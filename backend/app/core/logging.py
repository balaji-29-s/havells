"""
Structured logging configuration using structlog.
All logs are emitted as JSON in production, human-readable in development.
"""
import logging
import sys

import structlog
from app.config import get_settings


def configure_logging(log_level: str = "INFO") -> None:
    """Configure structlog with appropriate processors for environment."""
    settings = get_settings()
    is_production = settings.environment == "production"

    shared_processors = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.CallsiteParameterAdder(
            [
                structlog.processors.CallsiteParameter.FILENAME,
                structlog.processors.CallsiteParameter.FUNC_NAME,
                structlog.processors.CallsiteParameter.LINENO,
            ]
        ),
    ]

    if is_production:
        # JSON output for log aggregation (Datadog, CloudWatch, ELK)
        processors = shared_processors + [
            structlog.processors.dict_tracebacks,
            structlog.processors.JSONRenderer(),
        ]
    else:
        # Human-readable output for development
        processors = shared_processors + [
            structlog.dev.ConsoleRenderer(colors=True),
        ]

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # Configure stdlib logging to route through structlog
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, log_level.upper()),
    )

    # Silence noisy third-party loggers
    for noisy in ["httpx", "httpcore", "asyncio", "chromadb"]:
        logging.getLogger(noisy).setLevel(logging.WARNING)
