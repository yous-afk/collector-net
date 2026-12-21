import fs from "fs";
import os from "os";
import path from "path";

const BASE_URL_V1 = "https://www.binance.com/bapi/composite/v1/public/pgc/openApi";
const BASE_URL_V2 = "https://www.binance.com/bapi/composite/v2/public/pgc/openApi";
const POLL_INTERVAL_MS = 3000;
const MAX_POLL_RETRIES = 10;
const CONFIG_FILE = path.join(os.homedir(), ".config", "binance-square", "openapi-key");

const CONTENT_TYPE_MAP = { jpg: "image/jpeg", jpeg: "image/jpeg", png: "image/png", gif: "image/gif", webp: "image/webp", mp4: "video/mp4", mov: "video/quicktime", avi: "video/x-msvideo", webm: "video/webm" };

export class SquareApiError extends Error {
  constructor(message, { ambiguous = false, status = null, code = null } = {}) {
    super(message);
    this.name = "SquareApiError";
    this.ambiguous = ambiguous;
    this.status = status;
    this.code = code;
  }
}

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

function ambiguousStatus(status) {
  return status === 408 || status === 425 || status === 429 || status >= 500;
}

export async function api(endpoint, apiKey, body, baseUrl = BASE_URL_V2) {
  const publishing = endpoint === "/content/add";
  let res;
  let raw;
  try {
    res = await fetch(`${baseUrl}${endpoint}`, { method: "POST", headers: { "X-Square-OpenAPI-Key": apiKey, "Content-Type": "application/json", clienttype: "binanceSkill" }, body: JSON.stringify(body) });
    raw = await res.text();
  } catch (err) {
    if (publishing) throw new SquareApiError(`AMBIGUOUS_PUBLISH: network error; check Square before any retry: ${err.message}`, { ambiguous: true });
    throw err;
  }

  // A timeout/5xx can happen after Binance accepted the request. Never turn it
  // into success and never automatically retry it.
  if (publishing && ambiguousStatus(res.status)) {
    throw new SquareApiError(`AMBIGUOUS_PUBLISH: HTTP ${res.status}; check Square before any retry`, { ambiguous: true, status: res.status });
  }

  let json;
  try { json = JSON.parse(raw); } catch {
    if (publishing) throw new SquareApiError(`AMBIGUOUS_PUBLISH: non-JSON HTTP ${res.status} response; check Square before any retry`, { ambiguous: true, status: res.status });
    throw new SquareApiError(`API returned non-JSON response: ${res.status} ${res.statusText}`, { status: res.status });
  }
  if (!res.ok || json.code !== "000000") {
    const ambiguous = publishing && ambiguousStatus(res.status);
    throw new SquareApiError(`${ambiguous ? "AMBIGUOUS_PUBLISH: " : ""}API error [${json.code ?? "unknown"}]: ${json.message ?? res.statusText}`, { ambiguous, status: res.status, code: json.code });
  }

  const data = json.data;
  if (publishing && !data?.id) {
    throw new SquareApiError("AMBIGUOUS_PUBLISH: API returned no post ID; check Square before any retry", { ambiguous: true, status: res.status });
  }
  return data;
}

export async function uploadToS3(presignedUrl, filePath, contentType) {
  const res = await fetch(presignedUrl, { method: "PUT", headers: { "Content-Type": contentType }, body: fs.readFileSync(filePath) });
  if (!res.ok) throw new SquareApiError(`S3 upload failed: ${res.status} ${res.statusText}`, { status: res.status });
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
export function publish(apiKey, body) { return api("/content/add", apiKey, body, BASE_URL_V1); }
export function printPublishSuccess(result) {
  if (!result?.id) throw new SquareApiError("AMBIGUOUS_PUBLISH: missing post ID; check Square before any retry", { ambiguous: true });
  console.log("\nSuccess!\nID: " + result.id + "\nLink: " + (result.shareLink ?? "unavailable"));
}
export function parseArgs(args, required, optional = []) {
  const result = {};
  for (const flag of [...required, ...optional]) { const i = args.indexOf(`--${flag}`); if (i !== -1 && i + 1 < args.length) result[flag] = args[i + 1]; }
  for (const flag of required) if (!result[flag]) throw new Error(`--${flag} is required`);
  return result;
}
