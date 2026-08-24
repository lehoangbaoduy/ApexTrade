"""Static anti-fabrication scanner — PRD §29.7 / Engineering Handoff §18.

Spec: APEXTR-INFRA-003. Scans frontend/js/*.jsx for banned Math.random()
usage in finance paths, banned crypto/VIX/forex ticker literals, known
dead/fabricated action button labels, and browser-side Anthropic
API-key/endpoint leakage.

Out of scope by design: buildChain()'s seeded-PRNG (rng(hashBase(...)))
fabrication of option OI/IV/spreads in portfolio.jsx. That's synthetic
options-chain data, not Math.random(), and remediating it means wiring
real market option quotes — Phase 4 (options desk) territory, not this
Phase 0 gate.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

# (relative_path, line, exact matched text) -> (reason, phase that remediates it)
MATH_RANDOM_ALLOWLIST: dict[tuple[str, int, str], tuple[str, str]] = {
    ("portfolio.jsx", 126, "Math.random()"): (
        "paper-trading sandbox spot-price simulation engine — feeds simulated "
        "NAV/P&L, honestly labeled SIMULATED SANDBOX in the UI; only fires once "
        "a paper position exists (state.positions.length guard)",
        "Phase 4 (options desk) — replace with real spot-price-driven marks",
    ),
}

BANNED_TICKERS = [
    "BTCUSD", "ETHUSD", "SOLUSD", "AVAXUSD", "BNBUSD", "XRPUSD", "ADAUSD",
    "DOGEUSD", "LINKUSD", "MATICUSD", "DOTUSD", "LTCUSD", "VIX",
    "EURUSD", "USDJPY", "GBPUSD", "USDCAD", "AUDUSD", "NZDUSD", "USDCHF",
]

DEAD_ACTION_LABELS = ["Clone", "Track Whale", "Shadow"]

_MATH_RANDOM_RE = re.compile(r"Math\.random\(\)")
_BANNED_TICKER_RE = re.compile(
    r"""["'](%s)["']""" % "|".join(re.escape(t) for t in BANNED_TICKERS)
)
_DEAD_ACTION_RE = re.compile(
    r">(%s)<" % "|".join(re.escape(label) for label in DEAD_ACTION_LABELS)
)
_ANTHROPIC_LEAK_RE = re.compile(
    r"sk-ant-[A-Za-z0-9_-]+"
    r"|(?i:anthropic[_-]?api[_-]?key)\s*[:=]\s*[\"'][^\"']{0,1024}[\"']"
    r"|api\.anthropic\.com"
)


@dataclass(frozen=True)
class Violation:
    path: str
    line: int
    category: str
    text: str


def _frontend_root() -> Path:
    return Path(__file__).resolve().parents[3] / "frontend" / "js"


def scan_frontend(root: Path | None = None) -> list[Violation]:
    root = root or _frontend_root()
    if not root.is_dir():
        raise ValueError(f"scan_frontend root must be a directory: {root}")

    violations: list[Violation] = []
    unreadable: list[str] = []
    for path in sorted(root.glob("*.jsx")):
        rel = path.relative_to(root).as_posix()
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError) as exc:
            unreadable.append(f"{rel}: {exc}")
            continue
        for lineno, line in enumerate(lines, start=1):
            violations.extend(_scan_line(rel, lineno, line))

    if unreadable:
        # A silently-skipped file is a silently-narrowed gate — that's exactly
        # the kind of under-reporting NFR-0001 exists to rule out, so this
        # fails loudly instead of returning a shorter-than-real violation list.
        raise RuntimeError(f"could not scan {len(unreadable)} file(s): {'; '.join(unreadable)}")

    return violations


def _scan_line(rel: str, lineno: int, line: str) -> list[Violation]:
    found: list[Violation] = []

    for match in _MATH_RANDOM_RE.finditer(line):
        text = match.group(0)
        if (rel, lineno, text) not in MATH_RANDOM_ALLOWLIST:
            found.append(Violation(rel, lineno, "math_random", text))

    for match in _BANNED_TICKER_RE.finditer(line):
        found.append(Violation(rel, lineno, "banned_ticker", match.group(1)))

    for match in _DEAD_ACTION_RE.finditer(line):
        found.append(Violation(rel, lineno, "dead_action", match.group(1)))

    for match in _ANTHROPIC_LEAK_RE.finditer(line):
        found.append(Violation(rel, lineno, "anthropic_key_leak", _redact(match.group(0))))

    return found


def _redact(matched_text: str) -> str:
    # The scanner's whole point is catching a leaked secret — echoing the
    # real value back out in a Violation (and from there into test output or
    # CI logs) would leak it a second time. Keep just enough of the shape to
    # be recognizable without reproducing the secret itself.
    if matched_text.startswith("sk-ant-"):
        return "sk-ant-***REDACTED***"
    if matched_text.lower().startswith("api.anthropic.com"):
        return matched_text
    return "***REDACTED***"
