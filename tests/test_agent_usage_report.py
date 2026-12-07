"""Regression tests for dashboard refresh and ledger consistency."""

import contextlib
from datetime import datetime, timedelta, timezone
import importlib.util
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "agent_usage_report",
    Path(__file__).resolve().parents[1] / ".github" / "skills" / "copilot-agent-usage"
    / "scripts" / "agent-usage-report.py",
)
if SPEC is None or SPEC.loader is None:
    raise ImportError("Could not load the bundled usage reporter")
REPORT = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = REPORT
SPEC.loader.exec_module(REPORT)


def call_row(event_key: str, date: str, charged: float) -> dict:
    row = dict.fromkeys(REPORT.CSV_FIELDS, "")
    row.update(dict.fromkeys(REPORT.INT_FIELDS, 0))
    row.update(dict.fromkeys(REPORT.FLOAT_FIELDS, 0.0))
    row.update(
        event_key=event_key,
        timestamp_utc=f"{date}T12:00:00Z",
        date=date,
        developer="test",
        session_id=event_key,
        project="test",
        agent="Copilot",
        agent_kind="main",
        model="test-model",
        total_tokens=100,
        charged_credits=charged,
        list_credits=charged,
        priced="yes",
    )
    return row


def dashboard_data(output: Path) -> tuple[float, list[dict]]:
    content = (output / "dashboard.html").read_text(encoding="utf-8")
    match = re.search(r"const USD=(.*?),ROWS=(.*?);\n", content)
    return json.loads(match[1]), json.loads(match[2])


class DashboardTests(unittest.TestCase):
    def test_month_refresh_matches_merged_ledgers_and_keeps_other_months(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = root / "reports"
            prices = root / "prices.json"
            prices.write_text(
                json.dumps({"models": {}, "usdPerCredit": 0.02}), encoding="utf-8"
            )
            db = root / "store.db"
            db.touch()
            old = call_row("retained", "2026-12-07", 64.40)
            previous_month = call_row("previous", "2026-11-30", 10)
            REPORT.write_ledgers([old, previous_month], output, "test", None)
            REPORT.write_summaries(output, REPORT.PriceBook.load(prices))
            updated = call_row("new", "2026-12-07", 431.34)
            excluded = call_row("excluded", "2026-11-30", 20)
            with patch.object(REPORT, "collect_rows", return_value=[updated, excluded]):
                with contextlib.redirect_stdout(io.StringIO()):
                    status = REPORT.main([
                        "--workspace-root", str(root), "--output", str(output),
                        "--db", str(db), "--prices", str(prices),
                        "--developer", "test", "--month", "2026-12",
                    ])
            self.assertEqual(status, REPORT.EXIT_SUCCESS)
            rate, rows = dashboard_data(output)
            self.assertEqual({row["event_key"] for row in rows}, {"retained", "new", "previous"})
            today = [row for row in rows if row["date"] == "2026-12-07"]
            charged = sum(row["charged_credits"] for row in today)
            self.assertAlmostEqual(charged, 495.74)
            summary = (output / "2026-12.md").read_text(encoding="utf-8")
            self.assertIn(f"| Charged USD | ${charged * rate:.2f} |", summary)
            self.assertEqual(
                today, [
                    {**row, "wi": []}
                    for row in REPORT.read_csv(output / "data" / "2026-12" / "test.csv")
                ]
            )

    def test_embedded_text_is_safe_and_identical_render_does_not_rewrite_dashboard(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            row = call_row("safe", "2026-12-07", 1)
            row["task"] = "</script><script>alert(1)</script>__PROJECT__"
            row["work_items"] = "98765 98766"
            REPORT.write_ledgers([row], output, "test", None)
            book = REPORT.PriceBook(models={}, usd_per_credit=0.01, programs=[])
            project = 'A & <B> "__DATA__"'
            now = datetime(2026, 12, 7, 19, 0, tzinfo=timezone.utc)
            changed = REPORT.write_summaries(output, book, now=now, project=project)
            self.assertIn(output / "dashboard.html", changed)
            content = (output / "dashboard.html").read_text(encoding="utf-8")
            self.assertNotIn("</script><script>alert(1)", content)
            self.assertIn("A &amp; &lt;B&gt; &quot;__DATA__&quot;", content)
            _, rows = dashboard_data(output)
            self.assertEqual(rows[0]["task"], row["task"])
            self.assertEqual(rows[0]["wi"], ["98765", "98766"])
            self.assertEqual(REPORT.write_summaries(output, book, now=now, project=project), [])

    def test_refresh_updates_utc_timestamp_without_changing_usage(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            REPORT.write_ledgers([call_row("same", "2026-12-07", 1)], output, "test", None)
            book = REPORT.PriceBook(models={}, usd_per_credit=0.01, programs=[])
            now = datetime(2026, 12, 7, 20, 0, tzinfo=timezone(timedelta(hours=2)))
            REPORT.write_summaries(output, book, now=now)
            before = dashboard_data(output)
            content = (output / "dashboard.html").read_text(encoding="utf-8")
            self.assertIn(
                '<time id="updated" datetime="2026-12-07T18:00:00Z">'
                '2026-12-07 18:00:00 UTC</time>', content
            )
            changed = REPORT.write_summaries(output, book, now=now + timedelta(minutes=1))
            self.assertEqual(changed, [output / "dashboard.html"])
            content = (output / "dashboard.html").read_text(encoding="utf-8")
            self.assertIn('datetime="2026-12-07T18:01:00Z"', content)
            self.assertIn("2026-12-07 18:01:00 UTC</time>", content)
            self.assertEqual(dashboard_data(output), before)

    def test_empty_ledgers_replace_stale_dashboard_with_empty_data(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            (output / "dashboard.html").write_text("stale", encoding="utf-8")
            book = REPORT.PriceBook(models={}, usd_per_credit=0.01, programs=[])
            REPORT.write_summaries(output, book)
            self.assertEqual(dashboard_data(output), (0.01, []))


if __name__ == "__main__":
    unittest.main()
