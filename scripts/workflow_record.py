#!/usr/bin/env python3
"""Create slot claims, pack manifests, and machine-readable run results."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import sqlite3
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

CAIRO = ZoneInfo("Africa/Cairo")


def now_iso() -> str:
    return dt.datetime.now(CAIRO).isoformat()


def read_json(path: str | Path, default=None):
    p = Path(path)
    if not p.is_file():
        return default
    return json.loads(p.read_text(encoding="utf-8"))


def write_json(path: str | Path, value) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def command_claim() -> None:
    claim_file = Path(os.environ["CLAIM_FILE"])
    if claim_file.exists():
        raise SystemExit(f"Refusing to overwrite existing claim: {claim_file}")
    claim = {
        "status": "claimed",
        "cairo_date": os.environ["CAIRO_DATE"],
        "slot": os.environ["SLOT"],
        "run_id": os.environ["RUN_ID"],
        "run_url": os.environ["RUN_URL"],
        "claimed_at": now_iso(),
        "post_id": None,
        "share_link": None,
        "error": None,
    }
    write_json(claim_file, claim)
    print(json.dumps(claim, indent=2))


def command_manifest() -> None:
    gate = read_json(os.environ["GATE_FILE"], {})
    out_dir = Path(os.environ.get("OUT_DIR", "latest"))
    out_dir.mkdir(parents=True, exist_ok=True)

    ticks = {}
    fresh = True
    now = dt.datetime.now(CAIRO)
    db_path = Path("net.db").resolve()
    if db_path.is_file():
        con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        try:
            for sym in ("BTCUSDT", "ETHUSDT", "BNBUSDT"):
                ts = con.execute(
                    "select max(ts) from ticks where sym=?", (sym,)
                ).fetchone()[0]
                if not ts:
                    ticks[sym] = None
                    fresh = False
                    continue
                stamp = dt.datetime.fromtimestamp(ts, dt.timezone.utc).astimezone(CAIRO)
                ticks[sym] = stamp.isoformat()
                if (now - stamp).total_seconds() > 1800:
                    fresh = False
        finally:
            con.close()
    else:
        fresh = False

    post_path = Path("post.md")
    post_text = post_path.read_text(encoding="utf-8").rstrip("\n")
    files = {
        "post.md": {
            "sha256": sha256_bytes(post_text.encode("utf-8")),
            "bytes": len(post_text.encode("utf-8")),
        }
    }
    for name in ("image1_chart_poll.png", "image2_experiment.png", "video.mp4"):
        path = out_dir / name
        if path.is_file():
            raw = path.read_bytes()
            files[f"latest/{name}"] = {
                "sha256": sha256_bytes(raw),
                "bytes": len(raw),
            }

    manifest = {
        "status": "pack_built" if fresh else "stale_data",
        "run_id": os.environ.get("RUN_ID", ""),
        "run_url": os.environ.get("RUN_URL", ""),
        "source_sha": os.environ.get("SOURCE_SHA", ""),
        "created_at": now_iso(),
        "cairo_date": gate.get("cairo_date"),
        "slot": gate.get("slot"),
        "event": gate.get("event"),
        "autopublish": gate.get("autopublish", False),
        "publish_requested": gate.get("publish", False),
        "video_status": os.environ.get("VIDEO_STATUS", "unknown"),
        "fresh_data_within_30_minutes": fresh,
        "data_ticks_cairo": ticks,
        "files": files,
    }
    write_json(out_dir / "run-manifest.json", manifest)
    print(json.dumps(manifest, indent=2))
    if not fresh:
        raise SystemExit("Manifest refuses to certify stale or missing market data")


def manifest_problem(manifest, run_id: str) -> str | None:
    """Return why a manifest cannot certify this run's fresh post pack."""
    if not isinstance(manifest, dict):
        return "Missing or invalid run manifest"
    if not run_id:
        return "RUN_ID is required to verify the run manifest"
    if str(manifest.get("run_id") or "") != run_id:
        return "Run manifest run_id does not match the current Actions run"
    if manifest.get("status") != "pack_built":
        return "Run manifest status is not pack_built"
    if manifest.get("fresh_data_within_30_minutes") is not True:
        return "Run manifest does not certify fresh market data"
    return None


