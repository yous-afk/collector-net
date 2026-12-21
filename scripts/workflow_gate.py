#!/usr/bin/env python3
"""Decide whether a Digest run may build a pack or publish one Square post.

The decision logic is kept outside YAML so it can be tested without GitHub Actions.
All dates and slot windows use Africa/Cairo, never the runner's local timezone.
"""
from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path
from typing import Collection
from zoneinfo import ZoneInfo

CAIRO = ZoneInfo("Africa/Cairo")
VALID_REQUESTED_SLOTS = {"auto", "morning", "evening", ""}


def current_slot(now: dt.datetime) -> str:
    """Return the retry window containing *now*, or an empty string."""
    now = now.astimezone(CAIRO)
    if 10 <= now.hour <= 13:
        return "morning"
    if 20 <= now.hour <= 23:
        return "evening"
    return ""


def decide(
    now: dt.datetime,
    *,
    event: str,
    requested_slot: str = "auto",
    want_publish: bool = False,
    want_preflight: bool = False,
    autopublish: bool = False,
    ref_name: str = "main",
    default_branch: str = "main",
    existing_claims: Collection[str] = (),
) -> dict:
    now = now.astimezone(CAIRO)
    cairo_date = now.date().isoformat()
    active_slot = current_slot(now)

    if event != "workflow_dispatch":
        requested_slot = "auto"
        want_preflight = False
    if requested_slot not in VALID_REQUESTED_SLOTS:
        requested_slot = "auto"

    selected_slot = active_slot
    if event == "workflow_dispatch" and requested_slot in {"morning", "evening"}:
        selected_slot = requested_slot
    output_slot = selected_slot or "none"
    claim = f"posted/{cairo_date}-{output_slot}.json"
    has_claim = claim in existing_claims

    result = {
        "cairo_date": cairo_date,
        "cairo_time": now.isoformat(),
        "current_slot": active_slot or "none",
        "slot": output_slot,
        "claim": claim,
        "has_claim": has_claim,
        "build": False,
        "preflight": False,
        "publish": False,
        "autopublish": autopublish,
        "event": event,
        "status": "unsupported_event",
    }

    if event == "workflow_dispatch":
        result["status"] = "manual_build" if selected_slot else "no_current_slot"
        result["build"] = bool(selected_slot)

        if (want_preflight or want_publish) and ref_name != default_branch:
            result["status"] = "wrong_branch"
            result["build"] = False
            return result
        if want_preflight and not selected_slot:
            result["status"] = "no_current_slot"
            result["build"] = False
            return result

        result["preflight"] = bool(want_preflight and selected_slot)
        if want_preflight and not want_publish:
            result["status"] = "preflight_only"
            return result
        if not want_publish:
            return result

        # A publish request never overrides these safety gates. Where possible,
        # retain a no-publish build/preflight so the request can be verified safely.
        if not autopublish:
            result["status"] = "publish_disabled"
            return result
        if not selected_slot or selected_slot != active_slot:
            result["status"] = "not_current_slot"
            result["build"] = False
            result["preflight"] = False
            return result
        if has_claim:
            result["status"] = "already_claimed"
            result["build"] = False
            result["preflight"] = False
            return result
        result["status"] = "ready"
        result["build"] = True
        result["preflight"] = True
        result["publish"] = True
        return result

    if event == "schedule":
        if not autopublish:
            result["status"] = "publish_disabled"
        elif ref_name != default_branch:
            result["status"] = "wrong_branch"
        elif not active_slot:
            result["status"] = "outside_slot"
        elif has_claim:
            result["status"] = "already_claimed"
        else:
            result["status"] = "ready"
            result["build"] = True
            result["preflight"] = True
            result["publish"] = True
        return result

    return result


def main() -> None:
    now = dt.datetime.now(CAIRO)
    event = os.environ.get("EVENT", "")
    requested_slot = os.environ.get("REQUESTED_SLOT", "auto") or "auto"
    claim_preview = decide(
        now,
        event=event,
        requested_slot=requested_slot,
        ref_name=os.environ.get("REF_NAME", ""),
        default_branch=os.environ.get("DEFAULT_BRANCH", ""),
    )
    claim_path = Path(claim_preview["claim"])
    result = decide(
        now,
        event=event,
        requested_slot=requested_slot,
        want_publish=os.environ.get("WANT_PUBLISH", "false").lower() == "true",
        want_preflight=os.environ.get("WANT_PREFLIGHT", "false").lower() == "true",
        autopublish=os.environ.get("AUTOPUBLISH", "false").lower() == "true",
        ref_name=os.environ.get("REF_NAME", ""),
        default_branch=os.environ.get("DEFAULT_BRANCH", ""),
        existing_claims=(str(claim_path),) if claim_path.is_file() else (),
    )

    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as handle:
            for key in (
                "cairo_date",
                "current_slot",
                "slot",
                "claim",
                "status",
            ):
                handle.write(f"{key}={result[key]}\n")
            for key in ("has_claim", "build", "preflight", "publish", "autopublish"):
                handle.write(f"{key}={str(result[key]).lower()}\n")

    gate_file = os.environ.get("GATE_FILE")
    if gate_file:
        Path(gate_file).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
