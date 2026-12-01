import csv
import io
import sys
import time

from fastapi.testclient import TestClient

from sherlock_local.app import create_app
from sherlock_local.catalog import CatalogStore, site_catalog
from sherlock_local.jobs import JobManager


def test_catalog_update_keeps_network_targets_and_survives_restart(tmp_path):
    name, original = next((name, entry) for name, entry in site_catalog().items()
                          if entry["errorType"] == "message")
    path = tmp_path / "catalog.json"
    upstream = {name: {**original, "errorMsg": ["new marker"], "urlProbe": "https://example.invalid/{}"}}
    store = CatalogStore(path, fetch=lambda: upstream)
    with TestClient(create_app(catalog=store), base_url="http://127.0.0.1:8765") as client:
        assert client.post("/api/catalog/update").json() == {"changed_rules": 1}
        assert client.get("/api/sites").json()["catalog"]["rollback"]
        loaded, _ = CatalogStore(path).snapshot()
        assert loaded[name] == {**original, "errorMsg": ["new marker"]}
        upstream.clear()
        assert client.post("/api/catalog/update").status_code == 502
        assert store.snapshot()[0][name] == loaded[name]
        assert client.post("/api/catalog/rollback").status_code == 200
        assert CatalogStore(path).snapshot()[0][name] == original


def test_retry_keeps_unselected_results_and_counts_only_new_checks(tmp_path):
    script = tmp_path / "worker.py"
    script.write_text(
        "import json, sys\n"
        "p = json.loads(sys.stdin.readline())\n"
        "for site in p['sites']:\n"
        "    print(json.dumps(dict(type='result', site=site, "
        "status='unknown' if len(p['sites']) == 2 else 'found', "
        "url='https://example.com/alice')))\n"
        "print(json.dumps(dict(type='done')))\n",
        encoding="utf-8",
    )
    manager = JobManager(command_factory=lambda _: [sys.executable, str(script)])

    def completed(client, job_id):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            job = client.get(f"/api/searches/{job_id}").json()
            if job["state"] == "completed":
                return job
            time.sleep(0.02)
        raise AssertionError("Search did not complete")

    with TestClient(create_app(manager, CatalogStore(tmp_path / "catalog.json")),
                    base_url="http://127.0.0.1:8765") as client:
        first = client.post("/api/searches", json={
            "username": "alice", "sites": ["GitHub", "Reddit"], "source": "github_name",
        })
        assert first.status_code == 202
        job = completed(client, first.json()["id"])
        url = f"/api/searches/{job['id']}/retry"
        assert client.post(url, json={"sites": ["GitLab"]}).status_code == 422
        retry = client.post(url, json={"sites": ["GitHub", "GitHub"]})
        assert retry.status_code == 202
        result = completed(client, retry.json()["id"])
        assert result["checked"] == result["total"] == 1
        assert job["source"] == result["source"] == "github_name"
        assert {row["site"]: row["status"] for row in result["results"]} == {
            "GitHub": "found",
            "Reddit": "unknown",
        }
        assert client.get(f"/api/searches/{job['id']}").json()["results"] == job["results"]
        exported = client.get(f"/api/searches/{result['id']}/csv")
        rows = list(csv.DictReader(io.StringIO(exported.content.decode("utf-8-sig"))))
        assert [row["Kullanıcı adı kaynağı"] for row in rows] == ["GitHub isim araması"] * 2
