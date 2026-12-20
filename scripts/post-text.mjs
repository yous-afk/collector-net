#!/usr/bin/env node
import { parseArgs, printPublishSuccess, publish, resolveApiKey } from "./lib.mjs";
const args = process.argv.slice(2);
if (args.includes("--help")) { console.log('Usage: node post-text.mjs --text "content" [--title "title"] [--dry-run]'); process.exit(0); }
try {
  const { text } = parseArgs(args, ["text"]); const { title } = parseArgs(args, [], ["title"]);
  const body = { contentType: title ? 2 : 1, bodyTextOnly: text }; if (title) body.title = title;
  if (args.includes("--dry-run")) {
    delete body.bodyTextOnly;
    console.log("Dry run: no API request made.");
    console.log(JSON.stringify({ ...body, bodyTextOnly: text }, null, 2));
    process.exit(0);
  }
  const key = resolveApiKey(args);
  printPublishSuccess(await publish(key, body));
} catch (err) { console.error(`\nFailed: ${err.message}`); process.exit(1); }
