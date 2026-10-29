"""Offline Docker source-input checks; these do not build or run a container."""
from pathlib import Path, PurePosixPath
import posixpath
import re
import shlex

ROOT = Path(__file__).resolve().parents[2]


def test_frontend_image_stage_includes_relative_source_imports():
    stage = (ROOT / "Dockerfile").read_text().split("FROM python:", 1)[0]
    workdir = PurePosixPath("/")
    copied = {}
    for line in stage.splitlines():
        if line.startswith("WORKDIR "):
            workdir = PurePosixPath(line.split(maxsplit=1)[1])
        if not line.startswith("COPY "):
            continue
        *sources, destination = shlex.split(line)[1:]
        destination = workdir / destination
        for source in sources:
            source_path = ROOT / source
            if source_path.is_dir():
                for item in source_path.rglob("*"):
                    if item.is_file():
                        copied[str(destination / item.relative_to(source_path).as_posix())] = item
            else:
                target = destination / source_path.name if len(sources) > 1 or line.endswith("/") else destination
                copied[str(target)] = source_path
    for container_path, source in copied.items():
        if source.suffix not in {".ts", ".tsx"}:
            continue
        for imported in re.findall(r"(?:from\s*|import\s*)['\"](\.[^'\"]+)['\"]", source.read_text(encoding="utf-8")):
            target = posixpath.normpath(str(PurePosixPath(container_path).parent / imported))
            candidates = [target + suffix for suffix in ("", ".ts", ".tsx", ".json", "/index.ts", "/index.tsx")]
            assert any(candidate in copied for candidate in candidates), f"Docker frontend stage omits {imported} required by {source.relative_to(ROOT)}"
