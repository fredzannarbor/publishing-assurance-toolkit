"""Conservative pre-release scan for personal data and common secrets."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Iterable


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    rule: str
    excerpt: str


def _patterns() -> dict[str, re.Pattern[str]]:
    # Strings are split so this scanner does not trigger on its own source.
    return {
        "absolute-macos-home": re.compile("/" + "Users/" + r"[^/\s]+/"),
        "absolute-windows-home": re.compile(r"[A-Za-z]:\\" + r"Users\\[^\\\s]+\\"),
        "email-address": re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I),
        "openai-style-secret": re.compile("s" + r"k-[A-Za-z0-9_-]{20,}"),
        "aws-access-key": re.compile("AK" + r"IA[0-9A-Z]{16}"),
        "private-key-block": re.compile("BEGIN " + r"(?:RSA |EC |OPENSSH )?PRIVATE KEY"),
    }


def scan_tree(root: Path | str) -> list[Finding]:
    base = Path(root).resolve()
    patterns = _patterns()
    findings: list[Finding] = []
    excluded_parts = {".git", ".venv", "runs", "__pycache__", ".pytest_cache"}
    allowed_suffixes = {
        ".py",
        ".md",
        ".json",
        ".toml",
        ".yaml",
        ".yml",
        ".txt",
        ".html",
        ".sh",
    }
    for path in sorted(base.rglob("*")):
        if not path.is_file() or excluded_parts.intersection(path.relative_to(base).parts):
            continue
        if path.suffix.lower() not in allowed_suffixes and path.name not in {"LICENSE"}:
            continue
        try:
            lines: Iterable[str] = path.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            continue
        for line_number, line in enumerate(lines, start=1):
            for rule, pattern in patterns.items():
                if pattern.search(line):
                    findings.append(
                        Finding(
                            path=str(path.relative_to(base)),
                            line=line_number,
                            rule=rule,
                            excerpt=line.strip()[:160],
                        )
                    )
    return findings

