"""Opik client management and initialization

Opik SDK is lazy-loaded to avoid import-time side effects.
The client is only initialized when first requested.
"""

import logging
from typing import Optional, Any
from app.core.config import settings

logger = logging.getLogger(__name__)


class OpikClientManager:
    """Manages Opik client lifecycle and connectivity"""

    _instance: Optional["OpikClientManager"] = None
    _client: Optional[Any] = None  # Opik client - lazy-loaded to avoid import hanging
    _is_available: bool = False
    _initialized: bool = False  # Track if we've attempted initialization

    def __new__(cls) -> "OpikClientManager":
        """Singleton pattern - ensure only one instance exists"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self) -> None:
        """Initialize OpikClientManager (called once due to singleton)"""
        # Initialization deferred to first use via _initialize_client()
        # This prevents import-time side effects from Opik SDK

    def _initialize_client(self) -> None:
        """Initialize Opik client with configuration from settings
        
        Opik SDK is lazy-loaded here to avoid import-time side effects.
        """
        # Mark as initialized to prevent re-initialization attempts
        self._initialized = True
        
        try:
            if not settings.opik_api_key:
                logger.warning("Opik enabled but OPIK_API_KEY not configured")
                self._is_available = False
                return

            # Lazy-load Opik SDK only when needed
            from opik import Opik
            
            logger.info("Initializing Opik client...")
            client = Opik(api_key=settings.opik_api_key)
            self._client = client
            self._is_available = True
            logger.info("Opik client initialized successfully")

        except Exception as e:
            logger.warning(f"Failed to initialize Opik client: {e}. Opik tracing will be disabled.")
            self._is_available = False
            self._client = None

    @classmethod
    def get_client(cls) -> Optional[Any]:
        """Get Opik client instance
        
        Lazy-loads the client on first use to avoid hanging on import.
        """
        instance = cls()
        
        # Initialize on first use if not already initialized
        if not instance._initialized and settings.opik_enabled:
            instance._initialize_client()
        
        return instance._client if instance._is_available else None

    @classmethod
    def is_available(cls) -> bool:
        """Check if Opik service is available
        
        Lazy-loads the client on first use to avoid hanging on import.
        """
        instance = cls()
        
        # Initialize on first use if not already initialized
        if not instance._initialized and settings.opik_enabled:
            instance._initialize_client()
        
        return instance._is_available

    @classmethod
    def health_check(cls) -> dict:
        """
        Perform health check on Opik service

        Returns:
            dict: Health check result with status and details
        """
        instance = cls()

        if not settings.opik_enabled:
            return {
                "status": "disabled",
                "message": "Opik is disabled in configuration",
                "available": False,
            }

        if not settings.opik_api_key:
            return {
                "status": "error",
                "message": "Opik API key not configured",
                "available": False,
            }

        if instance._client is None:
            return {
                "status": "error",
                "message": "Opik client not initialized",
                "available": False,
            }

        if not instance._is_available:
            return {
                "status": "error",
                "message": "Opik service unavailable",
                "available": False,
            }

        # For cloud-hosted Opik, just report that client is initialized
        # Don't try to verify connectivity as it may timeout
        return {
            "status": "healthy",
            "message": "Opik client is initialized and ready",
            "available": True,
            "note": "Cloud-hosted Opik - connectivity verified on first trace",
        }


def get_opik_client() -> Optional[Any]:
    """Dependency injection function to get Opik client"""
    return OpikClientManager.get_client()
