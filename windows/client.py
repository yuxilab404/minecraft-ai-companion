"""Windows foreground launchers. No writes except an explicitly chosen new config."""
import json
import os
import re
import socket
import subprocess
import sys
import time
import threading
from http.client import HTTPConnection
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"
PORT = 31415


def configure():
    location = input("Game directory containing the mods folder: ").strip().strip('"')
    game = Path(location)
    if not game.is_absolute() or game.drive.startswith("\\\\") or not (game / "mods").is_dir():
        raise ValueError("Select an absolute local game folder containing mods.")
    target = game / "config" / "aicompanion.json"
    sample = (ROOT / "examples" / target.name).read_bytes()
    target.parent.mkdir(exist_ok=True)
    with target.open("xb") as config:
        config.write(sample)
    print("Created", target)


def health():
    connection = HTTPConnection(HOST, PORT, timeout=2)
    try:
        connection.request("GET", "/health")
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError(f"Health check returned HTTP {response.status}")
        status = json.loads(response.read(8192))
        if not isinstance(status, dict) or status.get("mode") not in ("live", "mock", "discover"):
            raise ValueError("Unexpected bridge mode.")
        return status["mode"]
    finally:
        connection.close()


def supervise(process, mode):
    print(f"Ready ({mode}) at http://{HOST}:{PORT}. Press Enter to stop.", flush=True)
    stop = threading.Event()

    def keyboard():
        try:
            sys.stdin.readline()
        finally:
            stop.set()

    threading.Thread(target=keyboard, daemon=True).start()
    deadline = time.monotonic() + 7200
    while not stop.wait(3):
        if time.monotonic() >= deadline or process.poll() is not None:
            return
        if health() != mode:
            raise RuntimeError("Bridge changed mode. Reconnect explicitly.")


def start(command, modes):
    with socket.socket() as probe:
        # Match asyncio's POSIX handling of sockets left in TIME_WAIT.
        if os.name == "posix":
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        probe.bind((HOST, PORT))
        probe.listen(1)
    with subprocess.Popen(command, cwd=ROOT) as process:
        try:
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    raise RuntimeError("Startup failed. Check port 31415 and the error above.")
                try:
                    actual = health()
                except OSError:
                    time.sleep(0.25)
                    continue
                if actual not in modes:
                    raise RuntimeError(f"Unexpected mode {actual}. Check port and backend.")
                # A second listener may have answered during a failed bind.
                time.sleep(0.3)
                if process.poll() is not None:
                    raise RuntimeError("Unexpected process exit.")
                supervise(process, actual)
                return
            raise RuntimeError("Health check timed out. Check the local or remote bridge.")
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()


def connect():
    alias = input("Existing trusted OpenSSH alias: ").strip()
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,62}", alias):
        raise ValueError("Use an existing alias of letters, digits, dot, dash or underscore.")
    ssh = Path(os.environ["SystemRoot"]) / "System32" / "OpenSSH" / "ssh.exe"
    start([
        str(ssh), "-N", "-T", "-n",
        "-o", "BatchMode=yes",
        "-o", "StrictHostKeyChecking=yes",
        "-o", "UpdateHostKeys=no",
        "-o", "ForwardAgent=no",
        "-o", "ForwardX11=no",
        "-o", "PermitLocalCommand=no",
        "-o", "ExitOnForwardFailure=yes",
        "-o", "ConnectTimeout=10",
        "-o", "ServerAliveInterval=15",
        "-o", "ServerAliveCountMax=2",
        "-L", f"{HOST}:{PORT}:{HOST}:{PORT}", alias,
    ], {"discover", "live"})


def main(action):
    if action == "configure":
        configure()
    elif action == "check":
        print("Mode:", health())
    elif action == "mock":
        start([sys.executable, "bridge.py", "--mock"], {"mock"})
    elif action == "connect":
        connect()
    else:
        raise ValueError("Choose configure, check, mock or connect.")


if __name__ == "__main__":
    try:
        main(sys.argv[1] if len(sys.argv) == 2 else "")
    except FileExistsError:
        sys.exit("Config already exists. Compare and merge manually.")
    except (OSError, ValueError, RuntimeError, EOFError) as error:
        sys.exit(f"Failed: {error}")
    except KeyboardInterrupt:
        sys.exit(130)
