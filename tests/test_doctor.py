from __future__ import annotations

from mgdoc.doctor import doctor_exit_code, format_checks, run_doctor


def test_doctor_reports_dependencies_and_provider_status(test_config, isolated_env):
    checks = run_doctor(test_config)
    text = format_checks(checks)
    assert "python" in text
    assert "google-config" in text
    assert "microsoft-config" in text
    assert doctor_exit_code(checks) in {0, 1}
