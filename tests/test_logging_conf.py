import logging

from src.logging_conf import setup_logging


def test_setup_logging_silences_faiss_and_leann() -> None:
    setup_logging()
    assert logging.getLogger("faiss").getEffectiveLevel() >= logging.WARNING
    assert logging.getLogger("leann").getEffectiveLevel() >= logging.WARNING
