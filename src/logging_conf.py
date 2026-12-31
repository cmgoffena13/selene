import logging
import warnings
from logging.config import dictConfig

import structlog

from src.settings import config


def setup_logging():
    warnings.filterwarnings(
        "ignore",
        message=".*Pydantic serializer warnings.*",
        category=UserWarning,
        module="pydantic.main",
    )

    handlers = {
        "default": {
            "class": "logging.StreamHandler",
            "level": config.LOG_LEVEL,
            "formatter": "console",
        },
    }

    fmt = "%(asctime)s - %(levelname)s - %(filename)s:%(funcName)s:%(lineno)d - %(message)s"

    formatters = {
        "console": {
            "class": "logging.Formatter",
            "datefmt": "%Y-%m-%dT%H:%M:%S",
            "format": fmt,
        }
    }

    loggers = {
        "src": {
            "level": config.LOG_LEVEL,
            "handlers": list(handlers.keys()),
            "propagate": False,
        },
        "faiss": {
            "level": "ERROR",
            "handlers": list(handlers.keys()),
            "propagate": False,
        },
        "leann": {
            "level": "ERROR",
            "handlers": list(handlers.keys()),
            "propagate": False,
        },
    }

    dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": formatters,
            "handlers": handlers,
            "loggers": loggers,
            "root": {
                "level": "WARNING",
                "handlers": list(handlers.keys()),
            },
        }
    )
    logging.getLogger("faiss").setLevel(logging.ERROR)
    logging.getLogger("leann").setLevel(logging.ERROR)
    structlog.reset_defaults()
    structlog.configure(
        wrapper_class=structlog.make_filtering_bound_logger(
            logging.getLevelNamesMapping()[config.LOG_LEVEL]
        ),
    )
