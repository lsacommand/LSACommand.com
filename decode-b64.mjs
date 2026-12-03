#!/usr/bin/env node
// Decode text-safe <file>.b64 sidecars into the binary files the site serves.
// The GitHub text-only push API cannot commit PNG/PDF/WebP bytes, so those
// assets are stored as base64 and restored here during the Vercel build.
// Skips _scheduled/ (that folder is also in .vercelignore and is decoded on publish).
import fs from "node:fs";
import path from "node:path";

const skip = new Set(["_scheduled", "node_modules", ".git"]);

function walk(dir, out = []) {
  for (const ent of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, ent.name);
    if (ent.isDirectory()) {
      if (!skip.has(ent.name)) walk(p, out);
    } else if (ent.name.endsWith(".b64")) {
      out.push(p);
    }
  }
  return out;
}

const files = walk(".");
for (const p of files) {
  const dest = p.slice(0, -".b64".length);
  fs.writeFileSync(dest, Buffer.from(fs.readFileSync(p, "utf8"), "base64"));
  const size = fs.statSync(dest).size;
  console.log(`decoded ${p} -> ${dest} (${size} bytes)`);
}
console.log(`decoded ${files.length} file(s)`);
