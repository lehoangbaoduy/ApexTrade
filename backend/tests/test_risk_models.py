"""RiskEnvelope + CircuitBreakerEvent data model — PRD §12.3/§17.7. Spec:
APEXTR-INFRA-037.

RiskEnvelope is a dedicated table (not folded into the generic
DirectorSynthesis shape) mirroring CioRecommendation's own precedent —
see risk_director.py's future module docstring for the full rationale.
dis_before/dis_min_after/var_before_pct_nav/var_max_after_pct_nav are
nullable and expected to stay null until Phase 4 supplies a real portfolio
ledger (NFR-0001: no fabricated DIS/VaR from zero real positions).
"""
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.pipeline.models import PipelineRun
from app.risk.models import CircuitBreakerEvent, RiskEnvelope


async def _make_run(db_session, symbol="AAPL"):
    run = PipelineRun(
        id=uuid.uuid4(), symbol=symbol, source="manual", status="QUEUED", config_revision=1,
        created_at=datetime.now(UTC), updated_at=datetime.now(UTC),
    )
    db_session.add(run)
    await db_session.flush()
    return run


@pytest.mark.asyncio
async def test_risk_envelope_persists_with_nullable_dis_and_var_fields(db_session):
    run = await _make_run(db_session)
    now = datetime.now(UTC)

    envelope = RiskEnvelope(
        id=uuid.uuid4(), run_id=run.id, symbol="AAPL", status="APPROVE_WITH_CONDITIONS",
        max_position_pct_nav=0.05, max_loss_pct_nav=0.01, max_contracts=None,
        allowed_strategy_classes=["long_equity"], prohibited_actions=["naked_short"],
        required_exit_conditions=["stop at -1% NAV"],
        risk_flags=["DIS/VaR unavailable — no portfolio ledger connected (Phase 4)"],
        dis_before=None, dis_min_after=None, var_before_pct_nav=None, var_max_after_pct_nav=None,
        created_at=now, updated_at=now,
    )
    db_session.add(envelope)
    await db_session.commit()
    await db_session.refresh(envelope)

    fetched = (await db_session.execute(
        select(RiskEnvelope).where(RiskEnvelope.run_id == run.id)
    )).scalar_one()

    assert fetched.status == "APPROVE_WITH_CONDITIONS"
    assert fetched.dis_before is None
    assert fetched.var_max_after_pct_nav is None
    assert fetched.allowed_strategy_classes == ["long_equity"]
    assert fetched.risk_flags == ["DIS/VaR unavailable — no portfolio ledger connected (Phase 4)"]


@pytest.mark.asyncio
async def test_risk_envelope_run_id_must_be_unique(db_session):
    # One envelope per run — mirrors CioRecommendation's own unique run_id.
    run = await _make_run(db_session)
    now = datetime.now(UTC)

    def _make_envelope(status):
        return RiskEnvelope(
            id=uuid.uuid4(), run_id=run.id, symbol="AAPL", status=status,
            max_position_pct_nav=None, max_loss_pct_nav=None, max_contracts=None,
            allowed_strategy_classes=[], prohibited_actions=[], required_exit_conditions=[],
            risk_flags=[], dis_before=None, dis_min_after=None,
            var_before_pct_nav=None, var_max_after_pct_nav=None,
            created_at=now, updated_at=now,
        )

    db_session.add(_make_envelope("APPROVE"))
    await db_session.commit()

    db_session.add(_make_envelope("VETO"))
    with pytest.raises(IntegrityError):
        await db_session.commit()


@pytest.mark.asyncio
async def test_circuit_breaker_event_persists_triggered_and_cleared_types(db_session):
    run = await _make_run(db_session)
    now = datetime.now(UTC)

    triggered = CircuitBreakerEvent(
        id=uuid.uuid4(), event_type="TRIGGERED", reason="Compliance hard-rule failure",
        triggered_by_run_id=run.id, cleared_by_user_id=None, created_at=now,
    )
    cleared = CircuitBreakerEvent(
        id=uuid.uuid4(), event_type="CLEARED", reason="Reviewed and confirmed safe",
        triggered_by_run_id=None, cleared_by_user_id=None, created_at=now,
    )
    db_session.add_all([triggered, cleared])
    await db_session.commit()

    rows = (await db_session.execute(select(CircuitBreakerEvent))).scalars().all()
    event_types = {row.event_type for row in rows}
    assert event_types == {"TRIGGERED", "CLEARED"}
