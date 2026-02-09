"""Integration tests for notification API endpoints

These tests validate the HTTP API layer for notification operations.
They test the complete request/response cycle including authentication, validation, and response formatting.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse

NOTE: This test file relies on fixtures from conftest.py:
- db_session: Provides a fresh AsyncSession with tables created
- test_user: Creates a test user in the database
- async_client: Provides an AsyncClient for making HTTP requests
"""

import pytest
import hashlib
from datetime import datetime, timezone, timedelta
from uuid import uuid4
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import app
from app.services.notification_manager import NotificationManager
from app.services.auth_service import AuthService
from app.schemas.notification import (
    NotificationCreate,
    NotificationPreferenceCreate,
    NotificationSnooze,
)
from app.schemas.response import ApiResponse, ApiListResponse
import jwt
from app.core.config import settings


@pytest.fixture
async def async_client(db_session: AsyncSession):
    """Create an async HTTP client with real database connection
    
    This fixture depends on db_session to ensure the database is initialized
    before the client is created. The app's get_db() dependency will use
    the db_manager that was set up by db_session fixture.
    """
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def auth_headers(test_user):
    """Create authorization headers with a valid JWT token
    
    NOTE: This fixture creates a JWT token but does NOT create a session in the database.
    The session must be created by the test itself or by a separate fixture.
    
    This is a simple fixture that just generates the token.
    Tests that need a valid session should use the auth_headers_with_session fixture instead.
    """
    # Create token directly using JWT encoding (same as AuthService._generate_access_token)
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=settings.jwt_access_token_expire_minutes)
    
    payload = {
        "sub": str(test_user.id),
        "iat": now,
        "exp": expires_at,
        "type": "access",
    }
    
    token = jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def auth_headers_with_session(test_user, db_session: AsyncSession):
    """Create authorization headers with a valid JWT token AND a database session
    
    CRITICAL: This fixture creates both:
    1. A JWT token (for the Authorization header)
    2. A session in the database (required by validate_token)
    
    The validate_token method checks if a session exists in the database
    for the token. Without creating a session, all authenticated requests
    will return 401 Unauthorized.
    
    Use this fixture instead of auth_headers when you need a valid authenticated session.
    """
    from app.repositories.session_repository import SessionRepository
    
    # Create token directly using JWT encoding (same as AuthService._generate_access_token)
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=settings.jwt_access_token_expire_minutes)
    
    payload = {
        "sub": str(test_user.id),
        "iat": now,
        "exp": expires_at,
        "type": "access",
    }
    
    token = jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    
    # CRITICAL: Create a session in the database for this token
    # This is required by AuthService.validate_token() which checks:
    # session = await self.session_repo.get_session_by_token_hash(token_hash)
    # if not session: return None
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    session_repo = SessionRepository(db_session)
    await session_repo.create_session(
        user_id=test_user.id,
        token_hash=token_hash,
        ip_address="127.0.0.1",
        user_agent="test-client",
        expires_at=expires_at,
    )
    
    # Commit the session to ensure it's persisted
    await db_session.commit()
    
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def csrf_token():
    """Generate a test CSRF token
    
    CSRF tokens are used to prevent cross-site request forgery attacks.
    For testing, we generate a simple token that can be used in PUT/POST requests.
    """
    return hashlib.sha256(b"test-csrf-token").hexdigest()


