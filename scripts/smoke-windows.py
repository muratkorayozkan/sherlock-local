"""Install and exercise the packaged app in an isolated Windows user folder."""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import time
from urllib.error import URLError
from urllib.request import Request, urlopen


def request(base, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    with urlopen(Request(base + path, data=data, headers={"Content-Type": "application/json"}),
                 timeout=5) as response:
        return response.read()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("setup", type=Path)
    setup = parser.parse_args().setup.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="sherlock-smoke-") as folder:
        root = Path(folder)
        windows = Path(os.environ["SystemRoot"])
        env = dict(os.environ, LOCALAPPDATA=str(root / "Local"), APPDATA=str(root / "Roaming"),
                   PATH=str(windows / "System32"))
        for key in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV"):
            env.pop(key, None)
        subprocess.run([str(setup), "--silent"], env=env, cwd=root, check=True, timeout=120)
        shortcut = root / "Roaming/Microsoft/Windows/Start Menu/Programs/Sherlock Local.lnk"
        assert shortcut.is_file(), "Start menu shortcut missing"
        app = root / "Local/Programs/SherlockLocal/SherlockLocal.exe"
        assert (app.parent / "licenses/Python.txt").is_file(), "Python license notice missing"
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        base = f"http://127.0.0.1:{port}"
        with (root / "server.log").open("wb") as log:
            process = subprocess.Popen([str(app), "--no-browser", "--port", str(port)],
                                       env=env, cwd=root, stdout=log, stderr=subprocess.STDOUT)
            try:
                for _ in range(100):
                    if process.poll() is not None:
                        raise RuntimeError("Installed app exited before startup")
                    try:
                        assert b"Sherlock Local" in request(base, "/")
                        break
                    except URLError:
                        time.sleep(0.2)
                else:
                    raise RuntimeError("Installed app did not start")
                assert "GitHub" in json.loads(request(base, "/api/sites"))["sites"]
                assert request(base, "/static/app.js")
                candidates = json.loads(request(base, "/api/name-candidates", {"name": "Octo Cat"}))["candidates"]
                assert candidates[0] == "octocat"
                matches = json.loads(request(base, "/api/github-name-search", {"name": "Linus Torvalds"}))["matches"]
                assert "torvalds" in matches
                job = json.loads(request(base, "/api/searches", {
                    "username": candidates[0], "sites": ["GitHub"], "source": "name_candidate",
                }))
                path = f"/api/searches/{job['id']}"
                for _ in range(120):
                    result = json.loads(request(base, path))
                    if result["state"] != "running":
                        break
                    time.sleep(0.25)
                assert result["state"] == "completed", result
                assert result["results"][0]["status"] == "found", result
                assert result["source"] == "name_candidate"
                csv = request(base, path + "/csv").decode("utf-8-sig")
                assert "octocat" in csv and "İsimden üretilen öneri" in csv
            except Exception:
                print((root / "server.log").read_text(encoding="utf-8", errors="replace"))
                raise
            finally:
                if process.poll() is None:
                    process.terminate()
                process.wait(timeout=10)
        subprocess.run([str(setup), "--silent", "--uninstall"], env=env, cwd=root, check=True, timeout=120)
        assert not app.parent.exists() and not shortcut.exists()
    print("Installer, Start menu shortcut, packaged app, live Sherlock search, CSV and uninstall passed.")


if __name__ == "__main__":
    main()
