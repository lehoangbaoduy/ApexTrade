"""Aggregate prompt-version tracking for config_revision. Spec: APEXTR-INFRA-032.

PRD §15.4: a new run must not coalesce with an existing one as equivalent if
the specialist/Director/CIO prompts differ. Each prompt module declares its
own PROMPT_VERSION; TOTAL_PROMPT_VERSION combines all of them into one value
that feeds pipeline/service.py's config_revision computation, so bumping any
single prompt's version is enough to stop a stale-prompt run from being
silently coalesced with one built against the new prompt.
"""
import zlib

from app.agents.prompts import (
    analyst_director,
    bear_researcher,
    bull_researcher,
    cio,
    event_risk,
    flow,
    macro,
    news,
    pos_risk,
    research_director,
    risk_director,
    tech,
)

_PROMPT_MODULES = (
    analyst_director, bear_researcher, bull_researcher, cio, event_risk, flow, macro, news, pos_risk,
    research_director, risk_director, tech,
)

# A plain sum would collide whenever two modules' version deltas cancel out
# (e.g. one +1, another -1); hashing the ordered sequence instead requires
# every module's version to match exactly for two aggregates to be equal.
TOTAL_PROMPT_VERSION = zlib.crc32(
    ":".join(str(module.PROMPT_VERSION) for module in _PROMPT_MODULES).encode()
)
