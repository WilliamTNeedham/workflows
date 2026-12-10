# docs/webui/devserver.md
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

WEB_DIR: Path = Path(__file__).resolve().parents[3] / "web"
HOST = "localhost"
START_TIMEOUT = 40.0
POLL_SECONDS = 0.25
REQUEST_SECONDS = 1.0
QUIET_WARNING = "VITE_CONFIG_NATIVE_IGNORE_WARNING"


def npm_path() -> str | None:
    return shutil.which("npm")


def available(web_dir: Path = WEB_DIR) -> bool:
    return (web_dir / "package.json").is_file() and npm_path() is not None


def ensure_dependencies(web_dir: Path = WEB_DIR) -> bool:
    if (web_dir / "node_modules").is_dir():
        return True
    npm = npm_path()
    if npm is None:
        return False
    print("web/node_modules is missing; running 'npm install' in " + str(web_dir) + " ...", flush=True)
    done = subprocess.run([npm, "install"], cwd=web_dir)
    if done.returncode != 0:
        print("npm install failed (exit code " + str(done.returncode) + ").", file=sys.stderr, flush=True)
        return False
    return True


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind((HOST, 0))
        return int(probe.getsockname()[1])


def responds(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=REQUEST_SECONDS):
            return True
    except (urllib.error.URLError, OSError):
        return False


class DevServer:
    def __init__(self, web_dir: Path = WEB_DIR) -> None:
        self.web_dir = web_dir
        self.process: subprocess.Popen[bytes] | None = None
        self.url = ""

    def start(self) -> bool:
        npm = npm_path()
        if npm is None:
            return False
        port = free_port()
        self.url = "http://" + HOST + ":" + str(port)
        print("Starting the web dev server at " + self.url + " ...", flush=True)
        environment = {**os.environ, QUIET_WARNING: "true"}
        options: dict[str, object] = {"start_new_session": True} if os.name != "nt" else {}
        self.process = subprocess.Popen(
            [npm, "run", "dev", "--", "--port", str(port), "--strictPort"],
            cwd=self.web_dir,
            env=environment,
            stdout=subprocess.DEVNULL,
            **options,
        )
        deadline = time.monotonic() + START_TIMEOUT
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                print("The web dev server stopped early (exit code " + str(self.process.returncode) + ").", file=sys.stderr, flush=True)
                return False
            if responds(self.url):
                print("The web dev server is ready; edits to web/src reload live.", flush=True)
                return True
            time.sleep(POLL_SECONDS)
        print("The web dev server did not answer in time.", file=sys.stderr, flush=True)
        self.stop()
        return False

    def stop(self) -> None:
        process = self.process
        self.process = None
        if process is None or process.poll() is not None:
            return
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            os.killpg(os.getpgid(process.pid), signal.SIGTERM)
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
