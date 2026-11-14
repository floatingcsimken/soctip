import logging

import pytest

from app.analysis.patterns import Pattern, PatternStore, TechniqueInfo
from app.logging_config import LOGGER


@pytest.fixture(autouse=True)
def restore_logger():
    """An app's startup configures the package logger (app.logging_config); undo it after
    every test, so no handler (or open log file) leaks into the next one."""
    logger = logging.getLogger(LOGGER)
    level = logger.level
    yield
    for handler in [h for h in logger.handlers if getattr(h, "_soctip", False)]:
        logger.removeHandler(handler)
        handler.close()
    logger.setLevel(level)


@pytest.fixture
def store() -> PatternStore:
    """Small synthetic pattern store.

    Tactic orders: T1=0, T6=1, T2=2, T3=3, T4=3, T5=5 (T5.001 is a sub-technique of T5).
    Platforms: T2 Windows, T3 Windows + Linux, T4 Linux, the rest unknown.
    G3 additionally knows T6 through its software.
    """
    techniques = {
        "T1": TechniqueInfo("T1", "One", tactic_orders=(0,)),
        "T2": TechniqueInfo("T2", "Two", tactic_orders=(2,), platforms=("Windows",)),
        "T3": TechniqueInfo("T3", "Three", tactic_orders=(3,), platforms=("Windows", "Linux")),
        "T4": TechniqueInfo("T4", "Four", tactic_orders=(3,), platforms=("Linux",)),
        "T5": TechniqueInfo("T5", "Five", tactic_orders=(5,)),
        "T5.001": TechniqueInfo("T5.001", "Five sub", parent="T5", tactic_orders=(5,)),
        "T6": TechniqueInfo("T6", "Six", tactic_orders=(1,)),
    }
    patterns = (
        Pattern("G1", "Group 1", "Group", frozenset({"T1", "T2", "T3"})),
        Pattern("G2", "Group 2", "Group", frozenset({"T1", "T4"})),
        Pattern("G3", "Group 3", "Group", frozenset({"T5"}), frozenset({"T6"})),
        Pattern("C1", "Campaign 1", "Campaign", frozenset({"T2", "T3", "T6"})),
    )
    return PatternStore(patterns, techniques)
