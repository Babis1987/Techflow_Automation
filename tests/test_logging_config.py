import logging

from techflow_automation.backend.logging_config import configure_logging


def test_configure_logging_sets_level_and_no_duplicate_handlers():
    # Reset handlers for the test
    root = logging.getLogger()
    root.handlers.clear()

    configure_logging("DEBUG")
    assert logging.getLogger().level == logging.DEBUG
    handlers_count = len(logging.getLogger().handlers)

    # Calling again should not add handlers, only adjust level
    configure_logging("INFO")
    assert logging.getLogger().level == logging.INFO
    assert len(logging.getLogger().handlers) == handlers_count
