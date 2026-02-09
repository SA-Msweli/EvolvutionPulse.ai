"""Integration tests for user service

These tests use the real Docker PostgreSQL database to validate user operations.
No mocks are used for database operations - all tests validate against actual database state.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse
"""

import pytest
from uuid import uuid4

from app.services.user_service import UserService
from app.utils.database import db_manager


@pytest.fixture(scope="session", autouse=True)
async def initialize_db():
    """Initialize database connection for all tests"""
    try:
        await db_manager.initialize()
        is_healthy = await db_manager.health_check()
        if not is_healthy:
            raise RuntimeError("Database health check failed after initialization")
        yield
        await db_manager.close()
    except Exception as e:
        pytest.skip(f"Database initialization failed. Ensure Docker is running: {e}")


@pytest.fixture
async def db_session():
    """Get a database session for tests"""
    async for session in db_manager.get_session():
        yield session


@pytest.fixture
async def user_service(db_session):
    """Create a user service instance with real database"""
    return UserService(db_session)


class TestUserServiceCreateUser:
    """Test user creation functionality"""

    @pytest.mark.asyncio
    async def test_create_user_with_valid_data(self, user_service):
        """Test creating user with valid data"""
        user = await user_service.create_user(
            email="test@example.com",
            password="TestPassword123!",
            name="Test User",
        )
        
        assert user.id is not None
        assert user.email == "test@example.com"
        assert user.name == "Test User"
        assert user.email_verified is False
        assert user.deleted_at is None

    @pytest.mark.asyncio
    async def test_create_user_email_lowercase(self, user_service):
        """Test email is stored in lowercase"""
        user = await user_service.create_user(
            email="Test@Example.COM",
            password="TestPassword123!",
            name="Test User",
        )
        
        assert user.email == "test@example.com"

    @pytest.mark.asyncio
    async def test_create_user_with_invalid_email(self, user_service):
        """Test creating user with invalid email"""
        with pytest.raises(ValueError, match="Invalid email format"):
            await user_service.create_user(
                email="invalid-email",
                password="TestPassword123!",
                name="Test User",
            )

    @pytest.mark.asyncio
    async def test_create_user_with_duplicate_email(self, user_service):
        """Test creating user with duplicate email"""
        # Create first user
        await user_service.create_user(
            email="test@example.com",
            password="TestPassword123!",
            name="Test User",
        )
        
        # Try to create second user with same email
        with pytest.raises(ValueError, match="Email already registered"):
            await user_service.create_user(
                email="test@example.com",
                password="TestPassword123!",
                name="Another User",
            )

    @pytest.mark.asyncio
    async def test_create_user_with_weak_password(self, user_service):
        """Test creating user with weak password"""
        with pytest.raises(ValueError, match="Password must be at least 8 characters"):
            await user_service.create_user(
                email="test@example.com",
                password="weak",
                name="Test User",
            )

    @pytest.mark.asyncio
    async def test_create_user_password_no_uppercase(self, user_service):
        """Test password validation requires uppercase"""
        with pytest.raises(ValueError, match="uppercase letter"):
            await user_service.create_user(
                email="test@example.com",
                password="testpassword123!",
                name="Test User",
            )

    @pytest.mark.asyncio
    async def test_create_user_password_no_lowercase(self, user_service):
        """Test password validation requires lowercase"""
        with pytest.raises(ValueError, match="lowercase letter"):
            await user_service.create_user(
                email="test@example.com",
                password="TESTPASSWORD123!",
                name="Test User",
            )

    @pytest.mark.asyncio
    async def test_create_user_password_no_digit(self, user_service):
        """Test password validation requires digit"""
        with pytest.raises(ValueError, match="digit"):
            await user_service.create_user(
                email="test@example.com",
                password="TestPassword!",
                name="Test User",
            )

    @pytest.mark.asyncio
    async def test_create_user_password_no_special_char(self, user_service):
        """Test password validation requires special character"""
        with pytest.raises(ValueError, match="special character"):
            await user_service.create_user(
                email="test@example.com",
                password="TestPassword123",
                name="Test User",
            )

    @pytest.mark.asyncio
    async def test_create_user_with_invalid_name(self, user_service):
        """Test creating user with invalid name"""
        with pytest.raises(ValueError, match="at least 2 characters"):
            await user_service.create_user(
                email="test@example.com",
                password="TestPassword123!",
                name="A",
            )

    @pytest.mark.asyncio
    async def test_create_user_with_special_chars_in_name(self, user_service):
        """Test creating user with special characters in name"""
        with pytest.raises(ValueError, match="only contain letters"):
            await user_service.create_user(
                email="test@example.com",
                password="TestPassword123!",
                name="Test@User",
            )

    @pytest.mark.asyncio
    async def test_create_user_password_hashed(self, user_service):
        """Test user password is hashed"""
        user = await user_service.create_user(
            email="test@example.com",
            password="TestPassword123!",
            name="Test User",
        )
        
        # Password should be hashed, not plain text
        assert user.password_hash != "TestPassword123!"
        assert len(user.password_hash) > 20


