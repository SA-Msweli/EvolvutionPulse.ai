"""Unit tests for Opik client manager"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from app.services.opik_client import OpikClientManager
from app.core.config import settings


class TestOpikClientManager:
    """Test OpikClientManager singleton and initialization"""

    def test_singleton_pattern(self):
        """Test that OpikClientManager follows singleton pattern"""
        manager1 = OpikClientManager()
        manager2 = OpikClientManager()
        assert manager1 is manager2

    def test_get_client_when_disabled(self):
        """Test get_client returns None when Opik is disabled"""
        with patch.object(settings, "opik_enabled", False):
            # Reset singleton for this test
            OpikClientManager._instance = None
            OpikClientManager._client = None
            OpikClientManager._is_available = False

            manager = OpikClientManager()
            client = manager.get_client()
            assert client is None

    def test_is_available_when_disabled(self):
        """Test is_available returns False when Opik is disabled"""
        with patch.object(settings, "opik_enabled", False):
            # Reset singleton for this test
            OpikClientManager._instance = None
            OpikClientManager._client = None
            OpikClientManager._is_available = False

            manager = OpikClientManager()
            assert manager.is_available() is False

    def test_health_check_when_disabled(self):
        """Test health_check returns disabled status when Opik is disabled"""
        with patch.object(settings, "opik_enabled", False):
            # Reset singleton for this test
            OpikClientManager._instance = None
            OpikClientManager._client = None
            OpikClientManager._is_available = False

            health = OpikClientManager.health_check()
            assert health["status"] == "disabled"
            assert health["available"] is False

    def test_health_check_when_no_api_key(self):
        """Test health_check returns error when API key is not configured"""
        with patch.object(settings, "opik_enabled", True):
            with patch.object(settings, "opik_api_key", None):
                # Reset singleton for this test
                OpikClientManager._instance = None
                OpikClientManager._client = None
                OpikClientManager._is_available = False

                health = OpikClientManager.health_check()
                assert health["status"] == "error"
                assert health["available"] is False
                assert "API key" in health["message"]

    @patch("opik.Opik")
    def test_client_initialization_success(self, mock_opik_class):
        """Test successful Opik client initialization"""
        # Setup mock
        mock_client = MagicMock()
        mock_client.list_projects.return_value = [{"id": "proj1"}]
        mock_opik_class.return_value = mock_client

        with patch.object(settings, "opik_enabled", True):
            with patch.object(settings, "opik_api_key", "test-api-key"):
                # Reset singleton for this test
                OpikClientManager._instance = None
                OpikClientManager._client = None
                OpikClientManager._is_available = False
                OpikClientManager._initialized = False

                manager = OpikClientManager()
                manager._initialize_client()
                assert manager._client is not None
                assert manager._is_available is True

    @patch("opik.Opik")
    def test_client_initialization_failure(self, mock_opik_class):
        """Test Opik client initialization failure"""
        # Setup mock to raise exception
        mock_opik_class.side_effect = Exception("Connection failed")

        with patch.object(settings, "opik_enabled", True):
            with patch.object(settings, "opik_api_key", "test-api-key"):
                # Reset singleton for this test
                OpikClientManager._instance = None
                OpikClientManager._client = None
                OpikClientManager._is_available = False
                OpikClientManager._initialized = False

                manager = OpikClientManager()
                manager._initialize_client()
                assert manager._client is None
                assert manager._is_available is False

    @patch("opik.Opik")
    def test_health_check_success(self, mock_opik_class):
        """Test health_check returns healthy status on success"""
        # Setup mock
        mock_client = MagicMock()
        mock_client.list_projects.return_value = [{"id": "proj1"}, {"id": "proj2"}]
        mock_opik_class.return_value = mock_client

        with patch.object(settings, "opik_enabled", True):
            with patch.object(settings, "opik_api_key", "test-api-key"):
                # Reset singleton for this test
                OpikClientManager._instance = None
                OpikClientManager._client = None
                OpikClientManager._is_available = False
                OpikClientManager._initialized = False

                manager = OpikClientManager()
                manager._initialize_client()
                health = manager.health_check()
                assert health["status"] == "healthy"
                assert health["available"] is True

    @patch("opik.Opik")
    def test_health_check_failure(self, mock_opik_class):
        """Test health_check returns error status on failure"""
        # Setup mock to raise exception
        mock_opik_class.side_effect = Exception("Service unavailable")

        with patch.object(settings, "opik_enabled", True):
            with patch.object(settings, "opik_api_key", "test-api-key"):
                # Reset singleton for this test
                OpikClientManager._instance = None
                OpikClientManager._client = None
                OpikClientManager._is_available = False
                OpikClientManager._initialized = False

                manager = OpikClientManager()
                manager._initialize_client()
                health = manager.health_check()
                assert health["status"] == "error"
                assert health["available"] is False

    @patch("opik.Opik")
    def test_get_opik_client_dependency(self, mock_opik_class):
        """Test get_opik_client dependency injection function"""
        from app.services.opik_client import get_opik_client

        # Setup mock
        mock_client = MagicMock()
        mock_client.list_projects.return_value = []
        mock_opik_class.return_value = mock_client

        with patch.object(settings, "opik_enabled", True):
            with patch.object(settings, "opik_api_key", "test-api-key"):
                # Reset singleton for this test
                OpikClientManager._instance = None
                OpikClientManager._client = None
                OpikClientManager._is_available = False

                client = get_opik_client()
                assert client is not None
