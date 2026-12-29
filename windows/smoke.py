"""Drive the foreground mock over real HTTP. No game, SSH or provider required."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from http.client import HTTPConnection
from pathlib import Path
from uuid import uuid4

from client import HOST, PORT, ROOT, health


def launcher(name):
    if os.name == "nt":
        return ["cmd.exe", "/d", "/c", f"windows\\{name}.cmd"]
    return [sys.executable, "-I", "windows/client.py", name]


def check_config():
    with tempfile.TemporaryDirectory() as temp:
        game = Path(temp).resolve() / "Test game"
        (game / "mods").mkdir(parents=True)
        command = launcher("configure")
        args = dict(input=f'"{game}"\n\n', text=True, cwd=ROOT, timeout=10)
        subprocess.run(command, check=True, **args)
        config = game / "config" / "aicompanion.json"
        sample = json.loads(config.read_bytes())
        assert sample["llm"]["clientBrain"] is False
        assert sample["llm"]["endpoint"] == f"http://{HOST}:{PORT}"
        assert sample["llm"]["model"] == "companion"
        assert sample["llm"]["useGrammar"] is True
        assert sample["behavior"]["triggerPrefix"] == "@"
        config.write_bytes(b"{}")
        assert subprocess.run(command, **args).returncode != 0
        assert config.read_bytes() == b"{}"


def check_chat():
    body = {
        "model": "companion",
        "messages": [
            {"role": "system", "content": "Reply using reason, command and message."},
            {"role": "user", "content": "你好，报告现在的状态。"},
        ],
        "response_format": {"type": "json_object"},
    }
    headers = {"Content-Type": "application/json", "x-grok-conv-id": f"aicompanion-{uuid4()}"}
    connection = HTTPConnection(HOST, PORT, timeout=5)
    try:
        connection.request("POST", "/v1/chat/completions", json.dumps(body).encode(), headers)
        response = connection.getresponse()
        assert response.status == 200, response.status
        message = json.load(response)["choices"][0]["message"]
        assert message["role"] == "assistant"
        reply = json.loads(message["content"])
        assert reply["command"] == "" and "MOCK" in reply["message"]
        assert isinstance(reply["reason"], str)
    finally:
        connection.close()


def main():
    os.environ["COMPANION_SMOKE"] = "1"
    check_config()
    with subprocess.Popen(launcher("mock"), cwd=ROOT, stdin=subprocess.PIPE, text=True) as process:
        try:
            for _ in range(100):
                if process.poll() is not None:
                    raise RuntimeError("Mock launcher exited during startup.")
                try:
                    assert health() == "mock"
                    break
                except OSError:
                    time.sleep(0.1)
            else:
                raise RuntimeError("No mock listener.")
            subprocess.run(launcher("check"), cwd=ROOT, check=True, timeout=10)
            check_chat()
        finally:
            try:
                process.communicate("\n", timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                raise
        assert process.returncode == 0
    with socket.socket() as probe:
        assert probe.connect_ex((HOST, PORT)) != 0, "Mock still running."
    print("Sample config, HTTP protocol and foreground cleanup passed.")


if __name__ == "__main__":
    main()
