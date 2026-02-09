"""Task share service for task sharing management"""

from typing import Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.task import Task
from app.models.task_share import TaskShare
from app.repositories.task_repository import TaskRepository
from app.repositories.task_share_repository import TaskShareRepository
from app.repositories.user_repository import UserRepository


class TaskShareService:
    """Service for managing task sharing"""

    def __init__(self, db: AsyncSession):
        """Initialize task share service with database session"""
        self.db = db
        self.task_repo = TaskRepository(db)
        self.share_repo = TaskShareRepository(db)
        self.user_repo = UserRepository(db)

    async def share_task(
        self,
        task_id: UUID,
        owner_id: UUID,
        shared_with_id: UUID,
        permission: str = "view",
    ) -> TaskShare:
        """
        Share a task with another user.

        Creates a share that allows another user to access the task with specified permissions.

        Args:
            task_id: ID of the task to share
            owner_id: ID of the user sharing the task (must be task owner)
            shared_with_id: ID of the user to share with
            permission: Permission level ('view' or 'edit')

        Returns:
            Created TaskShare object

        Raises:
            ValueError: If task not found, user is not task owner, or permissions are invalid

        Validates:
            - Task exists and belongs to owner
            - Shared user exists
            - Permissions are valid ('view' or 'edit')
            - Owner is not sharing with themselves
            - Share doesn't already exist

        Requirements: 10.1, 10.2
        """
        # Validate task exists and belongs to owner
        task = await self.task_repo.get_task_by_id(task_id)
        if not task:
            raise ValueError(f"Task {task_id} not found")
        if task.user_id != owner_id:
            raise ValueError("User is not the task owner")

        # Validate shared user exists
        shared_user = await self.user_repo.get_user_by_id(shared_with_id)
        if not shared_user:
            raise ValueError(f"User {shared_with_id} not found")

        # Validate owner is not sharing with themselves
        if owner_id == shared_with_id:
            raise ValueError("Cannot share task with yourself")

        # Validate permissions
        valid_permissions = {"view", "edit"}
        if permission not in valid_permissions:
            raise ValueError(f"Invalid permission: {permission}")

        # Check if share already exists
        existing_share = await self.share_repo.get_shared_with_user(task_id, shared_with_id)
        if existing_share:
            raise ValueError("Task is already shared with this user")

        # Create share
        share = await self.share_repo.create_share(
            task_id=task_id,
            owner_id=owner_id,
            shared_with_id=shared_with_id,
            permission=permission,
        )

        return share

    async def get_shared_task(
        self,
        task_id: UUID,
        user_id: UUID,
    ) -> Optional[Task]:
        """
        Access a shared task.

        Retrieves the task if the user has access through sharing.

        Args:
            task_id: ID of the task
            user_id: ID of the user accessing the task

        Returns:
            Task object if user has access, None otherwise

        Validates:
            - Task exists
            - User has access through sharing

        Requirements: 10.3
        """
        # Get task
        task = await self.task_repo.get_task_by_id(task_id)
        if not task:
            return None

        # Check if user has access through sharing
        has_access = await self.share_repo.check_user_has_access(task_id, user_id)
        if not has_access:
            return None

        return task

    async def revoke_share(
        self,
        share_id: UUID,
        owner_id: UUID,
    ) -> bool:
        """
        Revoke a task share.

        Removes access to a shared task. Only the user who created the share
        can revoke it.

        Args:
            share_id: ID of the share to revoke
            owner_id: ID of the user revoking the share (must be share creator)

        Returns:
            True if share was revoked, False if share not found

        Raises:
            ValueError: If user is not the share creator

        Validates:
            - Share exists
            - User is share creator

        Requirements: 10.5
        """
        # Get share
        share = await self.share_repo.get_share_by_id(share_id)
        if not share:
            return False

        # Verify user is share creator
        if share.owner_id != owner_id:
            raise ValueError("User is not the share creator")

        # Delete share
        return await self.share_repo.delete_share(share_id)

    async def get_task_shares(
        self,
        task_id: UUID,
        owner_id: UUID,
    ) -> list[TaskShare]:
        """
        Get all shares for a task.

        Returns all shares for a task. Only the task owner can view shares.

        Args:
            task_id: ID of the task
            owner_id: ID of the user requesting shares (must be task owner)

        Returns:
            List of TaskShare objects

        Raises:
            ValueError: If user is not the task owner

        Requirements: 10.1
        """
        # Verify user is task owner
        task = await self.task_repo.get_task_by_id(task_id)
        if not task:
            raise ValueError(f"Task {task_id} not found")
        if task.user_id != owner_id:
            raise ValueError("User is not the task owner")

        # Get shares
        return await self.share_repo.get_task_shares(task_id)

    async def get_user_shares(self, owner_id: UUID) -> list[TaskShare]:
        """
        Get all shares created by a user.

        Returns all shares created by the user.

        Args:
            owner_id: ID of the user

        Returns:
            List of TaskShare objects
        """
        return await self.share_repo.get_user_shares(owner_id)

    async def check_share_permission(
        self,
        task_id: UUID,
        user_id: UUID,
        permission_required: str = "view",
    ) -> bool:
        """
        Check if a user has required permission for a task.

        Validates that a user has the required permission level for a task.

        Args:
            task_id: ID of the task
            user_id: ID of the user
            permission_required: Required permission level ('view' or 'edit')

        Returns:
            True if user has required permission, False otherwise

        Validates:
            - Task exists
            - User has access through sharing
            - User has required permission

        Requirements: 10.2, 10.3
        """
        # Get task
        task = await self.task_repo.get_task_by_id(task_id)
        if not task:
            return False

        # Check if user is task owner (has all permissions)
        if task.user_id == user_id:
            return True

        # Get user's permission
        user_permission = await self.share_repo.get_user_access_permission(task_id, user_id)
        if not user_permission:
            return False

        # Check permission level
        if permission_required == "view":
            return user_permission in {"view", "edit"}
        elif permission_required == "edit":
            return user_permission == "edit"

        return False

    async def update_share_permission(
        self,
        share_id: UUID,
        owner_id: UUID,
        new_permission: str,
    ) -> Optional[TaskShare]:
        """
        Update the permission level of a share.

        Changes the permission level for a shared task. Only the share creator
        can update permissions.

        Args:
            share_id: ID of the share to update
            owner_id: ID of the user updating the share (must be share creator)
            new_permission: New permission level ('view' or 'edit')

        Returns:
            Updated TaskShare object, or None if share not found

        Raises:
            ValueError: If user is not the share creator or permission is invalid

        Requirements: 10.2
        """
        # Get share
        share = await self.share_repo.get_share_by_id(share_id)
        if not share:
            return None

        # Verify user is share creator
        if share.owner_id != owner_id:
            raise ValueError("User is not the share creator")

        # Validate new permission
        valid_permissions = {"view", "edit"}
        if new_permission not in valid_permissions:
            raise ValueError(f"Invalid permission: {new_permission}")

        # Update permission
        share.permission = new_permission
        await self.db.flush()
        return share

    async def get_users_with_access(self, task_id: UUID) -> list[dict]:
        """
        Get all users who have access to a task through sharing.

        Returns information about all users who have access to a task.

        Args:
            task_id: ID of the task

        Returns:
            List of dicts with user_id and permission

        Requirements: 10.1
        """
        shares = await self.share_repo.get_task_shares(task_id)
        return [
            {
                "user_id": share.shared_with_id,
                "permission": share.permission,
                "shared_at": share.shared_at,
            }
            for share in shares
        ]
