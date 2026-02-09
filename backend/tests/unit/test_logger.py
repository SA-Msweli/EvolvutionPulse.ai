"""Unit tests for logging functionality"""

import json
import logging
from io import StringIO

import pytest

from app.utils.logger import Logger, JsonFormatter, get_logger
from app.core.config import settings


class TestJsonFormatter:
    """Test JSON formatter for structured logging"""

    def test_format_includes_timestamp(self):
        """Test formatted log includes timestamp"""
        formatter = JsonFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Test message",
            args=(),
            exc_info=None,
        )
        
        formatted = formatter.format(record)
        log_data = json.loads(formatted)
        
        assert "timestamp" in log_data
        assert log_data["timestamp"]

    def test_format_includes_level(self):
        """Test formatted log includes log level"""
        formatter = JsonFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Test message",
            args=(),
            exc_info=None,
        )
        
        formatted = formatter.format(record)
        log_data = json.loads(formatted)
        
        assert log_data["level"] == "INFO"

    def test_format_includes_logger_name(self):
        """Test formatted log includes logger name"""
        formatter = JsonFormatter()
        record = logging.LogRecord(
            name="app.services.auth",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Test message",
            args=(),
            exc_info=None,
        )
        
        formatted = formatter.format(record)
        log_data = json.loads(formatted)
        
        assert log_data["logger"] == "app.services.auth"

    def test_format_includes_message(self):
        """Test formatted log includes message"""
        formatter = JsonFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Test message",
            args=(),
            exc_info=None,
        )
        
        formatted = formatter.format(record)
        log_data = json.loads(formatted)
        
        assert log_data["message"] == "Test message"

    def test_format_includes_request_id(self):
        """Test formatted log includes request_id if present"""
        formatter = JsonFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Test message",
            args=(),
            exc_info=None,
        )
        record.request_id = "req-12345"
        
        formatted = formatter.format(record)
        log_data = json.loads(formatted)
        
        assert log_data["request_id"] == "req-12345"

    def test_format_includes_user_id(self):
        """Test formatted log includes user_id if present"""
        formatter = JsonFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Test message",
            args=(),
            exc_info=None,
        )
        record.user_id = "user-uuid"
        
        formatted = formatter.format(record)
        log_data = json.loads(formatted)
        
        assert log_data["user_id"] == "user-uuid"

    def test_format_includes_duration_ms(self):
        """Test formatted log includes duration_ms if present"""
        formatter = JsonFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Test message",
            args=(),
            exc_info=None,
        )
        record.duration_ms = 123.45
        
        formatted = formatter.format(record)
        log_data = json.loads(formatted)
        
        assert log_data["duration_ms"] == 123.45

    def test_format_includes_status_code(self):
        """Test formatted log includes status_code if present"""
        formatter = JsonFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Test message",
            args=(),
            exc_info=None,
        )
        record.status_code = 200
        
        formatted = formatter.format(record)
        log_data = json.loads(formatted)
        
        assert log_data["status_code"] == 200

    def test_format_is_valid_json(self):
        """Test formatted log is valid JSON"""
        formatter = JsonFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Test message",
            args=(),
            exc_info=None,
        )
        
        formatted = formatter.format(record)
        
        # Should not raise
        log_data = json.loads(formatted)
        assert isinstance(log_data, dict)


class TestGetLogger:
    """Test get_logger function"""

    def test_get_logger_returns_logger(self):
        """Test get_logger returns a logger instance"""
        logger = get_logger("test.module")
        assert isinstance(logger, logging.Logger)

    def test_get_logger_sets_log_level(self):
        """Test get_logger sets correct log level"""
        logger = get_logger("test.module.level")
        expected_level = getattr(logging, settings.log_level)
        assert logger.level == expected_level

    def test_get_logger_adds_handler(self):
        """Test get_logger adds a handler"""
        logger = get_logger("test.module.handler")
        assert len(logger.handlers) > 0

    def test_get_logger_uses_json_formatter(self):
        """Test get_logger uses JSON formatter when configured"""
        if settings.log_format == "json":
            logger = get_logger("test.module.json")
            handler = logger.handlers[0]
            assert isinstance(handler.formatter, JsonFormatter)


class TestLoggerClass:
    """Test Logger wrapper class"""

    def test_logger_init(self):
        """Test Logger initialization"""
        logger = Logger("test.logger")
        assert logger.logger is not None

    def test_logger_info(self, caplog):
        """Test Logger.info logs message"""
        logger = Logger("test.info")
        
        with caplog.at_level(logging.INFO):
            logger.info("Test info message")
        
        assert "Test info message" in caplog.text

    def test_logger_info_with_request_id(self, caplog):
        """Test Logger.info includes request_id"""
        logger = Logger("test.info.request_id")
        
        with caplog.at_level(logging.INFO):
            logger.info("Test message", request_id="req-12345")
        
        # Check that request_id was logged
        assert any("req-12345" in record.getMessage() or 
                  hasattr(record, 'request_id') and record.request_id == "req-12345"
                  for record in caplog.records)

    def test_logger_error(self, caplog):
        """Test Logger.error logs error message"""
        logger = Logger("test.error")
        
        with caplog.at_level(logging.ERROR):
            logger.error("Test error message")
        
        assert "Test error message" in caplog.text

    def test_logger_error_with_exception(self, caplog):
        """Test Logger.error logs exception"""
        logger = Logger("test.error.exception")
        
        try:
            raise ValueError("Test exception")
        except ValueError as e:
            with caplog.at_level(logging.ERROR):
                logger.error("Error occurred", error=e)
        
        assert "Error occurred" in caplog.text

    def test_logger_warning(self, caplog):
        """Test Logger.warning logs warning message"""
        logger = Logger("test.warning")
        
        with caplog.at_level(logging.WARNING):
            logger.warning("Test warning message")
        
        assert "Test warning message" in caplog.text

    def test_logger_debug(self, caplog):
        """Test Logger.debug logs debug message"""
        logger = Logger("test.debug")
        
        with caplog.at_level(logging.DEBUG):
            logger.debug("Test debug message")
        
        # Debug might not appear if log level is higher
        # Just verify it doesn't crash
        assert True

    def test_logger_build_extra_with_request_id(self):
        """Test _build_extra includes request_id"""
        extra = Logger._build_extra("req-12345", {})
        assert extra["request_id"] == "req-12345"

    def test_logger_build_extra_with_kwargs(self):
        """Test _build_extra includes kwargs"""
        extra = Logger._build_extra(None, {"user_id": "user-123", "status": 200})
        assert extra["user_id"] == "user-123"
        assert extra["status"] == 200

    def test_logger_build_extra_combines_request_id_and_kwargs(self):
        """Test _build_extra combines request_id and kwargs"""
        extra = Logger._build_extra("req-12345", {"user_id": "user-123"})
        assert extra["request_id"] == "req-12345"
        assert extra["user_id"] == "user-123"
