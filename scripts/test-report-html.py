"""Turn pytest JUnit XML files into one static HTML summary (stdlib only).

Usage:
    python scripts/test-report-html.py OUT.html JUNIT.xml [JUNIT.xml ...] [--title TITLE]
        [--link LABEL=RELATIVE/PATH ...] [--coverage-json PATH] [--lighthouse MANIFEST]
        [--badges DIR] [--public]

Tests are grouped by layer: the first package after `tests.` / `e2e.` in the JUnit
`classname` (unit, integration, views, contract) or `e2e`. End-to-end tests are also grouped
by scenario (the test module). Failures and errors are listed with their messages; the
slowest tests are shown for each run.

Optional inputs:
    --coverage-json   `coverage json` output: total and a per-file table (paths and percents
                      only, never source text).
    --lighthouse      `manifest.json` written by `lhci autorun` (filesystem target): one row
                      per URL from the representative run, scores x100.
    --badges DIR      write DIR/tests.svg and, with --coverage-json, DIR/coverage.svg.
    --public          for a report that may be published: drop links to coverage/ and
                      e2e-failures/ (source code, traces) and to lighthouse/*.html (page
                      screenshots); a failure shows the test name and the first line of
                      the JUnit message (200 characters), never the traceback.

The input is our own pytest output, so the standard XML parser is enough (no network, no new
dependency).
"""

from __future__ import annotations

import argparse
import html
import json
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

STATUSES = ("passed", "failed", "error", "skipped")
SLOWEST = 15
LIGHTHOUSE_CATEGORIES = (
    ("performance", "Performance"),
    ("accessibility", "Accessibility"),
    ("best-practices", "Best practices"),
    ("seo", "SEO"),
)
LIGHTHOUSE_MIN = 90
PUBLIC_HIDDEN_LINK_PREFIXES = ("coverage/", "e2e-failures/")
GREEN, RED, AMBER = "#2e7d32", "#c62828", "#9a6700"


@dataclass(frozen=True)
class Case:
    layer: str
    scenario: str
    name: str
    status: str
    seconds: float
    message: str
    head: str = ""  # first line of the JUnit `message` attribute; never traceback text


PUBLIC_HEAD_MAX = 200


def layer_of(classname: str) -> str:
    parts = classname.split(".")
    if parts and parts[0] == "e2e":
        return "e2e"
    if len(parts) > 1 and parts[0] == "tests" and not parts[1].startswith("test_"):
        return parts[1]
    return parts[0] or "other"


def scenario_of(classname: str) -> str:
    """The test module of a JUnit classname (`e2e.test_mars.TestX` -> `test_mars`)."""
    parts = classname.split(".")
    for part in parts:
        if part.startswith("test_"):
            return part
    return parts[-1] or "other"


def read_cases(path: Path) -> list[Case]:
    root = ET.parse(path).getroot()  # noqa: S314 - trusted local pytest output
    cases: list[Case] = []
    for tc in root.iter("testcase"):
        classname = tc.get("classname", "")
        status, message, head = "passed", "", ""
        for child in tc:
            if child.tag in ("failure", "error", "skipped"):
                status = "failed" if child.tag == "failure" else child.tag
                attr = child.get("message") or ""
                message = attr + "\n" + (child.text or "")
                head = (attr.splitlines() or [""])[0][:PUBLIC_HEAD_MAX]
                break
        cases.append(
            Case(
                layer=layer_of(classname),
                scenario=scenario_of(classname),
                name=f"{classname}::{tc.get('name', '')}",
                status=status,
                seconds=float(tc.get("time") or 0),
                message=message.strip(),
                head=head,
            )
        )
    return cases


def fmt_percent(value: float) -> str:
    """`60` or `87.4`: a whole number without decimals, otherwise one decimal.

    Never rounds up to 100: only exactly 100 is `100%` (99.97 -> `99.9%`).
    """
    if value >= 100:
        return "100%"
    if abs(value - round(value)) < 0.05 and round(value) < 100:
        return f"{value:.0f}%"
    text = f"{value:.1f}%"
    return "99.9%" if text == "100.0%" else text


