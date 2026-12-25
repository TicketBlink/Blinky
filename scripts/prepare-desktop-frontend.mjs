import { createHash } from "node:crypto";
import { readdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const repositoryRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const outputDirectory = path.join(repositoryRoot, "apps", "web", "out");

async function htmlFiles(directory) {
  const entries = await readdir(directory, { withFileTypes: true });
  const files = [];
  for (const entry of entries) {
    const fullPath = path.join(directory, entry.name);
    if (entry.isDirectory()) files.push(...await htmlFiles(fullPath));
    else if (entry.isFile() && entry.name.endsWith(".html")) files.push(fullPath);
  }
  return files;
}

function escapeAttribute(value) {
  return value.replaceAll("&", "&amp;").replaceAll('"', "&quot;");
}

const files = await htmlFiles(outputDirectory);
if (files.length === 0) {
  throw new Error("No exported HTML files were found. Build the Next.js static export first.");
}

for (const file of files) {
  let html = await readFile(file, "utf8");
  const inlineScriptHashes = new Set();

  for (const match of html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)) {
    if (/\bsrc\s*=/.test(match[1])) continue;
    const digest = createHash("sha256").update(match[2], "utf8").digest("base64");
    inlineScriptHashes.add("'sha256-" + digest + "'");
  }

  const scriptSources = ["'self'", ...inlineScriptHashes].join(" ");
  const policy = [
    "default-src 'self'",
    "base-uri 'self'",
    "object-src 'none'",
    "script-src " + scriptSources,
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' asset: data: blob:",
    "font-src 'self' data:",
    "connect-src 'self' ipc: http://ipc.localhost http://127.0.0.1:*",
  ].join("; ");
  const meta = '<meta http-equiv="Content-Security-Policy" content="' + escapeAttribute(policy) + '">';

  if (/<meta\s+http-equiv=["']Content-Security-Policy["']/i.test(html)) {
    html = html.replace(/<meta\s+http-equiv=["']Content-Security-Policy["'][^>]*>/i, meta);
  } else {
    html = html.replace(/<head\b[^>]*>/i, (head) => head + meta);
  }
  await writeFile(file, html, "utf8");
}

process.stdout.write("Applied hash-based script CSP to " + files.length + " exported HTML files.\n");
