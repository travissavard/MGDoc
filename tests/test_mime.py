from __future__ import annotations

from pathlib import Path

from mgdoc.documents import SUPPORTED_MIME_TYPES
from mgdoc.mime import DESKTOP_ID, install_user_defaults, query_status


def test_phase1_mime_targets_exclude_spreadsheet_presentation_pdf():
    joined = "\n".join(SUPPORTED_MIME_TYPES)
    assert "spreadsheet" not in joined
    assert "presentation" not in joined
    assert "pdf" not in joined
    assert "application/vnd.openxmlformats-officedocument.wordprocessingml.document" in SUPPORTED_MIME_TYPES
    assert "text/markdown" in SUPPORTED_MIME_TYPES


def test_desktop_entry_exec_and_mime_targets():
    desktop = Path("packaging/mgdoc.desktop").read_text(encoding="utf-8")
    assert "Exec=mgdoc open %U" in desktop
    assert "application/vnd.openxmlformats-officedocument.wordprocessingml.document" in desktop
    assert "application/pdf" not in desktop
    assert "spreadsheet" not in desktop
    assert "presentation" not in desktop


def test_install_user_defaults_calls_xdg_mime_for_supported_types_only():
    calls = []

    def runner(command, check=True, **kwargs):
        calls.append(command)

    commands = install_user_defaults(("text/plain", "text/markdown"), runner=runner)
    assert calls == [
        ["xdg-mime", "default", DESKTOP_ID, "text/plain"],
        ["xdg-mime", "default", DESKTOP_ID, "text/markdown"],
    ]
    assert commands == [
        "xdg-mime default mgdoc.desktop text/plain",
        "xdg-mime default mgdoc.desktop text/markdown",
    ]


def test_mime_status_reports_without_mutation():
    calls = []

    class Result:
        stdout = "mgdoc.desktop\n"

    def runner(command, check=False, capture_output=True, text=True):
        calls.append(command)
        return Result()

    status = query_status(("text/plain",), runner=runner)
    assert status[0].is_mgdoc_default is True
    assert calls == [["xdg-mime", "query", "default", "text/plain"]]
