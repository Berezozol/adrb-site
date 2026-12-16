"""`check_sources` command (stage 9 rest, AC-7, AC-9; output format in spec 6.2)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from io import StringIO

import pytest
import time_machine
from django.core.management import call_command

from apps.core.models import SourceStatus
from apps.core.monitoring import MONITORED_SOURCES

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

NOW = datetime(2026, 12, 15, 10, 0, tzinfo=UTC)
HOUR = timedelta(hours=1)


@pytest.fixture(autouse=True)
def frozen_clock():
    with time_machine.travel(NOW, tick=False):
        yield


def _healthy(skip: tuple[str, ...] = ()) -> None:
    for source in MONITORED_SOURCES:
        if source not in skip:
            SourceStatus.objects.create(
                source=source,
                expected_interval=3 * HOUR,
                last_attempt_at=NOW,
                last_success_at=NOW - HOUR,
            )


def _run() -> tuple[int, str, str]:
    """(exit code, stdout, stderr); a clean run exits with 0 without raising."""
    out, err = StringIO(), StringIO()
    try:
        call_command("check_sources", stdout=out, stderr=err)
    except SystemExit as exc:
        return int(exc.code or 0), out.getvalue(), err.getvalue()
    return 0, out.getvalue(), err.getvalue()


def test_check_sources_all_fresh_prints_ok_and_exits_zero():
    _healthy()

    code, out, err = _run()

    assert (code, out, err) == (0, "OK: 5 sources\n", "")


def test_check_sources_failures_below_threshold_still_ok():
    _healthy()
    SourceStatus.objects.filter(source="mars").update(consecutive_failures=2)

    code, out, err = _run()

    assert (code, out, err) == (0, "OK: 5 sources\n", "")


def test_check_sources_mars_failing_prints_one_alert_line_to_stderr_and_exits_one():
    _healthy(skip=("mars",))
    SourceStatus.objects.create(
        source="mars",
        expected_interval=3 * HOUR,
        last_attempt_at=NOW,
        last_success_at=datetime(2026, 12, 15, 9, 41, tzinfo=UTC),
        last_error_at=NOW,
        last_error="HTTP 503 from Mars API",
        consecutive_failures=4,
    )

    code, out, err = _run()

    assert code == 1
    assert out == ""
    assert err == (
        "ALERT source=mars reasons=failures consecutive_failures=4 "
        'last_success_at=2026-12-15T09:41:00Z last_error="HTTP 503 from Mars API"\n'
    )


def test_check_sources_error_text_is_cut_to_200_chars_and_escaped():
    _healthy(skip=("mars",))
    message = 'say "hi"\\ok\nnext ' + "x" * 300
    SourceStatus.objects.create(
        source="mars",
        expected_interval=3 * HOUR,
        last_success_at=NOW - HOUR,
        last_error=message,
        consecutive_failures=3,
    )

    code, _out, err = _run()

    assert code == 1
    assert err.count("\n") == 1, "one alert is exactly one line"
    cut = message[:200]
    escaped = cut.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    assert err.endswith(f'last_error="{escaped}"\n')
    assert "x" * 200 not in err  # the tail of the message is cut off, not the head


def test_check_sources_missing_source_prints_zero_counters_and_never():
    _healthy(skip=("sky",))

    code, out, err = _run()

    assert code == 1
    assert out == ""
    assert err == (
        "ALERT source=sky reasons=missing consecutive_failures=0 "
        'last_success_at=never last_error=""\n'
    )


def test_check_sources_stale_and_failing_lists_both_reasons():
    _healthy(skip=("open-meteo",))
    SourceStatus.objects.create(
        source="open-meteo",
        expected_interval=HOUR,
        last_success_at=datetime(2026, 12, 15, 6, 59, 59, tzinfo=UTC),
        last_error="timeout",
        consecutive_failures=3,
    )

    _code, _out, err = _run()

    assert err == (
        "ALERT source=open-meteo reasons=stale,failures consecutive_failures=3 "
        'last_success_at=2026-12-15T06:59:59Z last_error="timeout"\n'
    )


def test_check_sources_several_alerts_are_one_line_each_in_source_order():
    _healthy(skip=("sky", "7timer"))

    _code, _out, err = _run()

    lines = err.splitlines()
    assert [line.split()[1] for line in lines] == ["source=7timer", "source=sky"]
    assert all(line.startswith("ALERT ") for line in lines)


def test_check_sources_exit_code_one_is_not_a_command_error():
    """`SystemExit(1)`, so the cron log has the ALERT line without a `CommandError:` prefix."""
    _healthy(skip=("mars",))

    with pytest.raises(SystemExit) as raised:
        call_command("check_sources", stdout=StringIO(), stderr=StringIO())

    assert raised.value.code == 1


def test_check_sources_alert_run_writes_nothing_but_alert_lines_to_stderr(capfd, caplog):
    """Process-level stderr (what supercronic logs) holds the ALERT lines and no log records."""
    import logging

    _healthy(skip=("mars", "sky"))

    with caplog.at_level(logging.DEBUG), pytest.raises(SystemExit):
        call_command("check_sources")

    captured = capfd.readouterr()
    assert captured.out == ""
    lines = captured.err.splitlines()
    assert [line.split()[1] for line in lines] == ["source=mars", "source=sky"]
    assert all(line.startswith("ALERT ") for line in lines)
    assert caplog.records == []


@pytest.mark.parametrize(
    ("char", "escaped"),
    [
        ("\x1b", "\\x1b"),
        ("\t", "\\x09"),
        ("\x0b", "\\x0b"),
        ("\x85", "\\x85"),
        (" ", "\\u2028"),
        (" ", "\\u2029"),
        ("\r", "\\n"),
        ("\n", "\\n"),
    ],
    ids=["esc", "tab", "vt", "nel", "line-separator", "paragraph-separator", "cr", "lf"],
)
def test_check_sources_error_text_control_characters_are_escaped(char, escaped):
    _healthy(skip=("mars",))
    SourceStatus.objects.create(
        source="mars",
        expected_interval=3 * HOUR,
        last_success_at=NOW - HOUR,
        last_error=f"a{char}b",
        consecutive_failures=3,
    )

    _code, _out, err = _run()

    assert err.endswith(f'last_error="a{escaped}b"\n')
    assert len(err.splitlines()) == 1
