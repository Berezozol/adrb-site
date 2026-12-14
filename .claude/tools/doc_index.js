#!/usr/bin/env node
// Line index of large documents: headings with their line numbers and section sizes, so a
// reader opens only the section it needs (Read with offset/limit) instead of the whole file.
//
//   node .claude/tools/doc_index.js docs/ARCHITECTURE.md [more files...]
//   node .claude/tools/doc_index.js --big          # every document over 30 KB, sizes only
//
// Markdown headings (#..####) are listed; for other text files, every 200th line is listed
// as a stop. Node, not Python: host Python is blocked on this machine (CLAUDE.md).
"use strict";

const fs = require("fs");
const path = require("path");

const LIMIT = 30 * 1024;
const SKIP = new Set([".git", "node_modules", "tasteshift", "worktrees", "impeccable", ".venv",
  "staticfiles", "media", "reports"]);

function kb(bytes) {
  return `${(bytes / 1024).toFixed(1)} KB`;
}

function index(file) {
  const text = fs.readFileSync(file, "utf8");
  const lines = text.split("\n");
  const bytes = Buffer.byteLength(text);
  const out = [`${file}: ${lines.length} lines, ${kb(bytes)}`];
  const marks = [];
  let fence = false;
  lines.forEach((line, i) => {
    if (/^\s*```/.test(line)) fence = !fence;
    const m = !fence && line.match(/^(#{1,4})\s+(.*)/);
    if (m) marks.push({ n: i + 1, depth: m[1].length, title: m[2].trim() });
  });
  if (marks.length === 0 || !/\.md$/i.test(file)) {
    marks.length = 0;
    for (let n = 1; n <= lines.length; n += 200) marks.push({ n, depth: 1, title: lines[n - 1].slice(0, 80) });
  }
  marks.forEach((mark, k) => {
    const end = k + 1 < marks.length ? marks[k + 1].n - 1 : lines.length;
    const size = Buffer.byteLength(lines.slice(mark.n - 1, end).join("\n"));
    const pad = "  ".repeat(mark.depth - 1);
    out.push(`${String(mark.n).padStart(5)}-${String(end).padEnd(5)} ${kb(size).padStart(8)}  ${pad}${mark.title}`);
  });
  out.push(`Read one section: Read(file, offset=<first line>, limit=<last - first + 1>).`);
  return out.join("\n");
}

function big(dir, found = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    if (SKIP.has(entry.name)) continue;
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) big(full, found);
    else if (/\.md$/i.test(entry.name)) {
      const size = fs.statSync(full).size;
      if (size > LIMIT) found.push([size, path.relative(process.cwd(), full).replace(/\\/g, "/")]);
    }
  }
  return found;
}

const args = process.argv.slice(2);
if (args.length === 0) {
  console.error("usage: node .claude/tools/doc_index.js <file>... | --big");
  process.exit(2);
}
if (args[0] === "--big") {
  for (const [size, file] of big(process.cwd()).sort((a, b) => b[0] - a[0])) {
    console.log(`${kb(size).padStart(9)}  ${file}`);
  }
} else {
  console.log(args.map(index).join("\n\n"));
}
