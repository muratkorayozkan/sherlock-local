import csv
import io
import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from requests.exceptions import RequestException
from starlette.middleware.trustedhost import TrustedHostMiddleware

from sherlock_local.catalog import CatalogStore
from sherlock_local.jobs import BusyError, JobManager
from sherlock_local.names import github_name_matches, username_candidates

STATIC = Path(__file__).parent / "static"
SOURCE_LABELS = {
    "manual": "Elle girildi",
    "name_candidate": "İsimden üretilen öneri",
    "github_name": "GitHub isim araması",
}


class SearchRequest(BaseModel):
    username: str
    source: Literal["manual", "name_candidate", "github_name"] = "manual"
    sites: list[str] = Field(default_factory=list, max_length=1000)
    timeout: int = Field(default=15, ge=3, le=60)

    @field_validator("username")
    @classmethod
    def valid_username(cls, value):
        value = value.strip()
        if not re.fullmatch(r"[\w][\w.\-]{0,63}", value, re.UNICODE):
            raise ValueError("1–64 karakter kullanın: harf, rakam, alt çizgi, nokta veya tire.")
        return value

class RetryRequest(BaseModel):
    sites: list[str] = Field(min_length=1, max_length=1000)
    timeout: int = Field(default=15, ge=3, le=60)


class NameRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)


def csv_cell(value):
    value = str(value if value is not None else "")
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")) else value


def create_app(manager=None, catalog=None):
    manager = manager or JobManager()
    catalog = catalog or CatalogStore()

    @asynccontextmanager
    async def lifespan(app):
        yield
        manager.close()

    app = FastAPI(title="Sherlock Local", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "[::1]"])

    @app.middleware("http")
    async def local_boundary(request: Request, call_next):
        if request.method in {"POST", "DELETE", "PUT", "PATCH"}:
            origin = request.headers.get("origin")
            expected = f"{request.url.scheme}://{request.headers.get('host', '')}"
            if (origin and origin != expected) or request.headers.get("sec-fetch-site") == "cross-site":
                return JSONResponse({"detail": "Yalnızca yerel uygulamadan gelen isteklere izin verilir."}, status_code=403)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        response.headers["Cache-Control"] = "no-store"
        return response

    def get_job(job_id):
        try:
            return manager.get(job_id)
        except KeyError:
            raise HTTPException(404, "Arama bulunamadı. Uygulama yeniden başlatılmış olabilir.")

    @app.get("/api/sites")
    def sites():
        definitions, revision = catalog.snapshot()
        names = sorted(definitions, key=str.casefold)
        popular = [name for name in ["GitHub", "Reddit", "Instagram", "YouTube", "Pinterest", "Twitch", "Steam", "GitLab", "Medium", "Spotify"] if name in names]
        return {"sites": names, "popular": popular, "engine": "Sherlock 0.16.0", "catalog": revision}

    def validated_candidates(body):
        try:
            candidates = username_candidates(body.name)
        except ValueError as error:
            raise HTTPException(422, str(error))
        if not candidates:
            raise HTTPException(422, "Bu addan geçerli uzunlukta bir kullanıcı adı üretilemedi.")
        return candidates

    @app.post("/api/name-candidates")
    def name_candidates(body: NameRequest):
        candidates = validated_candidates(body)
        accented = username_candidates(body.name, preserve_accents=True)
        return {"candidates": candidates, "accented_candidates": [
            candidate for candidate in accented if not candidate.isascii() and candidate not in candidates
        ]}

    @app.post("/api/github-name-search")
    def github_name_search(body: NameRequest):
        validated_candidates(body)
        try:
            return {"matches": github_name_matches(body.name)}
        except RequestException as error:
            raise HTTPException(502, "GitHub’a bağlanılamadı.") from error
        except ValueError as error:
            raise HTTPException(502, str(error)) from error

    @app.post("/api/catalog/update")
    def update_catalog():
        try:
            return catalog.update()
        except (RequestException, ValueError, OSError):
            raise HTTPException(502, "Katalog güncellenemedi. Mevcut katalog korunuyor.")

    @app.post("/api/catalog/rollback")
    def rollback_catalog():
        try:
            catalog.rollback()
            return catalog.snapshot()[1]
        except ValueError as error:
            raise HTTPException(409, str(error))
        except OSError:
            raise HTTPException(503, "Katalog geri yüklenemedi.")

    def launch(username, sites, timeout, *, source="manual", previous=None):
        definitions, revision = catalog.snapshot()
        names = list(dict.fromkeys(sites)) or list(definitions)
        if any(name not in definitions for name in names):
            raise HTTPException(422, "Bilinmeyen platform seçildi.")
        try:
            return manager.start(username, names, timeout, definitions={name: definitions[name] for name in names},
                                 catalog_version=revision["version"], previous=previous, source=source)
        except BusyError as error:
            raise HTTPException(409, str(error))
        except OSError:
            raise HTTPException(503, "Arama motoru başlatılamadı. Kurulumu kontrol edin.")

    @app.post("/api/searches", status_code=202)
    def start_search(body: SearchRequest):
        return launch(body.username, body.sites, body.timeout, source=body.source)

    @app.post("/api/platform-preview")
    def platform_preview(body: SearchRequest):
        definitions, _ = catalog.snapshot()
        names = list(dict.fromkeys(body.sites))
        if any(name not in definitions for name in names):
            raise HTTPException(422, "Bilinmeyen platform seçildi.")
        incompatible = []
        no_rule = []
        for name in names:
            pattern = definitions[name].get("regexCheck")
            if not pattern:
                no_rule.append(name)
            elif re.search(pattern, body.username) is None:
                incompatible.append(name)
        return {"checked": len(names), "incompatible": incompatible, "no_rule": no_rule}

    @app.post("/api/searches/{job_id}/retry", status_code=202)
    def retry_search(job_id: str, body: RetryRequest):
        job = get_job(job_id)
        if job["state"] == "running":
            raise HTTPException(409, "Önce devam eden aramayı tamamlayın veya durdurun.")
        observed = {row["site"] for row in job["results"]}
        if not set(body.sites) <= observed:
            raise HTTPException(422, "Yalnızca mevcut sonuçlar yeniden kontrol edilebilir.")
        return launch(job["username"], body.sites, body.timeout, previous=job)

    @app.get("/api/searches/{job_id}")
    def snapshot(job_id: str):
        return get_job(job_id)

    @app.delete("/api/searches/{job_id}")
    def cancel(job_id: str):
        get_job(job_id)
        return manager.cancel(job_id)

    @app.get("/api/searches/{job_id}/csv")
    def export(job_id: str):
        job = get_job(job_id)
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(["Kullanıcı adı", "Platform", "Durum", "Profil URL", "Süre (sn)", "Açıklama", "Kullanıcı adı kaynağı", "HTTP", "Katalog"])
        labels = {"found": "Bulundu", "absent": "Bulunamadı", "unknown": "Kontrol edilemedi"}
        source = SOURCE_LABELS.get(job.get("source"), "Kaynak kaydedilmedi")
        for result in job["results"]:
            writer.writerow([csv_cell(v) for v in [
                job["username"], result["site"], labels[result["status"]], result["url"],
                result.get("elapsed"), result.get("detail"), source, result.get("http_status"),
                result.get("catalog_version"),
            ]])
        return Response(output.getvalue().encode("utf-8-sig"), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="sherlock-{job_id[:8]}.csv"'})

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    STATIC.mkdir(exist_ok=True)
    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


app = create_app()
