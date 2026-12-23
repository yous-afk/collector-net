#!/usr/bin/env node
import fs from "fs"; import os from "os"; import path from "path"; import { spawnSync } from "child_process";
import { api, getContentType, parseArgs, printPublishSuccess, publish, resolveApiKey, uploadImage, uploadToS3, pollImageStatus } from "./lib.mjs";
const args = process.argv.slice(2);
if (args.includes("--help")) { console.log('Usage: node post-video.mjs --video video.mp4 --duration 7.5 [--text "description"]'); process.exit(0); }
function coverFor(video) { const dir = fs.mkdtempSync(path.join(os.tmpdir(), "square-cover-")); const cover = path.join(dir, `${path.parse(video).name}-cover.png`); const r = spawnSync(process.env.FFMPEG_BINARY || "ffmpeg", ["-y", "-loglevel", "error", "-i", video, "-frames:v", "1", "-q:v", "2", cover], { encoding: "utf8" }); if (r.status !== 0) throw new Error(r.stderr || "ffmpeg failed"); return { dir, cover }; }
try {
  const { video, duration } = parseArgs(args, ["video", "duration"]); const { text } = parseArgs(args, [], ["text"]); const seconds = Number(duration); if (!(seconds > 0)) throw new Error("--duration must be positive");
  const key = resolveApiKey(args); const fileName = path.basename(video); const { presignedUrl, fileTicket } = await api("/video/preSign", key, { fileName, size: fs.statSync(video).size });
  await uploadToS3(presignedUrl, video, getContentType(video)); await pollImageStatus(key, fileTicket);
  const temp = coverFor(video); try { const cover = await uploadImage(key, temp.cover); const body = { contentType: 3, fileTicket, cover, videoTimeSeconds: seconds, isPublish: true }; if (text) body.bodyTextOnly = text; printPublishSuccess(await publish(key, body)); } finally { fs.rmSync(temp.dir, { recursive: true, force: true }); }
} catch (err) { console.error(`\nFailed: ${err.message}`); process.exit(1); }
