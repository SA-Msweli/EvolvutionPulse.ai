"""Unit tests for security features"""

import pytest
from unittest.mock import Mock, patch, AsyncMock
from fastapi import Request, Response
from fastapi.testclient import TestClient

from app.utils.sanitizer import InputSanitizer
from app.utils.session_manager import SessionManager
from app.middleware.csrf_protection import CSRFProtectionMiddleware


class TestInputSanitizer:
    """Test input sanitization"""

    def test_sanitize_string_removes_null_bytes(self):
        """Test sanitize_string removes null bytes"""
        input_str = "hello\x00world"
        result = InputSanitizer.sanitize_string(input_str)
        assert "\x00" not in result
        assert "helloworld" in result

    def test_sanitize_string_strips_whitespace(self):
        """Test sanitize_string strips leading/trailing whitespace"""
        input_str = "  hello world  "
        result = InputSanitizer.sanitize_string(input_str)
        assert result == "hello world"

    def test_sanitize_string_escapes_html(self):
        """Test sanitize_string escapes HTML by default"""
        input_str = "<script>alert('xss')</script>"
        result = InputSanitizer.sanitize_string(input_str)
        assert "<script>" not in result
        assert "&lt;script&gt;" in result

    def test_sanitize_string_allows_html_when_specified(self):
        """Test sanitize_string allows HTML when allow_html=True"""
        input_str = "<b>bold</b>"
        result = InputSanitizer.sanitize_string(input_str, allow_html=True)
        assert "<b>bold</b>" in result

    def test_sanitize_string_truncates_to_max_length(self):
        """Test sanitize_string truncates to max_length"""
        input_str = "hello world"
        result = InputSanitizer.sanitize_string(input_str, max_length=5)
        assert len(result) == 5
        assert result == "hello"

    def test_sanitize_email_converts_to_lowercase(self):
        """Test sanitize_email converts to lowercase"""
        email = "Test@Example.COM"
        result = InputSanitizer.sanitize_email(email)
        assert result == "test@example.com"

    def test_sanitize_email_removes_invalid_characters(self):
        """Test sanitize_email removes invalid characters"""
        email = "test<script>@example.com"
        result = InputSanitizer.sanitize_email(email)
        assert "<script>" not in result
        assert "test" in result

    def test_sanitize_url_removes_javascript_protocol(self):
        """Test sanitize_url removes javascript: protocol"""
        url = "javascript:alert('xss')"
        result = InputSanitizer.sanitize_url(url)
        assert result == ""

    def test_sanitize_url_removes_data_protocol(self):
        """Test sanitize_url removes data: protocol"""
        url = "data:text/html,<script>alert('xss')</script>"
        result = InputSanitizer.sanitize_url(url)
        assert result == ""

    def test_sanitize_url_allows_http_protocol(self):
        """Test sanitize_url allows http protocol"""
        url = "http://example.com"
        result = InputSanitizer.sanitize_url(url)
        assert "http://example.com" in result

    def test_sanitize_integer_converts_to_int(self):
        """Test sanitize_integer converts to integer"""
        result = InputSanitizer.sanitize_integer("42")
        assert result == 42
        assert isinstance(result, int)

    def test_sanitize_integer_validates_min_value(self):
        """Test sanitize_integer validates minimum value"""
        result = InputSanitizer.sanitize_integer("5", min_value=10)
        assert result is None

    def test_sanitize_integer_validates_max_value(self):
        """Test sanitize_integer validates maximum value"""
        result = InputSanitizer.sanitize_integer("50", max_value=40)
        assert result is None

    def test_sanitize_float_converts_to_float(self):
        """Test sanitize_float converts to float"""
        result = InputSanitizer.sanitize_float("3.14")
        assert result == 3.14
        assert isinstance(result, float)

    def test_sanitize_boolean_converts_true_strings(self):
        """Test sanitize_boolean converts true strings"""
        assert InputSanitizer.sanitize_boolean("true") is True
        assert InputSanitizer.sanitize_boolean("1") is True
        assert InputSanitizer.sanitize_boolean("yes") is True
        assert InputSanitizer.sanitize_boolean("on") is True

    def test_sanitize_boolean_converts_false_strings(self):
        """Test sanitize_boolean converts false strings"""
        assert InputSanitizer.sanitize_boolean("false") is False
        assert InputSanitizer.sanitize_boolean("0") is False
        assert InputSanitizer.sanitize_boolean("no") is False

    def test_sanitize_dict_removes_null_bytes_from_values(self):
        """Test sanitize_dict removes null bytes from values"""
        data = {"key": "value\x00with\x00nulls"}
        result = InputSanitizer.sanitize_dict(data)
        assert "\x00" not in result["key"]

    def test_sanitize_dict_filters_to_allowed_keys(self):
        """Test sanitize_dict filters to allowed keys"""
        data = {"allowed": "value", "forbidden": "value"}
        result = InputSanitizer.sanitize_dict(data, allowed_keys=["allowed"])
        assert "allowed" in result
        assert "forbidden" not in result

    def test_sanitize_dict_prevents_deep_nesting(self):
        """Test sanitize_dict prevents deep nesting"""
        data = {"level1": {"level2": {"level3": {"level4": {"level5": "value"}}}}}
        result = InputSanitizer.sanitize_dict(data, max_depth=2)
        # Should truncate at max_depth
        assert "level1" in result

    def test_sanitize_list_sanitizes_elements(self):
        """Test sanitize_list sanitizes list elements"""
        data = ["hello\x00world", "<script>alert</script>"]
        result = InputSanitizer.sanitize_list(data)
        assert "\x00" not in result[0]
        assert "<script>" not in result[1]

    def test_check_sql_injection_detects_union_select(self):
        """Test check_sql_injection detects UNION SELECT"""
        assert InputSanitizer.check_sql_injection("' UNION SELECT * FROM users") is True

    def test_check_sql_injection_detects_drop_table(self):
        """Test check_sql_injection detects DROP TABLE"""
        assert InputSanitizer.check_sql_injection("'; DROP TABLE users; --") is True

    def test_check_sql_injection_allows_normal_text(self):
        """Test check_sql_injection allows normal text"""
        assert InputSanitizer.check_sql_injection("normal user input") is False

    def test_check_xss_detects_script_tag(self):
        """Test check_xss detects script tag"""
        assert InputSanitizer.check_xss("<script>alert('xss')</script>") is True

    def test_check_xss_detects_javascript_protocol(self):
        """Test check_xss detects javascript: protocol"""
        assert InputSanitizer.check_xss("javascript:alert('xss')") is True

    def test_check_xss_detects_event_handler(self):
        """Test check_xss detects event handler"""
        assert InputSanitizer.check_xss("<img onerror=alert('xss')>") is True

    def test_check_xss_allows_normal_text(self):
        """Test check_xss allows normal text"""
        assert InputSanitizer.check_xss("normal user input") is False

    def test_check_command_injection_detects_pipe(self):
        """Test check_command_injection detects pipe"""
        assert InputSanitizer.check_command_injection("command | another") is True

    def test_check_command_injection_detects_semicolon(self):
        """Test check_command_injection detects semicolon"""
        assert InputSanitizer.check_command_injection("command; another") is True

    def test_check_command_injection_allows_normal_text(self):
        """Test check_command_injection allows normal text"""
        assert InputSanitizer.check_command_injection("normal command") is False


