"""Build and test the LGPL port with JDK 25. Never starts a game or server."""
import argparse
import concurrent.futures
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
BASE = "7669e79e39e7e05307b48ffb55cd10fa1b01332f"
SOURCES = ("https://codeload.github.com/adevivo/ai-companion/zip/" + BASE,
           "dbb2393512a1a2cd5733e3c7fa30f23b96d7f7df48f6a492be0ee379c7a6dde7", "source.zip")
RELEASE = ("https://github.com/adevivo/ai-companion/releases/download/v0.4.4%2Bmc1.21.11/aicompanion-0.4.4%2Bmc1.21.11.jar",
           "10a0650c01ed62b21a9dd53c34651d0224310be82c53d90ca7f9dd2ffa562b3c", "original.jar")
LIBS = [(item["url"], item["sha256"], item["file"])
        for item in json.loads((ROOT / "deps.lock.json").read_text(encoding="utf-8"))]
MOD = "aicompanion-0.4.4-port.1+mc26.4.1.jar"
ENGINE = "playerengine-26.4.1.jar"
MEMORY = "aicompanion-memory-0.5.2.jar"


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def fetch(cache, entry):
    url, sha, name = entry
    path = cache / name
    if not path.exists():
        with tempfile.TemporaryDirectory(dir=cache) as temp:
            part = Path(temp) / name
            subprocess.run(["curl", "-q", "-fsSL", "--proto", "=https", "--retry", "2",
                            "--connect-timeout", "15", "--max-time", "180", "-o", part, url], check=True)
            if digest(part) != sha:
                raise ValueError("SHA-256 mismatch for " + name)
            part.replace(path)
    if digest(path) != sha:
        raise ValueError("Invalid cached file " + str(path))
    return path


def inputs(work, cache):
    cache.mkdir(parents=True, exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        source, release, *libs = pool.map(lambda entry: fetch(cache, entry), [SOURCES, RELEASE, *LIBS])
    with zipfile.ZipFile(source) as z:
        z.extractall(work)
    (work / ("ai-companion-" + BASE)).rename(work / "src")
    subprocess.run(["git", "-c", "core.autocrlf=false", "apply", "--whitespace=nowarn", ROOT / "upstream.patch"],
                   cwd=work / "src", env=dict(os.environ, GIT_CEILING_DIRECTORIES=str(work)), check=True)
    dest = work / "libs"
    dest.mkdir()
    for lib in libs:
        shutil.copyfile(lib, dest / lib.name)
        if lib.name.startswith("fabric-api-0."):
            with zipfile.ZipFile(lib) as z:
                for entry in json.loads(z.read("fabric.mod.json"))["jars"]:
                    name = entry["file"]
                    (dest / Path(name).name).write_bytes(z.read(name))
    with zipfile.ZipFile(release) as z:
        (dest / MEMORY).write_bytes(z.read("META-INF/jars/" + MEMORY))


def tree(path):
    return {p.relative_to(path).as_posix(): p.read_bytes() for p in sorted(path.rglob("*")) if p.is_file()}


def jar(entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in sorted(entries.items()):
            z.writestr(zipfile.ZipInfo(name), data, compress_type=zipfile.ZIP_DEFLATED)
    return buf.getvalue()


def package(work):
    src = work / "src"
    common = src / "engine/common/src/main/resources"
    licenses = {"META-INF/" + f: (ROOT / f).read_bytes() for f in ("LICENSE", "LICENSE.GPL-3.0.txt", "NOTICE")}
    classes = tree(work / "out")
    engine = {**tree(common), **tree(src / "engine/fabric/src/main/resources"), **licenses}
    outer = {**tree(src / "aicompanion/src/main/resources"), **licenses}
    for path, body in classes.items():
        if path.startswith("com/player2/"):
            engine[path] = body
        elif path.startswith("com/neovetta/"):
            outer[path] = body
        else:
            raise ValueError(path)
    for files in (engine, outer):
        meta = json.loads(files["fabric.mod.json"])
        for group in meta["entrypoints"].values():
            for entry in group:
                if entry.replace(".", "/") + ".class" not in files:
                    raise ValueError("Missing entry point " + entry)
    for name in ("README.md", "docker-compose.yml"):
        outer["aicompanion/tts/" + name] = (src / "tts" / name).read_bytes()
    outer["META-INF/jars/" + ENGINE] = jar(engine)
    outer["META-INF/jars/" + MEMORY] = (work / "libs" / MEMORY).read_bytes()
    (work / MOD).write_bytes(jar(outer))
    with zipfile.ZipFile(work / MOD) as z:
        for dep in json.loads(z.read("fabric.mod.json"))["jars"]:
            name = dep["file"]
            (work / Path(name).name).write_bytes(z.read(name))


def build(work, cache):
    inputs(work, cache)

    def run(*args):
        subprocess.run(args, check=True, cwd=work)

    def compile_java(folders, output, cp):
        sources = sorted(p.relative_to(work).as_posix() for folder in folders
                         for p in (work / "src" / folder).rglob("*.java"))
        (work / "files.txt").write_text("\n".join(sources), encoding="utf-8")
        run("javac", "-J-Xmx1350m", "-J-XX:ActiveProcessorCount=3", "-J-XX:+UseSerialGC",
            "--release", "25", "-proc:none", "-encoding", "UTF-8", "-cp", cp, "-d", output, "@files.txt")

    compile_java(["aicompanion/src/main/java", "engine/common/src/main/java", "engine/fabric/src/main/java"],
                 "out", "libs/*")
    package(work)
    cp = os.pathsep.join((MOD, ENGINE, "libs/*"))
    compile_java(["engine/common/src/test/java"], "tests", cp)
    run("java", "-Xmx700m", "-XX:ActiveProcessorCount=2", "-Xverify:all", "-cp", "tests" + os.pathsep + cp,
        "org.junit.platform.console.ConsoleLauncher", "execute", "--scan-class-path=tests",
        "--fail-if-no-tests", "--details=summary")
    run(sys.executable, ROOT / "mixin-check/verify.py", "--classes", ENGINE, "--resources", ENGINE)
    shutil.copyfile(work / MOD, BUILD / MOD)
    print(digest(BUILD / MOD), BUILD / MOD)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=BUILD / "cache")
    args = parser.parse_args()
    BUILD.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="mc264-") as folder:
        build(Path(folder).resolve(), args.cache.resolve())
