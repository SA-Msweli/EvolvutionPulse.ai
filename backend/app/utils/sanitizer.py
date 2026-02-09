"""Input sanitization utilities to prevent injection attacks"""

import re
import html
from typing import Any, Optional, Dict, List
from urllib.parse import quote


class InputSanitizer:
    """Sanitize user inputs to prevent injection attacks"""

    # SQL injection patterns
    SQL_INJECTION_PATTERNS = [
        r"(\b(UNION|SELECT|INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|EXEC|EXECUTE|SCRIPT)\b)",
        r"(--|#|/\*|\*/)",
        r"(;|\||&&)",
    ]

    # XSS patterns
    XSS_PATTERNS = [
        r"<script[^>]*>.*?</script>",
        r"javascript:",
        r"on\w+\s*=",
        r"<iframe[^>]*>",
        r"<object[^>]*>",
        r"<embed[^>]*>",
    ]

    # Command injection patterns
    COMMAND_INJECTION_PATTERNS = [
        r"[;&|`$(){}[\]<>]",
    ]

    @staticmethod
    def sanitize_string(
        value: str,
        max_length: Optional[int] = None,
        allow_html: bool = False,
    ) -> str:
        """
        Sanitize a string input.

        - Strip leading/trailing whitespace
        - Remove null bytes
        - Escape HTML entities (unless allow_html=True)
        - Optionally truncate to max_length

        Args:
            value: String to sanitize
            max_length: Maximum length (optional)
            allow_html: Whether to allow HTML (default: False)

        Returns:
            Sanitized string
        """
        if not isinstance(value, str):
            return ""

        # Strip whitespace
        value = value.strip()

        # Remove null bytes
        value = value.replace("\x00", "")

        # Remove control characters
        value = "".join(char for char in value if ord(char) >= 32 or char in "\t\n\r")

        # Escape HTML entities unless explicitly allowed
        if not allow_html:
            value = html.escape(value)

        # Truncate if needed
        if max_length and len(value) > max_length:
            value = value[:max_length]

        return value

    @staticmethod
    def sanitize_email(email: str) -> str:
        """
        Sanitize email address.

        - Convert to lowercase
        - Strip whitespace
        - Remove invalid characters

        Args:
            email: Email address to sanitize

        Returns:
            Sanitized email
        """
        if not isinstance(email, str):
            return ""

        email = email.strip().lower()

        # Remove any characters that aren't valid in email
        email = re.sub(r"[^\w\.\-@]", "", email)

        return email

    @staticmethod
    def sanitize_url(url: str, max_length: Optional[int] = None) -> str:
        """
        Sanitize URL.

        - Remove dangerous protocols
        - URL encode special characters
        - Validate URL format

        Args:
            url: URL to sanitize
            max_length: Maximum length (optional)

        Returns:
            Sanitized URL
        """
        if not isinstance(url, str):
            return ""

        url = url.strip()

        # Remove dangerous protocols
        dangerous_protocols = [
            "javascript:",
            "data:",
            "vbscript:",
            "file:",
        ]

        url_lower = url.lower()
        for protocol in dangerous_protocols:
            if url_lower.startswith(protocol):
                return ""

        # URL encode special characters
        url = quote(url, safe=":/?#[]@!$&'()*+,;=")

        # Truncate if needed
        if max_length and len(url) > max_length:
            url = url[:max_length]

        return url

    @staticmethod
    def sanitize_integer(
        value: Any, min_value: Optional[int] = None, max_value: Optional[int] = None
    ) -> Optional[int]:
        """
        Sanitize integer input.

        - Convert to integer
        - Validate range

        Args:
            value: Value to sanitize
            min_value: Minimum allowed value (optional)
            max_value: Maximum allowed value (optional)

        Returns:
            Sanitized integer or None if invalid
        """
        try:
            int_value = int(value)

            if min_value is not None and int_value < min_value:
                return None

            if max_value is not None and int_value > max_value:
                return None

            return int_value
        except (ValueError, TypeError):
            return None

    @staticmethod
    def sanitize_float(
        value: Any, min_value: Optional[float] = None, max_value: Optional[float] = None
    ) -> Optional[float]:
        """
        Sanitize float input.

        - Convert to float
        - Validate range

        Args:
            value: Value to sanitize
            min_value: Minimum allowed value (optional)
            max_value: Maximum allowed value (optional)

        Returns:
            Sanitized float or None if invalid
        """
        try:
            float_value = float(value)

            if min_value is not None and float_value < min_value:
                return None

            if max_value is not None and float_value > max_value:
                return None

            return float_value
        except (ValueError, TypeError):
            return None

    @staticmethod
    def sanitize_boolean(value: Any) -> bool:
        """
        Sanitize boolean input.

        Args:
            value: Value to sanitize

        Returns:
            Boolean value
        """
        if isinstance(value, bool):
            return value

        if isinstance(value, str):
            return value.lower() in ("true", "1", "yes", "on")

        return bool(value)

    @staticmethod
    def sanitize_dict(
        data: Dict[str, Any],
        allowed_keys: Optional[List[str]] = None,
        max_depth: int = 5,
    ) -> Dict[str, Any]:
        """
        Sanitize dictionary input.

        - Remove null bytes from keys and string values
        - Optionally filter to allowed keys
        - Prevent deep nesting

        Args:
            data: Dictionary to sanitize
            allowed_keys: List of allowed keys (optional)
            max_depth: Maximum nesting depth

        Returns:
            Sanitized dictionary
        """
        if not isinstance(data, dict):
            return {}

        if max_depth <= 0:
            return {}

        sanitized = {}

        for key, value in data.items():
            # Skip if key not in allowed list
            if allowed_keys and key not in allowed_keys:
                continue

            # Sanitize key
            if isinstance(key, str):
                key = key.replace("\x00", "")

            # Sanitize value based on type
            if isinstance(value, str):
                sanitized[key] = InputSanitizer.sanitize_string(value)
            elif isinstance(value, dict):
                sanitized[key] = InputSanitizer.sanitize_dict(
                    value,
                    max_depth=max_depth - 1,
                )
            elif isinstance(value, list):
                sanitized[key] = InputSanitizer.sanitize_list(
                    value,
                    max_depth=max_depth - 1,
                )
            else:
                sanitized[key] = value

        return sanitized

    @staticmethod
    def sanitize_list(
        data: List[Any],
        max_depth: int = 5,
    ) -> List[Any]:
        """
        Sanitize list input.

        - Sanitize each element
        - Prevent deep nesting

        Args:
            data: List to sanitize
            max_depth: Maximum nesting depth

        Returns:
            Sanitized list
        """
        if not isinstance(data, list):
            return []

        if max_depth <= 0:
            return []

        sanitized = []

        for item in data:
            if isinstance(item, str):
                sanitized.append(InputSanitizer.sanitize_string(item))
            elif isinstance(item, dict):
                sanitized.append(
                    InputSanitizer.sanitize_dict(
                        item,
                        max_depth=max_depth - 1,
                    )
                )
            elif isinstance(item, list):
                sanitized.append(
                    InputSanitizer.sanitize_list(
                        item,
                        max_depth=max_depth - 1,
                    )
                )
            else:
                sanitized.append(item)

        return sanitized

    @staticmethod
    def check_sql_injection(value: str) -> bool:
        """
        Check if string contains SQL injection patterns.

        Args:
            value: String to check

        Returns:
            True if SQL injection patterns detected, False otherwise
        """
        if not isinstance(value, str):
            return False

        value_upper = value.upper()

        for pattern in InputSanitizer.SQL_INJECTION_PATTERNS:
            if re.search(pattern, value_upper, re.IGNORECASE):
                return True

        return False

    @staticmethod
    def check_xss(value: str) -> bool:
        """
        Check if string contains XSS patterns.

        Args:
            value: String to check

        Returns:
            True if XSS patterns detected, False otherwise
        """
        if not isinstance(value, str):
            return False

        for pattern in InputSanitizer.XSS_PATTERNS:
            if re.search(pattern, value, re.IGNORECASE):
                return True

        return False

    @staticmethod
    def check_command_injection(value: str) -> bool:
        """
        Check if string contains command injection patterns.

        Args:
            value: String to check

        Returns:
            True if command injection patterns detected, False otherwise
        """
        if not isinstance(value, str):
            return False

        for pattern in InputSanitizer.COMMAND_INJECTION_PATTERNS:
            if re.search(pattern, value):
                return True

        return False
