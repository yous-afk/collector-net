import fs from "fs";
import os from "os";
import path from "path";

const BASE_URL_V1 = "https://www.binance.com/bapi/composite/v1/public/pgc/openApi";
const BASE_URL_V2 = "https://www.binance.com/bapi/composite/v2/public/pgc/openApi";
const POLL_INTERVAL_MS = 3000;
const MAX_POLL_RETRIES = 10;
const CONFIG_FILE = path.join(os.homedir(), ".config", "binance-square", "openapi-key");

const CONTENT_TYPE_MAP = { jpg: "image/jpeg", jpeg: "image/jpeg", png: "image/png", gif: "image/gif", webp: "image/webp", mp4: "video/mp4", mov: "video/quicktime", avi: "video/x-msvideo", webm: "video/webm" };

export function getContentType(filePath) { return CONTENT_TYPE_MAP[path.extname(filePath).slice(1).toLowerCase()] || "application/octet-stream"; }
export function sleep(ms) { return new Promise((resolve) => setTimeout(resolve, ms)); }
export function resolveApiKey(args = []) {
  if (args.includes("--key")) throw new Error("Do not pass API keys with --key. Set BINANCE_SQUARE_OPENAPI_KEY or use the local key file.");
  const envKey = process.env.BINANCE_SQUARE_OPENAPI_KEY || process.env.BINANCESQUAREOPENAPIKEY;
  if (envKey?.trim()) return envKey.trim();
  if (fs.existsSync(CONFIG_FILE)) {
    const saved = fs.readFileSync(CONFIG_FILE, "utf8").trim();
    if (saved) return saved;
  }
  throw new Error(`Missing Square OpenAPI key. Set BINANCE_SQUARE_OPENAPI_KEY.`);
}
export async function api(endpoint, apiKey, body, baseUrl = BASE_URL_V2) {
  const res = await fetch(`${baseUrl}${endpoint}`, { method: "POST", headers: { "X-Square-OpenAPI-Key": apiKey, "Content-Type": "application/json", clienttype: "binanceSkill" }, body: JSON.stringify(body) });
  const raw = await res.text();
  if (endpoint === "/content/add" && res.status === 504) return { id: null, shareLink: null, publishStatus: "success_without_post_id" };
  let json;
  try { json = JSON.parse(raw); } catch { throw new Error(`API returned non-JSON response: ${res.status} ${res.statusText}`); }
  if (json.code !== "000000") throw new Error(`API error [${json.code}]: ${json.message}`);
  return json.data;
}
export async function uploadToS3(presignedUrl, filePath, contentType) {
  const res = await fetch(presignedUrl, { method: "PUT", headers: { "Content-Type": contentType }, body: fs.readFileSync(filePath) });
  if (!res.ok) throw new Error(`S3 upload failed: ${res.status} ${res.statusText}`);
}
export async function pollImageStatus(apiKey, fileTicket) {
  for (let i = 0; i < MAX_POLL_RETRIES; i++) {
    const data = await api("/image/imageStatus", apiKey, { fileTicket });
    if (data.status === 1) return data;
    if (data.status === 2) throw new Error(`Processing failed: ${data.failedReason}`);
    console.log(`  Processing... (${i + 1}/${MAX_POLL_RETRIES})`);
    await sleep(POLL_INTERVAL_MS);
  }
  throw new Error(`Poll timed out after ${MAX_POLL_RETRIES} retries`);
}
export async function uploadImage(apiKey, imgPath) {
  const { presignedUrl, fileTicket } = await api("/image/presignedUrl", apiKey, { imageName: path.basename(imgPath) });
  await uploadToS3(presignedUrl, imgPath, getContentType(imgPath));
  const status = await pollImageStatus(apiKey, fileTicket);
  return status.imageUrl;
}
export async function publish(apiKey, body) { return api("/content/add", apiKey, body, BASE_URL_V1); }
export function printPublishSuccess(result) { console.log("\nSuccess!\nID: " + (result.id ?? "unavailable") + "\nLink: " + (result.shareLink ?? "unavailable")); }
export function parseArgs(args, required, optional = []) {
  const result = {};
  for (const flag of [...required, ...optional]) { const i = args.indexOf(`--${flag}`); if (i !== -1 && i + 1 < args.length) result[flag] = args[i + 1]; }
  for (const flag of required) if (!result[flag]) throw new Error(`--${flag} is required`);
  return result;
}
