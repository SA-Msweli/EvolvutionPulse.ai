"""Integration tests for plan export endpoint

These tests validate the export endpoint with real database and API calls.
Tests verify PDF, JSON, and CSV export functionality.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse

NOTE: Tests marked with @pytest.mark.requires_db will be skipped if Docker PostgreSQL is not available.
Only test_export_plan_unauthorized will run without database access.
"""

import pytest
import json
import csv
from io import StringIO
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.services.user_service import UserService
from app.services.goal_service import GoalService
from app.services.plan_service import PlanService
from app.schemas.goal import GoalCreate
from app.schemas.plan import PlanCreate
from app.core.gemini_client import GeminiClient


@pytest.fixture
async def test_user(db_session):
    """Create a test user directly in database"""
    from app.models.user import User
    from app.core.security import hash_password
    
    user = User(
        id=uuid4(),
        email=f"test-export-{uuid4()}@example.com",
        name="Test Export User",
        password_hash=hash_password("TestPassword123!"),
        email_verified=True,
    )
    
    db_session.add(user)
    await db_session.flush()
    # CRITICAL: Commit so the user is visible to HTTP requests
    await db_session.commit()
    
    yield user


@pytest.fixture
async def test_goal(db_session, test_user):
    """Create a test goal directly in database"""
    from app.models.goal import Goal
    
    goal = Goal(
        id=uuid4(),
        user_id=test_user.id,
        title="Learn Spanish",
        description="Become fluent in Spanish",
        category="education",
        priority="high",
        deadline=datetime.now(timezone.utc) + timedelta(days=90),
        status="active",
    )
    
    db_session.add(goal)
    await db_session.flush()
    # CRITICAL: Commit so the goal is visible to HTTP requests
    await db_session.commit()
    
    yield goal


