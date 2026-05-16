from __future__ import annotations

import subprocess
from pathlib import Path


def test_debian_control_has_required_dependencies_and_recommends():
    control = Path("debian/control").read_text(encoding="utf-8")
    assert "python3-requests" in control
    assert "python3-keyring" in control
    assert "xdg-utils" in control
    assert "desktop-file-utils" in control
    assert "shared-mime-info" in control
    assert "Recommends: pandoc, libreoffice-writer" in control


def test_maintainer_scripts_refresh_caches_but_do_not_force_user_defaults():
    scripts = "\n".join(Path(path).read_text(encoding="utf-8") for path in ("debian/postinst", "debian/postrm", "debian/prerm"))
    assert "update-desktop-database" in scripts
    assert "update-mime-database" in scripts
    assert "xdg-mime default" not in scripts
    assert "/home/" not in scripts
    assert "rm -rf" not in scripts


def test_package_install_manifest_contains_cli_desktop_icon_docs_metainfo():
    install = Path("debian/mgdoc.install").read_text(encoding="utf-8")
    assert "packaging/bin/mgdoc usr/bin/" in install
    assert "packaging/mgdoc.desktop usr/share/applications/" in install
    assert "packaging/icons/mgdoc.svg usr/share/icons/hicolor/scalable/apps/" in install
    assert "packaging/io.mgdoc.MGDoc.metainfo.xml usr/share/metainfo/" in install
    assert "src/mgdoc usr/lib/python3/dist-packages/" in install


def test_desktop_file_validates_with_system_tool_when_available():
    if not Path("/usr/bin/desktop-file-validate").exists():
        return
    result = subprocess.run(["desktop-file-validate", "packaging/mgdoc.desktop"], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_packaging_rules_build_expected_deb_without_debhelper():
    rules = Path("debian/rules").read_text(encoding="utf-8")
    assert "dpkg-deb --build --root-owner-group" in rules
    assert "dh $@" not in rules
    assert "usr/bin/mgdoc" in rules
    assert "usr/share/applications/mgdoc.desktop" in rules
