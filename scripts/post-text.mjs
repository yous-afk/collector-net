#!/usr/bin/env node
import { parseArgs, printPublishSuccess, publish, resolveApiKey } from "./lib.mjs";
const args = process.argv.slice(2);
if (args.includes("--help")) { console.log('Usage: node post-text.mjs --text "content" [--title "title"]'); process.exit(0); }
try {
  const { text } = parseArgs(args, ["text"]); const { title } = parseArgs(args, [], ["title"]); const key = resolveApiKey(args);
  const body = { contentType: title ? 2 : 1, bodyTextOnly: text }; if (title) body.title = title;
  printPublishSuccess(await publish(key, body));
} catch (err) { console.error(`\nFailed: ${err.message}`); process.exit(1); }