class TestSessionManager:
    """Test session management"""

    def test_set_session_cookie_sets_httponly_flag(self):
        """Test set_session_cookie sets httpOnly flag"""
        response = Response()
        SessionManager.set_session_cookie(response, "test_session_id")
        
        # Check that cookie was set
        assert "session_id" in response.headers.get("set-cookie", "")
        # httpOnly should be in the cookie
        assert "httponly" in response.headers.get("set-cookie", "").lower()

    def test_set_session_cookie_sets_secure_flag_in_production(self):
        """Test set_session_cookie sets secure flag in production"""
        with patch("app.utils.session_manager.settings.environment", "production"):
            response = Response()
            SessionManager.set_session_cookie(response, "test_session_id")
            
            # Secure should be in the cookie
            assert "secure" in response.headers.get("set-cookie", "").lower()

    def test_set_session_cookie_sets_samesite_strict(self):
        """Test set_session_cookie sets SameSite=Strict"""
        response = Response()
        SessionManager.set_session_cookie(response, "test_session_id")
        
        # SameSite=Strict should be in the cookie
        assert "samesite=strict" in response.headers.get("set-cookie", "").lower()

    def test_clear_session_cookie_deletes_cookie(self):
        """Test clear_session_cookie deletes the cookie"""
        response = Response()
        SessionManager.clear_session_cookie(response)
        
        # Check that delete-cookie was called
        assert "session_id" in response.headers.get("set-cookie", "")

    def test_get_session_id_returns_session_from_cookies(self):
        """Test get_session_id returns session ID from cookies"""
        request = Mock(spec=Request)
        request.cookies = {"session_id": "test_session_id"}
        
        result = SessionManager.get_session_id(request)
        assert result == "test_session_id"

    def test_get_session_id_returns_none_if_not_found(self):
        """Test get_session_id returns None if not found"""
        request = Mock(spec=Request)
        request.cookies = {}
        
        result = SessionManager.get_session_id(request)
        assert result is None

    def test_validate_session_cookie_returns_true_if_valid(self):
        """Test validate_session_cookie returns True if valid"""
        request = Mock(spec=Request)
        request.cookies = {"session_id": "test_session_id"}
        
        result = SessionManager.validate_session_cookie(request)
        assert result is True

    def test_validate_session_cookie_returns_false_if_missing(self):
        """Test validate_session_cookie returns False if missing"""
        request = Mock(spec=Request)
        request.cookies = {}
        
        result = SessionManager.validate_session_cookie(request)
        assert result is False

    def test_validate_session_cookie_returns_false_if_empty(self):
        """Test validate_session_cookie returns False if empty"""
        request = Mock(spec=Request)
        request.cookies = {"session_id": ""}
        
        result = SessionManager.validate_session_cookie(request)
        assert result is False


