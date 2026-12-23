# collector-net operations

## What the workflows do

- **Collect (the net)** runs hourly and stores public Binance market data in `net.db`.
- **Digest + post pack (the fisher)** collects fresh data, rejects data older than 30 minutes,
  builds the digest, slot-aware post text, two images, and a video, then saves the pack in
  `latest/`.
- Square publishing is **disabled by default**. It requires the Actions variable
  `SQUARE_AUTOPUBLISH=true` and a durable Cairo date/slot claim.
- The Digest install step uses pinned `imageio-ffmpeg==0.8.2` and passes its bundled encoder
  through `FFMPEG_BINARY`; no `apt-get` installation is required. A nonzero encoder exit marks
  the video as failed instead of being reported as successful. Chart bounds include plotted
  series and support/resistance levels, and the vertical-video outro wraps onto two lines.

The Digest schedule provides retries during these Africa/Cairo windows:

- Morning: **10:00–13:59**
- Evening: **20:00–23:59**

A post can therefore occur at any attempted run inside the selected window, not necessarily
exactly at 10:00 or 20:00. The gate uses `Africa/Cairo`, so the UTC schedule covers both
Egyptian UTC+2 and UTC+3 periods. Runs delayed until outside a window are skipped.

GitHub's cron delivery is **best-effort**, not a guarantee: delayed or dropped deliveries can
miss an entire window. Inspect both Actions runs and `posted/` claims. Manual catch-up is limited
to the current, unclaimed Cairo window (`slot=auto`, `publish=true`); do not backdate a slot,
delete a claim, or run a second scheduler alongside the native cron.

## GitHub configuration

1. Store the Square key as the Actions secret `BINANCE_SQUARE_OPENAPI_KEY`.
2. Leave the Actions variable `SQUARE_AUTOPUBLISH` unset or set it to `false` during setup
   and verification. Do not store the key in this variable or in source files.
3. Deploy the workflow to the default branch (`main`). Publishing is refused on other branches.

## Verify without publishing

In **Actions → Digest + post pack (the fisher) → Run workflow**:

1. Select `main`.
2. Select `morning` or `evening` explicitly for `slot`.
3. Set `verify_square=true` and `publish=false`.
4. Run and wait for that exact run to finish.
5. Download the `verification-<run-id>-<slot>` and `post-pack-<run-id>-<slot>` artifacts.

Review `automation-result.json` and `latest/run-manifest.json`. A successful verification has:

- `status=pack_built`
- `preflight_requested=true`
- `publish_requested=false`
- `post_id=null`
- `pack_fresh_data=true`
- `pack_video_status=success`

The Square preflight uses `--dry-run`: it checks that a key is configured and validates local
files, but makes **no API request** and does **not** validate the key with Binance. A successful
dry run therefore does not prove that the key is accepted. Verification must not create a file
under `posted/` other than `README.md`.
Inspect the generated text and media before enabling publishing. A video failure is recorded
in the manifest and does not block an image post; require `video_status=success` during your
initial verification if the video is required.

## Enable automatic posting

After approving the verification artifacts, set the Actions variable:

```text
SQUARE_AUTOPUBLISH=true
```

The native schedule can then build, preflight, claim, and publish once per Cairo date/slot.
Use **either** this native schedule **or** an external dispatcher—not both. The claim is a
second line of defense, not a reason to run duplicate schedulers.

For a manual live run after enablement, select `main`, use `slot=auto`, and set
`publish=true` during the current Cairo window. The gate still checks the variable, branch,
current slot, and existing claim.

## Claims and results

Before any publish request, the workflow commits:

```text
posted/YYYY-MM-DD-morning.json
posted/YYYY-MM-DD-evening.json
```

The claim is checked again after a Git rebase and immediately before it is committed. An
existing claim prevents another automatic publish attempt for that slot. After publishing,
the workflow records the result in the same file and uploads a verification artifact.

`automation-result.json` is the machine-readable report. Important statuses are:

- `pack_built`: a no-publish pack/preflight completed; no Square post was attempted.
- `posted`: a nonempty Square `post_id` is present.
- `failed` / `failed_before_publish`: the recorded publish attempt failed.
- `unconfirmed`: the slot was claimed but no confirmed post ID was recorded.
- `workflow_failed`: one or more Actions steps failed; inspect `failed_steps` and the run.

Before saving, claiming, or publishing, `verify-manifest` requires a manifest whose `run_id`
matches the exact Actions run, whose status is `pack_built`, and whose fresh-data flag is true.
The report repeats that check and fails closed on missing, stale, or wrong-run evidence. Claim
results are attributed to the current run only when `claim.run_id == RUN_ID`; older claims are
reported separately as `existing_claim`. A failed result-recording step requires manual
reconciliation even when Square returned a post ID.

**Do not treat a green Actions conclusion alone as proof of a Square post.** Require
`status=posted` and a nonempty `post_id`, and match the exact run ID/artifact.

## Failure recovery

- Build or preflight failures before a claim can be retried by a later native scheduled attempt.
- Once a claim exists, automatic external retries are always forbidden.
- Network errors, timeouts, HTTP 408/425/429/5xx, non-JSON publish responses, and missing post
  IDs are treated as ambiguous. Check the Square account and referenced Actions run manually.
- Do not delete or edit a claim to force another post. First reconcile whether Square actually
  created the post, then record the confirmed ID or the definitive failure.

This fail-closed behavior is intentional: a timeout can happen after Binance accepted a post,
and exactly-once external publishing cannot be guaranteed by Actions alone.

## Offline tests

```bash
python -m unittest discover -s tests -p 'test_*.py' -v
node --test tests/square.test.mjs
```

The Node tests intercept every fetch. They cover successful mock posts, dry-run zero-network
behavior, HTTP 504, network failure, missing IDs, and definitive rejection. No test places a
trade or contacts the real Square API.

If available, also run:

```bash
actionlint .github/workflows/digest.yml .github/workflows/collect.yml
```

The collector uses public market-data endpoints only. No trading or order-placement code is
part of this workflow.
