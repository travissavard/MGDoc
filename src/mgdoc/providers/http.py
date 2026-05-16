from __future__ import annotations


def require_requests():
    try:
        import requests  # type: ignore

        return requests
    except Exception as exc:
        raise RuntimeError("python3-requests is required for live provider operations") from exc