class TestCSRFProtection:
    """Test CSRF protection"""

    def test_generate_csrf_token_returns_string(self):
        """Test _generate_csrf_token returns a string"""
        token = CSRFProtectionMiddleware._generate_csrf_token()
        assert isinstance(token, str)
        assert len(token) > 0

    def test_generate_csrf_token_produces_different_tokens(self):
        """Test _generate_csrf_token produces different tokens"""
        token1 = CSRFProtectionMiddleware._generate_csrf_token()
        token2 = CSRFProtectionMiddleware._generate_csrf_token()
        assert token1 != token2

    def test_verify_csrf_token_returns_true_for_matching_tokens(self):
        """Test _verify_csrf_token returns True for matching tokens"""
        token = "test_token"
        result = CSRFProtectionMiddleware._verify_csrf_token(token, token)
        assert result is True

    def test_verify_csrf_token_returns_false_for_different_tokens(self):
        """Test _verify_csrf_token returns False for different tokens"""
        token1 = "token1"
        token2 = "token2"
        result = CSRFProtectionMiddleware._verify_csrf_token(token1, token2)
        assert result is False

    def test_should_skip_csrf_for_auth_endpoints(self):
        """Test _should_skip_csrf returns True for auth endpoints"""
        assert CSRFProtectionMiddleware._should_skip_csrf("/api/v1/auth/login") is True
        assert CSRFProtectionMiddleware._should_skip_csrf("/api/v1/auth/register") is True
        assert CSRFProtectionMiddleware._should_skip_csrf("/api/v1/auth/refresh") is True

    def test_should_skip_csrf_for_health_endpoint(self):
        """Test _should_skip_csrf returns True for health endpoint"""
        assert CSRFProtectionMiddleware._should_skip_csrf("/api/v1/health") is True

    def test_should_skip_csrf_returns_false_for_other_endpoints(self):
        """Test _should_skip_csrf returns False for other endpoints"""
        assert CSRFProtectionMiddleware._should_skip_csrf("/api/v1/goals") is False
        assert CSRFProtectionMiddleware._should_skip_csrf("/api/v1/tasks") is False
