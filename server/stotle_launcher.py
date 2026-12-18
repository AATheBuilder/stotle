"""Stotle launcher: the one visible window. Starts everything hidden, shows the model dashboard,
and when this window is closed (X) the Stotle server notices and stops the model and helpers."""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVER = ROOT / "server"
LOGS = ROOT / "logs"
STRATA_CMD = ROOT / "engine" / "app" / "terminal" / "current" / "bin" / "strata.cmd"
COMFY_DIR = Path(os.environ.get("COMFY_DIR") or r"C:\ComfyUI")
COMFY_PY = COMFY_DIR / ".venv" / "Scripts" / "python.exe"
COMFY_PYW = COMFY_DIR / ".venv" / "Scripts" / "pythonw.exe"
PYW = str(Path(sys.executable).with_name("pythonw.exe"))
PHONE = os.environ.get("STOTLE_PHONE_URL", "")


def local(key: str, env: str = "") -> str:
    """A value that belongs to this PC: the environment variable if set, else data/settings.json, else ""."""
    v = os.environ.get(env, "") if env else ""
    if v:
        return v
    try:
        return str(json.loads((ROOT / "data" / "settings.json").read_text(encoding="utf-8")).get(key) or "")
    except Exception:
        return ""


def engine_kind() -> str:
    kind = local("engine", "STOTLE_ENGINE")
    if kind in ("external", "basalt", "strata"):
        return kind
    return "strata" if STRATA_CMD.exists() else "external"


def basalt_monitor() -> None:
    """Basalt's own lines from its log, live: each reply's reading and writing speed."""
    path = LOGS / "basalt.log"
    print(f"  {DIM}Basalt live log (each reply's speed).  Dashboard: http://127.0.0.1:18080/{RST}\n")
    pos = path.stat().st_size if path.exists() else 0
    while True:
        try:
            with open(path, "rb") as f:
                f.seek(pos)
                chunk = f.read()
                pos = f.tell()
            for line in chunk.decode("utf-8", errors="replace").splitlines():
                if line.startswith("[server]") and " live " not in line:
                    print("  " + line.replace("[server] ", ""), flush=True)
        except Exception:
            pass
        time.sleep(0.5)

DETACHED = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
BREAKAWAY = 0x01000000              # CREATE_BREAKAWAY_FROM_JOB
NO_WINDOW = 0x08000000

LAV = "\033[38;2;154;140;255m"
DIM = "\033[2m"
OK = "\033[38;2;47;182;124m"
RST = "\033[0m"


