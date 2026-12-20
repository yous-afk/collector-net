#!/usr/bin/env node
import { parseArgs, printPublishSuccess, publish, resolveApiKey, uploadImage } from "./lib.mjs";
const args = process.argv.slice(2);
if (args.includes("--help")) { console.log('Usage: node post-image.mjs --text "content" --images "a.png,b.png"\n   or: node post-image.mjs --text "body" --title "title" --cover cover.png'); process.exit(0); }
try {
  const { text } = parseArgs(args, ["text"]); const { title, images, cover } = parseArgs(args, [], ["title", "images", "cover"]);
  if (title && images) throw new Error("Article posts use --cover, not --images");
  if (title && !cover) throw new Error("Article posts require --cover");
  if (cover && !title) throw new Error("--cover requires --title");
  const paths = images ? images.split(",").map((x) => x.trim()).filter(Boolean) : [];
  if (!title && paths.length === 0) throw new Error("Short image posts require --images");
  if (paths.length > 4) throw new Error("Maximum 4 images allowed");
  const key = resolveApiKey(args); const body = { contentType: title ? 2 : 1, bodyTextOnly: text };
  if (title) {
    body.title = title;
    body.cover = await uploadImage(key, cover);
  } else {
    body.imageList = [];
    for (const p of paths) body.imageList.push(await uploadImage(key, p));
  }
  printPublishSuccess(await publish(key, body));
} catch (err) { console.error(`\nFailed: ${err.message}`); process.exit(1); }
