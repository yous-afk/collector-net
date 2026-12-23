from __future__ import annotations

import datetime as dt
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import workflow_gate as gate  # noqa: E402

DIGEST_WORKFLOW = ROOT / ".github" / "workflows" / "digest.yml"
COLLECT_WORKFLOW = ROOT / ".github" / "workflows" / "collect.yml"
SCHEDULE_ENTRY = re.compile(
    r'^    - cron: "([^"]+)"\n      timezone: "([^"]+)"$', re.MULTILINE
)
MINUTES = ",".join(str(minute) for minute in range(3, 59, 5))


def numeric_field(field: str) -> list[int]:
    """Expand the integer lists/ranges used by the native schedule."""
    values: list[int] = []
    for part in field.split(","):
        if "-" in part:
            first, last = (int(value) for value in part.split("-", 1))
            values.extend(range(first, last + 1))
        else:
            values.append(int(part))
    return values


class NativeScheduleTests(unittest.TestCase):
    def entries(self) -> list[tuple[str, str]]:
        return SCHEDULE_ENTRY.findall(DIGEST_WORKFLOW.read_text(encoding="utf-8"))

    def test_two_native_cairo_five_minute_retry_windows(self):
        self.assertEqual(
            self.entries(),
            [
                (f"{MINUTES} 10-13 * * *", "Africa/Cairo"),
                (f"{MINUTES} 20-23 * * *", "Africa/Cairo"),
            ],
        )
        workflow = DIGEST_WORKFLOW.read_text(encoding="utf-8")
        self.assertNotIn("17,47 7-11,17-21 * * *", workflow)

    def test_every_attempt_is_inside_its_gate_window_in_summer_and_winter(self):
        for cron, timezone in self.entries():
            self.assertEqual(timezone, "Africa/Cairo")
            minute_field, hour_field, day, month, weekday = cron.split()
            self.assertEqual((day, month, weekday), ("*", "*", "*"))
            minutes = numeric_field(minute_field)
            hours = numeric_field(hour_field)
            self.assertEqual(minutes, list(range(3, 59, 5)))
            expected_slot = "morning" if hours == [10, 11, 12, 13] else "evening"
            self.assertEqual(
                hours,
                [10, 11, 12, 13] if expected_slot == "morning" else [20, 21, 22, 23],
            )
            self.assertEqual(len(minutes) * len(hours), 48)
            for month in (7, 12):
                for hour in hours:
                    for minute in minutes:
                        now = dt.datetime(2026, month, 21, hour, minute, tzinfo=gate.CAIRO)
                        self.assertEqual(gate.current_slot(now), expected_slot)

    def test_gate_still_rejects_times_outside_both_windows(self):
        cases = [
            (9, 58, ""),
            (10, 3, "morning"),
            (13, 58, "morning"),
            (14, 3, ""),
            (19, 58, ""),
            (20, 3, "evening"),
            (23, 58, "evening"),
            (0, 3, ""),
        ]
        for hour, minute, expected in cases:
            with self.subTest(hour=hour, minute=minute):
                now = dt.datetime(2026, 12, 21, hour, minute, tzinfo=gate.CAIRO)
                self.assertEqual(gate.current_slot(now), expected or "")

    def test_shared_queue_jobs_have_bounded_timeouts(self):
        for path, job, minutes in (
            (DIGEST_WORKFLOW, "digest", 20),
            (COLLECT_WORKFLOW, "collect", 15),
        ):
            with self.subTest(job=job):
                workflow = path.read_text(encoding="utf-8")
                self.assertRegex(
                    workflow,
                    rf"(?ms)^  {job}:\n.*?^    timeout-minutes: {minutes}$",
                )

    def test_gate_only_attempts_do_not_set_up_node(self):
        workflow = DIGEST_WORKFLOW.read_text(encoding="utf-8")
        gate_position = workflow.index("id: gate")
        node_position = workflow.index("uses: actions/setup-node@v4")
        install_position = workflow.index("- name: Install tools")
        self.assertLess(gate_position, node_position)
        self.assertLess(node_position, install_position)
        between_gate_and_node = workflow[gate_position:node_position]
        self.assertIn("if: steps.gate.outputs.build == 'true'", between_gate_and_node)


if __name__ == "__main__":
    unittest.main()
