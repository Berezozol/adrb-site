#!/usr/bin/env node
// PreToolUse hook (Read): a Markdown document over 30 KB is read by section, not whole.
//
// Denies Read of a .md file larger than 30 KB when no `limit` is given and points to the
// line index (.claude/tools/doc_index.js), which lists headings with line numbers so the
// reader opens only the section it needs. Any Read with a limit passes. Fails open.
"use strict";

const fs = require("fs");

const LIMIT = 30 * 1024;

let raw = "";
process.stdin.setEncoding("utf8");
process.stdin.on("data", (chunk) => { raw += chunk; });
process.stdin.on("end", () => {
  let input;
  try {
    input = JSON.parse(raw).tool_input || {};
  } catch {
    return;
  }
  const file = input.file_path;
  if (typeof file !== "string" || !/\.md$/i.test(file) || input.limit) return;
  let size;
  try {
    size = fs.statSync(file).size;
  } catch {
    return;
  }
  if (size <= LIMIT) return;
  const reason =
    `${file} is ${(size / 1024).toFixed(0)} KB; documents over 30 KB are read by section ` +
    "(CLAUDE.md). Run `node .claude/tools/doc_index.js <file>` for headings with line " +
    "numbers, then Read with offset and limit, or Grep for what you need.";
  process.stdout.write(JSON.stringify({
    hookSpecificOutput: {
      hookEventName: "PreToolUse",
      permissionDecision: "deny",
      permissionDecisionReason: reason,
    },
  }));
});
