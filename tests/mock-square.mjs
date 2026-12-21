// Imported with node --import in offline tests. Every request is intercepted.
let calls = 0;
globalThis.fetch = async (url, options = {}) => {
  calls += 1;
  const target = String(url);
  if (target.includes("/image/presignedUrl")) {
    return new Response(JSON.stringify({ code: "000000", data: { presignedUrl: "https://s3.invalid/upload", fileTicket: "ticket" } }), { status: 200 });
  }
  if (target === "https://s3.invalid/upload") {
    return new Response(null, { status: 200 });
  }
  if (target.includes("/image/imageStatus")) {
    return new Response(JSON.stringify({ code: "000000", data: { status: 1, imageUrl: "https://img.invalid/image.png" } }), { status: 200 });
  }
  if (target.includes("/content/add")) {
    const mode = process.env.MOCK_PUBLISH_MODE || "504";
    if (mode === "success") {
      return new Response(JSON.stringify({ code: "000000", data: { id: "post-123", shareLink: "https://square.invalid/post-123" } }), { status: 200 });
    }
    if (mode === "no_id") {
      return new Response(JSON.stringify({ code: "000000", data: { shareLink: null } }), { status: 200 });
    }
    if (mode === "bad_request") {
      return new Response(JSON.stringify({ code: "400000", message: "rejected by mock" }), { status: 400 });
    }
    return new Response("mock timeout", { status: 504 });
  }
  throw new Error(`Unexpected mock URL: ${target}`);
};
process.on("exit", () => console.error(`MOCK_FETCH_CALLS=${calls}`));
