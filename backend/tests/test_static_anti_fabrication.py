"""Static anti-fabrication gate — PRD §29.7 / Engineering Handoff §18.

Spec: APEXTR-INFRA-003.
"""
from pathlib import Path

import pytest

from app.quality.anti_fabrication import MATH_RANDOM_ALLOWLIST, scan_frontend

FRONTEND_ROOT = Path(__file__).resolve().parents[2] / "frontend" / "js"


def test_scanner_catches_every_banned_pattern_in_a_synthetic_fixture(tmp_path):
    fixture = tmp_path / "fixture.jsx"
    fixture.write_text(
        "\n".join(
            [
                "function Bad() {",
                "  const jitter = Math.random();",
                '  const sym = "BTCUSD";',
                "  return (",
                "    <button>Clone</button>",
                '    // const key = "sk-ant-abc123";',
                "  );",
                "}",
            ]
        ),
        encoding="utf-8",
    )

    violations = scan_frontend(tmp_path)
    categories = {v.category for v in violations}

    assert categories == {"math_random", "banned_ticker", "dead_action", "anthropic_key_leak"}


def test_real_frontend_tree_has_zero_unallowlisted_violations():
    violations = scan_frontend(FRONTEND_ROOT)

    assert violations == []


def test_allowlist_is_line_pinned_not_a_whole_file_exemption(tmp_path):
    assert MATH_RANDOM_ALLOWLIST, "expected a non-empty allowlist while portfolio.jsx has a dormant Math.random()"

    portfolio_src = (FRONTEND_ROOT / "portfolio.jsx").read_text(encoding="utf-8")
    mutated = portfolio_src + "\nconst extra = Math.random();\n"
    fixture = tmp_path / "portfolio.jsx"
    fixture.write_text(mutated, encoding="utf-8")

    violations = scan_frontend(tmp_path)
    math_random_violations = [v for v in violations if v.category == "math_random"]

    assert len(math_random_violations) == 1
    assert math_random_violations[0].line == len(mutated.splitlines())


def test_anthropic_key_leak_is_redacted_not_echoed_back(tmp_path):
    secret = "sk-ant-api03-" + "X" * 80
    fixture = tmp_path / "leaky.jsx"
    fixture.write_text(f'const key = "{secret}";\n', encoding="utf-8")

    violations = scan_frontend(tmp_path)
    leak_violations = [v for v in violations if v.category == "anthropic_key_leak"]

    assert len(leak_violations) == 1
    assert secret not in leak_violations[0].text


def test_scan_frontend_rejects_a_non_directory_root(tmp_path):
    not_a_dir = tmp_path / "not_a_dir.txt"
    not_a_dir.write_text("x", encoding="utf-8")

    with pytest.raises(ValueError):
        scan_frontend(not_a_dir)