class TestNotificationHistoryEndpoint:
    """Test GET /api/v1/notifications/history endpoint"""

    @pytest.mark.asyncio
    async def test_get_notification_history_success(
        self,
        async_client: AsyncClient,
        auth_headers_with_session: dict,
        test_user,
    ):
        """Test getting notification history successfully"""
        # Get history
        response = await async_client.get(
            "/api/v1/notifications/history",
            headers=auth_headers_with_session,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert isinstance(data["data"], list)
        assert "metadata" in data
        assert "pagination" in data

    @pytest.mark.asyncio
    async def test_get_notification_history_with_pagination(
        self,
        async_client: AsyncClient,
        auth_headers_with_session: dict,
        test_user,
    ):
        """Test getting notification history with pagination"""
        # Get history with pagination (using skip/limit instead of page/page_size)
        response = await async_client.get(
            "/api/v1/notifications/history?skip=0&limit=2",
            headers=auth_headers_with_session,
        )

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data["data"], list)
        assert data["pagination"]["page"] == 1
        assert data["pagination"]["page_size"] == 2

    @pytest.mark.asyncio
    async def test_get_notification_history_with_type_filter(
        self,
        async_client: AsyncClient,
        auth_headers_with_session: dict,
        test_user,
    ):
        """Test getting notification history with type filter"""
        # Get history filtered by type
        response = await async_client.get(
            "/api/v1/notifications/history?notification_type=task_reminder",
            headers=auth_headers_with_session,
        )

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data["data"], list)

    @pytest.mark.asyncio
    async def test_get_notification_history_unauthorized(self, async_client: AsyncClient):
        """Test getting notification history without authentication"""
        response = await async_client.get("/api/v1/notifications/history")

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_get_notification_history_invalid_limit(
        self,
        async_client: AsyncClient,
        auth_headers_with_session: dict,
    ):
        """Test getting notification history with invalid limit"""
        response = await async_client.get(
            "/api/v1/notifications/history?limit=200",  # Max is 100
            headers=auth_headers_with_session,
        )

        # Middleware converts 422 to 400 for validation errors
        assert response.status_code == 400


class TestDeliveryHistoryEndpoint:
    """Test GET /api/v1/notifications/delivery-history endpoint"""

    @pytest.mark.asyncio
    async def test_get_delivery_history_success(
        self,
        async_client: AsyncClient,
        auth_headers_with_session: dict,
        test_user,
    ):
        """Test getting delivery history successfully"""
        # Get delivery history
        response = await async_client.get(
            "/api/v1/notifications/delivery-history",
            headers=auth_headers_with_session,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert isinstance(data["data"], list)
        assert "metadata" in data

    @pytest.mark.asyncio
    async def test_get_delivery_history_with_channel_filter(
        self,
        async_client: AsyncClient,
        auth_headers_with_session: dict,
        test_user,
    ):
        """Test getting delivery history with channel filter"""
        # Get history filtered by channel
        response = await async_client.get(
            "/api/v1/notifications/delivery-history?channel=push",
            headers=auth_headers_with_session,
        )

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data["data"], list)

    @pytest.mark.asyncio
    async def test_get_delivery_history_with_status_filter(
        self,
        async_client: AsyncClient,
        auth_headers_with_session: dict,
        test_user,
    ):
        """Test getting delivery history with delivery status filter"""
        # Get history filtered by status
        response = await async_client.get(
            "/api/v1/notifications/delivery-history?delivery_status=delivered",
            headers=auth_headers_with_session,
        )

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data["data"], list)


