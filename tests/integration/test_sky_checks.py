"""System check `sky.W001`: the ephemeris file is missing (spec stage-6, 6.4.2; AC-3)."""

from __future__ import annotations

import io
import os
import subprocess
import sys
from pathlib import Path

import pytest
from django.core import checks
from django.core.management import call_command

pytestmark = [pytest.mark.integration]


def sky_warnings() -> list[checks.CheckMessage]:
    return [m for m in checks.run_checks() if m.id == "sky.W001"]


def test_check_missing_ephemeris_file_reports_warning_with_the_path_as_hint(settings, tmp_path):
    missing = tmp_path / "de440s-excerpt.bsp"
    settings.SKYFIELD_EPHEMERIS_PATH = str(missing)
    found = sky_warnings()
    assert len(found) == 1
    warning = found[0]
    assert isinstance(warning, checks.Warning)
    assert warning.msg == "Skyfield ephemeris file not found"
    assert warning.hint == str(missing)


def test_manage_check_missing_ephemeris_file_prints_the_warning_and_does_not_fail(
    settings, tmp_path
):
    settings.SKYFIELD_EPHEMERIS_PATH = str(tmp_path / "gone.bsp")
    out, err = io.StringIO(), io.StringIO()
    call_command("check", stdout=out, stderr=err)  # no SystemCheckError: a warning only
    text = out.getvalue() + err.getvalue()
    assert "sky.W001" in text
    assert "gone.bsp" in text


def test_check_existing_ephemeris_file_reports_nothing(settings):
    assert Path(settings.SKYFIELD_EPHEMERIS_PATH).exists()
    assert sky_warnings() == []


def test_check_with_an_existing_file_elsewhere_reports_nothing(settings, tmp_path):
    present = tmp_path / "any.bsp"
    present.write_bytes(b"x")
    settings.SKYFIELD_EPHEMERIS_PATH = str(present)
    assert sky_warnings() == []


def test_manage_check_exit_code_is_zero_with_a_missing_file_in_a_real_process(tmp_path):
    env = {
        **os.environ,
        "DJANGO_SETTINGS_MODULE": "config.settings.test",
        "SKYFIELD_EPHEMERIS_PATH": str(tmp_path / "nope.bsp"),
    }
    result = subprocess.run(
        [sys.executable, "manage.py", "check"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    assert "sky.W001" in result.stdout + result.stderr


def test_check_does_not_import_skyfield_or_numpy():
    code = (
        "import sys, django; django.setup(); from django.core import checks; checks.run_checks(); "
        "bad = [m for m in ('skyfield', 'numpy') if m in sys.modules]; "
        "sys.exit('imported: ' + ','.join(bad) if bad else 0)"
    )
    env = {**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings.test"}
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", code],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
