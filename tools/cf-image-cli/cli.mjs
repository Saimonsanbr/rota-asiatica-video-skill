#!/usr/bin/env node
import { execFile } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { mkdir, stat, unlink, writeFile } from "node:fs/promises";
import { createInterface } from "node:readline/promises";
import { stdin as input, stdout as output } from "node:process";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";

const execFileAsync = promisify(execFile);

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const OUTPUT_DIR = path.join(__dirname, "output");

function loadDotEnv(envPath) {
  if (!existsSync(envPath)) return;
  const content = readFileSync(envPath, "utf8");
  for (const rawLine of content.split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith("#")) continue;
    const eqIdx = line.indexOf("=");
    if (eqIdx === -1) continue;
    const key = line.slice(0, eqIdx).trim();
    let val = line.slice(eqIdx + 1).trim();
    if ((val.startsWith('"') && val.endsWith('"')) || (val.startsWith("'") && val.endsWith("'"))) {
      val = val.slice(1, -1);
    }
    if (key && !(key in process.env)) {
      process.env[key] = val;
    }
  }
}

loadDotEnv(path.join(__dirname, ".env"));

const ASPECT_PRESETS = {
  "1:1": { label: "Quadrada 1:1 (1024x1024)", width: 1024, height: 1024 },
  square: { label: "Quadrada 1:1 (1024x1024)", width: 1024, height: 1024 },
  "9:16": { label: "Vertical 9:16 (768x1344)", width: 768, height: 1344 },
  vertical: { label: "Vertical 9:16 (768x1344)", width: 768, height: 1344 },
  "16:9": { label: "Horizontal 16:9 (1344x768)", width: 1344, height: 768 },
  horizontal: { label: "Horizontal 16:9 (1344x768)", width: 1344, height: 768 },
  "4:5": { label: "Vertical 4:5 (896x1120)", width: 896, height: 1120 },
  "3:2": { label: "Horizontal 3:2 (1248x832)", width: 1248, height: 832 },
  "2:3": { label: "Vertical 2:3 (832x1248)", width: 832, height: 1248 },
};

function slugify(text) {
  return (
    text
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 40) || "image"
  );
}

function timestamp() {
  const now = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  return `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}-${pad(now.getHours())}${pad(now.getMinutes())}${pad(now.getSeconds())}`;
}

function normalizeFormat(fmt) {
  const f = (fmt || "jpg").toLowerCase().replace(/^\./, "");
  if (f === "jpeg") return "jpg";
  if (f === "jpg" || f === "png") return f;
  throw new Error(`Formato inválido "${fmt}". Use jpg ou png.`);
}

async function convertIfNeeded(rawBytes, contentType, targetFormat, finalPath) {
  const sourceIsPng = contentType.includes("png");
  const wantPng = targetFormat === "png";

  if (sourceIsPng === wantPng) {
    await writeFile(finalPath, rawBytes);
    return;
  }

  const tempPath = `${finalPath}.tmp.${sourceIsPng ? "png" : "jpg"}`;
  await writeFile(tempPath, rawBytes);
  try {
    if (process.platform === "darwin") {
      const sipsFormat = wantPng ? "png" : "jpeg";
      await execFileAsync("sips", ["-s", "format", sipsFormat, tempPath, "--out", finalPath]);
    } else {
      await execFileAsync("ffmpeg", ["-y", "-loglevel", "error", "-i", tempPath, finalPath]);
    }
  } finally {
    await unlink(tempPath).catch(() => {});
  }
}

async function generateImage({ workerUrl, apiKey, prompt, model, width, height, steps, seed, format, outPath }) {
  const headers = { "Content-Type": "application/json" };
  if (apiKey) headers.Authorization = `Bearer ${apiKey}`;

  const payload = { prompt };
  if (model) payload.model = model;
  if (Number.isFinite(width)) payload.width = width;
  if (Number.isFinite(height)) payload.height = height;
  if (Number.isFinite(steps)) payload.steps = steps;
  if (Number.isFinite(seed)) payload.seed = seed;

  const started = Date.now();
  const res = await fetch(workerUrl, {
    method: "POST",
    headers,
    body: JSON.stringify(payload),
  });

  if (!res.ok) {
    const text = await res.text();
    throw new Error(`HTTP ${res.status}: ${text}`);
  }

  const contentType = res.headers.get("content-type") || "image/jpeg";
  const modelUsed = res.headers.get("x-model-used") || model || "unknown";
  const rawBytes = Buffer.from(await res.arrayBuffer());

  const targetFormat = normalizeFormat(format);
  await mkdir(OUTPUT_DIR, { recursive: true });

  const filePath = outPath
    ? path.resolve(outPath)
    : path.join(OUTPUT_DIR, `${timestamp()}-${slugify(prompt)}.${targetFormat}`);

  await mkdir(path.dirname(filePath), { recursive: true });
  await convertIfNeeded(rawBytes, contentType, targetFormat, filePath);

  const info = await stat(filePath);
  const elapsedSec = ((Date.now() - started) / 1000).toFixed(2);
  const sizeKb = (info.size / 1024).toFixed(1);
  return { filePath, sizeKb, elapsedSec, modelUsed };
}

