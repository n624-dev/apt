"""Check an unsigned repository before the signing step."""
import gzip
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys


def require(valid, message):
    if not valid:
        sys.exit("Invalid prepared repository: " + str(message))


def validate(root, target, previous, recovery):
    version = r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}"
    require(re.fullmatch(version, target) and re.fullmatch(version, previous), "version")
    older = lambda a, b: tuple(map(int, a.split("."))) < tuple(map(int, b.split(".")))
    require(recovery or not older(target, previous), "select recovery for an older pair")
    files = set()
    directories = set()
    require(root.is_dir() and not root.is_symlink(), root)
    for path in root.rglob("*"):
        require(not path.is_symlink(), path)
        if path.is_dir():
            directories.add(path)
            continue
        info = path.stat()
        limit = 90 if path.parent == root / "pool" else 4
        require(path.is_file() and info.st_nlink == 1 and 0 < info.st_size <= limit * 1024**2, path)
        files.add(path)
    require(sum(p.stat().st_size for p in files) <= 600 * 1024**2, "size")

    suite = root / "dists/stable"
    release = suite / "Release"
    expected = {release}
    arches = ("amd64", "arm64")
    versions = set()
    for deb in (root / "pool").iterdir():
        match = re.fullmatch(rf"n624-latex_({version})_(amd64|arm64)\.deb", deb.name)
        require(match and deb in files, deb)
        v, arch = match.groups()
        require(v == target or older(v, target), v)
        versions.add(v)
        fields = subprocess.check_output(["dpkg-deb", "--show",
            "--showformat=${Package} ${Version} ${Architecture}", deb], text=True)
        require(fields == f"n624-latex {v} {arch}", deb)
    require(target in versions and len(versions) <= 2, "target and predecessor")
    if older(previous, target):
        require(previous in versions, "missing preceding version")
    for arch in arches:
        expected.update(root / "pool" / f"n624-latex_{v}_{arch}.deb" for v in versions)
    require(expected <= files, "complete package pairs and Release")

    def archive(*args, cwd=root):
        return subprocess.check_output(["apt-ftparchive", *args], cwd=cwd)

    records = archive("packages", "pool").strip().split(b"\n\n")
    for arch in arches:
        base = suite / "main" / ("binary-" + arch)
        index = base / "Packages"
        compressed = base / "Packages.gz"
        require({index, compressed} <= files, base)
        data = index.read_bytes()
        entries = [r for r in records if f"Architecture: {arch}".encode() in r.splitlines()]
        require(len(entries) == len(versions) and
                sorted(data.strip().split(b"\n\n")) == sorted(entries), index)
        with gzip.open(compressed) as stream:
            require(stream.read(len(data) + 1) == data, compressed)
        for path in (index, compressed):
            expected.add(path)
            for algorithm in ("SHA256", "SHA512"):
                content = path.read_bytes()
                copy = base / "by-hash" / algorithm / hashlib.new(algorithm, content).hexdigest()
                require(copy in files and copy.read_bytes() == content, copy)
                expected.add(copy)
    require(files == expected and directories == {p for f in files for p in f.parents if root in p.parents},
            "unexpected paths")

    policy = (b"Origin: n624-dev\nLabel: n624-latex\nSuite: stable\nCodename: stable\n"
              b"Architectures: amd64 arm64\nComponents: main\nAcquire-By-Hash: yes\n")
    content = release.read_bytes()
    # Regenerate Date on this runner and compare every other byte.
    unsigned = release.rename(root / "unsigned")
    try:
        generated = archive("release", ".", cwd=suite)
        date, indexes = generated.split(b"\n", 1)
        require(date.startswith(b"Date: ") and content.startswith(policy + b"Date: ") and
                content[len(policy):].partition(b"\n")[2] == indexes, "Release indexes")
    finally:
        unsigned.rename(release)
    release.write_bytes(policy + generated)


if __name__ == "__main__":
    validate(Path(sys.argv[1]).absolute(),
             os.environ["RELEASE_TAG"].removeprefix("v"), os.environ["PREVIOUS_VERSION"],
             os.environ["RECOVERY"] == "true")
