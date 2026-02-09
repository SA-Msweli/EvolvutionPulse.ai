"""Input validation utilities"""

import re
from datetime import datetime, timezone
from typing import Optional, Tuple, List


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


def validate_password(password: str) -> Tuple[bool, Optional[str]]:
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


def validate_name(name: str) -> Tuple[bool, Optional[str]]:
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
) -> Tuple[int, int]:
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


# Goal Validation Rules (Requirements 5.1-5.5)


def validate_goal_title(title: str) -> Tuple[bool, Optional[str]]:
    """
    Validate goal title.

    Requirements:
    - Required (not empty)
    - At least 3 characters
    - At most 255 characters

    Returns:
        Tuple of (is_valid, error_message)
    """
    if not title or len(title.strip()) == 0:
        return False, "Goal title is required"

    title = title.strip()

    if len(title) < 3:
        return False, "Goal title must be at least 3 characters long"

    if len(title) > 255:
        return False, "Goal title must be at most 255 characters long"

    return True, None


def validate_goal_deadline(deadline: Optional[datetime]) -> Tuple[bool, Optional[str]]:
    """
    Validate goal deadline.

    Requirements:
    - If provided, must not be in the past
    - Must be a valid datetime

    Returns:
        Tuple of (is_valid, error_message)
    """
    if deadline is None:
        return True, None

    # Ensure deadline has timezone info
    if deadline.tzinfo is None:
        deadline = deadline.replace(tzinfo=timezone.utc)

    now = datetime.now(timezone.utc)

    if deadline < now:
        return False, "Deadline cannot be in the past"

    return True, None


def validate_goal_category(category: Optional[str]) -> Tuple[bool, Optional[str]]:
    """
    Validate goal category.

    Requirements:
    - If provided, must be one of the valid categories
    - Valid categories: health, career, finance, personal, education, fitness, other

    Returns:
        Tuple of (is_valid, error_message)
    """
    if category is None:
        return True, None

    valid_categories = {
        "health",
        "career",
        "finance",
        "personal",
        "education",
        "fitness",
        "other",
    }

    if category not in valid_categories:
        return (
            False,
            f"Invalid category. Must be one of: {', '.join(sorted(valid_categories))}",
        )

    return True, None


def validate_goal_priority(priority: Optional[str]) -> Tuple[bool, Optional[str]]:
    """
    Validate goal priority.

    Requirements:
    - If provided, must be one of the valid priorities
    - Valid priorities: high, medium, low

    Returns:
        Tuple of (is_valid, error_message)
    """
    if priority is None:
        return True, None

    valid_priorities = {"high", "medium", "low"}

    if priority not in valid_priorities:
        return (
            False,
            f"Invalid priority. Must be one of: {', '.join(sorted(valid_priorities))}",
        )

    return True, None


def validate_goal_status(status: Optional[str]) -> Tuple[bool, Optional[str]]:
    """
    Validate goal status.

    Requirements:
    - If provided, must be one of the valid statuses
    - Valid statuses: active, completed, archived, abandoned

    Returns:
        Tuple of (is_valid, error_message)
    """
    if status is None:
        return True, None

    valid_statuses = {"active", "completed", "archived", "abandoned"}

    if status not in valid_statuses:
        return (
            False,
            f"Invalid status. Must be one of: {', '.join(sorted(valid_statuses))}",
        )

    return True, None


def validate_goal_description(description: Optional[str]) -> Tuple[bool, Optional[str]]:
    """
    Validate goal description.

    Requirements:
    - If provided, must be at most 2000 characters
    - Can be empty string

    Returns:
        Tuple of (is_valid, error_message)
    """
    if description is None:
        return True, None

    if len(description) > 2000:
        return False, "Goal description must be at most 2000 characters long"

    return True, None


def validate_goal_tags(tags: Optional[List[str]]) -> Tuple[bool, Optional[str]]:
    """
    Validate goal tags.

    Requirements:
    - If provided, must be a list
    - Each tag must be 1-50 characters
    - Maximum 10 tags per goal

    Returns:
        Tuple of (is_valid, error_message)
    """
    if tags is None:
        return True, None

    if not isinstance(tags, list):
        return False, "Tags must be a list"

    if len(tags) > 10:
        return False, "Maximum 10 tags per goal"

    for tag in tags:
        if not isinstance(tag, str):
            return False, "Each tag must be a string"

        if len(tag) < 1 or len(tag) > 50:
            return False, "Each tag must be 1-50 characters long"

    return True, None



# Task Validation Rules (Requirements 1.1-1.5, 2.1-2.5, 3.1-3.5, 4.1-4.5, 5.1-5.5)


def validate_task_title(title: str) -> Tuple[bool, Optional[str]]:
    """
    Validate task title.

    Requirements:
    - Required (not empty)
    - At least 1 character
    - At most 255 characters

    Returns:
        Tuple of (is_valid, error_message)
    """
    if not title or len(title.strip()) == 0:
        return False, "Task title is required"

    title = title.strip()

    if len(title) > 255:
        return False, "Task title must be at most 255 characters long"

    return True, None


def validate_task_priority(priority: Optional[str]) -> Tuple[bool, Optional[str]]:
    """
    Validate task priority.

    Requirements:
    - If provided, must be one of the valid priorities
    - Valid priorities: high, medium, low

    Returns:
        Tuple of (is_valid, error_message)
    """
    if priority is None:
        return True, None

    valid_priorities = {"high", "medium", "low"}

    if priority not in valid_priorities:
        return (
            False,
            f"Invalid priority. Must be one of: {', '.join(sorted(valid_priorities))}",
        )

    return True, None


def validate_task_status(status: Optional[str]) -> Tuple[bool, Optional[str]]:
    """
    Validate task status.

    Requirements:
    - If provided, must be one of the valid statuses
    - Valid statuses: pending, in_progress, completed, skipped

    Returns:
        Tuple of (is_valid, error_message)
    """
    if status is None:
        return True, None

    valid_statuses = {"pending", "in_progress", "completed", "skipped"}

    if status not in valid_statuses:
        return (
            False,
            f"Invalid status. Must be one of: {', '.join(sorted(valid_statuses))}",
        )

    return True, None


def validate_task_due_date(due_date: Optional[datetime]) -> Tuple[bool, Optional[str]]:
    """
    Validate task due date.

    Requirements:
    - If provided, must not be in the past
    - Must be a valid datetime

    Returns:
        Tuple of (is_valid, error_message)
    """
    if due_date is None:
        return True, None

    # Ensure due_date has timezone info
    if due_date.tzinfo is None:
        due_date = due_date.replace(tzinfo=timezone.utc)

    now = datetime.now(timezone.utc)

    if due_date < now:
        return False, "Due date cannot be in the past"

    return True, None


def validate_task_description(description: Optional[str]) -> Tuple[bool, Optional[str]]:
    """
    Validate task description.

    Requirements:
    - If provided, must be at most 5000 characters
    - Can be empty string

    Returns:
        Tuple of (is_valid, error_message)
    """
    if description is None:
        return True, None

    if len(description) > 5000:
        return False, "Task description must be at most 5000 characters long"

    return True, None
