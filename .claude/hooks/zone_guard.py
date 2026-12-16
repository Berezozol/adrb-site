"""PreToolUse hook (Edit|Write|NotebookEdit): keep role sub-agents inside their file zones.

The zones repeat the "file ownership" section of CLAUDE.md; when ownership changes there,
change ``ZONES`` here too. The payload carries ``agent_type`` only for calls made by a
sub-agent: calls from the lead session and from agents that are not project roles
(general-purpose, Explore, forks) are always allowed. Roles with an empty zone may not write.

Runs inside the ``web`` container (host Python is blocked on this machine), so file paths
arrive as host paths: the host project root is passed as the first argument. Fails open on
any parsing problem; a violation is denied with a reason the agent can act on.
"""

from __future__ import annotations

import json
import posixpath
import re
import sys

ZONES: dict[str, tuple[str, ...]] = {
    "backend-dev": ("config/", "apps/", "pyproject.toml", "uv.lock", ".env.example"),
    "frontend-dev": ("templates/", "static/"),
    "designer": ("design/", "DESIGN.md", "docs/reports/design-"),
    "qa-engineer": ("tests/", "scripts/record_fixtures.py"),
    "e2e-qa": ("e2e/",),
    "data-engineer": ("docs/DATA-SOURCES.md", "docs/reports/", "scripts/"),
    "content-editor": ("content/", "locale/"),
    "devops": (
        "Dockerfile",
        ".dockerignore",
        "docker-compose",
        "infra/",
        ".github/",
        "deploy/",
        "scripts/test-report",
    ),
    "architect": ("docs/ARCHITECTURE.md", "docs/adr/", "docs/proposals/"),
    "tech-writer": ("README.md", "docs/guide/", "docs/presentation/"),
    "reviewer": (),
    "security-reviewer": (),
    # Impeccable roles (owner's decision 2026-12-13): assets and DESIGN.md only; live mode
    # is not used, the reviewers only read.
    "impeccable-asset-producer": ("design/",),
    "impeccable-documenter": ("design/", "DESIGN.md"),
    "impeccable-manual-edit-applier": (),
    "impeccable-finish-reviewer": (),
    "impeccable-motion-reviewer": (),
}
# Paths a role must not write even though a broader prefix of its zone covers them.
EXCLUDED: dict[str, tuple[str, ...]] = {
    "data-engineer": ("docs/reports/design-", "scripts/record_fixtures.py", "scripts/test-report"),
}
WORKTREE = re.compile(r"^\.claude/worktrees/[^/]+/")


def relative(path: str, root: str) -> str | None:
    """Path relative to the project root with forward slashes, or None if outside it."""
    normal = path.replace("\\", "/")
    base = root.replace("\\", "/").rstrip("/") + "/"
    if normal.lower().startswith(base.lower()):
        normal = normal[len(base) :]
    elif normal.startswith("/") or re.match(r"^[A-Za-z]:", normal):
        return None
    normal = posixpath.normpath(normal)
    if normal.startswith("../") or normal == "..":
        return None
    return WORKTREE.sub("", normal)


def matches(rel: str, prefixes: tuple[str, ...]) -> bool:
    return any(rel == p or rel.startswith(p) for p in prefixes)


def is_own_handoff(role: str, rel: str) -> bool:
    """``handoff/<stage>-<role>.md``: the hand-over note of a role that writes files."""
    return (
        bool(ZONES[role]) and re.fullmatch(rf"handoff/[^/]+-{re.escape(role)}\.md", rel) is not None
    )


def allowed(role: str, rel: str) -> bool:
    if is_own_handoff(role, rel):
        return True
    return not matches(rel, EXCLUDED.get(role, ())) and matches(rel, ZONES[role])


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        role = payload.get("agent_type") or ""
        tool_input = payload.get("tool_input") or {}
        path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
        root = sys.argv[1] if len(sys.argv) > 1 else payload.get("cwd") or ""
    except (ValueError, AttributeError):
        return 0
    if role not in ZONES or not path or not root:
        return 0
    rel = relative(path, root)
    if rel is None:
        return 0  # outside the project (scratchpad, notes): not this hook's business
    if allowed(role, rel):
        return 0
    zone = ", ".join(ZONES[role]) or "nothing (this role does not change files)"
    reason = (
        f"{role} may write only: {zone}. '{rel}' belongs to another role "
        "(CLAUDE.md, file ownership). Describe the change you need in your report instead."
    )
    json.dump(
        {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": reason,
            }
        },
        sys.stdout,
        ensure_ascii=False,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
