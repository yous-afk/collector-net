import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { api } from "../scripts/lib.mjs";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const MOCK = path.join(ROOT, "tests", "mock-square.mjs");
const SCRIPT = path.join(ROOT, "scripts", "post-image.mjs");

function mockResponse(t, response) {
  const original = globalThis.fetch;
  globalThis.fetch = async () => response;
  t.after(() => { globalThis.fetch = original; });
}

function runScript(mode, extraArgs = []) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "square-test-"));
  const image1 = path.join(dir, "one.png");
  const image2 = path.join(dir, "two.png");
  const result = path.join(dir, "result.json");
  fs.writeFileSync(image1, "one");
  fs.writeFileSync(image2, "two");
  const run = spawnSync(process.execPath, [
    "--import", MOCK,
    SCRIPT,
    "--text", "offline test post",
    "--images", `${image1},${image2}`,
    ...extraArgs,
  ], {
    cwd: ROOT,
    encoding: "utf8",
    env: {
      ...process.env,
      BINANCE_SQUARE_OPENAPI_KEY: "offline-test-key",
      MOCK_PUBLISH_MODE: mode,
      RESULT_FILE: result,
    },
  });
  return { run, result, dir };
}

test("content/add HTTP 504 is ambiguous, never success", async (t) => {
  mockResponse(t, new Response("timeout", { status: 504 }));
  await assert.rejects(
    api("/content/add", "test", {}, "https://unit.invalid"),
    (err) => err.ambiguous === true && err.status === 504,
  );
});

test("content/add network failure is ambiguous", async (t) => {
  const original = globalThis.fetch;
  globalThis.fetch = async () => { throw new TypeError("offline mock network failure"); };
  t.after(() => { globalThis.fetch = original; });
  await assert.rejects(
    api("/content/add", "test", {}, "https://unit.invalid"),
    (err) => err.ambiguous === true,
  );
});

test("content/add success without an ID is ambiguous", async (t) => {
  mockResponse(t, new Response(JSON.stringify({ code: "000000", data: {} }), { status: 200 }));
  await assert.rejects(
    api("/content/add", "test", {}, "https://unit.invalid"),
    (err) => err.ambiguous === true,
  );
});

test("content/add valid response returns its ID", async (t) => {
  mockResponse(t, new Response(JSON.stringify({ code: "000000", data: { id: "abc" } }), { status: 200 }));
  const result = await api("/content/add", "test", {}, "https://unit.invalid");
  assert.equal(result.id, "abc");
});

test("definitive HTTP 400 is not labeled ambiguous", async (t) => {
  mockResponse(t, new Response(JSON.stringify({ code: "400000", message: "bad request" }), { status: 400 }));
  await assert.rejects(
    api("/content/add", "test", {}, "https://unit.invalid"),
    (err) => err.ambiguous === false && err.status === 400,
  );
});

test("image dry-run checks key presence and files locally with zero fetch calls", () => {
  const { run, result } = runScript("success", ["--dry-run"]);
  assert.equal(run.status, 0, run.stderr);
  assert.match(run.stdout, /"api_request_made": false/);
  assert.match(run.stderr, /MOCK_FETCH_CALLS=0/);
  assert.equal(fs.existsSync(result), false);
});

test("mocked successful image post records its post ID", () => {
  const { run, result } = runScript("success");
  assert.equal(run.status, 0, run.stderr);
  assert.match(run.stdout, /ID: post-123/);
  const saved = JSON.parse(fs.readFileSync(result, "utf8"));
  assert.equal(saved.status, "posted");
  assert.equal(saved.id, "post-123");
  assert.equal(saved.publish_attempted, true);
  assert.match(saved.post_sha256, /^[0-9a-f]{64}$/);
});

test("mocked 504 records unconfirmed and exits unsuccessfully", () => {
  const { run, result } = runScript("504");
  assert.equal(run.status, 1);
  assert.match(run.stderr, /do not retry automatically/);
  const saved = JSON.parse(fs.readFileSync(result, "utf8"));
  assert.equal(saved.status, "unconfirmed");
  assert.equal(saved.ambiguous, true);
  assert.equal(saved.publish_attempted, true);
  assert.equal(saved.id, null);
});

test("mocked success without ID records unconfirmed", () => {
  const { run, result } = runScript("no_id");
  assert.equal(run.status, 1);
  const saved = JSON.parse(fs.readFileSync(result, "utf8"));
  assert.equal(saved.status, "unconfirmed");
  assert.equal(saved.ambiguous, true);
});

test("mocked definitive rejection records failed", () => {
  const { run, result } = runScript("bad_request");
  assert.equal(run.status, 1);
  const saved = JSON.parse(fs.readFileSync(result, "utf8"));
  assert.equal(saved.status, "failed");
  assert.equal(saved.ambiguous, false);
});
