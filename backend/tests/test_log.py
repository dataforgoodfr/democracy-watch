"""Tests du filtre de log d'accès et de la config uvicorn."""

import json
import logging
import logging.config
from pathlib import Path

from backend.utils.log import ErrorStatusFilter

LOG_CONFIG = Path(__file__).resolve().parents[1] / "api" / "log_config.json"


def _access(status):
    return logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        "",
        0,
        '%s - "%s %s HTTP/%s" %d',
        ("127.0.0.1:1", "GET", "/x", "1.1", status),
        None,
    )


def test_error_status_filter_keeps_only_errors():
    f = ErrorStatusFilter()
    assert not f.filter(_access(200))
    assert f.filter(_access(404))
    assert f.filter(_access(503))


def test_log_config_is_loadable():
    logging.config.dictConfig(json.loads(LOG_CONFIG.read_text()))