class TestUserServiceGetUser:
    """Test user retrieval functionality"""

    @pytest.mark.asyncio
    async def test_get_user_by_id(self, user_service):
        """Test getting user by ID"""
        created_user = await user_service.create_user(
            email="test@example.com",
            password="TestPassword123!",
            name="Test User",
        )
        
        user = await user_service.get_user_by_id(created_user.id)
        
        assert user is not None
        assert user.id == created_user.id
        assert user.email == "test@example.com"

    @pytest.mark.asyncio
    async def test_get_user_by_id_not_found(self, user_service):
        """Test getting non-existent user by ID"""
        user = await user_service.get_user_by_id(uuid4())
        assert user is None

    @pytest.mark.asyncio
    async def test_get_user_by_email(self, user_service):
        """Test getting user by email"""
        created_user = await user_service.create_user(
            email="test@example.com",
            password="TestPassword123!",
            name="Test User",
        )
        
        user = await user_service.get_user_by_email("test@example.com")
        
        assert user is not None
        assert user.id == created_user.id
        assert user.email == "test@example.com"

    @pytest.mark.asyncio
    async def test_get_user_by_email_case_insensitive(self, user_service):
        """Test getting user by email is case insensitive"""
        created_user = await user_service.create_user(
            email="test@example.com",
            password="TestPassword123!",
            name="Test User",
        )
        
        user = await user_service.get_user_by_email("TEST@EXAMPLE.COM")
        
        assert user is not None
        assert user.id == created_user.id

    @pytest.mark.asyncio
    async def test_get_user_by_email_not_found(self, user_service):
        """Test getting non-existent user by email"""
        user = await user_service.get_user_by_email("nonexistent@example.com")
        assert user is None

    @pytest.mark.asyncio
    async def test_get_deleted_user_returns_none(self, user_service):
        """Test getting deleted user returns None"""
        created_user = await user_service.create_user(
            email="test@example.com",
            password="TestPassword123!",
            name="Test User",
        )
        
        # Delete user
        await user_service.delete_user(created_user.id)
        
        # Try to get deleted user
        user = await user_service.get_user_by_id(created_user.id)
        assert user is None


class TestUserServiceUpdateUser:
    """Test user update functionality"""

    @pytest.mark.asyncio
    async def test_update_user_name(self, user_service):
        """Test updating user name"""
        created_user = await user_service.create_user(
            email="test@example.com",
            password="TestPassword123!",
            name="Test User",
        )
        
        updated_user = await user_service.update_user(
            created_user.id,
            name="Updated Name",
        )
        
        assert updated_user is not None
        assert updated_user.name == "Updated Name"
        assert updated_user.email == "test@example.com"

    @pytest.mark.asyncio
    async def test_update_user_email(self, user_service):
        """Test updating user email"""
        created_user = await user_service.create_user(
            email="test@example.com",
            password="TestPassword123!",
            name="Test User",
        )
        
        updated_user = await user_service.update_user(
            created_user.id,
            email="newemail@example.com",
        )
        
        assert updated_user is not None
        assert updated_user.email == "newemail@example.com"
        assert updated_user.email_verified is False

    @pytest.mark.asyncio
    async def test_update_user_email_to_duplicate(self, user_service):
        """Test updating user email to duplicate email"""
        # Create two users
        user1 = await user_service.create_user(
            email="test1@example.com",
            password="TestPassword123!",
            name="User One",
        )
        
        await user_service.create_user(
            email="test2@example.com",
            password="TestPassword123!",
            name="User Two",
        )
        
        # Try to update user1 email to user2's email
        with pytest.raises(ValueError, match="Email already registered"):
            await user_service.update_user(
                user1.id,
                email="test2@example.com",
            )

    @pytest.mark.asyncio
    async def test_update_user_with_invalid_name(self, user_service):
        """Test updating user with invalid name"""
        created_user = await user_service.create_user(
            email="test@example.com",
            password="TestPassword123!",
            name="Test User",
        )
        
        with pytest.raises(ValueError, match="at least 2 characters"):
            await user_service.update_user(
                created_user.id,
                name="A",
            )

    @pytest.mark.asyncio
    async def test_update_user_with_invalid_email(self, user_service):
        """Test updating user with invalid email"""
        created_user = await user_service.create_user(
            email="test@example.com",
            password="TestPassword123!",
            name="Test User",
        )
        
        with pytest.raises(ValueError, match="Invalid email format"):
            await user_service.update_user(
                created_user.id,
                email="invalid-email",
            )

    @pytest.mark.asyncio
    async def test_update_nonexistent_user(self, user_service):
        """Test updating non-existent user"""
        result = await user_service.update_user(
            uuid4(),
            name="New Name",
        )
        assert result is None