function parseArgs(argv) {
  const promptParts = [];
  let steps;
  let seed;
  let width;
  let height;
  let model;
  let format = "jpg";
  let outPath;

  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    if (arg === "--steps" && argv[i + 1]) {
      steps = Number(argv[++i]);
    } else if (arg === "--seed" && argv[i + 1]) {
      seed = Number(argv[++i]);
    } else if ((arg === "--ratio" || arg === "--aspect") && argv[i + 1]) {
      const key = argv[++i].toLowerCase();
      const preset = ASPECT_PRESETS[key];
      if (!preset) {
        throw new Error(`Proporção inválida "${key}". Opções: ${Object.keys(ASPECT_PRESETS).join(", ")}`);
      }
      width = preset.width;
      height = preset.height;
    } else if (arg === "--width" && argv[i + 1]) {
      width = Number(argv[++i]);
    } else if (arg === "--height" && argv[i + 1]) {
      height = Number(argv[++i]);
    } else if (arg === "--model" && argv[i + 1]) {
      model = argv[++i];
    } else if (arg === "--format" && argv[i + 1]) {
      format = normalizeFormat(argv[++i]);
    } else if (arg === "--out" && argv[i + 1]) {
      outPath = argv[++i];
    } else if (arg === "--help" || arg === "-h") {
      return { help: true };
    } else {
      promptParts.push(arg);
    }
  }

  return {
    help: false,
    prompt: promptParts.join(" ").trim(),
    steps: Number.isFinite(steps) ? Math.round(steps) : undefined,
    seed: Number.isFinite(seed) ? Math.round(seed) : undefined,
    width: Number.isFinite(width) ? Math.round(width) : undefined,
    height: Number.isFinite(height) ? Math.round(height) : undefined,
    model,
    format,
    outPath,
  };
}

function resolveInteractiveRatio(choice, current) {
  const c = choice.trim().toLowerCase();
  if (!c) return current;
  if (c === "1") return { label: "1:1 (1024x1024)", width: 1024, height: 1024, model: undefined };
  if (c === "2") return { label: "9:16 vertical (768x1344)", width: 768, height: 1344, model: "lucid-origin" };
  if (c === "3") return { label: "16:9 horizontal (1344x768)", width: 1344, height: 768, model: "lucid-origin" };
  if (ASPECT_PRESETS[c]) {
    const p = ASPECT_PRESETS[c];
    const isSquare = p.width === 1024 && p.height === 1024;
    return { label: p.label, width: p.width, height: p.height, model: isSquare ? undefined : "lucid-origin" };
  }
  const match = c.match(/^(\d{3,4})x(\d{3,4})$/);
  if (match) {
    const width = Number(match[1]);
    const height = Number(match[2]);
    return { label: `Custom (${width}x${height})`, width, height, model: "lucid-origin" };
  }
  return null;
}