def read_coverage(path: Path) -> tuple[float, list[tuple[str, float]]]:
    """(total percent, [(file, percent)] with the least covered file first); no source text."""
    data = json.loads(path.read_text(encoding="utf-8"))
    total = float(data["totals"]["percent_covered"])
    files = [
        (name, float(info["summary"]["percent_covered"]))
        for name, info in data.get("files", {}).items()
    ]
    files.sort(key=lambda item: (item[1], item[0]))
    return total, files


def read_lighthouse(path: Path) -> list[dict[str, Any]]:
    """One run per URL: the representative one (the first run when none is marked)."""
    runs = json.loads(path.read_text(encoding="utf-8"))
    chosen: dict[str, dict[str, Any]] = {}
    for run in runs:
        url = run["url"]
        if url not in chosen or run.get("isRepresentativeRun"):
            chosen[url] = run
    return list(chosen.values())


def badge_svg(label: str, value: str, color: str) -> str:
    """A flat two-part badge; no external references."""
    left_w = 12 + 7 * len(label)
    right_w = 12 + 7 * len(value)
    width = left_w + right_w
    label_x = left_w / 2
    value_x = left_w + right_w / 2
    esc = html.escape
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="20" role="img" '
        f'aria-label="{esc(label)}: {esc(value)}">'
        f"<title>{esc(label)}: {esc(value)}</title>"
        f'<rect width="{left_w}" height="20" fill="#555"/>'
        f'<rect x="{left_w}" width="{right_w}" height="20" fill="{color}"/>'
        '<g fill="#fff" text-anchor="middle" font-family="Verdana,DejaVu Sans,sans-serif" '
        'font-size="11">'
        f'<text x="{label_x}" y="14">{esc(label)}</text>'
        f'<text x="{value_x}" y="14">{esc(value)}</text>'
        "</g></svg>\n"
    )


def write_badges(
    directory: Path, runs: dict[str, list[Case]], coverage_total: float | None
) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    counts = Counter(c.status for cases in runs.values() for c in cases)
    failed = counts["failed"] + counts["error"]
    text = f"{counts['passed']} passed" + (f", {failed} failed" if failed else "")
    (directory / "tests.svg").write_text(
        badge_svg("tests", text, RED if failed else GREEN), encoding="utf-8"
    )
    if coverage_total is not None:
        color = GREEN if coverage_total >= 90 else AMBER if coverage_total >= 75 else RED
        (directory / "coverage.svg").write_text(
            badge_svg("coverage", fmt_percent(coverage_total), color), encoding="utf-8"
        )


CSS = """
:root { color-scheme: light dark; --ok: #1a7f37; --bad: #cf222e; --muted: #6e7781; }
body { font: 15px/1.5 system-ui, sans-serif; margin: 0 auto; max-width: 72rem; padding: 1rem; }
table { border-collapse: collapse; width: 100%; margin: .5rem 0 1.5rem; }
th, td { border-bottom: 1px solid #8884; padding: .3rem .5rem; text-align: left; }
td.n, th.n { text-align: right; font-variant-numeric: tabular-nums; }
.passed { color: var(--ok); } .failed, .error, .below { color: var(--bad); }
.skipped { color: var(--muted); }
pre { white-space: pre-wrap; font-size: 13px; background: #8881; padding: .5rem; overflow-x: auto; }
code { word-break: break-all; }
"""


