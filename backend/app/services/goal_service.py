"""Goal management service"""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.goal import Goal
from app.repositories.goal_repository import GoalRepository
from app.schemas.goal import GoalCreate, GoalUpdate
from app.utils.validators import (
    sanitize_string,
    validate_goal_category,
    validate_goal_deadline,
    validate_goal_description,
    validate_goal_priority,
    validate_goal_status,
    validate_goal_tags,
    validate_goal_title,
)


class GoalService:
    """Service for goal management operations"""

    def __init__(self, db: AsyncSession):
        """Initialize goal service with database session"""
        self.db = db
        self.goal_repo = GoalRepository(db)

    async def create_goal(
        self,
        user_id: UUID,
        goal_data: GoalCreate,
    ) -> Goal:
        """
        Create a new goal.

        Validates:
        - Title is required and at least 3 characters
        - Deadline is not in the past
        - Category and priority are valid
        - Parent goal exists (if specified)

        Raises:
            ValueError: If validation fails
        """
        # Sanitize inputs
        title = sanitize_string(goal_data.title)
        description = sanitize_string(goal_data.description) if goal_data.description else None
        category = sanitize_string(goal_data.category) if goal_data.category else None

        # Validate title (Requirement 5.1, 5.2)
        is_valid, error_msg = validate_goal_title(title)
        if not is_valid:
            raise ValueError(error_msg)

        # Validate deadline (Requirement 5.3)
        is_valid, error_msg = validate_goal_deadline(goal_data.deadline)
        if not is_valid:
            raise ValueError(error_msg)

        # Validate category (Requirement 5.4)
        is_valid, error_msg = validate_goal_category(category)
        if not is_valid:
            raise ValueError(error_msg)

        # Validate priority (Requirement 5.5)
        is_valid, error_msg = validate_goal_priority(goal_data.priority)
        if not is_valid:
            raise ValueError(error_msg)

        # Validate description
        is_valid, error_msg = validate_goal_description(description)
        if not is_valid:
            raise ValueError(error_msg)

        # Validate tags
        is_valid, error_msg = validate_goal_tags(goal_data.tags)
        if not is_valid:
            raise ValueError(error_msg)

        # Validate parent goal exists if specified
        if goal_data.parent_goal_id:
            parent_goal = await self.goal_repo.get_goal_by_id(goal_data.parent_goal_id)
            if not parent_goal:
                raise ValueError("Parent goal does not exist")
            if parent_goal.user_id != user_id:
                raise ValueError("Parent goal must belong to the same user")

        # Create goal
        goal = await self.goal_repo.create_goal(
            user_id=user_id,
            title=title,
            description=description,
            category=category,
            priority=goal_data.priority,
            deadline=goal_data.deadline,
            parent_goal_id=goal_data.parent_goal_id,
            tags=goal_data.tags or [],
        )

        return goal

    async def get_goal(self, user_id: UUID, goal_id: UUID) -> Optional[Goal]:
        """
        Get a goal by ID.

        Validates:
        - Goal exists
        - Goal belongs to the user

        Raises:
            ValueError: If goal doesn't belong to user
        """
        goal = await self.goal_repo.get_goal_by_id(goal_id)
        if not goal:
            return None

        if goal.user_id != user_id:
            raise ValueError("Goal does not belong to this user")

        return goal

    async def get_user_goals(
        self,
        user_id: UUID,
        skip: int = 0,
        limit: int = 20,
        status: Optional[str] = None,
        category: Optional[str] = None,
        priority: Optional[str] = None,
    ) -> list[Goal]:
        """
        Get user's goals with optional filtering.

        Filters:
        - status: active, completed, archived, abandoned
        - category: goal category
        - priority: high, medium, low
        """
        return await self.goal_repo.get_user_goals(
            user_id=user_id,
            skip=skip,
            limit=limit,
            status=status,
            category=category,
            priority=priority,
        )

    async def count_user_goals(
        self,
        user_id: UUID,
        status: Optional[str] = None,
        category: Optional[str] = None,
    ) -> int:
        """Count user's goals with optional filtering"""
        return await self.goal_repo.count_user_goals(
            user_id=user_id,
            status=status,
            category=category,
        )

    async def update_goal(
        self,
        user_id: UUID,
        goal_id: UUID,
        goal_data: GoalUpdate,
    ) -> Optional[Goal]:
        """
        Update a goal.

        Validates:
        - Goal exists and belongs to user
        - Updated fields are valid
        - Deadline is not in the past
        - Parent goal exists (if updating parent_goal_id)

        Raises:
            ValueError: If validation fails
        """
        # Get goal
        goal = await self.goal_repo.get_goal_by_id(goal_id)
        if not goal:
            return None

        if goal.user_id != user_id:
            raise ValueError("Goal does not belong to this user")

        # Prepare updates
        updates = {}

        # Validate and update title
        if goal_data.title is not None:
            title = sanitize_string(goal_data.title)
            is_valid, error_msg = validate_goal_title(title)
            if not is_valid:
                raise ValueError(error_msg)
            updates["title"] = title

        # Validate and update description
        if goal_data.description is not None:
            description = sanitize_string(goal_data.description)
            is_valid, error_msg = validate_goal_description(description)
            if not is_valid:
                raise ValueError(error_msg)
            updates["description"] = description

        # Validate and update category
        if goal_data.category is not None:
            category = sanitize_string(goal_data.category)
            is_valid, error_msg = validate_goal_category(category)
            if not is_valid:
                raise ValueError(error_msg)
            updates["category"] = category

        # Validate and update status
        if goal_data.status is not None:
            is_valid, error_msg = validate_goal_status(goal_data.status)
            if not is_valid:
                raise ValueError(error_msg)
            updates["status"] = goal_data.status
            # Set completed_at if status is completed
            if goal_data.status == "completed" and not goal.completed_at:
                updates["completed_at"] = datetime.now(timezone.utc)

        # Validate and update priority
        if goal_data.priority is not None:
            is_valid, error_msg = validate_goal_priority(goal_data.priority)
            if not is_valid:
                raise ValueError(error_msg)
            updates["priority"] = goal_data.priority

        # Validate and update deadline
        if goal_data.deadline is not None:
            is_valid, error_msg = validate_goal_deadline(goal_data.deadline)
            if not is_valid:
                raise ValueError(error_msg)
            updates["deadline"] = goal_data.deadline

        # Validate and update parent_goal_id
        if goal_data.parent_goal_id is not None:
            if goal_data.parent_goal_id == goal_id:
                raise ValueError("Goal cannot be its own parent")
            parent_goal = await self.goal_repo.get_goal_by_id(goal_data.parent_goal_id)
            if not parent_goal:
                raise ValueError("Parent goal does not exist")
            if parent_goal.user_id != user_id:
                raise ValueError("Parent goal must belong to the same user")
            updates["parent_goal_id"] = goal_data.parent_goal_id

        # Update tags
        if goal_data.tags is not None:
            is_valid, error_msg = validate_goal_tags(goal_data.tags)
            if not is_valid:
                raise ValueError(error_msg)
            updates["tags"] = goal_data.tags

        # Update completed_at if provided
        if goal_data.completed_at is not None:
            updates["completed_at"] = goal_data.completed_at

        # Update goal
        if updates:
            goal = await self.goal_repo.update_goal(goal_id, updates)

        return goal

    async def delete_goal(self, user_id: UUID, goal_id: UUID) -> bool:
        """
        Soft delete a goal.

        Validates:
        - Goal exists and belongs to user

        Raises:
            ValueError: If goal doesn't belong to user
        """
        goal = await self.goal_repo.get_goal_by_id(goal_id)
        if not goal:
            return False

        if goal.user_id != user_id:
            raise ValueError("Goal does not belong to this user")

        return await self.goal_repo.delete_goal(goal_id)

    async def archive_goal(self, user_id: UUID, goal_id: UUID) -> Optional[Goal]:
        """
        Archive a goal (move to archived status).

        Validates:
        - Goal exists and belongs to user
        """
        goal = await self.goal_repo.get_goal_by_id(goal_id)
        if not goal:
            return None

        if goal.user_id != user_id:
            raise ValueError("Goal does not belong to this user")

        return await self.goal_repo.update_goal(
            goal_id,
            {"status": "archived"},
        )

    async def search_goals(
        self,
        user_id: UUID,
        query: str,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Goal]:
        """
        Search goals by title or description.

        Returns:
        - Goals matching the search query
        - Sorted by relevance (created_at descending)
        """
        if not query or len(query.strip()) == 0:
            return []

        query = sanitize_string(query)
        return await self.goal_repo.search_goals(
            user_id=user_id,
            query=query,
            skip=skip,
            limit=limit,
        )

    async def get_goals_by_tag(
        self,
        user_id: UUID,
        tag: str,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Goal]:
        """
        Get goals by tag.

        Returns:
        - Goals with the specified tag
        """
        tag = sanitize_string(tag)
        return await self.goal_repo.get_goals_by_tag(
            user_id=user_id,
            tag=tag,
            skip=skip,
            limit=limit,
        )

    async def get_child_goals(
        self,
        user_id: UUID,
        parent_goal_id: UUID,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Goal]:
        """
        Get all child goals for a parent goal.

        Validates:
        - Parent goal exists and belongs to user

        Returns:
        - List of child goals sorted by priority and deadline
        """
        # Verify parent goal exists and belongs to user
        parent_goal = await self.goal_repo.get_goal_by_id(parent_goal_id)
        if not parent_goal:
            raise ValueError("Parent goal does not exist")
        if parent_goal.user_id != user_id:
            raise ValueError("Parent goal does not belong to this user")

        return await self.goal_repo.get_child_goals(
            user_id=user_id,
            parent_goal_id=parent_goal_id,
            skip=skip,
            limit=limit,
        )

    async def count_child_goals(
        self,
        user_id: UUID,
        parent_goal_id: UUID,
    ) -> int:
        """Count child goals for a parent goal"""
        # Verify parent goal exists and belongs to user
        parent_goal = await self.goal_repo.get_goal_by_id(parent_goal_id)
        if not parent_goal:
            raise ValueError("Parent goal does not exist")
        if parent_goal.user_id != user_id:
            raise ValueError("Parent goal does not belong to this user")

        return await self.goal_repo.count_child_goals(
            user_id=user_id,
            parent_goal_id=parent_goal_id,
        )

    async def get_parent_goal(
        self,
        user_id: UUID,
        goal_id: UUID,
    ) -> Optional[Goal]:
        """
        Get the parent goal for a given goal.

        Validates:
        - Goal exists and belongs to user

        Returns:
        - Parent goal if it exists, None otherwise
        """
        # Verify goal exists and belongs to user
        goal = await self.goal_repo.get_goal_by_id(goal_id)
        if not goal:
            return None
        if goal.user_id != user_id:
            raise ValueError("Goal does not belong to this user")

        return await self.goal_repo.get_parent_goal(user_id=user_id, goal_id=goal_id)

    async def get_goal_hierarchy(
        self,
        user_id: UUID,
        goal_id: UUID,
    ) -> dict:
        """
        Get the complete hierarchy for a goal.

        Returns:
        - Dictionary with:
          - goal: The goal itself
          - parent_chain: List of all ancestor goals (from root to immediate parent)
          - children: List of direct child goals

        Validates:
        - Goal exists and belongs to user
        """
        # Verify goal exists and belongs to user
        goal = await self.goal_repo.get_goal_by_id(goal_id)
        if not goal:
            return {}
        if goal.user_id != user_id:
            raise ValueError("Goal does not belong to this user")

        return await self.goal_repo.get_goal_hierarchy(user_id=user_id, goal_id=goal_id)

    async def get_all_descendants(
        self,
        user_id: UUID,
        goal_id: UUID,
    ) -> list[Goal]:
        """
        Get all descendant goals (recursive) for a given goal.

        Validates:
        - Goal exists and belongs to user

        Returns:
        - List of all descendant goals (children, grandchildren, etc.)
        """
        # Verify goal exists and belongs to user
        goal = await self.goal_repo.get_goal_by_id(goal_id)
        if not goal:
            return []
        if goal.user_id != user_id:
            raise ValueError("Goal does not belong to this user")

        return await self.goal_repo.get_all_descendants(user_id=user_id, goal_id=goal_id)

    async def get_root_goals(
        self,
        user_id: UUID,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Goal]:
        """
        Get all root goals (goals with no parent) for a user.

        Returns:
        - List of root goals sorted by priority and deadline
        """
        return await self.goal_repo.get_root_goals(
            user_id=user_id,
            skip=skip,
            limit=limit,
        )

    async def count_root_goals(
        self,
        user_id: UUID,
    ) -> int:
        """Count root goals (goals with no parent) for a user"""
        return await self.goal_repo.count_root_goals(user_id=user_id)
