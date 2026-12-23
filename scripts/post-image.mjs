#!/usr/bin/env node
import fs from "fs";
import path from "path";
import crypto from "crypto";
import { parseArgs, printPublishSuccess, publish, resolveApiKey, uploadImage } from "./lib.mjs";

const args = process.argv.slice(2);
if (args.includes("--help")) { console.log('Usage: node post-image.mjs --text "content" --images "a.png,b.png" [--dry-run]\n   or: node post-image.mjs --text "body" --title "title" --cover cover.png\nDry run checks key presence and local files but makes no API request and does not validate the key with Binance.'); process.exit(0); }

const resultFile = process.env.RESULT_FILE;
let publishAttempted = false;
let publishedResult = null;
let postSha256 = null;

function writeResult(value) {
  if (!resultFile) return;
  fs.mkdirSync(path.dirname(resultFile), { recursive: true });
  fs.writeFileSync(resultFile, JSON.stringify({ ...value, post_sha256: postSha256, publish_attempted: publishAttempted }, null, 2) + "\n");
}

try {
  const { text } = parseArgs(args, ["text"]);
  const { title, images, cover } = parseArgs(args, [], ["title", "images", "cover"]);
  if (title && images) throw new Error("Article posts use --cover, not --images");
  if (title && !cover) throw new Error("Article posts require --cover");
  if (cover && !title) throw new Error("--cover requires --title");
  const paths = images ? images.split(",").map((x) => x.trim()).filter(Boolean) : [];
  if (!title && paths.length === 0) throw new Error("Short image posts require --images");
  if (paths.length > 4) throw new Error("Maximum 4 images allowed");
  for (const file of title ? [cover] : paths) {
    if (!fs.existsSync(file) || !fs.statSync(file).isFile() || fs.statSync(file).size === 0) throw new Error(`Missing or empty image: ${file}`);
  }

  postSha256 = crypto.createHash("sha256").update(text, "utf8").digest("hex");
  const key = resolveApiKey(args); // Preflight also verifies that the secret is present.
  if (args.includes("--dry-run")) {
    console.log(JSON.stringify({ dry_run: true, api_request_made: false, key_configured: true, post_sha256: postSha256, images: title ? [cover] : paths }, null, 2));
    process.exit(0);
  }

  const body = { contentType: title ? 2 : 1, bodyTextOnly: text };
  if (title) {
    body.title = title;
    body.cover = await uploadImage(key, cover);
  } else {
    body.imageList = [];
    for (const p of paths) body.imageList.push(await uploadImage(key, p));
  }

  publishAttempted = true;
  publishedResult = await publish(key, body);
  printPublishSuccess(publishedResult);
  writeResult({ status: "posted", id: publishedResult.id, shareLink: publishedResult.shareLink ?? null, error: null, ambiguous: false });
} catch (err) {
  const confirmedId = publishedResult?.id ?? null;
  const ambiguous = err.ambiguous === true || (publishAttempted && !confirmedId && err.ambiguous !== false);
  const status = confirmedId ? "posted" : publishAttempted ? (ambiguous ? "unconfirmed" : "failed") : "failed_before_publish";
  const value = {
    status,
    id: confirmedId,
    shareLink: publishedResult?.shareLink ?? null,
    error: err.message,
    ambiguous,
  };
  try { writeResult(value); } catch (writeErr) { console.error(`Could not write result file: ${writeErr.message}`); }
  console.error(`\nFailed: ${err.message}`);
  if (status === "unconfirmed") console.error("Publish outcome is unconfirmed. Check Square manually; do not retry automatically.");
  process.exit(1);
}
