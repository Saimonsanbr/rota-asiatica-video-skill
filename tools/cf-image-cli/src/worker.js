const MODELS = {
  "flux-1-schnell": "@cf/black-forest-labs/flux-1-schnell",
  "lucid-origin": "@cf/leonardo/lucid-origin",
};

function decodeBase64ToBytes(base64) {
  const binary = atob(base64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (request.method === "OPTIONS") {
      return new Response(null, {
        headers: {
          "Access-Control-Allow-Origin": "*",
          "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
          "Access-Control-Allow-Headers": "Content-Type, Authorization",
        },
      });
    }

    if (env.API_KEY) {
      const auth = request.headers.get("Authorization");
      if (auth !== `Bearer ${env.API_KEY}`) {
        return Response.json({ error: "Unauthorized" }, { status: 401 });
      }
    }

    let prompt = "";
    let steps;
    let seed;
    let width;
    let height;
    let requestedModel;

    if (request.method === "POST") {
      try {
        const body = await request.json();
        prompt = typeof body.prompt === "string" ? body.prompt.trim() : "";
        if (body.steps !== undefined) steps = Number(body.steps);
        if (body.seed !== undefined) seed = Number(body.seed);
        if (body.width !== undefined) width = Number(body.width);
        if (body.height !== undefined) height = Number(body.height);
        if (typeof body.model === "string") requestedModel = body.model.trim();
      } catch {
        return Response.json({ error: "Invalid JSON body" }, { status: 400 });
      }
    } else if (request.method === "GET") {
      prompt = (url.searchParams.get("prompt") || "").trim();
      if (url.searchParams.has("steps")) steps = Number(url.searchParams.get("steps"));
      if (url.searchParams.has("seed")) seed = Number(url.searchParams.get("seed"));
      if (url.searchParams.has("width")) width = Number(url.searchParams.get("width"));
      if (url.searchParams.has("height")) height = Number(url.searchParams.get("height"));
      if (url.searchParams.has("model")) requestedModel = url.searchParams.get("model").trim();
    } else {
      return Response.json({ error: "Method not allowed" }, { status: 405 });
    }

    if (!prompt) {
      return Response.json({
        status: "ok",
        models: Object.keys(MODELS),
        usage: "POST / with { prompt, model?, width?, height?, steps?, seed? }",
      });
    }

    const hasCustomDimensions = Number.isFinite(width) && Number.isFinite(height);
    const modelKey =
      requestedModel && MODELS[requestedModel]
        ? requestedModel
        : hasCustomDimensions && (width !== 1024 || height !== 1024)
          ? "lucid-origin"
          : "flux-1-schnell";
    const modelId = MODELS[modelKey];

    const input = { prompt: prompt.slice(0, 2048) };

    if (modelKey === "flux-1-schnell") {
      input.steps = Number.isFinite(steps) ? Math.min(8, Math.max(1, Math.round(steps))) : 4;
    } else {
      input.steps = Number.isFinite(steps) ? Math.min(40, Math.max(1, Math.round(steps))) : 15;
      if (Number.isFinite(width)) input.width = Math.min(2500, Math.max(256, Math.round(width)));
      if (Number.isFinite(height)) input.height = Math.min(2500, Math.max(256, Math.round(height)));
      if (Number.isFinite(seed)) input.seed = Math.round(seed);
    }

    try {
      const result = await env.AI.run(modelId, input);

      if (result instanceof ReadableStream) {
        return new Response(result, {
          headers: {
            "Content-Type": "image/png",
            "Cache-Control": "no-store",
            "Access-Control-Allow-Origin": "*",
            "X-Model-Used": modelId,
          },
        });
      }

      if (result && typeof result.image === "string") {
        const bytes = decodeBase64ToBytes(result.image);
        return new Response(bytes, {
          headers: {
            "Content-Type": "image/jpeg",
            "Cache-Control": "no-store",
            "Access-Control-Allow-Origin": "*",
            "X-Model-Used": modelId,
          },
        });
      }

      return Response.json({ error: "Workers AI did not return an image" }, { status: 502 });
    } catch (err) {
      return Response.json(
        { error: err instanceof Error ? err.message : "Failed to generate image" },
        { status: 500 }
      );
    }
  },
};
