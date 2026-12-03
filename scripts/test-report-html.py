"""Turn pytest JUnit XML files into one static HTML summary (stdlib only).

Usage:
    python scripts/test-report-html.py OUT.html JUNIT.xml [JUNIT.xml ...] [--title TITLE]
        [--link LABEL=RELATIVE/PATH ...]

Tests are grouped by layer: the first package after `tests.` / `e2e.` in the JUnit
`classname` (unit, integration, views, contract) or `e2e`. Failures and errors are listed
with their messages; the slowest tests are shown for each run. The input is our own pytest
output, so the standard XML parser is enough (no network, no new dependency).
"""

from __future__ import annotations

import argparse
import html
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

STATUSES = ("passed", "failed", "error", "skipped")
SLOWEST = 15


@dataclass(frozen=True)
class Case:
    layer: str
    name: str
    status: str
    seconds: float
    message: str


def layer_of(classname: str) -> str:
    parts = classname.split(".")
    if parts and parts[0] == "e2e":
        return "e2e"
    if len(parts) > 1 and parts[0] == "tests" and not parts[1].startswith("test_"):
        return parts[1]
    return parts[0] or "other"


def read_cases(path: Path) -> list[Case]:
    root = ET.parse(path).getroot()  # noqa: S314 - trusted local pytest output
    cases: list[Case] = []
    for tc in root.iter("testcase"):
        classname = tc.get("classname", "")
        status, message = "passed", ""
        for child in tc:
            if child.tag in ("failure", "error", "skipped"):
                status = "failed" if child.tag == "failure" else child.tag
                message = (child.get("message") or "") + "\n" + (child.text or "")
                break
        cases.append(
            Case(
                layer=layer_of(classname),
                name=f"{classname}::{tc.get('name', '')}",
                status=status,
                seconds=float(tc.get("time") or 0),
                message=message.strip(),
            )
        )
    return cases


CSS = """
:root { color-scheme: light dark; --ok: #1a7f37; --bad: #cf222e; --muted: #6e7781; }
body { font: 15px/1.5 system-ui, sans-serif; margin: 0 auto; max-width: 72rem; padding: 1rem; }
table { border-collapse: collapse; width: 100%; margin: .5rem 0 1.5rem; }
th, td { border-bottom: 1px solid #8884; padding: .3rem .5rem; text-align: left; }
td.n, th.n { text-align: right; font-variant-numeric: tabular-nums; }
.passed { color: var(--ok); } .failed, .error { color: var(--bad); }
.skipped { color: var(--muted); }
pre { white-space: pre-wrap; font-size: 13px; background: #8881; padding: .5rem; overflow-x: auto; }
code { word-break: break-all; }
"""


def render(title: str, runs: dict[str, list[Case]], links: list[tuple[str, str]]) -> str:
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

    out.append("<h2>Summary</h2><table><tr><th>Run</th><th>Layer</th>")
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
                f"<tr><td>{esc(run)}</td><td>{esc(layer)}</td>{cells}"
                f"<td class='n'>{seconds:.1f}</td></tr>"
            )
    out.append("</table>")

    problems = [c for cases in runs.values() for c in cases if c.status in ("failed", "error")]
    out.append(f"<h2>Failures and errors ({len(problems)})</h2>")
    if not problems:
        out.append("<p class='passed'>None.</p>")
    for case in problems:
        out.append(
            f"<h3 class='{case.status}'><code>{esc(case.name)}</code></h3>"
            f"<pre>{esc(case.message[:4000])}</pre>"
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
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(render(args.title, runs, links), encoding="utf-8")
    failed = sum(c.status in ("failed", "error") for cases in runs.values() for c in cases)
    print(f"{args.output}: {sum(map(len, runs.values()))} tests, {failed} failed/errors")
    return 0


if __name__ == "__main__":
    sys.exit(main())
