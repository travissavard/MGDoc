from __future__ import annotations

import subprocess


def open_url(url: str, runner=subprocess.run) -> None:
    if not (url.startswith("https://") or url.startswith("http://")):
        raise ValueError("refusing to open non-web URL")
    runner(["xdg-open", url], check=True, shell=False)
