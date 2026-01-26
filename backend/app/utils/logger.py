"""Structured logging utilities"""

import json
import logging
import sys
from datetime import datetime
from typing import Any, Optional

from app.core.config import settings


class JsonFormatter(logging.Formatter):
    """JSON formatter for structured logging"""

    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON"""
        log_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        # Add exception info if present
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        # Add extra fields
        if hasattr(record, "request_id"):
            log_data["request_id"] = record.request_id
        if hasattr(record, "user_id"):
            log_data["user_id"] = record.user_id
        if hasattr(record, "duration_ms"):
            log_data["duration_ms"] = record.duration_ms
        if hasattr(record, "status_code"):
            log_data["status_code"] = record.status_code

        return json.dumps(log_data)


def get_logger(name: str) -> logging.Logger:
    """Get a configured logger instance"""
    logger = logging.getLogger(name)

    # Only configure if not already configured
    if not logger.handlers:
        logger.setLevel(getattr(logging, settings.log_level))

        handler = logging.StreamHandler(sys.stdout)

        if settings.log_format == "json":
            formatter = JsonFormatter()
        else:
            formatter = logging.Formatter(
                "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
            )

        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger


class Logger:
    """Structured logger wrapper"""

    def __init__(self, name: str):
        self.logger = get_logger(name)

    def info(
        self,
        message: str,
        request_id: Optional[str] = None,
        **kwargs: Any,
    ) -> None:
        """Log info level message"""
        extra = self._build_extra(request_id, kwargs)
        self.logger.info(message, extra=extra)

    def error(
        self,
        message: str,
        error: Optional[Exception] = None,
        request_id: Optional[str] = None,
        **kwargs: Any,
    ) -> None:
        """Log error level message"""
        extra = self._build_extra(request_id, kwargs)
        if error:
            self.logger.error(message, exc_info=error, extra=extra)
        else:
            self.logger.error(message, extra=extra)

    def warning(
        self,
        message: str,
        request_id: Optional[str] = None,
        **kwargs: Any,
    ) -> None:
        """Log warning level message"""
        extra = self._build_extra(request_id, kwargs)
        self.logger.warning(message, extra=extra)

    def debug(
        self,
        message: str,
        request_id: Optional[str] = None,
        **kwargs: Any,
    ) -> None:
        """Log debug level message"""
        extra = self._build_extra(request_id, kwargs)
        self.logger.debug(message, extra=extra)

    @staticmethod
    def _build_extra(request_id: Optional[str], kwargs: dict[str, Any]) -> dict:
        """Build extra fields for logging"""
        extra = {}
        if request_id:
            extra["request_id"] = request_id
        extra.update(kwargs)
        return extra
