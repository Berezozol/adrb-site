"""`scripts/test-report-html.py` (spec stage 9, AC-5, AC-6, AC-7, AC-16 and the --public flag).

The script has a dash in its name, so it is loaded by path. It is run in-process through `main`
on the fixtures in `tests/fixtures/report/`; the checks read the produced HTML and SVG.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from types import ModuleType

import pytest

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "test-report-html.py"
FIXTURES = ROOT / "tests" / "fixtures" / "report"
TESTS_XML = FIXTURES / "tests.xml"
E2E_XML = FIXTURES / "e2e.xml"
COVERAGE_JSON = FIXTURES / "coverage.json"
LIGHTHOUSE_MANIFEST = FIXTURES / "lighthouse-manifest.json"

SVG_NS = "{http://www.w3.org/2000/svg}"
RED = "#c62828"
GREEN = "#2e7d32"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("test_report_html_script", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look the module up by name
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def script() -> ModuleType:
    return _load()


class Page(HTMLParser):
    """Collect table rows (cells with text and classes), links, headings and `<pre>` count."""

    def __init__(self) -> None:
        super().__init__()
        self.rows: list[list[tuple[str, set[str]]]] = []
        self.links: list[str] = []
        self.headings: list[str] = []
        self.pre_count = 0
        self._row: list[tuple[str, set[str]]] | None = None
        self._cell: list[str] | None = None
        self._cell_classes: set[str] = set()
        self._heading: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        data = dict(attrs)
        if tag == "tr":
            self._row = []
        elif tag in {"td", "th"} and self._row is not None:
            self._cell = []
            self._cell_classes = set((data.get("class") or "").split())
        elif tag == "a" and data.get("href") is not None:
            self.links.append(data["href"] or "")
        elif tag == "pre":
            self.pre_count += 1
        elif tag in {"h1", "h2", "h3", "caption"}:
            self._heading = []

    def handle_endtag(self, tag: str) -> None:
        if tag in {"td", "th"} and self._row is not None and self._cell is not None:
            text = re.sub(r"\s+", " ", "".join(self._cell)).strip()
            self._row.append((text, self._cell_classes))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self.rows.append(self._row)
            self._row = None
        elif tag in {"h1", "h2", "h3", "caption"} and self._heading is not None:
            self.headings.append(re.sub(r"\s+", " ", "".join(self._heading)).strip())
            self._heading = None

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)
        if self._heading is not None:
            self._heading.append(data)


def _page(html: str) -> Page:
    page = Page()
    page.feed(html)
    return page


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def _build(script: ModuleType, tmp_path: Path, *args: object) -> str:
    out = tmp_path / "out" / "index.html"
    code = script.main([str(out), *map(str, args)])
    assert code == 0
    return out.read_text(encoding="utf-8")


def _number(cell: str) -> float:
    match = re.fullmatch(r"(\d+(?:\.\d+)?)%?", cell)
    assert match, f"not a number: {cell!r}"
    return float(match.group(1))


# --- AC-5: coverage ----------------------------------------------------------------------------


def test_coverage_total_is_shown_as_rounded_percent(script, tmp_path):
    html = _build(script, tmp_path, TESTS_XML, "--coverage-json", COVERAGE_JSON)

    assert "Coverage 60%" in _text(html)


def test_coverage_table_lists_every_file_with_least_covered_first(script, tmp_path):
    html = _build(script, tmp_path, TESTS_XML, "--coverage-json", COVERAGE_JSON)

    rows = [r for r in _page(html).rows if r and r[0][0].startswith("apps/")]

    assert [(r[0][0], _number(r[1][0])) for r in rows] == [
        ("apps/core/none.py", 0.0),
        ("apps/core/half.py", 50.0),
        ("apps/core/full.py", 100.0),
    ]


def test_coverage_report_carries_no_source_lines_and_no_pre_blocks(script, tmp_path):
    html = _build(script, tmp_path, TESTS_XML, "--coverage-json", COVERAGE_JSON)

    assert "executed_lines" not in html
    assert "missing_lines" not in html
    assert _page(html).pre_count == 0


def test_coverage_flag_absent_report_has_no_coverage_section(script, tmp_path):
    html = _build(script, tmp_path, TESTS_XML)

    assert "Coverage 60%" not in _text(html)
    assert not [r for r in _page(html).rows if r and r[0][0].startswith("apps/")]


# --- AC-6: e2e grouped by scenario -------------------------------------------------------------


def test_e2e_scenarios_are_counted_per_file(script, tmp_path):
    html = _build(script, tmp_path, E2E_XML)

    rows = {r[0][0]: [c[0] for c in r[1:5]] for r in _page(html).rows if r}

    # columns: passed, failed, error, skipped
    assert rows["test_forecast"] == ["3", "1", "0", "0"]
    assert rows["test_mars"] == ["2", "0", "0", "0"]


def test_e2e_failure_message_is_shown_after_its_scenario(script, tmp_path):
    html = _build(script, tmp_path, E2E_XML)

    message = "AssertionError: expected 5 rows, got 4"
    assert message in html
    assert html.index(message) > html.index("test_forecast")
    assert "test_forecast_table_order" in html


def test_e2e_scenarios_are_not_listed_for_pytest_layers(script, tmp_path):
    html = _build(script, tmp_path, TESTS_XML)

    names = {r[0][0] for r in _page(html).rows if r}
    assert "test_forecast" not in names


# --- AC-7: badges ------------------------------------------------------------------------------


def _svg(path: Path) -> tuple[ET.Element, str]:
    raw = path.read_text(encoding="utf-8")
    return ET.fromstring(raw), raw  # noqa: S314 - our own file


def test_badges_tests_svg_with_failures_is_red_and_counts_both_runs(script, tmp_path):
    badges = tmp_path / "badges"
    _build(
        script, tmp_path, TESTS_XML, E2E_XML, "--coverage-json", COVERAGE_JSON, "--badges", badges
    )

    root, raw = _svg(badges / "tests.svg")

    texts = [t.strip() for t in root.itertext() if t.strip()]
    assert root.tag == f"{SVG_NS}svg"
    assert "tests" in texts
    assert "9 passed, 1 failed" in texts
    assert RED in raw
    assert GREEN not in raw


def test_badges_tests_svg_without_failures_is_green(script, tmp_path):
    badges = tmp_path / "badges"
    _build(script, tmp_path, TESTS_XML, "--badges", badges)

    root, raw = _svg(badges / "tests.svg")

    texts = [t.strip() for t in root.itertext() if t.strip()]
    assert "4 passed" in texts
    assert not any("failed" in t for t in texts)
    assert GREEN in raw
    assert RED not in raw


def test_badges_coverage_svg_shows_label_and_total(script, tmp_path):
    badges = tmp_path / "badges"
    _build(script, tmp_path, TESTS_XML, "--coverage-json", COVERAGE_JSON, "--badges", badges)

    root, _ = _svg(badges / "coverage.svg")

    texts = [t.strip() for t in root.itertext() if t.strip()]
    assert root.tag == f"{SVG_NS}svg"
    assert "coverage" in texts
    assert "60%" in texts


@pytest.mark.parametrize("name", ["tests.svg", "coverage.svg"])
def test_badges_svg_has_no_external_references(script, tmp_path, name):
    badges = tmp_path / "badges"
    _build(script, tmp_path, TESTS_XML, "--coverage-json", COVERAGE_JSON, "--badges", badges)

    raw = (badges / name).read_text(encoding="utf-8")

    assert "href" not in raw
    assert "url(" not in raw
    assert "http://" not in raw.replace("http://www.w3.org/2000/svg", "")
    assert "https://" not in raw


# --- AC-16: Lighthouse table -------------------------------------------------------------------


def _lighthouse_rows(html: str) -> dict[str, list[tuple[str, set[str]]]]:
    rows: dict[str, list[tuple[str, set[str]]]] = {}
    for row in _page(html).rows:
        match = re.search(r"(/sr/mars/|/sr/)$", row[0][0]) if row else None
        if match:
            rows[match.group(1)] = [c for c in row if re.fullmatch(r"\d+", c[0])]
    return rows


def test_lighthouse_table_has_a_heading_and_one_row_per_address(script, tmp_path):
    html = _build(script, tmp_path, TESTS_XML, "--lighthouse", LIGHTHOUSE_MANIFEST)

    assert "Lighthouse (mobile)" in _page(html).headings
    assert sorted(_lighthouse_rows(html)) == ["/sr/", "/sr/mars/"]


def test_lighthouse_scores_come_from_the_representative_run_times_100(script, tmp_path):
    html = _build(script, tmp_path, TESTS_XML, "--lighthouse", LIGHTHOUSE_MANIFEST)

    rows = _lighthouse_rows(html)

    # columns: performance, accessibility, best-practices, seo
    assert [c[0] for c in rows["/sr/"]] == ["95", "100", "96", "92"]
    assert [c[0] for c in rows["/sr/mars/"]] == ["87", "98", "100", "90"]


def test_lighthouse_marks_only_values_below_90(script, tmp_path):
    html = _build(script, tmp_path, TESTS_XML, "--lighthouse", LIGHTHOUSE_MANIFEST)

    rows = _lighthouse_rows(html)

    below = {
        path: [value for value, classes in cells if "below" in classes]
        for path, cells in rows.items()
    }
    assert below == {"/sr/": [], "/sr/mars/": ["87"]}  # 90 itself is not below


def test_lighthouse_row_links_to_the_html_report_of_the_representative_run(script, tmp_path):
    html = _build(script, tmp_path, TESTS_XML, "--lighthouse", LIGHTHOUSE_MANIFEST)

    links = _page(html).links

    assert any(href.endswith("sr-run2.report.html") for href in links)
    assert any(href.endswith("mars-run3.report.html") for href in links)
    assert not any(
        href.endswith(name)
        for href in links
        for name in ("sr-run1.report.html", "sr-run3.report.html", "mars-run1.report.html")
    )


# --- --public ----------------------------------------------------------------------------------

LINKS = ("--link", "Coverage=coverage/index.html", "--link", "E2E failures=e2e-failures/")


def test_public_flag_drops_links_to_source_bearing_directories(script, tmp_path):
    html = _build(
        script, tmp_path, TESTS_XML, E2E_XML, *LINKS, "--link", "Workflow=https://example.test/ci"
    )

    assert "coverage/" in html and "e2e-failures/" in html, "control: both links appear by default"

    public = _build(
        script,
        tmp_path / "public",
        TESTS_XML,
        E2E_XML,
        "--coverage-json",
        COVERAGE_JSON,
        *LINKS,
        "--link",
        "Workflow=https://example.test/ci",
        "--public",
    )

    assert "coverage/" not in public
    assert "e2e-failures/" not in public
    assert "https://example.test/ci" in _page(public).links
    assert "Coverage 60%" in _text(public)


TRACEBACK_XML = """<?xml version="1.0" encoding="utf-8"?>
<testsuites><testsuite name="pytest" tests="2">
  <testcase classname="e2e.test_forecast" name="test_forecast_table_order" time="1.0">
    <failure message="AssertionError: expected 5 rows, got 4&#10;where 4 = len(rows)">