def _summary_table(runs: dict[str, list[Case]]) -> list[str]:
    out = ["<h2>Summary</h2><table><tr><th>Run</th><th>Layer</th>"]
    out += [f"<th class='n'>{s}</th>" for s in STATUSES]
    out.append("<th class='n'>Time, s</th></tr>")
    for run, cases in runs.items():
        by_layer: dict[str, list[Case]] = defaultdict(list)
        for case in cases:
            by_layer[case.layer].append(case)
        for layer in sorted(by_layer):
            counts = Counter(c.status for c in by_layer[layer])
            seconds = sum(c.seconds for c in by_layer[layer])
            cells = "".join(f"<td class='n {s}'>{counts.get(s, 0)}</td>" for s in STATUSES)
            out.append(
                f"<tr><td>{html.escape(run)}</td><td>{html.escape(layer)}</td>{cells}"
                f"<td class='n'>{seconds:.1f}</td></tr>"
            )
    out.append("</table>")
    return out


def _failure_body(case: Case, public: bool) -> str:
    """The full message in a <pre>; in a public report only its first line, no traceback."""
    if public:
        return f"<p>{html.escape(case.head)}</p>"
    return f"<pre>{html.escape(case.message[:4000])}</pre>"


def _e2e_scenarios(runs: dict[str, list[Case]], public: bool = False) -> list[str]:
    esc = html.escape
    e2e = [c for cases in runs.values() for c in cases if c.layer == "e2e"]
    if not e2e:
        return []
    by_scenario: dict[str, list[Case]] = defaultdict(list)
    for case in e2e:
        by_scenario[case.scenario].append(case)
    out = ["<h2>End-to-end scenarios</h2><table><tr><th>Scenario</th>"]
    out += [f"<th class='n'>{s}</th>" for s in STATUSES]
    out.append("</tr>")
    for scenario in sorted(by_scenario):
        cases = by_scenario[scenario]
        counts = Counter(c.status for c in cases)
        cells = "".join(f"<td class='n {s}'>{counts.get(s, 0)}</td>" for s in STATUSES)
        out.append(f"<tr><td><code>{esc(scenario)}</code></td>{cells}</tr>")
        for case in cases:
            if case.status in ("failed", "error"):
                out.append(
                    f"<tr><td colspan='{len(STATUSES) + 1}'>"
                    f"<span class='{case.status}'><code>{esc(case.name)}</code></span>"
                    f"{_failure_body(case, public)}</td></tr>"
                )
    out.append("</table>")
    return out


def _coverage_section(total: float, files: list[tuple[str, float]]) -> list[str]:
    esc = html.escape
    out = [
        f"<h2>Coverage {fmt_percent(total)}</h2>",
        "<table><tr><th>File</th><th class='n'>Covered</th></tr>",
    ]
    out += [
        f"<tr><td><code>{esc(name)}</code></td><td class='n'>{fmt_percent(pct)}</td></tr>"
        for name, pct in files
    ]
    out.append("</table>")
    return out


def _lighthouse_section(runs: list[dict[str, Any]], public: bool = False) -> list[str]:
    esc = html.escape
    out = ["<h2>Lighthouse (mobile)</h2><table><tr><th>URL</th>"]
    out += [f"<th class='n'>{label}</th>" for _, label in LIGHTHOUSE_CATEGORIES]
    out.append("</tr>")
    for run in runs:
        summary = run.get("summary", {})
        report = Path(str(run.get("htmlPath", "")).replace("\\", "/")).name
        url = esc(run["url"])
        # The HTML reports hold page screenshots: a public report does not link to them.
        linked = bool(report) and not public
        label = f"<a href='lighthouse/{esc(report)}'>{url}</a>" if linked else url
        cells = []
        for key, _ in LIGHTHOUSE_CATEGORIES:
            value = summary.get(key)
            score = round(float(value) * 100) if value is not None else 0
            css = "n below" if score < LIGHTHOUSE_MIN else "n"
            cells.append(f"<td class='{css}'>{score}</td>")
        out.append(f"<tr><td>{label}</td>{''.join(cells)}</tr>")
    out.append("</table>")
    return out


