"""Load the versioned site definitions shipped by Sherlock, without startup networking."""
import json
import hashlib
import os
import tempfile
from functools import lru_cache
from importlib.resources import files
from pathlib import Path
from threading import Lock

import requests

SOURCE = "https://raw.githubusercontent.com/sherlock-project/sherlock/master/sherlock_project/resources/data.json"
LIMIT = 4 * 1024 * 1024


@lru_cache(maxsize=1)
def site_catalog():
    data = json.loads(files("sherlock_project").joinpath("resources/data.json").read_text(encoding="utf-8"))
    return {name: info for name, info in data.items() if not name.startswith("$") and not info.get("isNSFW", False)}


def download_catalog():
    with requests.get(SOURCE, timeout=(5, 10), stream=True, allow_redirects=False) as response:
        if response.status_code != 200:
            raise ValueError("Sherlock kataloğu indirilemedi.")
        data = bytearray()
        for chunk in response.iter_content(65536):
            data.extend(chunk)
            if len(data) > LIMIT:
                raise ValueError("Katalog izin verilen boyutu aşıyor.")
        return json.loads(data)


class CatalogStore:
    def __init__(self, path=None, fetch=download_catalog):
        root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local" / "share")
        self.path = path or root / "Sherlock Local" / "catalog.json"
        self.fetch = fetch
        self.lock = Lock()

    def _read(self):
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {"active": None}

    def _write(self, state):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False, mode="w", encoding="utf-8") as stream:
            temporary = Path(stream.name)
            try:
                json.dump(state, stream, ensure_ascii=False)
                stream.close()
                temporary.replace(self.path)
            finally:
                temporary.unlink(missing_ok=True)

    def snapshot(self):
        with self.lock:
            state = self._read()
        active = state["active"]
        sites = site_catalog()
        if active is not None:
            sites = {name: {**definition, **active["rules"].get(name, {})} for name, definition in sites.items()}
        return sites, {
            "version": active["version"] if active else "Sherlock 0.16.0 · paket kataloğu",
            "rollback": "previous" in state,
        }

    def update(self):
        upstream = self.fetch()
        if not isinstance(upstream, dict):
            raise ValueError("Katalog biçimi geçersiz.")
        rules = {}
        compatible = 0
        for name, bundled in site_catalog().items():
            entry = upstream.get(name)
            if not isinstance(entry, dict) or entry.get("isNSFW") or entry.get("url") != bundled["url"]:
                continue
            # Retain bundled request targets, methods and payloads. Only update
            # message markers the installed engine can interpret safely.
            if entry.get("errorType") != bundled.get("errorType"):
                continue
            compatible += 1
            if bundled.get("errorType") != "message":
                continue
            marker = entry.get("errorMsg")
            markers = [marker] if isinstance(marker, str) else marker
            if (isinstance(markers, list) and 0 < len(markers) <= 32
                    and all(isinstance(m, str) and 0 < len(m) <= 512 for m in markers)
                    and marker != bundled.get("errorMsg")):
                rules[name] = {"errorMsg": marker}
        if not compatible:
            raise ValueError("Bu Sherlock sürümüyle uyumlu platform kuralı bulunamadı.")
        digest = hashlib.sha256(json.dumps(rules, sort_keys=True).encode()).hexdigest()[:12]
        active = {"version": digest, "rules": rules} if rules else None
        with self.lock:
            state = self._read()
            if state["active"] != active:
                self._write({"active": active, "previous": state["active"]})
        return {"changed_rules": len(rules)}

    def rollback(self):
        with self.lock:
            state = self._read()
            if "previous" not in state:
                raise ValueError("Geri dönülecek katalog bulunamadı.")
            self._write({"active": state["previous"]})