def test_forecast_table_order(page):
&gt;       assert rows == 5
E       AssertionError
apps/x.py:12: AssertionError
  File "apps/x.py", line 12, in view
    secret_call()</failure>
  </testcase>
  <testcase classname="tests.unit.test_long" name="test_long_message" time="1.0">
    <error message="{long}">File "apps/y.py", line 3</error>
  </testcase>
</testsuite></testsuites>
"""
LEAKS = (
    'File "apps/x.py"',
    "def test_forecast_table_order(page)",
    "assert rows == 5",
    "secret_call",
)


def _traceback_input(tmp_path: Path) -> Path:
    path = tmp_path / "trace.xml"
    path.write_text(TRACEBACK_XML.replace("{long}", "L" * 500), encoding="utf-8")
    return path


def test_public_flag_hides_tracebacks_and_keeps_name_and_first_message_line(script, tmp_path):
    xml = _traceback_input(tmp_path)

    public = _build(script, tmp_path / "pub", xml, "--public")

    assert "test_forecast_table_order" in public
    assert "AssertionError: expected 5 rows, got 4" in public
    for leak in LEAKS:
        assert leak not in public
    assert "where 4 = len(rows)" not in public, "only the first line of the message"
    assert "apps/y.py" not in public


def test_public_flag_truncates_the_message_to_200_characters(script, tmp_path):
    public = _build(script, tmp_path / "pub", _traceback_input(tmp_path), "--public")

    assert "L" * 200 in public
    assert "L" * 201 not in public


def test_default_report_keeps_the_traceback_body(script, tmp_path):
    full = _build(script, tmp_path / "full", _traceback_input(tmp_path))

    assert "secret_call" in full
    assert "assert rows == 5" in full


def test_public_flag_keeps_the_summary_and_failure_names(script, tmp_path):
    public = _build(script, tmp_path, TESTS_XML, E2E_XML, *LINKS, "--public")

    assert "test_forecast_table_order" in public
    assert "AssertionError: expected 5 rows, got 4" in public
    assert {r[0][0]: r[1][0] for r in _page(public).rows if r and r[0][0] == "test_forecast"} == {
        "test_forecast": "3"
    }


def test_public_flag_has_no_lighthouse_html_links_but_keeps_the_scores(script, tmp_path):
    public = _build(script, tmp_path, TESTS_XML, "--lighthouse", LIGHTHOUSE_MANIFEST, "--public")

    assert not any("lighthouse/" in href or href.endswith(".html") for href in _page(public).links)
    assert "report.html" not in public
    rows = _lighthouse_rows(public)
    assert [c[0] for c in rows["/sr/"]] == ["95", "100", "96", "92"]
    assert [c[0] for c in rows["/sr/mars/"]] == ["87", "98", "100", "90"]


# --- NIT 10, NIT 11 ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [(100.0, "100%"), (99.97, "99.9%"), (99.94, "99.9%"), (60.0, "60%"), (87.4, "87.4%")],
    ids=["exact-100", "almost-100-not-rounded-up", "99.94", "whole", "one-decimal"],
)
def test_fmt_percent_never_shows_100_for_less_than_100(script, value, expected):
    assert script.fmt_percent(value) == expected


def test_lighthouse_null_category_counts_as_zero_and_is_marked_below(script, tmp_path):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            [
                {
                    "url": "http://localhost:8180/sr/",
                    "isRepresentativeRun": True,
                    "htmlPath": "/r/sr.report.html",
                    "summary": {
                        "performance": None,
                        "accessibility": 1,
                        "best-practices": 0.95,
                        "seo": 0.9,
                    },
                }
            ]
        ),
        encoding="utf-8",
    )

    html = _build(script, tmp_path, TESTS_XML, "--lighthouse", manifest)

    cells = _lighthouse_rows(html)["/sr/"]
    assert [c[0] for c in cells] == ["0", "100", "95", "90"]
    assert [c[0] for c in cells if "below" in c[1]] == ["0"]