class TestUserServiceDeleteUser:
    """Test user deletion functionality"""

    @pytest.mark.asyncio
    async def test_delete_user(self, user_service):
        """Test soft deleting user"""
        created_user = await user_service.create_user(
            email="test@example.com",
            password="TestPassword123!",
            name="Test User",
        )
        
        result = await user_service.delete_user(created_user.id)
        
        assert result is True
        
        # Verify user is soft deleted
        user = await user_service.get_user_by_id(created_user.id)
        assert user is None

    @pytest.mark.asyncio
    async def test_delete_nonexistent_user(self, user_service):
        """Test deleting non-existent user"""
        result = await user_service.delete_user(uuid4())
        assert result is False


class TestUserServiceVerifyEmail:
    """Test email verification functionality"""

    @pytest.mark.asyncio
    async def test_verify_email(self, user_service):
        """Test verifying user email"""
        created_user = await user_service.create_user(
            email="test@example.com",
            password="TestPassword123!",
            name="Test User",
        )
        
        assert created_user.email_verified is False
        
        result = await user_service.verify_email(created_user.id)
        
        assert result is True
        
        # Verify email is marked as verified
        user = await user_service.get_user_by_id(created_user.id)
        assert user.email_verified is True

    @pytest.mark.asyncio
    async def test_verify_email_nonexistent_user(self, user_service):
        """Test verifying email for non-existent user"""
        result = await user_service.verify_email(uuid4())
        assert result is False


class TestUserServiceGetAllUsers:
    """Test getting all users"""

    @pytest.mark.asyncio
    async def test_get_all_users(self, user_service):
        """Test getting all users"""
        # Create multiple users
        for i in range(3):
            await user_service.create_user(
                email=f"test{i}@example.com",
                password="TestPassword123!",
                name=f"Test User {chr(65 + i)}",
            )
        
        users = await user_service.get_all_users()
        
        assert len(users) == 3

    @pytest.mark.asyncio
    async def test_get_all_users_pagination(self, user_service):
        """Test getting all users with pagination"""
        # Create 5 users
        for i in range(5):
            await user_service.create_user(
                email=f"test{i}@example.com",
                password="TestPassword123!",
                name=f"Test User {chr(65 + i)}",
            )
        
        # Get first page
        users_page1 = await user_service.get_all_users(skip=0, limit=2)
        assert len(users_page1) == 2
        
        # Get second page
        users_page2 = await user_service.get_all_users(skip=2, limit=2)
        assert len(users_page2) == 2
        
        # Get third page
        users_page3 = await user_service.get_all_users(skip=4, limit=2)
        assert len(users_page3) == 1

    @pytest.mark.asyncio
    async def test_get_all_users_excludes_deleted(self, user_service):
        """Test getting all users excludes deleted users"""
        # Create 3 users
        user1 = await user_service.create_user(
            email="test1@example.com",
            password="TestPassword123!",
            name="Test User A",
        )
        
        await user_service.create_user(
            email="test2@example.com",
            password="TestPassword123!",
            name="Test User B",
        )
        
        await user_service.create_user(
            email="test3@example.com",
            password="TestPassword123!",
            name="Test User C",
        )
        
        # Delete one user
        await user_service.delete_user(user1.id)
        
        # Get all users
        users = await user_service.get_all_users()
        
        assert len(users) == 2


class TestUserServiceCountUsers:
    """Test counting users"""

    @pytest.mark.asyncio
    async def test_count_users(self, user_service):
        """Test counting users"""
        # Create 3 users
        for i in range(3):
            await user_service.create_user(
                email=f"test{i}@example.com",
                password="TestPassword123!",
                name=f"Test User {chr(65 + i)}",
            )
        
        count = await user_service.count_users()
        
        assert count == 3

    @pytest.mark.asyncio
    async def test_count_users_excludes_deleted(self, user_service):
        """Test counting users excludes deleted users"""
        # Create 3 users
        user1 = await user_service.create_user(
            email="test1@example.com",
            password="TestPassword123!",
            name="Test User A",
        )
        
        await user_service.create_user(
            email="test2@example.com",
            password="TestPassword123!",
            name="Test User B",
        )
        
        await user_service.create_user(
            email="test3@example.com",
            password="TestPassword123!",
            name="Test User C",
        )
        
        # Delete one user
        await user_service.delete_user(user1.id)
        
        # Count users
        count = await user_service.count_users()
        
        assert count == 2
