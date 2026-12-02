#!/usr/bin/env python3
"""Visual Archive watchdog.

Checks GET /health every interval. If the server is not answering, it restarts
uvicorn and records the event. Runs until stopped.

Start:  python ops\\watchdog.py
Stop:   create the file ops\\watchdog.stop
"""
import json, os, subprocess, sys, time, urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.environ.get("WNE_ARCHIVE_DATA", os.path.join(ROOT, "data"))
LOG = os.path.join(ROOT, "ops", "watchdog.log")
STOP = os.path.join(ROOT, "ops", "watchdog.stop")
PIDFILE = os.path.join(ROOT, "ops", "watchdog.pid")
HEALTH = "http://127.0.0.1:18904/health"
INTERVAL = 20
PYTHON = sys.executable


def log(msg):
    line = f"{datetime.now(timezone.utc).isoformat()}  {msg}"
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass
    print(line, flush=True)


def healthy():
    try:
        with urllib.request.urlopen(HEALTH, timeout=8) as r:
            return r.status == 200
    except Exception:
        return False


def start_server():
    log("starting uvicorn on 127.0.0.1:18904")
    env = dict(os.environ)
    env["WNE_ARCHIVE_DATA"] = DATA
    proc = subprocess.Popen(
        [PYTHON, "-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", "18904"],
        cwd=ROOT, env=env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=getprocessflags(),
    )
    log(f"uvicorn pid={proc.pid}")
    return proc


def getprocessflags():
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


def main():
    os.makedirs(os.path.join(ROOT, "ops"), exist_ok=True)
    if os.path.exists(STOP):
        os.remove(STOP)
    with open(PIDFILE, "w") as f:
        f.write(str(os.getpid()))
    log(f"watchdog start pid={os.getpid()} root={ROOT}")
    server = None
    restarts = 0
    try:
        while not os.path.exists(STOP):
            if healthy():
                if server is None:
                    log("server healthy (adopted external process)")
                server = None
            else:
                if server is None or server.poll() is not None:
                    restarts += 1
                    log(f"health check FAILED - restart #{restarts}")
                    server = start_server()
                    for _ in range(12):
                        time.sleep(2)
                        if healthy():
                            log("server recovered")
                            break
                    else:
                        log("server did NOT recover within 24s")
            time.sleep(INTERVAL)
    except KeyboardInterrupt:
        pass
    finally:
        log(f"watchdog stop (restarts={restarts})")
        try:
            os.remove(PIDFILE)
        except OSError:
            pass


if __name__ == "__main__":
    main()
