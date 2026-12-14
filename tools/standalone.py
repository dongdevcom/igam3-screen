"""Linux foreground supervisor and detached launcher for LXC."""
import os
import subprocess
import sys
import time
from pathlib import Path

from platform_support import matching_processes, stop_processes

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".standalone"


class Service:
    def __init__(self, name, script, arg):
        self.script = ROOT / "tools" / script
        self.arg = arg
        self.log = STATE / (name + ".log")

    def processes(self):
        return [p for p in matching_processes(self.script, self.arg)
                if p.info["cmdline"][1:3] == [str(self.script), self.arg]
                and "--worker" not in p.info["cmdline"]]

    def state(self):
        return "active" if self.processes() else "inactive"

    def autostart(self):
        return False

    def set_autostart(self, enabled, now=False):
        if self.arg == "--lan" and now:
            return self.start() if enabled else self.stop()
        print("Use the optional LXC boot unit in docs/proxmox-lxc.md", file=sys.stderr)
        return 1

    def start(self):
        if self.processes():
            return 0
        if self.log.exists() and self.log.stat().st_size > 2**20:
            self.log.replace(self.log.with_suffix(".old"))
        with self.log.open("ab") as log:
            proc = subprocess.Popen([sys.executable, str(self.script), self.arg],
                                    cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log,
                                    stderr=subprocess.STDOUT, start_new_session=True,
                                    env=dict(os.environ, PYTHONUNBUFFERED="1"))
        time.sleep(.4)
        return 0 if proc.poll() is None else proc.returncode or 1

    def stop(self):
        stop_processes(self.processes(), timeout=12)
        return 0

    def restart(self):
        self.stop()
        return self.start()


def supervise(core):
    lock = core.lock_once("display")
    if lock is None:
        raise SystemExit("Display already running")
    stop = core.stop_on_signals()
    last = None
    index = 0
    while not stop.is_set():
        port = core.find_port()
        if not port or not os.access(port, os.R_OK | os.W_OK):
            reason = f"Waiting for serial device (check LXC passthrough and dialout): {port}"
            if last != reason:
                print(reason, flush=True)
                last = reason
            stop.wait(5)
            continue
        last = None
        settings = core.load_settings()
        rotate = settings["mode"] == "kuma" and settings["kuma"].get("rotate")
        mode = "stats" if rotate and index % 2 else settings["mode"]
        child = subprocess.Popen([sys.executable, str(core.TOOLS / "igam3_screen.py"), "run", "--worker"],
                                 env=dict(os.environ, IGAM3_WORKER=mode),
                                 pass_fds=(lock.fileno(),))
        deadline = time.monotonic() + 60 if rotate else float("inf")
        try:
            while child.poll() is None and not stop.wait(1):
                if time.monotonic() >= deadline:
                    index += 1
                    break
                if not os.path.exists(port):
                    break
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=7)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
        if time.monotonic() < deadline and not stop.is_set():
            print(f"Screen worker exited ({child.returncode}), retry in 5s", flush=True)
            stop.wait(5)
