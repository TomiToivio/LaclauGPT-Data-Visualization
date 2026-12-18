#!/usr/bin/env python3
"""Check that a deployed Streamlit dashboard actually *renders* something (#476).

`/_stcore/health` answers 200 for as long as Tornado is alive. It answered 200 for weeks on a
dashboard that rendered a header, a banner and an "access is disabled" error and **no research
content at all** (measured 2026-12-15: a stale `demo_mode`/`demo_source=live` pair in the unit's
environment, refused by the security gate, on a service that was `active`, bound to the intended
address and current at `origin/main`). Three checkers passed that state, because all three asked
the port rather than the page.

This probe asks the page. It renders the real application entry point headlessly with
`streamlit.testing`, in the environment the unit would use, and reports what a visitor would get:

* `ok`    — renders, and the rendered structure has at least `--min-tabs` tabs and
            `--min-dataframes` dataframes;
* `empty` — renders without raising, but the structure is below those thresholds (an empty page
            is not a healthy page);
* `error` — the script raised. Nothing else matters once it has.

It reads nothing but the app's own sources and whatever the app itself reads; it never writes,
never starts the service, and never touches the store on its own behalf.

    # the four arguments are host layout, so they stay out of this public repository
    python deploy/check-dashboard-content.py \\
        --entry /srv/laclaugpt/visualization/src/pkg/dashboard.py \\
        --env-file /srv/laclaugpt/private/<study>/dashboard.env \\
        --min-tabs 3 --min-dataframes 1 --json

Exit codes: 0 ok, 1 empty or error, 2 the invocation itself is wrong (cannot probe).

Privacy: the report carries paths, counts, tab and metric *labels*, and the text of `st.error` /
`st.warning` blocks the app chose to show a visitor. It never prints environment values; a probe
that printed them would leak the credentials the unit was given.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import sys
from pathlib import Path


def load_env_file(path: Path) -> int:
    """Apply a systemd-style EnvironmentFile to os.environ. Returns the number of keys set.

    Minimal on purpose: KEY=VALUE, `export ` prefixes, blank lines and `#` comments, and one
    layer of matching quotes. Anything else is left to the app. Values are never printed.
    """
    applied = 0
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].lstrip()
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if not key:
            continue
        os.environ[key] = value
        applied += 1
    return applied


def probe(entry: Path, timeout: int, min_tabs: int, min_dataframes: int) -> dict:
    from streamlit.testing.v1 import AppTest

    report: dict = {"entry": str(entry), "status": "error"}
    # `AppTest.run()` lets the ScriptRunner write its own diagnostics to the process
    # stdout/stderr; with streamlit >= 1.58 an unhandled exception is rendered there as a
    # rich ANSI traceback. In `--json` mode stdout must stay a single JSON document (#482),
    # so capture the runner's noise and carry it in the report instead.
    runner_log = io.StringIO()
    with contextlib.redirect_stdout(runner_log), contextlib.redirect_stderr(runner_log):
        app = AppTest.from_file(str(entry), default_timeout=timeout).run()
    exceptions = [str(e.value) for e in app.exception]
    errors = [str(e.value) for e in getattr(app, "error", [])]
    warnings = [str(w.value) for w in getattr(app, "warning", [])]
    tabs = [str(t.label) for t in app.tabs]
    metrics = {}
    for m in getattr(app, "metric", []):
        metrics[str(m.label)] = str(m.value)
    report.update(
        {
            "exceptions": exceptions,
            "errors": errors[:5],
            "warnings": warnings[:3],
            "tabs": tabs,
            "tab_count": len(tabs),
            "dataframe_count": len(app.dataframe),
            "metric_count": len(getattr(app, "metric", [])),
            "metrics": dict(list(metrics.items())[:6]),
            "runner_log": runner_log.getvalue(),
        }
    )
    if exceptions:
        report["status"] = "error"
        report["reason"] = "the entry point raised"
    elif len(tabs) < min_tabs or len(app.dataframe) < min_dataframes:
        report["status"] = "empty"
        report["reason"] = (
            f"rendered {len(tabs)} tab(s) and {len(app.dataframe)} dataframe(s); "
            f"threshold is {min_tabs}/{min_dataframes}"
        )
        if errors:
            report["reason"] += f"; the page showed: {errors[0][:200]}"
    else:
        report["status"] = "ok"
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--entry", type=Path, required=True, help="the Streamlit entry point the unit runs"
    )
    parser.add_argument("--env-file", type=Path, help="EnvironmentFile the unit runs with")
    parser.add_argument("--name", default="dashboard", help="label for this deployment")
    parser.add_argument("--min-tabs", type=int, default=3)
    parser.add_argument("--min-dataframes", type=int, default=1)
    parser.add_argument("--timeout", type=int, default=300, help="per-run timeout in seconds")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    entry = args.entry.expanduser().resolve()
    if not entry.is_file():
        print(f"ERROR: entry point not found: {entry}", file=sys.stderr)
        return 2
    if args.env_file:
        env_path = args.env_file.expanduser().resolve()
        if not env_path.is_file():
            print(f"ERROR: environment file not found: {env_path}", file=sys.stderr)
            return 2
        load_env_file(env_path)

    try:
        report = probe(entry, args.timeout, args.min_tabs, args.min_dataframes)
    except ImportError as exc:  # streamlit absent from the interpreter that will serve the unit
        print(
            f"ERROR: cannot probe without the serving interpreter's streamlit ({exc})",
            file=sys.stderr,
        )
        return 2
    report["name"] = args.name

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(f"{report['status']:5s} {report['name']}  {entry}")
        print(
            f"      tabs={report['tab_count']} dataframes={report['dataframe_count']} "
            f"metrics={report['metric_count']} exceptions={len(report['exceptions'])}"
        )
        if report["tabs"]:
            print("      " + ", ".join(report["tabs"][:12]))
        if report.get("reason"):
            print(f"      {report['reason']}")
        for exc in report["exceptions"][:2]:
            print(f"      ! {exc[:300]}")

    return 0 if report["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