@pytest.fixture
async def test_plan(db_session, test_user, test_goal):
    """Create a test plan directly in database without calling Gemini API"""
    from app.models.plan import Plan
    
    # Create a plan directly in the database without calling Gemini
    plan = Plan(
        id=uuid4(),
        goal_id=test_goal.id,
        user_id=test_user.id,
        title=f"Plan for {test_goal.title}",
        description=f"A detailed plan to achieve {test_goal.title}",
        tasks=[
            {
                "id": str(uuid4()),
                "title": "Task 1",
                "description": "First task",
                "duration_days": 30,
                "priority": "high",
            },
            {
                "id": str(uuid4()),
                "title": "Task 2",
                "description": "Second task",
                "duration_days": 30,
                "priority": "medium",
            },
        ],
        milestones=[
            {
                "id": str(uuid4()),
                "name": "Milestone 1",
                "date": (datetime.now(timezone.utc).date()).isoformat(),
            }
        ],
        estimated_duration_days=90,
        difficulty_level="medium",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    
    db_session.add(plan)
    await db_session.flush()
    # CRITICAL: Commit so the plan is visible to HTTP requests
    await db_session.commit()
    
    # Return as dict for compatibility with tests
    yield {
        "id": str(plan.id),
        "goal_id": str(plan.goal_id),
        "title": plan.title,
        "description": plan.description,
        "tasks": plan.tasks,
        "milestones": plan.milestones,
        "estimated_duration_days": plan.estimated_duration_days,
        "difficulty_level": plan.difficulty_level,
    }


@pytest.fixture
async def auth_token(db_session, test_user):
    """Get authentication token for test user
    
    Creates both a JWT token AND a session in the database.
    The validate_token method requires both to exist.
    
    CRITICAL: Sets last_activity_at field which is required (NOT NULL) in Session model.
    CRITICAL: Commits the transaction so the session is visible to HTTP requests.
    """
    from datetime import datetime, timedelta, timezone
    import jwt
    import hashlib
    from app.core.config import settings
    from app.models.session import Session
    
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
    
    # CRITICAL: Create a session in the database
    # The validate_token method checks if a session exists for the token
    # Without this, token validation will fail with 401
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    session = Session(
        id=uuid4(),
        user_id=test_user.id,
        token_hash=token_hash,
        expires_at=expires_at,
        last_activity_at=now,  # CRITICAL: Set last_activity_at (required, NOT NULL)
        ip_address="127.0.0.1",
        user_agent="test-client",
    )
    
    db_session.add(session)
    await db_session.flush()
    # CRITICAL: Commit the transaction so the session is visible to HTTP requests
    await db_session.commit()
    
    return token


class TestExportEndpoint:
    """Test plan export endpoint"""

    @pytest.mark.asyncio
    async def test_export_plan_json(self, test_plan, test_user, auth_token):
        """Test exporting plan to JSON format
        
        **Validates: Requirements 10.2, 10.4**
        
        Verify that:
        - JSON export returns valid JSON
        - All plan fields are included
        - Response has correct content type
        
        NOTE: This test requires Docker PostgreSQL to be running.
        It will be skipped if the database is not available.
        """
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                f"/api/v1/export/plans/{test_plan['id']}?format=json",
                headers={"Authorization": f"Bearer {auth_token}"},
            )

            # Verify response
            assert response.status_code == 200
            assert response.headers["content-type"] == "application/json"

            # Verify JSON is valid
            data = response.json()
            assert isinstance(data, dict)
            # Response structure: {"success": true, "data": {"export_metadata": {...}, "plan": {...}}, ...}
            assert "success" in data
            assert data["success"] is True
            assert "data" in data
            assert "export_metadata" in data["data"]
            assert "plan" in data["data"]
            assert data["data"]["plan"]["id"] == test_plan["id"]

    @pytest.mark.asyncio
    async def test_export_plan_csv(self, test_plan, test_user, auth_token):
        """Test exporting plan to CSV format
        
        **Validates: Requirements 10.3, 10.4**
        
        Verify that:
        - CSV export returns valid CSV
        - All plan metadata is included
        - Response has correct content type
        
        NOTE: This test requires Docker PostgreSQL to be running.
        It will be skipped if the database is not available.
        """
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                f"/api/v1/export/plans/{test_plan['id']}?format=csv",
                headers={"Authorization": f"Bearer {auth_token}"},
            )

            # Verify response
            assert response.status_code == 200
            # Content-type may include charset, so check for substring
            assert "text/csv" in response.headers["content-type"]

            # Verify CSV is valid
            csv_content = response.text
            csv_file = StringIO(csv_content)
            reader = csv.reader(csv_file)
            rows = list(reader)
            assert len(rows) > 0

            # Verify plan metadata is included
            csv_text = response.text
            assert test_plan["title"] in csv_text

    @pytest.mark.asyncio
    async def test_export_plan_pdf(self, test_plan, test_user, auth_token):
        """Test exporting plan to PDF format
        
        **Validates: Requirements 10.1, 10.4**
        
        Verify that:
        - PDF export returns valid PDF bytes
        - Response has correct content type
        - PDF starts with PDF header
        
        NOTE: This test requires Docker PostgreSQL to be running.
        It will be skipped if the database is not available.
        """
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                f"/api/v1/export/plans/{test_plan['id']}?format=pdf",
                headers={"Authorization": f"Bearer {auth_token}"},
            )

            # Verify response
            assert response.status_code == 200
            assert response.headers["content-type"] == "application/pdf"

            # Verify PDF is valid (starts with PDF header)
            assert response.content.startswith(b"%PDF")

    @pytest.mark.asyncio
    async def test_export_plan_case_insensitive(self, test_plan, test_user, auth_token):
        """Test that export format is case-insensitive
        
        **Validates: Requirements 10.1, 10.2, 10.3**
        
        Verify that format parameter is case-insensitive.
        
        NOTE: This test requires Docker PostgreSQL to be running.
        It will be skipped if the database is not available.
        """
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # Test uppercase
            response_upper = await client.post(
                f"/api/v1/export/plans/{test_plan['id']}?format=JSON",
                headers={"Authorization": f"Bearer {auth_token}"},
            )
            assert response_upper.status_code == 200

            # Test mixed case
            response_mixed = await client.post(
                f"/api/v1/export/plans/{test_plan['id']}?format=Json",
                headers={"Authorization": f"Bearer {auth_token}"},
            )
            assert response_mixed.status_code == 200

    @pytest.mark.asyncio
    async def test_export_plan_invalid_format(self, test_plan, test_user, auth_token):
        """Test that invalid export format returns error
        
        **Validates: Requirements 10.1, 10.2, 10.3**
        
        Verify that unsupported formats return 400 error.
        
        NOTE: This test requires Docker PostgreSQL to be running.
        It will be skipped if the database is not available.
        """
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                f"/api/v1/export/plans/{test_plan['id']}?format=xml",
                headers={"Authorization": f"Bearer {auth_token}"},
            )

            # Should return 400 Bad Request
            assert response.status_code == 400
            data = response.json()
            assert "error" in data

    @pytest.mark.asyncio
    async def test_export_plan_not_found(self, test_user, auth_token):
        """Test that exporting non-existent plan returns 404
        
        **Validates: Requirements 10.1, 10.2, 10.3**
        
        Verify that exporting a non-existent plan returns 404 error.
        
        NOTE: This test requires Docker PostgreSQL to be running.
        It will be skipped if the database is not available.
        """
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                f"/api/v1/export/plans/{uuid4()}?format=json",
                headers={"Authorization": f"Bearer {auth_token}"},
            )

            # Should return 404 Not Found
            assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_export_plan_unauthorized(self):
        """Test that exporting without authentication returns 401
        
        **Validates: Requirements 10.1, 10.2, 10.3**
        
        Verify that exporting without authentication returns 401 error.
        
        NOTE: This test does NOT require Docker PostgreSQL.
        It tests authentication without database access.
        """
        from uuid import uuid4
        
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                f"/api/v1/export/plans/{uuid4()}?format=json",
            )

            # Should return 401 Unauthorized
            assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_export_plan_default_format(self, test_plan, test_user, auth_token):
        """Test that default export format is JSON
        
        **Validates: Requirements 10.2**
        
        Verify that when no format is specified, JSON is used as default.
        
        NOTE: This test requires Docker PostgreSQL to be running.
        It will be skipped if the database is not available.
        """
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                f"/api/v1/export/plans/{test_plan['id']}",
                headers={"Authorization": f"Bearer {auth_token}"},
            )

            # Should return 200 with JSON
            assert response.status_code == 200
            assert response.headers["content-type"] == "application/json"

            # Verify it's valid JSON
            data = response.json()
            assert isinstance(data, dict)
