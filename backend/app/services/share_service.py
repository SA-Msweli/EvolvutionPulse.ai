"""Share service for goal sharing management"""

import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.goal import Goal
from app.models.goal_share import GoalShare
from app.repositories.goal_repository import GoalRepository
from app.repositories.goal_share_repository import GoalShareRepository


class ShareService:
    """Service for managing goal sharing"""

    def __init__(self, db: AsyncSession):
        """Initialize share service with database session"""
        self.db = db
        self.goal_repo = GoalRepository(db)
        self.share_repo = GoalShareRepository(db)

    async def share_goal(
        self,
        goal_id: UUID,
        user_id: UUID,
        permissions: str = "read",
        shared_with_user_id: Optional[UUID] = None,
        expires_in_days: Optional[int] = None,
    ) -> GoalShare:
        """
        Share a goal with another user or create a public share link.

        Creates a share link that allows others to access the goal with specified permissions.
        The share link is unique and can be used to access the goal without authentication.

        Args:
            goal_id: ID of the goal to share
            user_id: ID of the user sharing the goal (must be goal owner)
            permissions: Permission level ('read' or 'read-write')
            shared_with_user_id: Optional ID of specific user to share with
            expires_in_days: Optional number of days until share expires

        Returns:
            Created GoalShare object with share token

        Raises:
            ValueError: If goal not found or user is not goal owner
            ValueError: If permissions are invalid

        Validates:
            - Goal exists and belongs to user
            - Permissions are valid ('read' or 'read-write')
            - User is goal owner

        Requirement: 10.1, 10.2
        """
        # Validate goal exists and belongs to user
        goal = await self.goal_repo.get_goal_by_id(goal_id)
        if not goal:
            raise ValueError(f"Goal {goal_id} not found")
        if goal.user_id != user_id:
            raise ValueError("User is not the goal owner")

        # Validate permissions
        valid_permissions = {"read", "read-write"}
        if permissions not in valid_permissions:
            raise ValueError(f"Invalid permissions: {permissions}")

        # Generate unique share token
        share_token = secrets.token_urlsafe(32)

        # Calculate expiration if specified
        expires_at = None
        if expires_in_days:
            expires_at = datetime.now(timezone.utc) + timedelta(days=expires_in_days)

        # Create share
        share = await self.share_repo.create_share(
            goal_id=goal_id,
            shared_by_user_id=user_id,
            permissions=permissions,
            share_token=share_token,
            shared_with_user_id=shared_with_user_id,
            expires_at=expires_at,
        )

        return share

    async def get_shared_goal(
        self,
        share_token: str,
    ) -> Optional[Goal]:
        """
        Access a shared goal using a share token.

        Retrieves the goal associated with a share token if the share is valid
        and not expired.

        Args:
            share_token: Share token to access the goal

        Returns:
            Goal object if share is valid, None otherwise

        Validates:
            - Share token exists
            - Share is not expired
            - Goal exists

        Requirement: 10.3
        """
        # Get share by token
        share = await self.share_repo.get_share_by_token(share_token)
        if not share:
            return None

        # Check if share is expired
        if await self.share_repo.is_share_expired(share):
            return None

        # Get goal
        goal = await self.goal_repo.get_goal_by_id(share.goal_id)
        return goal

    async def revoke_share(
        self,
        share_id: UUID,
        user_id: UUID,
    ) -> bool:
        """
        Revoke a goal share.

        Removes access to a shared goal. Only the user who created the share
        can revoke it.

        Args:
            share_id: ID of the share to revoke
            user_id: ID of the user revoking the share (must be share creator)

        Returns:
            True if share was revoked, False if share not found

        Raises:
            ValueError: If user is not the share creator

        Validates:
            - Share exists
            - User is share creator

        Requirement: 10.5
        """
        # Get share
        share = await self.share_repo.get_share_by_id(share_id)
        if not share:
            return False

        # Verify user is share creator
        if share.shared_by_user_id != user_id:
            raise ValueError("User is not the share creator")

        # Delete share
        return await self.share_repo.delete_share(share_id)

    async def get_goal_shares(
        self,
        goal_id: UUID,
        user_id: UUID,
    ) -> list[GoalShare]:
        """
        Get all shares for a goal.

        Returns all shares for a goal. Only the goal owner can view shares.

        Args:
            goal_id: ID of the goal
            user_id: ID of the user requesting shares (must be goal owner)

        Returns:
            List of GoalShare objects

        Raises:
            ValueError: If user is not the goal owner

        Requirement: 10.1
        """
        # Verify user is goal owner
        goal = await self.goal_repo.get_goal_by_id(goal_id)
        if not goal:
            raise ValueError(f"Goal {goal_id} not found")
        if goal.user_id != user_id:
            raise ValueError("User is not the goal owner")

        # Get shares
        return await self.share_repo.get_goal_shares(goal_id)

    async def get_user_shares(self, user_id: UUID) -> list[GoalShare]:
        """
        Get all shares created by a user.

        Returns all shares created by the user.

        Args:
            user_id: ID of the user

        Returns:
            List of GoalShare objects
        """
        return await self.share_repo.get_user_shares(user_id)

    async def check_share_permission(
        self,
        share_token: str,
        permission_required: str = "read",
    ) -> bool:
        """
        Check if a share has required permission.

        Validates that a share token has the required permission level.

        Args:
            share_token: Share token to check
            permission_required: Required permission level ('read' or 'read-write')

        Returns:
            True if share has required permission, False otherwise

        Validates:
            - Share exists
            - Share is not expired
            - Share has required permission

        Requirement: 10.2, 10.3
        """
        # Get share
        share = await self.share_repo.get_share_by_token(share_token)
        if not share:
            return False

        # Check if expired
        if await self.share_repo.is_share_expired(share):
            return False

        # Check permission
        if permission_required == "read":
            return share.permissions in {"read", "read-write"}
        elif permission_required == "read-write":
            return share.permissions == "read-write"

        return False