async function runInteractive(workerUrl, apiKey) {
  let ratio = { label: "1:1 (1024x1024)", width: 1024, height: 1024, model: undefined };
  let format = "jpg";
  let steps;
  let seed;

  console.log("Cloudflare Workers AI - Image CLI");
  console.log(`Endpoint: ${workerUrl}`);
  console.log("Dica: aperte Enter nas opções para manter o padrão. Digite /exit para sair.\n");

  const rl = createInterface({ input, output });
  try {
    while (true) {
      const line = (await rl.question("prompt> ")).trim();
      if (!line) continue;
      if (line === "/exit" || line === "exit" || line === "quit") break;

      const ratioAns = await rl.question(
        `orientação [1=1:1 flux | 2=9:16 vertical | 3=16:9 horizontal | LxA] (${ratio.label}): `
      );
      const nextRatio = resolveInteractiveRatio(ratioAns, ratio);
      if (!nextRatio) {
        console.log("Orientação inválida. Mantendo a anterior.\n");
      } else {
        ratio = nextRatio;
      }

      const fmtAns = (await rl.question(`formato do arquivo [jpg/png] (${format}): `)).trim();
      if (fmtAns) {
        try {
          format = normalizeFormat(fmtAns);
        } catch (e) {
          console.log(`${e.message} Mantendo ${format}.`);
        }
      }

      const defaultSteps = ratio.model === "lucid-origin" ? 15 : 4;
      const stepsAns = (await rl.question(`steps (${steps ?? defaultSteps}): `)).trim();
      if (stepsAns) {
        const parsed = Number(stepsAns);
        if (Number.isFinite(parsed) && parsed >= 1) steps = Math.round(parsed);
      }

      const seedAns = (await rl.question(`seed [numero ou auto] (${seed ?? "auto"}): `)).trim().toLowerCase();
      if (seedAns === "auto") seed = undefined;
      else if (seedAns && Number.isFinite(Number(seedAns))) seed = Math.round(Number(seedAns));

      process.stdout.write(`Gerando ${ratio.label} em .${format}... `);
      try {
        const { filePath, sizeKb, elapsedSec, modelUsed } = await generateImage({
          workerUrl,
          apiKey,
          prompt: line,
          model: ratio.model,
          width: ratio.width,
          height: ratio.height,
          steps: steps ?? defaultSteps,
          seed,
          format,
        });
        console.log(`pronto em ${elapsedSec}s (${sizeKb} KB, modelo: ${modelUsed})`);
        console.log(`Salvo em: ${filePath}\n`);
      } catch (err) {
        console.log("erro!");
        console.error(`${err.message}\n`);
      }
    }
  } finally {
    rl.close();
  }
}

async function main() {
  const workerUrl = (process.env.CF_IMAGE_WORKER_URL || "").trim();
  const apiKey = (process.env.CF_IMAGE_API_KEY || "").trim() || undefined;
  const args = parseArgs(process.argv.slice(2));

  if (args.help) {
    console.log(`Uso:
  node cli.mjs                                        # modo interativo (escolhe antes de enviar)
  node cli.mjs "a cyberpunk cat"                      # 1:1 (flux-1-schnell), jpg
  node cli.mjs "forest waterfall" --ratio 9:16 --format png
  node cli.mjs "mountain landscape" --ratio 16:9 --steps 15
  node cli.mjs "poster" --width 768 --height 1344 --model lucid-origin --format png

Opções:
  --ratio, --aspect   1:1 (square), 9:16 (vertical), 16:9 (horizontal), 4:5, 3:2, 2:3
  --width, --height   Dimensões customizadas em pixels (usa lucid-origin)
  --model             flux-1-schnell (padrão 1:1) | lucid-origin (suporta LxA)
  --format            jpg (padrão) | png
  --steps             Passos de difusão (1-8 no flux-1-schnell; 1-40 no lucid-origin)
  --seed              Semente numérica (lucid-origin)
  --out               Caminho de saída customizado

Configuração necessária (variáveis de ambiente ou arquivo .env nesta pasta):
  CF_IMAGE_WORKER_URL  URL do seu Cloudflare Worker publicado (obrigatório)
  CF_IMAGE_API_KEY     Token Bearer caso a secret API_KEY esteja configurada no Worker (opcional)`);
    return;
  }

  if (!workerUrl) {
    throw new Error(
      "CF_IMAGE_WORKER_URL não configurada.\n" +
        "Configure seu próprio Worker na Cloudflare com 'npx wrangler login && npx wrangler deploy'\n" +
        "e defina CF_IMAGE_WORKER_URL no ambiente ou em tools/cf-image-cli/.env (veja .env.example)."
    );
  }

  if (args.prompt) {
    const { filePath, sizeKb, elapsedSec, modelUsed } = await generateImage({
      workerUrl,
      apiKey,
      prompt: args.prompt,
      model: args.model,
      width: args.width,
      height: args.height,
      steps: args.steps,
      seed: args.seed,
      format: args.format,
      outPath: args.outPath,
    });
    console.log(`Imagem gerada em ${elapsedSec}s (${sizeKb} KB, modelo: ${modelUsed}): ${filePath}`);
    return;
  }

  await runInteractive(workerUrl, apiKey);
}

main().catch((err) => {
  console.error(err.message);
  process.exit(1);
});