def listening(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0


def kill_port(port: int) -> None:
    try:
        import psutil
        for c in psutil.net_connections(kind="tcp"):
            if c.laddr and c.laddr.port == port and c.status == psutil.CONN_LISTEN and c.pid:
                psutil.Process(c.pid).kill()
    except Exception:
        pass


def spawn(exe: str, script: Path, env: dict, log_name: str) -> None:
    out = open(LOGS / log_name, "ab")
    args = [exe, str(script)]
    for flags in (DETACHED | BREAKAWAY, DETACHED):   # breakaway is refused inside some job objects
        try:
            subprocess.Popen(args, cwd=str(SERVER), env=env, stdout=out, stderr=out,
                             stdin=subprocess.DEVNULL, creationflags=flags, close_fds=True)
            return
        except OSError:
            continue


def status() -> dict:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8070/api/status", timeout=3) as r:
            return json.load(r)
    except Exception:
        return {}


def open_app(url: str) -> None:
    """Opens Stotle: in its own window with no address bar when "app_window" is on in data/settings.json
    (the installer turns it on), otherwise as a tab in the default browser."""
    if local("app_window", "STOTLE_APP_WINDOW").lower() in ("true", "1", "yes"):
        roots = [os.environ.get(v, "") for v in ("ProgramFiles", "ProgramFiles(x86)", "LocalAppData")]
        for rel in (r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe"):
            for root in roots:
                exe = Path(root) / rel if root else None
                if exe and exe.exists():
                    subprocess.Popen([str(exe), f"--app={url}", "--window-size=1320,860"], creationflags=DETACHED)
                    return
    webbrowser.open(url)


def main() -> None:
    os.system("")  # enable colours
    for stream in (sys.stdout, sys.stderr):      # never fail on a symbol the console or a log file cannot show
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    LOGS.mkdir(exist_ok=True)
    print(f"\n  {LAV}Stotle{RST}  {DIM}starting…{RST}\n")

    env = dict(os.environ)
    env["STOTLE_OWNER_PID"] = str(os.getpid())
    env["STRATA_DATA_DIR"] = str(ROOT / "engine" / "app")

    # a fresh start: anything left over from an earlier run is replaced so it watches this window
    for port in (8070, 8071, 8072):
        if listening(port):
            kill_port(port)
    time.sleep(0.5)

    # ComfyUI: your own start script ("comfy_start" in data/settings.json or STOTLE_COMFY_START), else its main.py
    comfy_start = local("comfy_start", "STOTLE_COMFY_START")
    if listening(8188):
        pass
    elif comfy_start and Path(comfy_start).exists():
        print(f"  {DIM}starting the picture engine (ComfyUI)…{RST}")
        env["STOTLE_STOP_COMFY"] = "1"
        subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", comfy_start],
                         creationflags=NO_WINDOW)
    elif COMFY_PY.exists() and (COMFY_DIR / "main.py").exists():
        print(f"  {DIM}starting the picture engine (ComfyUI)…{RST}")
        env["STOTLE_STOP_COMFY"] = "1"
        out = open(LOGS / "comfyui.log", "ab")
        subprocess.Popen([str(COMFY_PY), "-u", "-s", str(COMFY_DIR / "main.py"), "--port", "8188", "--disable-auto-launch"],
                         cwd=str(COMFY_DIR), stdout=out, stderr=out, stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)

    if COMFY_PYW.exists():
        spawn(str(COMFY_PYW), SERVER / "stotle_media.py", env, "media.log")
    else:
        print(f"  {DIM}ComfyUI was not found at {COMFY_DIR}, so pictures, video and music are off.{RST}")
        print(f"  {DIM}Install it there, or set COMFY_DIR to where it lives. Chat works without it.{RST}")
    spawn(PYW, SERVER / "stotle_voice.py", env, "voice.log")
    spawn(PYW, SERVER / "stotle_server.py", env, "server.log")

    kind = engine_kind()
    if kind == "external":
        print(f"  {DIM}looking for your model server at {local('model_url', 'STOTLE_MODEL_URL') or 'http://127.0.0.1:18080'}…{RST}")
    else:
        print(f"  {DIM}loading the model on {'Basalt' if kind == 'basalt' else 'Strata'} (about a minute)…{RST}")
    t0 = time.time()
    last = ""
    while True:
        st = (status().get("engine") or {})
        state = st.get("state", "")
        if state == "ready":
            break
        if state == "error" and kind == "external":
            # no model server yet: open Stotle anyway, it explains what to start and finds it by itself later
            print(f"\n  {DIM}{st.get('detail')}{RST}")
            break
        if state == "error":
            print(f"\n  The model did not start: {st.get('detail')}\n  Details: {LOGS / 'stotle_server.log'}")
            input("\n  Press Enter to close.")
            return
        if state and state != last:
            last = state
        if time.time() - t0 > 600:
            print("\n  Still not ready after 10 minutes. See logs\\stotle_server.log")
            input("\n  Press Enter to close.")
            return
        time.sleep(1.5)

    print(f"\n  {OK}●{RST} {'Ready' if state == 'ready' else 'Open'} in {time.time() - t0:.0f} s")
    print(f"    Laptop  http://127.0.0.1:8070")
    if PHONE:
        print(f"    Phone   {PHONE}")
    print(f"\n  {DIM}Close this window (X) to stop Stotle.{RST}\n")
    open_app("http://127.0.0.1:8070/")
    time.sleep(2)

    # the dashboard: Strata's live monitor (q leaves it; Stotle keeps running until this window closes)
    if engine_kind() == "basalt":
        basalt_monitor()
    elif STRATA_CMD.exists():
        subprocess.call(["cmd.exe", "/c", str(STRATA_CMD), "monitor", "--url", "http://127.0.0.1:18080"], env=env)
    print(f"\n  {LAV}Stotle{RST} is still running.  {DIM}Close this window (X) to stop it.{RST}\n")
    while True:
        time.sleep(3600)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
