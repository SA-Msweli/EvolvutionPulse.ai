"""Input validation utilities"""

import re
from typing import Optional


class ValidationError(Exception):
    """Validation error exception"""

    def __init__(self, field: str, message: str):
        self.field = field
        self.message = message
        super().__init__(f"{field}: {message}")


def validate_email(email: str) -> bool:
    """Validate email format"""
    pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    return bool(re.match(pattern, email))


def validate_password(password: str) -> tuple[bool, Optional[str]]:
    """
    Validate password strength.
    
    Requirements:
    - At least 8 characters
    - At least one uppercase letter
    - At least one lowercase letter
    - At least one digit
    - At least one special character
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    if len(password) < 8:
        return False, "Password must be at least 8 characters long"

    if not re.search(r"[A-Z]", password):
        return False, "Password must contain at least one uppercase letter"

    if not re.search(r"[a-z]", password):
        return False, "Password must contain at least one lowercase letter"

    if not re.search(r"\d", password):
        return False, "Password must contain at least one digit"

    if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
        return False, "Password must contain at least one special character"

    return True, None


def validate_name(name: str) -> tuple[bool, Optional[str]]:
    """
    Validate user name.
    
    Requirements:
    - At least 2 characters
    - At most 255 characters
    - Only letters, spaces, hyphens, and apostrophes
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    if len(name) < 2:
        return False, "Name must be at least 2 characters long"

    if len(name) > 255:
        return False, "Name must be at most 255 characters long"

    if not re.match(r"^[a-zA-Z\s\-']+$", name):
        return False, "Name can only contain letters, spaces, hyphens, and apostrophes"

    return True, None


def sanitize_string(value: str, max_length: Optional[int] = None) -> str:
    """
    Sanitize string input.
    
    - Strip leading/trailing whitespace
    - Remove null bytes
    - Optionally truncate to max_length
    """
    value = value.strip()
    value = value.replace("\x00", "")

    if max_length and len(value) > max_length:
        value = value[:max_length]

    return value


def validate_pagination(
    page: Optional[int] = None,
    page_size: Optional[int] = None,
) -> tuple[int, int]:
    """
    Validate and normalize pagination parameters.
    
    Returns:
        Tuple of (page, page_size)
    """
    page = page or 1
    page_size = page_size or 20

    if page < 1:
        page = 1

    if page_size < 1:
        page_size = 1
    elif page_size > 100:
        page_size = 100

    return page, page_size
