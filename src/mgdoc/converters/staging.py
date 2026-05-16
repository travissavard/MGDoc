from __future__ import annotations

import hashlib
from pathlib import Path

from .. import paths
from ..documents import LocalDocument


def staging_dir_for(document: LocalDocument) -> Path:
    digest = hashlib.sha256()
    digest.update(str(document.path.resolve(strict=False)).encode("utf-8"))
    if document.path.exists():
        with document.path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
    return paths.staging_root() / digest.hexdigest()
