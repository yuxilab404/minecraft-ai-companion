"""Copy a verified offline kit to an empty local HMCL instance. Never launch Minecraft."""
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent


def install(game):
    if not game.is_absolute() or game.drive.startswith("\\\\") or not game.is_dir():
        raise ValueError("Select a local, existing, absolute game directory.")
    game = game.resolve()
    mods = game / "mods"
    config = game / "config"
    if any(d.is_symlink() or d.resolve() != d for d in (mods, config, game / "saves")):
        raise ValueError("Use a separate instance without redirected mods or config.")
    if (game / "saves").exists() and any((game / "saves").iterdir()):
        raise ValueError("Please create a fresh instance without saves.")
    if mods.exists() and any(mods.glob("*.jar")):
        raise ValueError("Mods already installed. Use a fresh Fabric instance.")
    if (config / "aicompanion.json").exists():
        raise ValueError("Keeping existing companion settings.")
    files = json.loads((HERE / "checksums.json").read_bytes())
    parts = {}
    for name, digest in files.items():
        path = Path(name)
        if (len(path.parts) != 2 or path.drive or path.is_absolute() or ":" in name or
                not (name == "config/aicompanion.json" or
                     path.parts[0] == "mods" and path.suffix == ".jar")):
            raise ValueError("Invalid kit entry")
        data = (HERE / "instance" / path).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Checksum mismatch for " + name)
        parts[game / path] = data
    if len(parts) != 4 or config / "aicompanion.json" not in parts:
        raise ValueError("Incomplete kit")
    mods.mkdir(exist_ok=True)
    config.mkdir(exist_ok=True)
    created = []
    try:
        for target, data in parts.items():
            with target.open("xb") as stream:
                created.append(target)
                stream.write(data)
    except OSError:
        for target in reversed(created):
            target.unlink(missing_ok=True)
        raise
    print("Installed 3 mods and loopback config. Run windows/mock.cmd before starting the game.")


if __name__ == "__main__":
    try:
        install(Path(input("Empty HMCL 26.4.1 Fabric game folder: ").strip().strip('"')))
    except (ValueError, OSError, EOFError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
