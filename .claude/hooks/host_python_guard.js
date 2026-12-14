#!/usr/bin/env node
// PreToolUse hook (Bash|PowerShell): no Python on the host.
//
// On this machine Windows Application Control blocks binary modules from the venv and
// Python downloaded by uv; a host `python3 -` does not fail, it hangs and burns a CPU core
// for hours while the agent that started it waits (2026-12-13: four such processes, agents
// stuck for 17-22 hours). Python runs only in the `web` container (CLAUDE.md, "Команды").
//
// Denies a command when any of its simple commands starts with a Python launcher or a
// Python tool (python, python3, python3.13, py, pythonw, pip, uv run, uvx, pytest, mypy,
// django-admin), with or without a path or .exe. Commands run through `docker ...` pass:
// their first word is docker. Heredoc bodies are skipped, `bash -c` / `sh -c` /
// `powershell -Command` strings are checked too. Written in Node, not Python, so it runs
// on the host without the container and adds no docker round trip to every command.
// Fails open on anything it cannot parse.
"use strict";

const LAUNCHERS = /^(python[0-9.]*|pythonw|py|pip[0-9.]*|uvx|pytest|py\.test|mypy|django-admin)(\.exe)?$/i;
const PREFIXES = new Set(["env", "time", "nohup", "timeout", "exec", "command", "nice", "&", "."]);
const SHELLS = /^(bash|sh|zsh|dash|cmd|powershell|pwsh)(\.exe)?$/i;
const REASON =
  "Python does not run on the host here: Windows Application Control blocks it and the " +
  "process hangs instead of failing (CLAUDE.md, \"Команды\"). Run it in the container: " +
  "docker compose -f docker-compose.dev.yml exec -T web <command>, e.g. " +
  "`... exec -T web python -m pytest -q tests` or `... exec -T web python manage.py ...`. " +
  "For a one-off script use `... exec -T web python - <<'EOF'`.";

function stripHeredocs(text) {
  const lines = text.split(/\r?\n/);
  const out = [];
  let terminator = null;
  let dash = false;
  for (const line of lines) {
    if (terminator !== null) {
      const probe = dash ? line.replace(/^\t+/, "") : line;
      if (probe.trim() === terminator) terminator = null;
      continue;
    }
    out.push(line);
    const m = line.match(/<<(-?)\s*(['"]?)([A-Za-z_][A-Za-z0-9_]*)\2/);
    if (m) {
      dash = m[1] === "-";
      terminator = m[3];
    }
  }
  // PowerShell here-strings @' ... '@ and @" ... "@
  return out.join("\n").replace(/@(['"])\r?\n[\s\S]*?\r?\n\1@/g, "''");
}

function words(segment) {
  const result = [];
  const re = /"((?:[^"\\]|\\.)*)"|'([^']*)'|(\S+)/g;
  let m;
  while ((m = re.exec(segment)) !== null) {
    result.push(m[1] !== undefined ? m[1] : m[2] !== undefined ? m[2] : m[3]);
  }
  return result;
}

function basename(word) {
  return word.replace(/\\/g, "/").split("/").pop();
}

function offending(command, depth = 0) {
  if (depth > 3) return null;
  const text = stripHeredocs(command).replace(/\$\(|`|\(|\)|\{|\}/g, "\n");
  for (const segment of text.split(/&&|\|\||[;|\n]/)) {
    const ws = words(segment.trim());
    let i = 0;
    while (i < ws.length) {
      const w = ws[i];
      if (/^[A-Za-z_][A-Za-z0-9_]*=/.test(w) || /^\$env:/i.test(w)) { i += 1; continue; }
      if (PREFIXES.has(w)) {
        i += 1;
        if (w === "timeout") while (i < ws.length && /^(-|\d)/.test(ws[i])) i += 1;
        continue;
      }
      break;
    }
    if (i >= ws.length) continue;
    const head = basename(ws[i]);
    if (LAUNCHERS.test(head)) return ws.slice(i, i + 3).join(" ");
    if (/^uv(\.exe)?$/i.test(head) && /^(run|tool|pip)$/.test(ws[i + 1] || "")) {
      return ws.slice(i, i + 3).join(" ");
    }
    if (SHELLS.test(head)) {
      const flag = ws.findIndex((x, k) => k > i && /^(-c|\/c|-command)$/i.test(x));
      if (flag !== -1 && ws[flag + 1] !== undefined) {
        const found = offending(ws.slice(flag + 1).join(" "), depth + 1);
        if (found) return found;
      }
    }
  }
  return null;
}

function main() {
  let raw = "";
  process.stdin.setEncoding("utf8");
  process.stdin.on("data", (chunk) => { raw += chunk; });
  process.stdin.on("end", () => {
    let command;
    try {
      command = JSON.parse(raw).tool_input.command;
    } catch {
      return;
    }
    if (typeof command !== "string") return;
    const found = offending(command);
    if (!found) return;
    process.stdout.write(JSON.stringify({
      hookSpecificOutput: {
        hookEventName: "PreToolUse",
        permissionDecision: "deny",
        permissionDecisionReason: `'${found}' would run Python on the host. ${REASON}`,
      },
    }));
  });
}

if (require.main === module) main();
module.exports = { offending };
