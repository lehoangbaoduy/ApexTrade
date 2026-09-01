"""Specialist mode registry + Analyst quorum — PRD §11.5. Spec: APEXTR-INFRA-016.

No admin UI for editing modes was requested this phase, so modes are a
Python constant (mirrors the already-locked prompt-versioning-as-constants
decision) rather than a new DB column.
"""
from dataclasses import dataclass

from app.pipeline.models import AgentRun

# 'flow' (Options Flow Intelligence — unusual activity, dark pools, gamma
# exposure, OI, dealer positioning) has no real data source anywhere in this
# codebase: no options adapter exists, and PRD §31 places real indicative
# options data in Phase 4. The canonical AgentContext (PRD §11.7) confirms
# this independently — it has no flow evidence channel at all. Registering
# flow as PAUSED (not Active) is an honest PRD §11.5 mode rather than
# fabricating output over unrelated equity/news/macro data (NFR-0001).
SPECIALIST_MODES: dict[str, str] = {
    "news": "ACTIVE",
    "tech": "ACTIVE",
    "flow": "PAUSED",
    "macro": "ACTIVE",
}

# Research division (Handoff §11.2, PRD §31 Phase 2): Bull/Bear are both
# always-Active — there is no PAUSED-equivalent seat in Research the way
# flow is in Analyst.
RESEARCH_MODES: dict[str, str] = {
    "bull_researcher": "ACTIVE",
    "bear_researcher": "ACTIVE",
}

# Risk division (PRD §7.1, §31 Phase 3/4): pos_risk (real Alpaca bars) and
# event_risk (real Alpha Vantage earnings calendar) have had a real data
# source since Phase 3. port_risk/corr_shield_ag flipped ACTIVE in Phase 4
# M2 (APEXTR-INFRA-047) once the M1 ledger + this milestone's real DIS/
# correlation (app/risk/dis.py, app/risk/portfolio_snapshot.py) gave them
# something real to compute — see PORT_RISK_ACTIVATION_NOTE/
# CORR_SHIELD_ACTIVATION_NOTE below for what unblocked them. opts_risk
# stays PAUSED — it needs a real option chain, which only Tradier provides
# here, blocked on the same still-unresolved sandbox-account-fee question
# flow also carries. Honest PAUSED-with-reason (NFR-0001) for the one
# still-blocked seat.
RISK_MODES: dict[str, str] = {
    "pos_risk": "ACTIVE",
    "event_risk": "ACTIVE",
    "port_risk": "ACTIVE",
    "opts_risk": "PAUSED",
    "corr_shield_ag": "ACTIVE",
}

PORT_RISK_ACTIVATION_NOTE = (
    "Flipped ACTIVE in Phase 4 M2 (APEXTR-INFRA-047): the M1 ledger "
    "(app/ledger/) gives real open-position exposure, and this milestone's "
    "app/risk/dis.py gives a real correlation-adjusted DIS over that "
    "exposure using real Alpaca bars. gather_context lives in "
    "app/agents/specialists/port_risk.py, reading the shared "
    "app/risk/portfolio_snapshot.py snapshot so port_risk and "
    "corr_shield_ag never compute from two independently-derived reads."
)

CORR_SHIELD_ACTIVATION_NOTE = (
    "Flipped ACTIVE alongside port_risk in Phase 4 M2 (APEXTR-INFRA-047) — "
    "same real ledger + real correlation data unblocked both at once, per "
    "PORT_RISK_ACTIVATION_NOTE. gather_context lives in "
    "app/agents/specialists/corr_shield_ag.py."
)

OPTS_RISK_PAUSED_REASON = (
    "Options Risk needs a real option chain (Greeks, IV) to compute "
    "anything, and the only options data source in this codebase is "
    "Tradier (app/market/providers/tradier.py) — the exact same provider "
    "flow's own FLOW_PAUSED_REASON below is blocked on, pending the user's "
    "confirmation of Tradier's sandbox-account fee terms. Once that's "
    "resolved: flip both flow and this entry to ACTIVE together."
)

FLOW_PAUSED_REASON = (
    "A real options data source now exists (Tradier sandbox options chain — "
    "app/market/providers/tradier.py) and flow's gather_context is built and "
    "tested (app/agents/specialists/flow.py, spec APEXTR-INFRA-017), but the "
    "specialist is kept PAUSED pending user confirmation of Tradier's "
    "account-fee terms for a sandbox-only account. Once resolved: flip this "
    "entry to ACTIVE and add 'flow' to specialists/service.py's "
    "_SYSTEM_PROMPTS and _gather_context dispatch. Dark pool prints, dealer "
    "gamma exposure, and other unusual-activity signals in the specialist's "
    "original name remain uncomputable from a single chain snapshot — flow's "
    "actual scope is put/call volume ratio, open interest, and the "
    "highest-volume contract only (NFR-0001)."
)


@dataclass(frozen=True)
class QuorumResult:
    required_count: int
    valid_count: int
    met: bool


def compute_quorum(modes: dict[str, str], agent_runs: list[AgentRun]) -> QuorumResult:
    """PRD §11.5: ≥50% of required Active seats for the given division's
    modes dict. A non-Active seat (e.g. Analyst's PAUSED flow) must never
    count toward required_count or valid_count, and must never mask a real
    failure among the Active seats (paused != failed)."""
    required_ids = {agent_id for agent_id, mode in modes.items() if mode == "ACTIVE"}
    valid_count = sum(1 for run in agent_runs if run.agent_id in required_ids and run.status == "COMPLETED")
    required_count = len(required_ids)
    met = required_count > 0 and (valid_count / required_count) >= 0.5
    return QuorumResult(required_count=required_count, valid_count=valid_count, met=met)


def compute_analyst_quorum(agent_runs: list[AgentRun]) -> QuorumResult:
    return compute_quorum(SPECIALIST_MODES, agent_runs)


def compute_research_quorum(agent_runs: list[AgentRun]) -> QuorumResult:
    return compute_quorum(RESEARCH_MODES, agent_runs)


def compute_risk_quorum(agent_runs: list[AgentRun]) -> QuorumResult:
    return compute_quorum(RISK_MODES, agent_runs)
