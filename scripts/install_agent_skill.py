#!/usr/bin/env python3
"""Install the canonical skill into a supported agent's discovery directory."""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "skills" / "publishing-assurance"


def default_root(agent: str, scope: str) -> Path:
    if agent == "codex":
        return Path.home() / ".codex" / "skills"
    if agent == "claude":
        return Path.home() / ".claude" / "skills"
    if scope != "project":
        raise ValueError("Gemini Agent Skills use project scope in this installer")
    return Path.cwd() / ".agents" / "skills"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("agent", choices=["codex", "claude", "gemini"])
    parser.add_argument("--scope", choices=["user", "project"], default="user")
    parser.add_argument("--destination", type=Path)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if args.agent == "gemini" and args.scope == "user" and not args.destination:
        args.scope = "project"
    parent = (args.destination or default_root(args.agent, args.scope)).expanduser().resolve()
    destination = parent / SOURCE.name
    if destination.exists():
        if not args.force:
            parser.error(f"destination exists: {destination}; use --force to replace it")
        shutil.rmtree(destination)
    parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(SOURCE, destination)
    print(destination)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

