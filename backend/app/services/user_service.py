"""User management service"""

from typing import Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.services.email_service import EmailService
from app.utils.validators import (
    validate_email,
    validate_password,
    validate_name,
    sanitize_string,
)


class UserService:
    """Service for user management operations"""

    def __init__(self, db: AsyncSession):
        """Initialize user service with database session"""
        self.db = db
        self.user_repo = UserRepository(db)
        self.email_service = EmailService()

    async def create_user(
        self,
        email: str,
        password: str,
        name: str,
    ) -> User:
        """
        Create a new user account.

        Validates:
        - Email format and uniqueness
        - Password strength requirements
        - Name format

        Raises:
            ValueError: If validation fails
        """
        # Sanitize inputs
        email = sanitize_string(email).lower()
        name = sanitize_string(name)

        # Validate email format
        if not validate_email(email):
            raise ValueError("Invalid email format")

        # Check if email already exists
        existing_user = await self.user_repo.get_user_by_email(email)
        if existing_user:
            raise ValueError("Email already registered")

        # Validate password strength
        is_valid, error_msg = validate_password(password)
        if not is_valid:
            raise ValueError(error_msg)

        # Validate name
        is_valid, error_msg = validate_name(name)
        if not is_valid:
            raise ValueError(error_msg)

        # Hash password
        password_hash = hash_password(password)

        # Create user
        user = await self.user_repo.create_user(
            email=email,
            password_hash=password_hash,
            name=name,
        )

        # Generate verification token (simple UUID-based token for now)
        # In production, this should be a secure token with expiration
        verification_token = str(user.id)

        # Send verification email
        await self.email_service.send_verification_email(user.id, user.email, verification_token)

        return user

    async def get_user_by_id(self, user_id: UUID) -> Optional[User]:
        """Get user by ID"""
        return await self.user_repo.get_user_by_id(user_id)

    async def get_user_by_email(self, email: str) -> Optional[User]:
        """Get user by email"""
        email = sanitize_string(email).lower()
        return await self.user_repo.get_user_by_email(email)

    async def update_user(
        self,
        user_id: UUID,
        name: Optional[str] = None,
        email: Optional[str] = None,
    ) -> Optional[User]:
        """
        Update user profile.

        Validates:
        - Email uniqueness (if updating email)
        - Name format (if updating name)

        Raises:
            ValueError: If validation fails
        """
        # Get user
        user = await self.user_repo.get_user_by_id(user_id)
        if not user:
            return None

        updates = {}

        # Validate and update name
        if name is not None:
            name = sanitize_string(name)
            is_valid, error_msg = validate_name(name)
            if not is_valid:
                raise ValueError(error_msg)
            updates["name"] = name

        # Validate and update email
        if email is not None:
            email = sanitize_string(email).lower()
            if not validate_email(email):
                raise ValueError("Invalid email format")

            # Check if email is already taken by another user
            existing_user = await self.user_repo.get_user_by_email(email)
            if existing_user and existing_user.id != user_id:
                raise ValueError("Email already registered")

            updates["email"] = email
            updates["email_verified"] = False

        # Update user
        if updates:
            user = await self.user_repo.update_user(user_id, updates)

            # Send verification email if email was changed
            if "email" in updates:
                verification_token = str(user.id)
                await self.email_service.send_verification_email(user.id, user.email, verification_token)

        return user

    async def delete_user(self, user_id: UUID) -> bool:
        """Soft delete a user account"""
        return await self.user_repo.delete_user(user_id)

    async def verify_email(self, user_id: UUID) -> bool:
        """Mark user's email as verified"""
        return await self.user_repo.verify_email(user_id)

    async def get_all_users(
        self,
        skip: int = 0,
        limit: int = 20,
    ) -> list[User]:
        """Get all users with pagination"""
        return await self.user_repo.get_all_users(skip=skip, limit=limit)

    async def count_users(self) -> int:
        """Count all users"""
        return await self.user_repo.count_users()
