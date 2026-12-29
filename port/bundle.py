"""Assemble the personal Windows test kit from a successful local build."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile
from build import ROOT, BUILD, LIBS, MOD, jar, digest

KIT = BUILD / "companion-26.4.1-preview1-windows.zip"


def bundle():
    repo = ROOT.parent
    entries = {name: (repo / name).read_bytes() for name in (
        "LICENSE", "README.md", "UPSTREAM.md", "VALIDATION.md", "bridge.py", "providers.py",
        "protocol.py", "cage_backend.py", "smoke.py", "examples/aicompanion.json")}
    for path in (repo / "windows").iterdir():
        if path.suffix in (".cmd", ".py", ".md"):
            entries["windows/" + path.name] = path.read_bytes()
    for name in ("LICENSE", "LICENSE.GPL-3.0.txt", "NOTICE", "upstream.patch", "deps.lock.json",
                 "build.py", "bundle.py", "install.py", "install.cmd", "mixin-check/Offline.java",
                 "mixin-check/verify.py", "README.md"):
        entries["port/" + name] = (ROOT / name).read_bytes()
    for name in ("install.py", "install.cmd", "README.md"):
        entries["START-HERE.md" if name == "README.md" else name] = (ROOT / name).read_bytes()
    files = {"mods/" + MOD: (BUILD / MOD).read_bytes(),
             "config/aicompanion.json": entries["examples/aicompanion.json"]}
    for _, sha, name in LIBS:
        if name.startswith(("architectury-fabric-", "fabric-api-0.")):
            path = BUILD / "cache" / name
            if digest(path) != sha:
                raise ValueError("Invalid dependency " + name)
            files["mods/" + name] = path.read_bytes()
    entries.update({"instance/" + key: data for key, data in files.items()})
    entries["checksums.json"] = json.dumps(
        {key: hashlib.sha256(data).hexdigest() for key, data in files.items()}, indent=2).encode()
    KIT.write_bytes(jar(entries))
    print(digest(KIT), KIT)


def test():
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp).resolve() / "Companion kit"
        with zipfile.ZipFile(KIT) as z:
            z.extractall(folder)
        game = folder.parent / "HMCL test"
        game.mkdir()
        cmd = (["cmd.exe", "/d", "/c", "install.cmd"] if os.name == "nt" else
               [sys.executable, "-I", "-X", "utf8", "install.py"])

        def invoke(ok):
            proc = subprocess.run(cmd, cwd=folder, input=str(game) + "\n", encoding="utf-8",
                                  env=dict(os.environ, COMPANION_SMOKE="1"), timeout=30)
            assert (proc.returncode == 0) == ok

        invoke(True)
        assert len(list((game / "mods").glob("*.jar"))) == 3
        config = game / "config/aicompanion.json"
        assert config.read_bytes() == (folder / "examples/aicompanion.json").read_bytes()
        config.write_bytes(b"keep")
        invoke(False)
        assert config.read_bytes() == b"keep"
        game = folder.parent / "Fresh"
        game.mkdir()
        (folder / "instance/mods" / MOD).write_bytes(b"invalid")
        invoke(False)
        assert not list(game.iterdir())
        subprocess.run([sys.executable, "windows/smoke.py"], cwd=folder, check=True, timeout=50)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    bundle()
    if args.test:
        test()
