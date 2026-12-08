#!/usr/bin/env python3
"""
AlgoSharp launcher: one command to set up and run on Windows, macOS or Linux.

    python algosharp.py setup            # once: Python env, packages, dashboard build, .env files
    python algosharp.py start            # run the app at http://127.0.0.1:8000 (+ built-in scheduler)
    python algosharp.py report           # this month's hand-trading report (long-term momentum)
    python algosharp.py news             # check NSE announcements for your stocks now
    python algosharp.py rebalance        # record the month in the paper ledger (after placing orders)
    python algosharp.py test             # run the offline test suite and the dashboard build
    python algosharp.py doctor           # check the installation

Standard library only, so it runs before anything is installed. Use `python3` on macOS/Linux
and `py` (or `python`) on Windows. Paper-only by default: no order reaches a broker unless
LIVE_TRADING_ENABLED=true is set in apex_terminal/.env (see docs/KITE_ORDERS.md).
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "apex_terminal"
FRONTEND = ROOT / "apex-terminal"
RESEARCH = ROOT / "research" / "ml"
VENV = ROOT / ".venv"
IS_WIN = platform.system() == "Windows"
MIN_PY = (3, 11)
MIN_NODE = 18
HOST, PORT = "127.0.0.1", 8000
STATE = RESEARCH / "data" / "scheduler_state.json"


# --------------------------------------------------------------------------- helpers

def say(msg: str) -> None:
    print(f"[algosharp] {msg}", flush=True)


def fail(msg: str) -> None:
    print(f"[algosharp] ERROR: {msg}", file=sys.stderr, flush=True)
    sys.exit(1)


def venv_python() -> Path:
    return VENV / ("Scripts/python.exe" if IS_WIN else "bin/python")


def npm() -> str:
    exe = shutil.which("npm.cmd" if IS_WIN else "npm") or shutil.which("npm")
    if not exe:
        fail(f"Node.js {MIN_NODE}+ (with npm) is required: https://nodejs.org/")
    return exe


def run(cmd: list, cwd: Path = ROOT, check: bool = True, env: dict | None = None) -> int:
    say("$ " + " ".join(str(c) for c in cmd))
    code = subprocess.call([str(c) for c in cmd], cwd=str(cwd), env=env)
    if check and code != 0:
        fail(f"command failed with exit code {code}")
    return code


def node_major() -> int | None:
    exe = shutil.which("node")
    if not exe:
        return None
    try:
        out = subprocess.check_output([exe, "--version"], text=True).strip().lstrip("v")
        return int(out.split(".")[0])
    except Exception:
        return None


def copy_env_templates() -> None:
    """Create apex_terminal/.env from the template, with a random per-install SECRET_KEY."""
    import secrets
    example, env = BACKEND / ".env.example", BACKEND / ".env"
    if example.exists() and not env.exists():
        shutil.copyfile(example, env)
        say(f"created {env.relative_to(ROOT)} (add your own keys there or in the dashboard's Settings)")
    if env.exists():
        lines = env.read_text().splitlines()
        weak = {"", "development_secret_key_change_in_prod"}
        changed = False
        for i, line in enumerate(lines):
            if line.startswith("SECRET_KEY=") and line.split("=", 1)[1].strip() in weak:
                lines[i] = f"SECRET_KEY={secrets.token_urlsafe(48)}"
                changed = True
        if not any(l.startswith("SECRET_KEY=") for l in lines):
            lines.append(f"SECRET_KEY={secrets.token_urlsafe(48)}")
            changed = True
        if changed:
            env.write_text("\n".join(lines) + "\n")
            say("generated a random SECRET_KEY for this install")


def ensure_installed() -> None:
    if not venv_python().exists():
        fail("not set up yet: run `python algosharp.py setup` first")


# --------------------------------------------------------------------------- commands

def cmd_setup(a) -> None:
    if sys.version_info < MIN_PY:
        fail(f"Python {MIN_PY[0]}.{MIN_PY[1]}+ is required (this is {platform.python_version()}): https://www.python.org/downloads/")
    nm = node_major()
    if nm is None or nm < MIN_NODE:
        fail(f"Node.js {MIN_NODE}+ is required (found {nm or 'none'}): https://nodejs.org/")
    say(f"Python {platform.python_version()}, Node {nm}, {platform.system()} {platform.machine()}")

    if not venv_python().exists():
        run([sys.executable, "-m", "venv", VENV])
    py = venv_python()
    run([py, "-m", "pip", "install", "--upgrade", "pip"])
    reqs = ["-r", BACKEND / "requirements.txt", "-r", RESEARCH / "requirements.txt"]
    if a.with_ai:
        reqs += ["-r", BACKEND / "requirements-ai.txt"]
    run([py, "-m", "pip", "install", *reqs])

    run([npm(), "ci" if (FRONTEND / "package-lock.json").exists() else "install"], cwd=FRONTEND)
    run([npm(), "run", "build"], cwd=FRONTEND)
    copy_env_templates()
    say("setup complete. Next: `python algosharp.py start`, then open http://127.0.0.1:8000")


def cmd_doctor(a) -> None:
    ok = True
    checks = [
        ("Python >= 3.11", sys.version_info >= MIN_PY),
        ("Node.js >= 18", (node_major() or 0) >= MIN_NODE),
        ("virtual env (.venv)", venv_python().exists()),
        ("dashboard built (apex-terminal/dist)", (FRONTEND / "dist" / "index.html").exists()),
        ("backend settings (apex_terminal/.env)", (BACKEND / ".env").exists()),
    ]
    for name, good in checks:
        say(f"{'OK  ' if good else 'MISS'} {name}")
        ok &= good
    env = {}
    if (BACKEND / ".env").exists():
        for line in (BACKEND / ".env").read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.split("#")[0].strip()
    live = env.get("LIVE_TRADING_ENABLED", "").lower() == "true"
    angel = all(env.get(k) for k in ("ANGEL_API_KEY", "ANGEL_CLIENT_CODE", "ANGEL_MPIN", "ANGEL_TOTP_SECRET"))
    say(f"live trading: {'ENABLED (real orders possible)' if live else 'off (paper only)'}")
    say(f"Angel One data keys: {'present' if angel else 'not set (intraday charts and paper trading need them)'}")
    if not ok:
        say("run `python algosharp.py setup` to fix the missing items")


def research(script: str, *args: str) -> int:
    ensure_installed()
    return run([venv_python(), script, *args], cwd=RESEARCH, check=False)


def cmd_report(a) -> None:
    if not a.skip_fetch:
        research("fetch.py")
    research("monthly_report.py")


def cmd_news(a) -> None:
    research("news_watch.py")


def cmd_rebalance(a) -> None:
    research("rebalance.py", *(["--show"] if a.show else []), *(["--capital", str(a.capital)] if a.capital else []))


def cmd_test(a) -> None:
    ensure_installed()
    code = run([venv_python(), "-m", "pytest", "tests/trading", "tests/backtest", "tests/intraday", "tests/safety",
                "tests/position", "tests/nse", "-q", "-p", "no:cacheprovider", "-W", "ignore"], cwd=BACKEND, check=False)
    code |= run([venv_python(), "test_features.py"], cwd=RESEARCH, check=False)
    code |= run([npm(), "run", "build"], cwd=FRONTEND, check=False)
    if code:
        fail("some checks failed (see above)")
    say("all checks passed")


# --------------------------------------------------------------------------- scheduler

def load_state() -> dict:
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {}


def save_state(s: dict) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(s, indent=1))


def scheduler(stop: threading.Event) -> None:
    """
    Runs inside `start`, so no cron / Task Scheduler / launchd is needed on any OS:
      * news watcher every 2 hours, weekdays 09:00–21:00 local time;
      * monthly report once, on the first weekday of a new month after 16:00.
    """
    while not stop.is_set():
        now = datetime.now()
        st = load_state()
        try:
            slot = f"{now:%Y-%m-%d}-{now.hour // 2}"
            if now.weekday() < 5 and 9 <= now.hour < 21 and st.get("news_slot") != slot:
                st["news_slot"] = slot
                save_state(st)
                research("news_watch.py")
            month = f"{now:%Y-%m}"
            if now.weekday() < 5 and now.hour >= 16 and st.get("report_month") != month:
                st["report_month"] = month
                save_state(st)
                research("fetch.py")
                research("monthly_report.py")
                say(f"monthly report written to {RESEARCH / 'data' / 'reports'}")
        except Exception as e:  # never let the scheduler kill the app
            say(f"scheduler: {e}")
        stop.wait(60)


def cmd_start(a) -> None:
    ensure_installed()
    copy_env_templates()
    if not (FRONTEND / "dist" / "index.html").exists():
        say("dashboard not built yet: building it now")
        run([npm(), "run", "build"], cwd=FRONTEND)
    env = dict(os.environ, PYTHONUNBUFFERED="1")
    server = subprocess.Popen([str(venv_python()), "-m", "uvicorn", "app.main:app", "--host", HOST, "--port", str(a.port)],
                              cwd=str(BACKEND), env=env)
    url = f"http://{HOST}:{a.port}"
    stop = threading.Event()
    for _ in range(120):
        if server.poll() is not None:
            fail("the backend exited during startup (see the messages above)")
        try:
            urllib.request.urlopen(f"{url}/health", timeout=2)
            break
        except Exception:
            time.sleep(1)
    say(f"AlgoSharp is running: {url}   (Ctrl+C to stop)")
    say("paper-only unless LIVE_TRADING_ENABLED=true in apex_terminal/.env")
    if not a.no_browser:
        webbrowser.open(url)
    if not a.no_scheduler:
        threading.Thread(target=scheduler, args=(stop,), daemon=True).start()
        say("scheduler on: NSE news every 2 h on weekdays, monthly report on the first weekday of each month")
    try:
        while server.poll() is None:
            time.sleep(1)
    except KeyboardInterrupt:
        say("stopping…")
    finally:
        stop.set()
        if server.poll() is None:
            if IS_WIN:
                server.terminate()
            else:
                server.send_signal(signal.SIGINT)
            try:
                server.wait(timeout=15)
            except subprocess.TimeoutExpired:
                server.kill()


def main() -> None:
    ap = argparse.ArgumentParser(prog="algosharp", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("setup", help="create the Python env, install packages, build the dashboard")
    p.add_argument("--with-ai", action="store_true", help="also install the optional AI copilot packages")
    p.set_defaults(fn=cmd_setup)
    p = sub.add_parser("start", help="run the app (backend + dashboard + scheduler)")
    p.add_argument("--port", type=int, default=PORT)
    p.add_argument("--no-browser", action="store_true")
    p.add_argument("--no-scheduler", action="store_true")
    p.set_defaults(fn=cmd_start)
    p = sub.add_parser("report", help="write this month's hand-trading report")
    p.add_argument("--skip-fetch", action="store_true", help="use the daily data already downloaded")
    p.set_defaults(fn=cmd_report)
    sub.add_parser("news", help="check NSE announcements now").set_defaults(fn=cmd_news)
    p = sub.add_parser("rebalance", help="record this month in the paper ledger")
    p.add_argument("--show", action="store_true")
    p.add_argument("--capital", type=float)
    p.set_defaults(fn=cmd_rebalance)
    sub.add_parser("test", help="run the offline tests and the dashboard build").set_defaults(fn=cmd_test)
    sub.add_parser("doctor", help="check the installation").set_defaults(fn=cmd_doctor)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
