import asyncio

from app.main import create_app


def test_each_app_instance_gets_its_own_db_engine():
    """Regression: the engine must be created per app lifespan, not cached as
    a process-wide singleton. A module-level @lru_cache'd engine gets bound to
    whichever event loop first constructed it and raises RuntimeError when a
    later loop (a fresh test run, a fresh app instance) tries to use it.
    """

    async def run() -> tuple[object, object]:
        app1 = create_app()
        async with app1.router.lifespan_context(app1):
            engine1 = app1.state.engine

        app2 = create_app()
        async with app2.router.lifespan_context(app2):
            engine2 = app2.state.engine

        return engine1, engine2

    engine1, engine2 = asyncio.run(run())
    assert engine1 is not engine2
