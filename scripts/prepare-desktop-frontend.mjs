import { createHash } from "node:crypto";
import { readdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { parse, serialize } from "parse5";

const repositoryRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const outputDirectory = path.join(repositoryRoot, "apps", "web", "out");
const HTML_NAMESPACE = "http://www.w3.org/1999/xhtml";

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

function walk(node, visit) {
  visit(node);
  for (const child of node.childNodes ?? []) walk(child, visit);
}

function attribute(node, name) {
  return node.attrs?.find((item) => item.name === name)?.value;
}

function createCspMeta(content) {
  return {
    nodeName: "meta",
    tagName: "meta",
    attrs: [
      { name: "http-equiv", value: "Content-Security-Policy" },
      { name: "content", value: content },
    ],
    namespaceURI: HTML_NAMESPACE,
    childNodes: [],
    parentNode: null,
  };
}

const files = await htmlFiles(outputDirectory);
if (files.length === 0) {
  throw new Error("No exported HTML files were found. Build the Next.js static export first.");
}

for (const file of files) {
  const document = parse(await readFile(file, "utf8"));
  const inlineScriptHashes = new Set();
  let head = null;

  walk(document, (node) => {
    if (node.tagName === "head" && !head) head = node;
    if (node.tagName !== "script" || attribute(node, "src") !== undefined) return;

    const source = (node.childNodes ?? [])
      .map((child) => child.value ?? "")
      .join("");
    const digest = createHash("sha256").update(source, "utf8").digest("base64");
    inlineScriptHashes.add("'sha256-" + digest + "'");
  });

  if (!head) {
    throw new Error("The exported HTML document has no head element: " + file);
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

  head.childNodes = (head.childNodes ?? []).filter((node) => {
    if (node.tagName !== "meta") return true;
    return !(
      (attribute(node, "http-equiv") ?? "").toLowerCase() ===
      "content-security-policy"
    );
  });

  const meta = createCspMeta(policy);
  meta.parentNode = head;
  head.childNodes.unshift(meta);

  await writeFile(file, serialize(document), "utf8");
}

process.stdout.write("Applied parser-based hash CSP to " + files.length + " exported HTML files.\n");