def render(
    title: str,
    runs: dict[str, list[Case]],
    links: list[tuple[str, str]],
    coverage: tuple[float, list[tuple[str, float]]] | None = None,
    lighthouse: list[dict[str, Any]] | None = None,
    public: bool = False,
) -> str:
    esc = html.escape
    out = [
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width, initial-scale=1'>",
        f"<title>{esc(title)}</title><style>{CSS}</style></head><body>",
        f"<h1>{esc(title)}</h1>",
        f"<p>Generated {datetime.now(UTC):%Y-%m-%d %H:%M} UTC.</p>",
    ]
    if links:
        items = "".join(f"<li><a href='{esc(href)}'>{esc(label)}</a></li>" for label, href in links)
        out.append(f"<ul>{items}</ul>")

    out += _summary_table(runs)
    if coverage is not None:
        out += _coverage_section(*coverage)
    out += _e2e_scenarios(runs, public)
    if lighthouse:
        out += _lighthouse_section(lighthouse, public)

    problems = [
        c
        for cases in runs.values()
        for c in cases
        if c.status in ("failed", "error") and c.layer != "e2e"
    ]
    out.append(f"<h2>Failures and errors ({len(problems)})</h2>")
    if not problems:
        out.append("<p class='passed'>None outside the end-to-end table.</p>")
    for case in problems:
        out.append(
            f"<h3 class='{case.status}'><code>{esc(case.name)}</code></h3>"
            f"{_failure_body(case, public)}"
        )

    for run, cases in runs.items():
        slow = sorted(cases, key=lambda c: c.seconds, reverse=True)[:SLOWEST]
        out.append(f"<h2>Slowest in {esc(run)}</h2><table>")
        out += [
            f"<tr><td><code>{esc(c.name)}</code></td><td class='n'>{c.seconds:.2f}</td></tr>"
            for c in slow
        ]
        out.append("</table>")
    out.append("</body></html>")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("output", type=Path)
    parser.add_argument("junit", type=Path, nargs="+")
    parser.add_argument("--title", default="ADRB test report")
    parser.add_argument("--link", action="append", default=[], metavar="LABEL=PATH")
    parser.add_argument("--coverage-json", type=Path, metavar="PATH")
    parser.add_argument("--badges", type=Path, metavar="DIR")
    parser.add_argument("--lighthouse", type=Path, metavar="PATH")
    parser.add_argument("--public", action="store_true")
    args = parser.parse_args(argv)

    runs: dict[str, list[Case]] = {}
    for path in args.junit:
        if not path.is_file():
            print(f"skip: {path} not found", file=sys.stderr)
            continue
        runs[path.stem] = read_cases(path)
    if not runs:
        print("no JUnit files found", file=sys.stderr)
        return 1

    links = [(label, href) for label, _, href in (i.partition("=") for i in args.link) if href]
    if args.public:
        links = [(k, v) for k, v in links if not v.startswith(PUBLIC_HIDDEN_LINK_PREFIXES)]

    coverage = None
    if args.coverage_json is not None:
        if args.coverage_json.is_file():
            coverage = read_coverage(args.coverage_json)
        else:
            print(f"skip: {args.coverage_json} not found", file=sys.stderr)
    lighthouse = None
    if args.lighthouse is not None:
        if args.lighthouse.is_file():
            lighthouse = read_lighthouse(args.lighthouse)
        else:
            print(f"skip: {args.lighthouse} not found", file=sys.stderr)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    html_text = render(args.title, runs, links, coverage, lighthouse, args.public)
    args.output.write_text(html_text, encoding="utf-8")
    if args.badges is not None:
        write_badges(args.badges, runs, coverage[0] if coverage else None)
    failed = sum(c.status in ("failed", "error") for cases in runs.values() for c in cases)
    print(f"{args.output}: {sum(map(len, runs.values()))} tests, {failed} failed/errors")
    return 0


if __name__ == "__main__":
    sys.exit(main())