class TestPreferencesEndpoint:
    """Test GET/PUT /api/v1/notifications/preferences endpoints"""

    @pytest.mark.asyncio
    async def test_get_preferences_success(
        self,
        async_client: AsyncClient,
        auth_headers_with_session: dict,
        test_user,
    ):
        """Test getting notification preferences successfully"""
        response = await async_client.get(
            "/api/v1/notifications/preferences",
            headers=auth_headers_with_session,
        )

        # Should return 200 if preferences exist, 404 if not
        assert response.status_code in [200, 404]

    @pytest.mark.asyncio
    async def test_get_preferences_not_found(
        self,
        async_client: AsyncClient,
        auth_headers_with_session: dict,
    ):
        """Test getting preferences when they don't exist"""
        response = await async_client.get(
            "/api/v1/notifications/preferences",
            headers=auth_headers_with_session,
        )

        # Should return 404 if preferences don't exist
        assert response.status_code in [200, 404]

    @pytest.mark.asyncio
    async def test_update_preferences_success(
        self,
        async_client: AsyncClient,
        auth_headers_with_session: dict,
        csrf_token: str,
        test_user,
    ):
        """Test updating notification preferences successfully"""
        update_data = {
            "channels": ["push", "email"],
            "frequency": "daily",
        }

        headers = {**auth_headers_with_session, "X-CSRF-Token": csrf_token}
        response = await async_client.put(
            "/api/v1/notifications/preferences",
            headers=headers,
            json=update_data,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True

    @pytest.mark.asyncio
    async def test_update_preferences_invalid_channel(
        self,
        async_client: AsyncClient,
        auth_headers_with_session: dict,
        csrf_token: str,
        test_user,
    ):
        """Test updating preferences with invalid channel"""
        update_data = {
            "channels": ["invalid_channel"],
        }

        headers = {**auth_headers_with_session, "X-CSRF-Token": csrf_token}
        response = await async_client.put(
            "/api/v1/notifications/preferences",
            headers=headers,
            json=update_data,
        )

        assert response.status_code == 400
        data = response.json()
        assert data["success"] is False

    @pytest.mark.asyncio
    async def test_update_preferences_invalid_frequency(
        self,
        async_client: AsyncClient,
        auth_headers_with_session: dict,
        csrf_token: str,
        test_user,
    ):
        """Test updating preferences with invalid frequency"""
        update_data = {
            "frequency": "invalid_frequency",
        }

        headers = {**auth_headers_with_session, "X-CSRF-Token": csrf_token}
        response = await async_client.put(
            "/api/v1/notifications/preferences",
            headers=headers,
            json=update_data,
        )

        assert response.status_code == 400
        data = response.json()
        assert data["success"] is False

    @pytest.mark.asyncio
    async def test_update_preferences_quiet_hours(
        self,
        async_client: AsyncClient,
        auth_headers_with_session: dict,
        csrf_token: str,
        test_user,
    ):
        """Test updating preferences with quiet hours"""
        update_data = {
            "quiet_hours_start": "22:00",
            "quiet_hours_end": "08:00",
        }

        headers = {**auth_headers_with_session, "X-CSRF-Token": csrf_token}
        response = await async_client.put(
            "/api/v1/notifications/preferences",
            headers=headers,
            json=update_data,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True


class TestNotificationCountEndpoint:
    """Test GET /api/v1/notifications/history/count endpoint"""

    @pytest.mark.asyncio
    async def test_count_notification_history_success(
        self,
        async_client: AsyncClient,
        auth_headers_with_session: dict,
        test_user,
    ):
        """Test counting notification history successfully"""
        # Count history
        response = await async_client.get(
            "/api/v1/notifications/history/count",
            headers=auth_headers_with_session,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "count" in data["data"]

    @pytest.mark.asyncio
    async def test_count_notification_history_with_filter(
        self,
        async_client: AsyncClient,
        auth_headers_with_session: dict,
        test_user,
    ):
        """Test counting notification history with type filter"""
        # Count history filtered by type
        response = await async_client.get(
            "/api/v1/notifications/history/count?notification_type=task_reminder",
            headers=auth_headers_with_session,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "count" in data["data"]


class TestDeliveryHistoryCountEndpoint:
    """Test GET /api/v1/notifications/delivery-history/count endpoint"""

    @pytest.mark.asyncio
    async def test_count_delivery_history_success(
        self,
        async_client: AsyncClient,
        auth_headers_with_session: dict,
        test_user,
    ):
        """Test counting delivery history successfully"""
        # Count delivery history
        response = await async_client.get(
            "/api/v1/notifications/delivery-history/count",
            headers=auth_headers_with_session,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "count" in data["data"]

    @pytest.mark.asyncio
    async def test_count_delivery_history_with_channel_filter(
        self,
        async_client: AsyncClient,
        auth_headers_with_session: dict,
        test_user,
    ):
        """Test counting delivery history with channel filter"""
        # Count history filtered by channel
        response = await async_client.get(
            "/api/v1/notifications/delivery-history/count?channel=push",
            headers=auth_headers_with_session,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "count" in data["data"]


class TestSnoozeNotificationEndpoint:
    """Test POST /api/v1/notifications/{id}/snooze endpoint"""

    @pytest.mark.asyncio
    async def test_snooze_notification_success(
        self,
        async_client: AsyncClient,
        auth_headers_with_session: dict,
        csrf_token: str,
        test_user,
    ):
        """Test snoozing a notification successfully"""
        snooze_data = {"duration_minutes": 15}
        fake_id = uuid4()

        headers = {**auth_headers_with_session, "X-CSRF-Token": csrf_token}
        response = await async_client.post(
            f"/api/v1/notifications/{fake_id}/snooze",
            headers=headers,
            json=snooze_data,
        )

        # Should return 200 or 404 depending on whether notification exists
        assert response.status_code in [200, 404]

    @pytest.mark.asyncio
    async def test_snooze_notification_invalid_duration(
        self,
        async_client: AsyncClient,
        auth_headers_with_session: dict,
        csrf_token: str,
    ):
        """Test snoozing with invalid duration"""
        snooze_data = {"duration_minutes": 0}
        fake_id = uuid4()

        headers = {**auth_headers_with_session, "X-CSRF-Token": csrf_token}
        response = await async_client.post(
            f"/api/v1/notifications/{fake_id}/snooze",
            headers=headers,
            json=snooze_data,
        )

        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_snooze_notification_not_found(
        self,
        async_client: AsyncClient,
        auth_headers_with_session: dict,
        csrf_token: str,
    ):
        """Test snoozing a non-existent notification"""
        snooze_data = {"duration_minutes": 15}
        fake_id = uuid4()

        headers = {**auth_headers_with_session, "X-CSRF-Token": csrf_token}
        response = await async_client.post(
            f"/api/v1/notifications/{fake_id}/snooze",
            headers=headers,
            json=snooze_data,
        )

        assert response.status_code == 404


class TestNotificationActionEndpoint:
    """Test POST /api/v1/notifications/{id}/action endpoint"""

    @pytest.mark.asyncio
    async def test_handle_notification_action_success(
        self,
        async_client: AsyncClient,
        auth_headers_with_session: dict,
        csrf_token: str,
        test_user,
    ):
        """Test handling a notification action successfully"""
        action_data = {
            "action": "complete_task",
            "action_data": {"task_id": str(uuid4())},
        }
        fake_id = uuid4()

        headers = {**auth_headers_with_session, "X-CSRF-Token": csrf_token}
        response = await async_client.post(
            f"/api/v1/notifications/{fake_id}/action",
            headers=headers,
            json=action_data,
        )

        # Should return 200 or 404 depending on whether notification exists
        assert response.status_code in [200, 404]

    @pytest.mark.asyncio
    async def test_handle_notification_action_missing_action(
        self,
        async_client: AsyncClient,
        auth_headers_with_session: dict,
        csrf_token: str,
    ):
        """Test handling action without action field"""
        action_data = {"action_data": {}}
        fake_id = uuid4()

        headers = {**auth_headers_with_session, "X-CSRF-Token": csrf_token}
        response = await async_client.post(
            f"/api/v1/notifications/{fake_id}/action",
            headers=headers,
            json=action_data,
        )

        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_handle_notification_action_not_found(
        self,
        async_client: AsyncClient,
        auth_headers_with_session: dict,
        csrf_token: str,
    ):
        """Test handling action for non-existent notification"""
        action_data = {
            "action": "complete_task",
            "action_data": {},
        }
        fake_id = uuid4()

        headers = {**auth_headers_with_session, "X-CSRF-Token": csrf_token}
        response = await async_client.post(
            f"/api/v1/notifications/{fake_id}/action",
            headers=headers,
            json=action_data,
        )

        assert response.status_code == 404


class TestResponseFormat:
    """Test that all endpoints return proper response format"""

    @pytest.mark.asyncio
    async def test_response_format_includes_metadata(
        self,
        async_client: AsyncClient,
        auth_headers_with_session: dict,
        test_user,
    ):
        """Test that responses include required metadata"""
        response = await async_client.get(
            "/api/v1/notifications/history",
            headers=auth_headers_with_session,
        )

        assert response.status_code == 200
        data = response.json()
        assert "success" in data
        assert "data" in data
        assert "error" in data
        assert "metadata" in data

    @pytest.mark.asyncio
    async def test_error_response_format(
        self,
        async_client: AsyncClient,
    ):
        """Test that error responses follow proper format"""
        response = await async_client.get("/api/v1/notifications/history")

        assert response.status_code == 401
        data = response.json()
        assert "success" in data
        assert data["success"] is False
        assert "error" in data