def command_verify_manifest() -> None:
    """Fail closed before saving, claiming, or publishing an uncertified pack."""
    path = Path(os.environ.get("MANIFEST_FILE", "latest/run-manifest.json"))
    manifest = read_json(path, None)
    run_id = str(os.environ.get("RUN_ID", "") or "")
    problem = manifest_problem(manifest, run_id)
    if problem:
        raise SystemExit(f"{problem}: {path}")
    print(json.dumps({"status": "manifest_verified", "run_id": run_id, "manifest": str(path)}))


def command_record() -> None:
    claim_file = Path(os.environ["CLAIM_FILE"])
    claim = read_json(claim_file)
    if not claim:
        raise SystemExit(f"Cannot record a result without a claim: {claim_file}")

    result_file = os.environ.get("RESULT_FILE", "")
    result = read_json(result_file, None) if result_file else None
    if not result:
        result = {
            "status": "unconfirmed",
            "ambiguous": True,
            "error": "No publish result file was written; manual reconciliation is required.",
        }

    post_id = result.get("id") or result.get("post_id")
    share_link = result.get("shareLink") or result.get("share_link")
    result_status = result.get("status", "unconfirmed")
    if result_status == "posted" and post_id:
        status = "posted"
    elif result_status in {"failed", "failed_before_publish"} and not result.get("ambiguous"):
        status = result_status
    else:
        status = "unconfirmed"
        post_id = None
        share_link = None

    claim.update(
        {
            "status": status,
            "post_id": post_id,
            "share_link": share_link,
            "error": result.get("error"),
            "result_run_id": os.environ.get("RUN_ID", ""),
            "recorded_at": now_iso(),
        }
    )
    write_json(claim_file, claim)
    print(json.dumps(claim, indent=2))


