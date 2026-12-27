"""Build the upstream Pillow security fix as a traceable downstream wheel."""

from __future__ import annotations

import argparse
import subprocess
import tarfile
import tempfile
import urllib.request
from pathlib import Path


PILLOW_COMMIT = "f1d7ae17507a9131ee5f7599dd045a6ef4d40e08"
PILLOW_VERSION = "13.1.0+f1d7ae1"
SOURCE_URL = (
    "https://github.com/python-pillow/Pillow/archive/"
    f"{PILLOW_COMMIT}.tar.gz"
)


def build_wheel(wheel_dir: Path) -> Path:
    wheel_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="pillow-fixed-") as temporary_dir:
        temporary_path = Path(temporary_dir)
        archive_path = temporary_path / "pillow.tar.gz"
        source_root = temporary_path / "source"
        source_root.mkdir()

        urllib.request.urlretrieve(SOURCE_URL, archive_path)
        with tarfile.open(archive_path, "r:gz") as archive:
            archive.extractall(source_root, filter="data")

        source_dirs = list(source_root.iterdir())
        if len(source_dirs) != 1 or not source_dirs[0].is_dir():
            raise RuntimeError("Unexpected Pillow source archive layout")
        source_dir = source_dirs[0]

        version_file = source_dir / "src/PIL/_version.py"
        original = '__version__ = "13.1.0.dev0"'
        updated = f'__version__ = "{PILLOW_VERSION}"'
        version_text = version_file.read_text(encoding="utf-8")
        if original not in version_text:
            raise RuntimeError("Pillow source version did not match expected commit")
        version_file.write_text(version_text.replace(original, updated), encoding="utf-8")

        subprocess.run(
            [
                "python",
                "-m",
                "pip",
                "wheel",
                "--no-deps",
                "--wheel-dir",
                str(wheel_dir),
                str(source_dir),
            ],
            check=True,
        )

    wheels = list(wheel_dir.glob("pillow-13.1.0+f1d7ae1-*.whl"))
    if len(wheels) != 1:
        raise RuntimeError(f"Expected one fixed Pillow wheel, found {len(wheels)}")
    return wheels[0]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel-dir", type=Path, required=True)
    args = parser.parse_args()
    wheel_path = build_wheel(args.wheel_dir)
    print(f"Built fixed Pillow wheel: {wheel_path}")


if __name__ == "__main__":
    main()
