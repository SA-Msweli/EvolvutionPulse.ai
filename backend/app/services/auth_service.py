"""Authentication service for user authentication and session management"""

import hashlib
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

import bcrypt
import jwt
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.user import User
from app.models.session import Session
from app.repositories.session_repository import SessionRepository


class AuthToken:
    """Authentication token response"""

    def __init__(
        self,
        access_token: str,
        token_type: str = "Bearer",
        expires_in: int = 86400,
        refresh_token: Optional[str] = None,
    ):
        """Initialize auth token"""
        self.access_token = access_token
        self.token_type = token_type
        self.expires_in = expires_in
        self.refresh_token = refresh_token

    def to_dict(self) -> dict:
        """Convert to dictionary"""
        result = {
            "access_token": self.access_token,
            "token_type": self.token_type,
            "expires_in": self.expires_in,
        }
        if self.refresh_token:
            result["refresh_token"] = self.refresh_token
        return result


class AuthService:
    """Service for authentication operations"""

    def __init__(self, db: AsyncSession):
        """Initialize auth service with database session"""
        self.db = db
        self.session_repo = SessionRepository(db)

    @staticmethod
    def hash_password(password: str) -> str:
        """Hash a password using bcrypt"""
        salt = bcrypt.gensalt(rounds=settings.bcrypt_rounds)
        return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")

    @staticmethod
    def verify_password(password: str, password_hash: str) -> bool:
        """Verify a password against its hash"""
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))

    def _generate_access_token(self, user_id: UUID) -> str:
        """Generate a JWT access token"""
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(minutes=settings.jwt_access_token_expire_minutes)

        payload = {
            "sub": str(user_id),
            "iat": now,
            "exp": expires_at,
            "type": "access",
        }

        token = jwt.encode(
            payload,
            settings.jwt_secret_key,
            algorithm=settings.jwt_algorithm,
        )
        return token

    def _generate_refresh_token(self, user_id: UUID) -> str:
        """Generate a JWT refresh token"""
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(days=settings.jwt_refresh_token_expire_days)

        payload = {
            "sub": str(user_id),
            "iat": now,
            "exp": expires_at,
            "type": "refresh",
        }

        token = jwt.encode(
            payload,
            settings.jwt_secret_key,
            algorithm=settings.jwt_algorithm,
        )
        return token

    def _hash_token(self, token: str) -> str:
        """Hash a token for storage"""
        return hashlib.sha256(token.encode()).hexdigest()

    async def authenticate(
        self,
        user: User,
        password: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> AuthToken:
        """Authenticate a user and create a session"""
        # Verify password
        if not self.verify_password(password, user.password_hash):
            raise ValueError("Invalid credentials")

        # Generate tokens
        access_token = self._generate_access_token(user.id)
        refresh_token = self._generate_refresh_token(user.id)

        # Create session
        token_hash = self._hash_token(access_token)
        expires_at = datetime.now(timezone.utc) + timedelta(
            minutes=settings.jwt_access_token_expire_minutes
        )

        await self.session_repo.create_session(
            user_id=user.id,
            token_hash=token_hash,
            ip_address=ip_address,
            user_agent=user_agent,
            expires_at=expires_at,
        )

        return AuthToken(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=settings.jwt_access_token_expire_minutes * 60,
        )

    async def validate_token(self, token: str) -> Optional[User]:
        """Validate a JWT token and return the associated user"""
        try:
            # Decode token
            payload = jwt.decode(
                token,
                settings.jwt_secret_key,
                algorithms=[settings.jwt_algorithm],
            )

            # Check token type
            if payload.get("type") != "access":
                return None

            # Get user ID from token
            user_id = UUID(payload.get("sub"))

            # Verify session exists
            token_hash = self._hash_token(token)
            session = await self.session_repo.get_session_by_token_hash(token_hash)

            if not session:
                return None

            # Check if session is expired
            # Handle both naive and aware datetimes
            expires_at = session.expires_at
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)

            if expires_at <= datetime.now(timezone.utc):
                return None

            # Update last activity
            await self.session_repo.update_last_activity(session.id)

            # Return user (in real implementation, would fetch from DB)
            # For now, we return a minimal user object with just the ID
            user = User(id=user_id)
            return user

        except (jwt.InvalidTokenError, jwt.ExpiredSignatureError, ValueError):
            return None

    async def refresh_token(self, refresh_token: str) -> Optional[AuthToken]:
        """Refresh an access token using a refresh token"""
        try:
            # Decode refresh token
            payload = jwt.decode(
                refresh_token,
                settings.jwt_secret_key,
                algorithms=[settings.jwt_algorithm],
            )

            # Check token type
            if payload.get("type") != "refresh":
                return None

            # Get user ID from token
            user_id = UUID(payload.get("sub"))

            # Generate new access token
            access_token = self._generate_access_token(user_id)

            # Create new session
            token_hash = self._hash_token(access_token)
            expires_at = datetime.now(timezone.utc) + timedelta(
                minutes=settings.jwt_access_token_expire_minutes
            )

            await self.session_repo.create_session(
                user_id=user_id,
                token_hash=token_hash,
                ip_address=None,
                user_agent=None,
                expires_at=expires_at,
            )

            return AuthToken(
                access_token=access_token,
                expires_in=settings.jwt_access_token_expire_minutes * 60,
            )

        except (jwt.InvalidTokenError, jwt.ExpiredSignatureError, ValueError):
            return None

    async def logout(self, token: str) -> bool:
        """Logout a user by invalidating their session"""
        try:
            # Decode token to get user ID
            payload = jwt.decode(
                token,
                settings.jwt_secret_key,
                algorithms=[settings.jwt_algorithm],
            )

            # Get session by token hash
            token_hash = self._hash_token(token)
            session = await self.session_repo.get_session_by_token_hash(token_hash)

            if not session:
                return False

            # Delete session
            return await self.session_repo.delete_session(session.id)

        except (jwt.InvalidTokenError, jwt.ExpiredSignatureError, ValueError):
            return False

    async def generate_token(self, user_id: UUID) -> AuthToken:
        """Generate tokens for a user (used for testing or admin operations)"""
        access_token = self._generate_access_token(user_id)
        refresh_token = self._generate_refresh_token(user_id)

        # Create session
        token_hash = self._hash_token(access_token)
        expires_at = datetime.now(timezone.utc) + timedelta(
            minutes=settings.jwt_access_token_expire_minutes
        )

        await self.session_repo.create_session(
            user_id=user_id,
            token_hash=token_hash,
            ip_address=None,
            user_agent=None,
            expires_at=expires_at,
        )

        return AuthToken(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=settings.jwt_access_token_expire_minutes * 60,
        )

    async def verify_email_token(self, token: str) -> Optional[User]:
        """Verify an email verification token and mark email as verified
        
        Currently uses user ID as token (simple implementation).
        In production, should use secure tokens with expiration.
        
        Args:
            token: The verification token (currently user ID or any string)
            
        Returns:
            User object if token is valid, None otherwise
        """
        try:
            # Try to parse token as UUID (currently using user ID as token)
            try:
                user_id = UUID(token)
            except (ValueError, TypeError):
                # If token is not a valid UUID, return None
                # In production, would validate against a token store
                return None
            
            # Get user from database
            from app.repositories.user_repository import UserRepository
            user_repo = UserRepository(self.db)
            user = await user_repo.get_user_by_id(user_id)
            
            if not user:
                return None
            
            # Mark email as verified
            await user_repo.verify_email(user_id)
            
            # Refresh user object to get updated state
            user = await user_repo.get_user_by_id(user_id)
            
            return user
            
        except Exception:
            # Any other error, return None
            return None