def command_report() -> None:
    gate_file = os.environ.get("GATE_FILE", "")
    gate = read_json(gate_file, {}) if gate_file else {}
    claim_file = Path(os.environ.get("CLAIM_FILE") or gate.get("claim", ""))
    claim = read_json(claim_file, None) if str(claim_file) not in {"", "."} else None
    manifest_path = Path(os.environ.get("MANIFEST_FILE", "latest/run-manifest.json"))
    try:
        manifest = read_json(manifest_path, None)
    except (OSError, json.JSONDecodeError):
        manifest = None

    current_run_id = str(os.environ.get("RUN_ID", "") or "")
    outcome_names = {
        "build": "BUILD_OUTCOME",
        "save_pack": "SAVE_OUTCOME",
        "preflight": "PREFLIGHT_OUTCOME",
        "claim": "CLAIM_OUTCOME",
        "publish": "PUBLISH_OUTCOME",
        "record": "RECORD_OUTCOME",
    }
    outcomes = {name: os.environ.get(env, "") for name, env in outcome_names.items()}
    failed_steps = [
        name for name, outcome in outcomes.items() if outcome in {"failure", "cancelled"}
    ]
    manual_build_only = (
        gate.get("event") == "workflow_dispatch"
        and gate.get("build") is True
        and gate.get("publish") is False
    )

    manifest_error = None
    if gate.get("build") is True:
        manifest_error = manifest_problem(manifest, current_run_id)
        if manifest_error:
            failed_steps.append("manifest")
    manifest_matches_run = bool(
        manifest
        and current_run_id
        and str(manifest.get("run_id") or "") == current_run_id
    )
    current_claim = bool(
        claim
        and not manual_build_only
        and current_run_id
        and str(claim.get("run_id") or "") == current_run_id
    )

    post_id = None
    share_link = None
    error = None
    claim_run_id = None
    claim_run_url = None
    manual_required = False
    existing_claim = None
    if claim and not current_claim:
        existing_claim = {
            "status": claim.get("status"),
            "post_id": claim.get("post_id"),
            "share_link": claim.get("share_link"),
            "run_id": claim.get("run_id"),
            "run_url": claim.get("run_url"),
            "result_run_id": claim.get("result_run_id"),
            "error": claim.get("error"),
        }

    if current_claim:
        claim_run_id = claim.get("run_id")
        claim_run_url = claim.get("run_url")
        post_id = claim.get("post_id")
        share_link = claim.get("share_link")
        status = claim.get("status", "unconfirmed")
        error = claim.get("error")
        if post_id:
            status = "posted"
        elif status == "posted":
            status = "unconfirmed"
            error = "A posted status was found without a post ID; manual reconciliation is required."
        elif status == "claimed":
            status = "unconfirmed"
            error = error or "The slot is claimed but has no confirmed post ID; do not retry automatically."
        elif status not in {"failed", "failed_before_publish", "unconfirmed"}:
            status = "unconfirmed"
        manual_required = status != "posted"
    elif claim:
        # An older claim describes the slot, not this run's publishing result.
        status = gate.get("status", "already_claimed")
        existing_status = claim.get("status", "unconfirmed")
        if manual_build_only:
            if outcomes.get("build") == "success" and not failed_steps:
                status = "pack_built"
        elif gate.get("has_claim") or gate.get("publish") or status in {"ready", "manual_build"}:
            status = "already_claimed"
        if existing_status != "posted":
            error = claim.get("error") or "The existing claim is not posted; manual reconciliation is required."
        manual_required = existing_status != "posted"
    else:
        status = gate.get("status", "workflow_error")
        if manual_build_only and outcomes.get("build") == "success" and not failed_steps:
            status = "pack_built"
        if gate.get("has_claim"):
            status = "unconfirmed"
            error = "The gate found a claim, but the report could not read it; manual reconciliation is required."
            manual_required = True

    if failed_steps:
        if not current_claim:
            status = "workflow_failed"
        step_error = "Failed or cancelled steps: " + ", ".join(failed_steps)
        error = "; ".join(str(value) for value in (error, step_error) if value)
        manual_required = True

    report = {
        "status": status,
        "gate_status": gate.get("status"),
        "run_id": current_run_id,
        "run_url": os.environ.get("RUN_URL", ""),
        "claim_run_id": claim_run_id,
        "claim_run_url": claim_run_url,
        "cairo_date": gate.get("cairo_date") or (claim or {}).get("cairo_date"),
        "slot": gate.get("slot") or (claim or {}).get("slot"),
        "claim": gate.get("claim") or (str(claim_file) if claim else None),
        "post_id": post_id,
        "share_link": share_link,
        "error": error,
        "existing_claim": existing_claim,
        "existing_claim_during_manual_build": existing_claim if manual_build_only else None,
        "manifest_valid": (manifest_error is None) if gate.get("build") is True else None,
        "manifest_error": manifest_error,
        "manifest_run_id": (manifest or {}).get("run_id"),
        "pack_video_status": (manifest or {}).get("video_status") if manifest_matches_run else None,
        "pack_fresh_data": (manifest or {}).get("fresh_data_within_30_minutes") if manifest_matches_run else None,
        "build_requested": gate.get("build", False),
        "preflight_requested": gate.get("preflight", False),
        "publish_requested": gate.get("publish", False),
        "autopublish": gate.get("autopublish", False),
        "step_outcomes": outcomes,
        "failed_steps": failed_steps,
        "manual_reconciliation_required": manual_required,
        "external_automatic_retry_allowed": False,
        "native_schedule_retry_allowed": not bool(claim) and not gate.get("has_claim", False),
        "reported_at": now_iso(),
    }
    output_file = os.environ.get("OUTPUT_FILE")
    if output_file:
        write_json(output_file, report)
    print("AUTOMATION_RESULT=" + json.dumps(report, separators=(",", ":")))
    if manifest_error:
        raise SystemExit(f"Report rejected run manifest: {manifest_error}")


def main() -> None:
    commands = {"claim", "manifest", "verify-manifest", "record", "report"}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        raise SystemExit("Usage: workflow_record.py {claim|manifest|verify-manifest|record|report}")
    {
        "claim": command_claim,
        "manifest": command_manifest,
        "verify-manifest": command_verify_manifest,
        "record": command_record,
        "report": command_report,
    }[sys.argv[1]]()


if __name__ == "__main__":
    main()
