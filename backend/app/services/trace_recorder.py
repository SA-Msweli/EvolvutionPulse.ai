"""Trace recording utilities for Opik integration

This module provides safe wrappers around Opik SDK calls that handle
unavailability gracefully without crashing the application.

IMPORTANT: Opik SDK is lazy-loaded to avoid hanging on import.
The SDK tries to connect to cloud service during import, which can timeout.
We only import Opik when actually needed.

All Opik calls are wrapped in try-except blocks to ensure:
1. Failures are logged but don't crash the system
2. Execution continues without tracing if Opik is unavailable
3. Metrics and metadata are recorded when possible
4. System remains functional even if Opik service is down
"""

import logging
import functools
import time
from typing import Any, Callable, Optional, Dict
from app.services.opik_client import OpikClientManager
from app.core.config import settings

logger = logging.getLogger(__name__)


def safe_track(project_name: str) -> Callable:
    """
    Decorator for safe trace recording with graceful degradation.
    
    Wraps the @track decorator to handle Opik unavailability gracefully.
    If Opik is unavailable, the function still executes normally without tracing.
    
    IMPORTANT: Opik SDK is lazy-loaded here to avoid hanging on import.
    The SDK tries to connect to cloud service during import, which can timeout.
    
    **Graceful Degradation:**
    - If Opik is disabled in config, function executes without tracing
    - If Opik is unavailable at runtime, function executes without tracing
    - If trace recording fails, failure is logged but function continues
    - System remains fully functional even if Opik is down
    
    Args:
        project_name: Name of the Opik project for organizing traces
        
    Returns:
        Decorator function
        
    Example:
        @safe_track(project_name="Plan Generation")
        def generate_plan(goal_id: str, user_id: str) -> dict:
            trace = get_current_trace()
            plan = ai_model.generate(goal_id)
            trace.log_metrics({"tasks_count": len(plan.tasks)})
            return plan
    """
    def decorator(func: Callable) -> Callable:
        # Store the original function
        original_func = func
        
        # Track if we've already applied the Opik decorator
        _opik_decorator_applied = False
        _opik_decorated_func = None
        
        # Check if the function is async
        import asyncio
        is_async = asyncio.iscoroutinefunction(original_func)
        
        if is_async:
            @functools.wraps(original_func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                nonlocal _opik_decorator_applied, _opik_decorated_func
                
                # On first call, try to apply Opik decorator if available
                # This defers the Opik initialization to first function call
                # instead of import time, avoiding import hangs
                if not _opik_decorator_applied:
                    _opik_decorator_applied = True
                    
                    try:
                        if settings.opik_enabled and OpikClientManager.is_available():
                            # Lazy-load Opik SDK only when needed
                            from opik import track
                            
                            # Apply the Opik @track decorator
                            _opik_decorated_func = track(project_name=project_name)(original_func)
                            logger.debug(f"Applied Opik @track decorator to {original_func.__name__}")
                    except Exception as e:
                        logger.warning(
                            f"Failed to apply @track decorator to {original_func.__name__}: {e}. "
                            "Function will execute without tracing."
                        )
                
                # Call the decorated function if available, otherwise call original
                try:
                    if _opik_decorated_func:
                        return await _opik_decorated_func(*args, **kwargs)
                    else:
                        return await original_func(*args, **kwargs)
                except Exception as e:
                    # Log the error but re-raise it
                    # Opik tracing failures should not prevent function execution
                    logger.error(f"Error in {original_func.__name__}: {e}", exc_info=True)
                    raise
            
            return async_wrapper
        else:
            @functools.wraps(original_func)
            def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
                nonlocal _opik_decorator_applied, _opik_decorated_func
                
                # On first call, try to apply Opik decorator if available
                # This defers the Opik initialization to first function call
                # instead of import time, avoiding import hangs
                if not _opik_decorator_applied:
                    _opik_decorator_applied = True
                    
                    try:
                        if settings.opik_enabled and OpikClientManager.is_available():
                            # Lazy-load Opik SDK only when needed
                            from opik import track
                            
                            # Apply the Opik @track decorator
                            _opik_decorated_func = track(project_name=project_name)(original_func)
                            logger.debug(f"Applied Opik @track decorator to {original_func.__name__}")
                    except Exception as e:
                        logger.warning(
                            f"Failed to apply @track decorator to {original_func.__name__}: {e}. "
                            "Function will execute without tracing."
                        )
                
                # Call the decorated function if available, otherwise call original
                try:
                    if _opik_decorated_func:
                        return _opik_decorated_func(*args, **kwargs)
                    else:
                        return original_func(*args, **kwargs)
                except Exception as e:
                    # Log the error but re-raise it
                    # Opik tracing failures should not prevent function execution
                    logger.error(f"Error in {original_func.__name__}: {e}", exc_info=True)
                    raise
            
            return sync_wrapper
    
    return decorator


def get_trace() -> Optional[Any]:
    """
    Safely get the current trace object.
    
    Returns None if Opik is unavailable or not enabled.
    
    IMPORTANT: Opik SDK is lazy-loaded here to avoid hanging on import.
    
    **Graceful Degradation:**
    - Returns None if Opik is disabled in config
    - Returns None if Opik service is unavailable
    - Returns None if trace context is not available
    - Logs warnings but doesn't crash
    
    Returns:
        Current trace object or None
    """
    if not settings.opik_enabled or not OpikClientManager.is_available():
        return None
    
    try:
        # Try to get current trace from Opik context
        # This works within @track decorated functions
        from opik.decorator import get_current_trace
        return get_current_trace()
    except (ImportError, AttributeError):
        # Fallback: try alternative import paths
        try:
            from opik import Opik
            client = Opik()
            # Return the client as a trace-like object
            return client
        except Exception as e:
            logger.debug(f"Could not get Opik trace context: {e}")
            return None
    except Exception as e:
        logger.warning(f"Failed to get current trace: {e}")
        return None


def safe_log_metrics(trace: Optional[Any], metrics: Dict[str, Any]) -> None:
    """
    Safely log metrics to the current trace.
    
    Handles Opik unavailability gracefully without raising exceptions.
    
    **Graceful Degradation:**
    - If trace is None, silently returns (Opik not available)
    - If logging fails, logs warning but doesn't crash
    - Metrics are lost if Opik is unavailable, but system continues
    
    Args:
        trace: Current trace object (can be None)
        metrics: Dictionary of metrics to log
        
    Example:
        trace = get_trace()
        safe_log_metrics(trace, {
            "tasks_count": 10,
            "generation_time_ms": 1234,
            "tokens_used": 450
        })
    """
    if trace is None:
        return
    
    try:
        trace.log_metrics(metrics)
    except Exception as e:
        logger.warning(
            f"Failed to log metrics to Opik: {e}. "
            f"Metrics will not be recorded, but execution continues."
        )


def safe_log_metadata(trace: Optional[Any], metadata: Dict[str, Any]) -> None:
    """
    Safely log metadata to the current trace.
    
    Handles Opik unavailability gracefully without raising exceptions.
    
    **Graceful Degradation:**
    - If trace is None, silently returns (Opik not available)
    - If logging fails, logs warning but doesn't crash
    - Metadata is lost if Opik is unavailable, but system continues
    
    Args:
        trace: Current trace object (can be None)
        metadata: Dictionary of metadata to log
        
    Example:
        trace = get_trace()
        safe_log_metadata(trace, {
            "user_id": "user-123",
            "goal_id": "goal-456",
            "model_version": "gpt-4o-mini"
        })
    """
    if trace is None:
        return
    
    try:
        trace.log_metadata(metadata)
    except Exception as e:
        logger.warning(
            f"Failed to log metadata to Opik: {e}. "
            f"Metadata will not be recorded, but execution continues."
        )


class TraceSpan:
    """
    Context manager for creating spans within a trace.
    
    Handles Opik unavailability gracefully.
    
    **Graceful Degradation:**
    - If trace is None, context manager is a no-op
    - If span creation fails, logs warning and continues
    - If span exit fails, logs warning but doesn't crash
    - Span metrics are lost if Opik is unavailable, but system continues
    
    Example:
        trace = get_trace()
        with TraceSpan(trace, "retrieve_goal_details"):
            goal_details = db.get_goal(goal_id)
    """
    
    def __init__(self, trace: Optional[Any], name: str) -> None:
        """
        Initialize a trace span.
        
        Args:
            trace: Current trace object (can be None)
            name: Name of the span
        """
        self.trace = trace
        self.name = name
        self.span = None
        self.start_time = None
    
    def __enter__(self) -> "TraceSpan":
        """Enter the span context"""
        if self.trace is None:
            return self
        
        try:
            self.start_time = time.time()
            self.span = self.trace.span(name=self.name)
            self.span.__enter__()
        except Exception as e:
            logger.warning(
                f"Failed to create span '{self.name}': {e}. "
                f"Span will not be recorded, but execution continues."
            )
            self.span = None
        
        return self
    
    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Exit the span context"""
        if self.span is None:
            return
        
        try:
            self.span.__exit__(exc_type, exc_val, exc_tb)
        except Exception as e:
            logger.warning(
                f"Failed to exit span '{self.name}': {e}. "
                f"Span metrics may not be recorded, but execution continues."
            )
    
    def log_span_metrics(self, metrics: Dict[str, Any]) -> None:
        """
        Log metrics for this span.
        
        Args:
            metrics: Dictionary of metrics to log
        """
        if self.span is None:
            return
        
        try:
            # Calculate duration if we have start time
            if self.start_time is not None:
                duration_ms = (time.time() - self.start_time) * 1000
                metrics = {**metrics, "duration_ms": duration_ms}
            
            self.span.log_metrics(metrics)
        except Exception as e:
            logger.warning(
                f"Failed to log span metrics for '{self.name}': {e}. "
                f"Span metrics will not be recorded, but execution continues."
            )


def create_span(trace: Optional[Any], name: str) -> TraceSpan:
    """
    Create a new span within the current trace.
    
    Args:
        trace: Current trace object (can be None)
        name: Name of the span
        
    Returns:
        TraceSpan context manager
        
    Example:
        trace = get_trace()
        with create_span(trace, "llm_call") as span:
            response = llm.generate(prompt)
            span.log_span_metrics({"tokens_used": 450})
    """
    return TraceSpan(trace, name)
