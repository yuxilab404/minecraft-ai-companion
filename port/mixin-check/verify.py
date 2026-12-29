"""Check PlayerEngine mixins offline using a local JDK 25 and Minecraft 26.4.1.

From the build root, run python mixin-check/verify.py --help for path overrides.
No game launch, dependency downloads, or changes to the mod output.
"""

import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import zipfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jdk", type=Path, default=os.environ.get("JAVA_HOME"),
                        help="JDK 25 directory (default JAVA_HOME, then PATH)")
    parser.add_argument("--classes", type=Path, default=Path("out"),
                        help="compiled PlayerEngine class directory or JAR")
    parser.add_argument("--libs", type=Path, default=Path("libs"),
                        help="directory with client.jar, Sponge Mixin, ASM, Gson and build dependencies")
    parser.add_argument("--resources", type=Path, default=Path("src/engine/common/src/main/resources"),
                        help="directory or JAR containing playerengine.mixins.json")
    args = parser.parse_args()
    java_bin = args.jdk.resolve() / "bin" if args.jdk else Path()
    java = str(java_bin / "java")
    javac = str(java_bin / "javac")
    source = Path(__file__).with_name("Offline.java").resolve()
    for path in (args.classes, args.resources, args.libs / "client.jar"):
        if not path.exists():
            parser.error(f"Missing input {path}")
    with zipfile.ZipFile(args.libs / "client.jar") as client:
        version = json.loads(client.read("version.json"))
        if version.get("id") != "26.4.1" or version.get("java_version") != 25:
            parser.error("Expected Minecraft 26.4.1 (Java 25)")
    libs = str(args.libs.resolve() / "*")
    with tempfile.TemporaryDirectory(prefix="mixin-check-") as tmp:
        services = Path(tmp) / "META-INF" / "services"
        services.mkdir(parents=True)
        for interface in ("IMixinService", "IGlobalPropertyService"):
            (services / ("org.spongepowered.asm.service." + interface)).write_text(
                "Offline\n", encoding="utf-8")
        subprocess.run([javac, "-J-Xmx128m", "-J-XX:+UseSerialGC", "-proc:none", "-cp", libs,
                        "-d", tmp, str(source)], check=True)
        classpath = os.pathsep.join((tmp, str(args.resources.resolve()),
                                     str(args.classes.resolve()), libs))
        for side in ("CLIENT", "SERVER"):
            subprocess.run([java, "-Xmx168m", "-XX:ActiveProcessorCount=2", "-XX:+UseSerialGC",
                            "-cp", classpath, "Offline", side], check=True, cwd=tmp)


if __name__ == "__main__":
    main()
