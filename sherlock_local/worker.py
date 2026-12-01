"""Isolated Sherlock worker. stdin: request JSON; stdout: JSON-line events."""
import contextlib
import copy
import json
import sys
import time

from requests import exceptions
from sherlock_project.notify import QueryNotify
from sherlock_project.sherlock import sherlock

from sherlock_local.catalog import site_catalog

MAX_AUTO_RETRIES = 8
RETRYABLE_HTTP = {500, 502, 503, 504}


def run_scan(payload, emit):
    catalog = payload.get("definitions") or site_catalog()
    names = payload.get("sites") or list(catalog)
    data = {name: copy.deepcopy(catalog[name]) for name in names}
    emit({"type": "started", "total": len(data)})
    deferred = {}

    class Notify(QueryNotify):
        def __init__(self, definitions, allow_retry):
            super().__init__()
            self.definitions = definitions
            self.allow_retry = allow_retry

        def update(self, result):
            status = {"Claimed": "found", "Available": "absent"}.get(result.status.value, "unknown")
            detail = {
                "found": "Sherlock’un platform kuralı bir profil eşleşmesi buldu.",
                "absent": "Sherlock’un platform kuralı profil eşleşmesi bulamadı.",
                "unknown": "Profil durumu doğrulanamadı.",
            }[status]
            code = None
            timed_out = False
            # Sherlock 0.16 calls every non-2xx status_code response Available.
            # Its completed future lets the adapter distinguish errors from 404.
            future = self.definitions[result.site_name].get("request_future")
            if future is not None and future.done():
                try:
                    code = future.result().status_code
                    if code in (404, 410):
                        status = "absent"
                        detail = f"Platform profilin bulunmadığını bildirdi (HTTP {code})."
                    elif code >= 400:
                        status = "unknown"
                        detail = ("Platform istek sınırına ulaştı (HTTP 429)." if code == 429
                                  else f"Platform HTTP {code} yanıtı verdi. Profil doğrulanamadı.")
                except exceptions.Timeout:
                    timed_out = True
                    status = "unknown"
                    detail = "Platform yanıtı zaman aşımına uğradı."
                except exceptions.RequestException:
                    status = "unknown"
                    detail = "Platforma bağlanılamadı."
                except Exception:
                    status = "unknown"
                    detail = "Platform yanıtı işlenemedi."
            if result.status.value == "Illegal":
                detail = "Kullanıcı adı bu platformun biçimine uygun değil."
            elif result.status.value == "WAF":
                status = "unknown"
                detail = "Platform otomatik isteği engelledi."
            event = {"type": "result", "site": result.site_name, "url": result.site_url_user,
                     "status": status, "detail": detail, "elapsed": result.query_time, "http_status": code}
            if (self.allow_retry and len(deferred) < MAX_AUTO_RETRIES
                    and result.status.value not in {"Illegal", "WAF"}
                    and self.definitions[result.site_name].get("request_method") in {None, "GET", "HEAD"}
                    and (timed_out or code in RETRYABLE_HTTP)):
                deferred[result.site_name] = event
                return
            if not self.allow_retry:
                deferred.pop(result.site_name, None)
                event["detail"] += " Bir kez yeniden kontrol edildi."
            emit(event)

    username, timeout = payload["username"], payload.get("timeout", 15)
    sherlock(username, data, Notify(data, True), timeout=timeout)
    if deferred:
        time.sleep(1)
        retry_data = {name: copy.deepcopy(catalog[name]) for name in deferred}
        try:
            sherlock(username, retry_data, Notify(retry_data, False), timeout=timeout)
        except Exception:
            # Keep the first-pass outcomes if an optional retry cannot complete.
            pass
        for event in deferred.values():
            emit(event)
    emit({"type": "done"})


def main():
    output = sys.stdout

    def emit(event):
        output.write(json.dumps(event, ensure_ascii=True) + "\n")
        output.flush()

    try:
        payload = json.loads(sys.stdin.readline())
        # Upstream diagnostics must not corrupt the JSON protocol.
        with contextlib.redirect_stdout(sys.stderr):
            run_scan(payload, emit)
    except Exception:
        emit({"type": "error", "message": "Sherlock araması tamamlanamadı. Bağlantınızı kontrol edip yeniden deneyin."})
        sys.exit(1)


if __name__ == "__main__":
    main()
