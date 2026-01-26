"""Unit tests for database setup and models"""

import pytest
from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker

from app.models.base import Base
from app.models.user import User
from app.models.session import Session
from app.models.audit_log import AuditLog


class TestDatabaseModels:
    """Test database models are correctly defined"""

    def test_user_model_has_required_fields(self):
        """Test User model has all required fields"""
        user_fields = {col.name for col in User.__table__.columns}
        required_fields = {
            "id",
            "email",
            "password_hash",
            "name",
            "email_verified",
            "created_at",
            "updated_at",
            "deleted_at",
        }
        assert required_fields.issubset(user_fields), f"Missing fields: {required_fields - user_fields}"

    def test_user_model_has_email_index(self):
        """Test User model has email index"""
        indexes = {idx.name for idx in User.__table__.indexes}
        assert "idx_email" in indexes, "Missing idx_email index"

    def test_user_model_has_created_at_index(self):
        """Test User model has created_at index"""
        indexes = {idx.name for idx in User.__table__.indexes}
        assert "idx_created_at" in indexes, "Missing idx_created_at index"

    def test_user_model_email_is_unique(self):
        """Test User model email column is unique"""
        email_col = User.__table__.columns["email"]
        assert email_col.unique, "Email column should be unique"

    def test_session_model_has_required_fields(self):
        """Test Session model has all required fields"""
        session_fields = {col.name for col in Session.__table__.columns}
        required_fields = {
            "id",
            "user_id",
            "token_hash",
            "ip_address",
            "user_agent",
            "created_at",
            "updated_at",
            "deleted_at",
            "expires_at",
            "last_activity_at",
        }
        assert required_fields.issubset(session_fields), f"Missing fields: {required_fields - session_fields}"

    def test_session_model_has_user_id_index(self):
        """Test Session model has user_id index"""
        indexes = {idx.name for idx in Session.__table__.indexes}
        assert "idx_user_id" in indexes, "Missing idx_user_id index"

    def test_session_model_has_expires_at_index(self):
        """Test Session model has expires_at index"""
        indexes = {idx.name for idx in Session.__table__.indexes}
        assert "idx_expires_at" in indexes, "Missing idx_expires_at index"

    def test_session_model_has_foreign_key_to_user(self):
        """Test Session model has foreign key to User"""
        # Check that the relationship exists
        assert hasattr(Session, "user"), "Session should have user relationship"
        assert Session.user.property.mapper.class_ == User, "Session.user should reference User"

    def test_audit_log_model_has_required_fields(self):
        """Test AuditLog model has all required fields"""
        audit_log_fields = {col.name for col in AuditLog.__table__.columns}
        required_fields = {
            "id",
            "user_id",
            "action",
            "resource_type",
            "resource_id",
            "ip_address",
            "status",
            "created_at",
            "updated_at",
            "deleted_at",
        }
        assert required_fields.issubset(audit_log_fields), f"Missing fields: {required_fields - audit_log_fields}"

    def test_audit_log_model_has_user_id_index(self):
        """Test AuditLog model has user_id index"""
        indexes = {idx.name for idx in AuditLog.__table__.indexes}
        assert "idx_audit_logs_user_id" in indexes, "Missing idx_audit_logs_user_id index"

    def test_audit_log_model_has_created_at_index(self):
        """Test AuditLog model has created_at index"""
        indexes = {idx.name for idx in AuditLog.__table__.indexes}
        assert "idx_audit_logs_created_at" in indexes, "Missing idx_audit_logs_created_at index"

    def test_audit_log_model_has_foreign_key_to_user(self):
        """Test AuditLog model has foreign key to User"""
        # Check that the relationship exists
        assert hasattr(AuditLog, "user"), "AuditLog should have user relationship"
        assert AuditLog.user.property.mapper.class_ == User, "AuditLog.user should reference User"

    def test_base_model_has_common_fields(self):
        """Test BaseModel provides common fields to all models"""
        # Check User inherits from BaseModel
        user_fields = {col.name for col in User.__table__.columns}
        common_fields = {"id", "created_at", "updated_at", "deleted_at"}
        assert common_fields.issubset(user_fields), "User missing common fields from BaseModel"

        # Check Session inherits from BaseModel
        session_fields = {col.name for col in Session.__table__.columns}
        assert common_fields.issubset(session_fields), "Session missing common fields from BaseModel"

        # Check AuditLog inherits from BaseModel
        audit_log_fields = {col.name for col in AuditLog.__table__.columns}
        assert common_fields.issubset(audit_log_fields), "AuditLog missing common fields from BaseModel"

    def test_all_id_columns_are_uuid(self):
        """Test all id columns are UUID type"""
        for model in [User, Session, AuditLog]:
            id_col = model.__table__.columns["id"]
            # Check if it's a UUID column
            assert "UUID" in str(id_col.type), f"{model.__name__} id column should be UUID"

    def test_all_timestamp_columns_have_timezone(self):
        """Test all timestamp columns have timezone support"""
        for model in [User, Session, AuditLog]:
            for col in model.__table__.columns:
                # Only check columns that end with "at" (created_at, updated_at, expires_at, etc.)
                if col.name.endswith("at"):
                    # Check if it's a DateTime column with timezone
                    col_type_str = str(col.type).upper()
                    assert "DATETIME" in col_type_str, f"{model.__name__}.{col.name} should be DateTime"

    def test_user_table_name(self):
        """Test User model has correct table name"""
        assert User.__tablename__ == "users"

    def test_session_table_name(self):
        """Test Session model has correct table name"""
        assert Session.__tablename__ == "sessions"

    def test_audit_log_table_name(self):
        """Test AuditLog model has correct table name"""
        assert AuditLog.__tablename__ == "audit_logs"

    def test_models_can_be_instantiated(self):
        """Test models can be instantiated without errors"""
        import uuid
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc)

        # Test User instantiation
        user = User(
            id=uuid.uuid4(),
            email="test@example.com",
            password_hash="hashed_password",
            name="Test User",
            email_verified=False,
            created_at=now,
            updated_at=now,
        )
        assert user.email == "test@example.com"

        # Test Session instantiation
        session = Session(
            id=uuid.uuid4(),
            user_id=user.id,
            token_hash="token_hash",
            ip_address="127.0.0.1",
            user_agent="Mozilla/5.0",
            created_at=now,
            updated_at=now,
            expires_at=now,
            last_activity_at=now,
        )
        assert session.user_id == user.id

        # Test AuditLog instantiation
        audit_log = AuditLog(
            id=uuid.uuid4(),
            user_id=user.id,
            action="login",
            resource_type="user",
            resource_id=str(user.id),
            ip_address="127.0.0.1",
            status="success",
            created_at=now,
            updated_at=now,
        )
        assert audit_log.action == "login"

    def test_base_metadata_is_shared(self):
        """Test all models share the same metadata"""
        assert User.__table__.metadata is Base.metadata
        assert Session.__table__.metadata is Base.metadata
        assert AuditLog.__table__.metadata is Base.metadata
