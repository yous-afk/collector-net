from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import sqlite3
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import workflow_gate as gate  # noqa: E402
import workflow_record as record  # noqa: E402


def cairo(hour: int, minute: int = 0, month: int = 12) -> dt.datetime:
    return dt.datetime(2026, month, 21, hour, minute, tzinfo=gate.CAIRO)


class GateTests(unittest.TestCase):
    def test_schedule_is_disabled_by_default(self):
        result = gate.decide(cairo(10), event="schedule", autopublish=False)
        self.assertEqual(result["status"], "publish_disabled")
        self.assertFalse(result["build"])
        self.assertFalse(result["publish"])

    def test_schedule_ready_in_morning_window(self):
        result = gate.decide(cairo(10), event="schedule", autopublish=True)
        self.assertEqual(result["status"], "ready")
        self.assertTrue(result["build"])
        self.assertTrue(result["publish"])
        self.assertEqual(result["slot"], "morning")
        self.assertEqual(result["claim"], "posted/2026-12-21-morning.json")

    def test_schedule_claim_blocks_another_post(self):
        claim = "posted/2026-12-21-morning.json"
        result = gate.decide(
            cairo(11), event="schedule", autopublish=True, existing_claims={claim}
        )
        self.assertEqual(result["status"], "already_claimed")
        self.assertFalse(result["build"])
        self.assertFalse(result["publish"])

    def test_schedule_outside_window_skips(self):
        result = gate.decide(cairo(14), event="schedule", autopublish=True)
        self.assertEqual(result["status"], "outside_slot")
        self.assertFalse(result["publish"])

    def test_evening_window(self):
        result = gate.decide(cairo(20), event="schedule", autopublish=True)
        self.assertEqual(result["slot"], "evening")
        self.assertTrue(result["publish"])

    def test_cairo_dst_offsets_select_same_local_slot(self):
        winter = dt.datetime(2026, 12, 21, 8, 0, tzinfo=dt.timezone.utc)
        summer = dt.datetime(2026, 7, 21, 7, 0, tzinfo=dt.timezone.utc)
        self.assertEqual(gate.current_slot(winter), "morning")
        self.assertEqual(gate.current_slot(summer), "morning")

    def test_manual_no_publish_build_can_use_explicit_slot_outside_window(self):
        result = gate.decide(
            cairo(15), event="workflow_dispatch", requested_slot="evening"
        )
        self.assertEqual(result["status"], "manual_build")
        self.assertEqual(result["slot"], "evening")
        self.assertTrue(result["build"])
        self.assertFalse(result["publish"])

    def test_manual_auto_outside_window_does_not_build(self):
        result = gate.decide(cairo(15), event="workflow_dispatch", requested_slot="auto")
        self.assertEqual(result["status"], "no_current_slot")
        self.assertFalse(result["build"])

    def test_manual_publish_requires_opt_in_variable(self):
        result = gate.decide(
            cairo(10),
            event="workflow_dispatch",
            want_publish=True,
            autopublish=False,
        )
        self.assertEqual(result["status"], "publish_disabled")
        self.assertTrue(result["build"])
        self.assertFalse(result["publish"])

    def test_manual_publish_ready_only_in_current_slot(self):
        result = gate.decide(
            cairo(10),
            event="workflow_dispatch",
            want_publish=True,
            autopublish=True,
        )
        self.assertEqual(result["status"], "ready")
        self.assertTrue(result["publish"])

    def test_manual_publish_rejects_noncurrent_slot(self):
        result = gate.decide(
            cairo(10),
            event="workflow_dispatch",
            requested_slot="evening",
            want_publish=True,
            autopublish=True,
        )
        self.assertEqual(result["status"], "not_current_slot")
        self.assertFalse(result["build"])
        self.assertFalse(result["publish"])

    def test_manual_publish_rejects_nondefault_branch(self):
        result = gate.decide(
            cairo(10),
            event="workflow_dispatch",
            want_publish=True,
            autopublish=True,
            ref_name="fix-branch",
            default_branch="main",
        )
        self.assertEqual(result["status"], "wrong_branch")
        self.assertFalse(result["publish"])

    def test_manual_publish_existing_claim_blocks_build_and_publish(self):
        claim = "posted/2026-12-21-morning.json"
        result = gate.decide(
            cairo(10),
            event="workflow_dispatch",
            want_publish=True,
            autopublish=True,
            existing_claims={claim},
        )
        self.assertEqual(result["status"], "already_claimed")
        self.assertFalse(result["build"])
        self.assertFalse(result["publish"])

    def test_verify_square_is_a_no_publish_preflight(self):
        result = gate.decide(
            cairo(15),
            event="workflow_dispatch",
            requested_slot="morning",
            want_preflight=True,
            autopublish=False,
        )
        self.assertEqual(result["status"], "preflight_only")
        self.assertTrue(result["build"])
        self.assertTrue(result["preflight"])
        self.assertFalse(result["publish"])

    def test_verify_square_rejects_nondefault_branch(self):
        result = gate.decide(
            cairo(10),
            event="workflow_dispatch",
            want_preflight=True,
            ref_name="fix-branch",
            default_branch="main",
        )
        self.assertEqual(result["status"], "wrong_branch")
        self.assertFalse(result["build"])
        self.assertFalse(result["preflight"])
        self.assertFalse(result["publish"])

    def test_publish_disabled_can_still_verify_without_posting(self):
        result = gate.decide(
            cairo(10),
            event="workflow_dispatch",
            want_preflight=True,
            want_publish=True,
            autopublish=False,
        )
        self.assertEqual(result["status"], "publish_disabled")
        self.assertTrue(result["preflight"])
        self.assertFalse(result["publish"])

    def test_ready_publish_always_includes_preflight(self):
        scheduled = gate.decide(cairo(10), event="schedule", autopublish=True)
        manual = gate.decide(
            cairo(10), event="workflow_dispatch", want_publish=True, autopublish=True
        )
        self.assertTrue(scheduled["preflight"])
        self.assertTrue(manual["preflight"])


class RecordTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.claim = self.root / "posted" / "2026-12-21-morning.json"
        self.result = self.root / "square-result.json"
        self.output = self.root / "automation-result.json"
        self.gate = self.root / "gate.json"
        self.manifest = self.root / "latest" / "run-manifest.json"
        self.base_claim = {
            "status": "claimed",
            "cairo_date": "2026-12-21",
            "slot": "morning",
            "run_id": "101",
            "run_url": "https://example.invalid/run/101",
            "post_id": None,
            "share_link": None,
            "error": None,
        }

    def tearDown(self):
        self.temp.cleanup()

    def write_claim(self, **updates):
        value = {**self.base_claim, **updates}
        record.write_json(self.claim, value)
        return value

    def write_manifest(self, **updates):
        value = {
            "status": "pack_built",
            "run_id": "101",
            "fresh_data_within_30_minutes": True,
            "video_status": "success",
        }
        value.update(updates)
        record.write_json(self.manifest, value)
        return value

    def write_build_gate(self, **updates):
        value = {
            "status": "manual_build",
            "event": "workflow_dispatch",
            "build": True,
            "publish": False,
            "preflight": True,
            "cairo_date": "2026-12-21",
            "slot": "morning",
            "claim": str(self.claim),
        }
        value.update(updates)
        record.write_json(self.gate, value)

    def env(self, **updates):
        values = {
            "CLAIM_FILE": str(self.claim),
            "RESULT_FILE": str(self.result),
            "OUTPUT_FILE": str(self.output),
            "GATE_FILE": str(self.gate),
            "MANIFEST_FILE": str(self.manifest),
            "CAIRO_DATE": "2026-12-21",
            "SLOT": "morning",
            "RUN_ID": "101",
            "RUN_URL": "https://example.invalid/run/101",
        }
        values.update(updates)
        return patch.dict(os.environ, values, clear=False)

    def make_manifest_work(self, name, age=None):
        work = self.root / name
        (work / "latest").mkdir(parents=True)
        (work / "post.md").write_text("hello\n\n", encoding="utf-8")
        (work / "latest" / "image1_chart_poll.png").write_bytes(b"image-one")
        (work / "latest" / "image2_experiment.png").write_bytes(b"image-two")
        if age is not None:
            con = sqlite3.connect(work / "net.db")
            con.execute("create table ticks(ts integer,sym text,price real,chg24 real,high24 real,low24 real,qvol real)")
            for sym in ("BTCUSDT", "ETHUSDT", "BNBUSDT"):
                con.execute(
                    "insert into ticks values(?,?,?,?,?,?,?)",
                    (int(time.time()) - age, sym, 1, 0, 1, 1, 1),
                )
            con.commit()
            con.close()
        record.write_json(
            self.gate,
            {
                "cairo_date": "2026-12-21",
                "slot": "morning",
                "event": "workflow_dispatch",
                "autopublish": False,
                "publish": False,
            },
        )
        return work

    def call_manifest(self, work):
        previous = Path.cwd()
        try:
            os.chdir(work)
            with self.env(OUT_DIR="latest", VIDEO_STATUS="success", SOURCE_SHA="abc123"):
                record.command_manifest()
        finally:
            os.chdir(previous)

    def test_claim_refuses_to_overwrite(self):
        self.write_claim()
        before = self.claim.read_bytes()
        with self.env(), self.assertRaises(SystemExit):
            record.command_claim()
        self.assertEqual(self.claim.read_bytes(), before)

    def test_record_posted_id(self):
        self.write_claim()
        record.write_json(
            self.result,
            {"status": "posted", "id": "square-123", "shareLink": "https://example.invalid/p/123"},
        )
        with self.env():
            record.command_record()
        saved = record.read_json(self.claim)
        self.assertEqual(saved["status"], "posted")
        self.assertEqual(saved["post_id"], "square-123")

    def test_missing_result_becomes_unconfirmed(self):
        self.write_claim()
        with self.env():
            record.command_record()
        saved = record.read_json(self.claim)
        self.assertEqual(saved["status"], "unconfirmed")
        self.assertIsNone(saved["post_id"])

    def test_posted_status_without_id_becomes_unconfirmed(self):
        self.write_claim()
        record.write_json(self.result, {"status": "posted", "id": None})
        with self.env():
            record.command_record()
        self.assertEqual(record.read_json(self.claim)["status"], "unconfirmed")

    def test_report_posted_claim(self):
        self.write_claim(status="posted", post_id="square-123")
        self.write_manifest()
        self.write_build_gate(status="ready", event="schedule", publish=True, preflight=True)
        with self.env():
            record.command_report()
        report = record.read_json(self.output)
        self.assertEqual(report["status"], "posted")
        self.assertEqual(report["post_id"], "square-123")
        self.assertEqual(report["claim_run_id"], "101")
        self.assertTrue(report["manifest_valid"])
        self.assertFalse(report["manual_reconciliation_required"])
        self.assertFalse(report["native_schedule_retry_allowed"])
        self.assertFalse(report["external_automatic_retry_allowed"])

    def test_report_does_not_attribute_old_claim_to_current_run(self):
        self.write_claim(status="posted", post_id="old-post", run_id="100")
        self.write_build_gate(
            status="already_claimed",
            event="schedule",
            build=False,
            publish=False,
            preflight=False,
            has_claim=True,
        )
        with self.env():
            record.command_report()
        report = record.read_json(self.output)
        self.assertEqual(report["status"], "already_claimed")
        self.assertIsNone(report["post_id"])
        self.assertIsNone(report["claim_run_id"])
        self.assertEqual(report["existing_claim"]["post_id"], "old-post")
        self.assertEqual(report["existing_claim"]["run_id"], "100")
        self.assertFalse(report["native_schedule_retry_allowed"])

    def test_report_unclaimed_result_requires_manual_reconciliation(self):
        self.write_claim(status="claimed")
        with self.env():
            record.command_report()
        report = record.read_json(self.output)
        self.assertEqual(report["status"], "unconfirmed")
        self.assertTrue(report["manual_reconciliation_required"])
        self.assertFalse(report["native_schedule_retry_allowed"])

    def test_record_failure_requires_manual_reconciliation_even_with_post_id(self):
        self.write_claim(status="posted", post_id="square-123")
        self.write_manifest()
        self.write_build_gate(status="ready", event="schedule", publish=True, preflight=True)
        with self.env(RECORD_OUTCOME="failure"):
            record.command_report()
        report = record.read_json(self.output)
        self.assertEqual(report["status"], "posted")
        self.assertEqual(report["post_id"], "square-123")
        self.assertTrue(report["manual_reconciliation_required"])
        self.assertIn("record", report["failed_steps"])
        self.assertIn("record", report["error"])

    def test_build_failure_without_claim_allows_native_retry(self):
        self.write_manifest()
        self.write_build_gate(status="ready", event="schedule", publish=True, preflight=True)
        with self.env(BUILD_OUTCOME="failure"):
            record.command_report()
        report = record.read_json(self.output)
        self.assertEqual(report["status"], "workflow_failed")
        self.assertTrue(report["native_schedule_retry_allowed"])
        self.assertFalse(report["external_automatic_retry_allowed"])

    def test_manual_build_does_not_report_an_old_claim_as_its_post(self):
        self.write_claim(status="posted", post_id="old-post", run_id="100")
        self.write_manifest()
        self.write_build_gate()
        with self.env(BUILD_OUTCOME="success", SAVE_OUTCOME="success"):
            record.command_report()
        report = record.read_json(self.output)
        self.assertEqual(report["status"], "pack_built")
        self.assertIsNone(report["post_id"])
        self.assertEqual(report["existing_claim_during_manual_build"]["post_id"], "old-post")

    def test_report_rejects_missing_manifest(self):
        self.write_build_gate()
        with self.env(BUILD_OUTCOME="success"), self.assertRaises(SystemExit):
            record.command_report()
        report = record.read_json(self.output)
        self.assertEqual(report["status"], "workflow_failed")
        self.assertFalse(report["manifest_valid"])
        self.assertIn("manifest", report["failed_steps"])
        self.assertTrue(report["manual_reconciliation_required"])

    def test_report_rejects_stale_manifest(self):
        self.write_manifest(status="stale_data", fresh_data_within_30_minutes=False)
        self.write_build_gate()
        with self.env(BUILD_OUTCOME="success"), self.assertRaises(SystemExit):
            record.command_report()
        report = record.read_json(self.output)
        self.assertEqual(report["status"], "workflow_failed")
        self.assertFalse(report["manifest_valid"])
        self.assertFalse(report["pack_fresh_data"])

    def test_report_rejects_wrong_run_manifest(self):
        self.write_manifest(run_id="999")
        self.write_build_gate()
        with self.env(BUILD_OUTCOME="success"), self.assertRaises(SystemExit):
            record.command_report()
        report = record.read_json(self.output)
        self.assertEqual(report["status"], "workflow_failed")
        self.assertFalse(report["manifest_valid"])
        self.assertIsNone(report["pack_fresh_data"])
        self.assertEqual(report["manifest_run_id"], "999")

    def test_verify_manifest_accepts_current_fresh_pack(self):
        self.write_manifest()
        with self.env():
            record.command_verify_manifest()

    def test_verify_manifest_rejects_missing_manifest(self):
        with self.env(), self.assertRaises(SystemExit):
            record.command_verify_manifest()

    def test_verify_manifest_rejects_stale_manifest(self):
        self.write_manifest(status="stale_data", fresh_data_within_30_minutes=False)
        with self.env(), self.assertRaises(SystemExit):
            record.command_verify_manifest()

    def test_verify_manifest_rejects_wrong_run_manifest(self):
        self.write_manifest(run_id="999")
        with self.env(), self.assertRaises(SystemExit):
            record.command_verify_manifest()

    def test_manifest_certifies_fresh_data_and_hashes_post(self):
        work = self.make_manifest_work("fresh", age=0)
        self.call_manifest(work)
        manifest = record.read_json(work / "latest" / "run-manifest.json")
        self.assertEqual(manifest["status"], "pack_built")
        self.assertTrue(manifest["fresh_data_within_30_minutes"])
        self.assertEqual(
            manifest["files"]["post.md"]["sha256"],
            hashlib.sha256(b"hello").hexdigest(),
        )

    def test_manifest_rejects_missing_market_data(self):
        work = self.make_manifest_work("missing-db", age=None)
        with self.assertRaises(SystemExit):
            self.call_manifest(work)
        manifest = record.read_json(work / "latest" / "run-manifest.json")
        self.assertEqual(manifest["status"], "stale_data")
        self.assertFalse(manifest["fresh_data_within_30_minutes"])

    def test_manifest_rejects_stale_market_data(self):
        work = self.make_manifest_work("stale-db", age=1801)
        with self.assertRaises(SystemExit):
            self.call_manifest(work)
        manifest = record.read_json(work / "latest" / "run-manifest.json")
        self.assertEqual(manifest["status"], "stale_data")
        self.assertFalse(manifest["fresh_data_within_30_minutes"])


if __name__ == "__main__":
    unittest.main()
