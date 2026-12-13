"""Structured logging with sensitive credential redaction."""

import logging
import re

SENSITIVE_PATTERNS = [
    re.compile(r"(password|secret|token|authorization)\s*[:=]\s*[^\s,;]+", re.IGNORECASE),
    re.compile(r"Bearer\s+[A-Za-z0-9\-_\.]+", re.IGNORECASE),
]


class RedactingFilter(logging.Filter):
    """Filter log records to redact common sensitive fields."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            msg = record.msg
            for pattern in SENSITIVE_PATTERNS:
                msg = pattern.sub("[REDACTED]", msg)
            record.msg = msg
        return True


def configure_logging(debug: bool = False) -> logging.Logger:
    """Configure root and application loggers."""
    level = logging.DEBUG if debug else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    logger = logging.getLogger("interviewprep")
    logger.setLevel(level)
    logger.addFilter(RedactingFilter())
    return logger
