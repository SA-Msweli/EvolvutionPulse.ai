"""Search service for goal management"""

from typing import Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.goal import Goal
from app.repositories.goal_repository import GoalRepository
from app.utils.validators import sanitize_string


class SearchService:
    """Service for searching and filtering goals"""

    def __init__(self, db: AsyncSession):
        """Initialize search service with database session"""
        self.db = db
        self.goal_repo = GoalRepository(db)

    async def search_goals(
        self,
        user_id: UUID,
        query: str,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Goal]:
        """
        Search goals by title or description.

        Performs full-text search across goal titles and descriptions.
        Returns results sorted by relevance (created_at descending).

        Args:
            user_id: User ID to search goals for
            query: Search query string
            skip: Number of results to skip (pagination)
            limit: Maximum number of results to return

        Returns:
            List of goals matching the search query

        Validates:
            - Query is not empty
            - Query is sanitized

        Requirement: 7.1, 7.2, 7.3, 7.4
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

    async def filter_goals(
        self,
        user_id: UUID,
        status: Optional[str] = None,
        category: Optional[str] = None,
        priority: Optional[str] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Goal]:
        """
        Filter goals by status, category, and priority.

        Returns goals matching all specified filters.
        Results are sorted by priority (descending) and deadline (ascending).

        Args:
            user_id: User ID to filter goals for
            status: Goal status filter (active, completed, archived, abandoned)
            category: Goal category filter
            priority: Goal priority filter (high, medium, low)
            skip: Number of results to skip (pagination)
            limit: Maximum number of results to return

        Returns:
            List of goals matching the filters

        Requirement: 7.1, 7.2, 7.3, 7.4
        """
        return await self.goal_repo.get_user_goals(
            user_id=user_id,
            skip=skip,
            limit=limit,
            status=status,
            category=category,
            priority=priority,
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

        Returns all goals with the specified tag.
        Results are sorted by created_at (descending).

        Args:
            user_id: User ID to get goals for
            tag: Tag to filter by
            skip: Number of results to skip (pagination)
            limit: Maximum number of results to return

        Returns:
            List of goals with the specified tag

        Validates:
            - Tag is not empty
            - Tag is sanitized

        Requirement: 7.5
        """
        if not tag or len(tag.strip()) == 0:
            return []

        tag = sanitize_string(tag)
        return await self.goal_repo.get_goals_by_tag(
            user_id=user_id,
            tag=tag,
            skip=skip,
            limit=limit,
        )

    async def count_search_results(
        self,
        user_id: UUID,
        query: str,
    ) -> int:
        """
        Count search results for a query.

        Args:
            user_id: User ID to search goals for
            query: Search query string

        Returns:
            Number of goals matching the search query
        """
        if not query or len(query.strip()) == 0:
            return 0

        query = sanitize_string(query)
        return await self.goal_repo.count_search_results(
            user_id=user_id,
            query=query,
        )

    async def count_filtered_goals(
        self,
        user_id: UUID,
        status: Optional[str] = None,
        category: Optional[str] = None,
        priority: Optional[str] = None,
    ) -> int:
        """
        Count filtered goals.

        Args:
            user_id: User ID to count goals for
            status: Goal status filter
            category: Goal category filter
            priority: Goal priority filter

        Returns:
            Number of goals matching the filters
        """
        return await self.goal_repo.count_user_goals(
            user_id=user_id,
            status=status,
            category=category,
        )

    async def count_goals_by_tag(
        self,
        user_id: UUID,
        tag: str,
    ) -> int:
        """
        Count goals with a specific tag.

        Args:
            user_id: User ID to count goals for
            tag: Tag to filter by

        Returns:
            Number of goals with the specified tag
        """
        if not tag or len(tag.strip()) == 0:
            return 0

        tag = sanitize_string(tag)
        return await self.goal_repo.count_goals_by_tag(
            user_id=user_id,
            tag=tag,
        )
