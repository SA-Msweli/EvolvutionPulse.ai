"""Performance optimization for Opik integration

Implements:
- Sampling for high-volume operations
- Batch metric logging
- Background task logging
"""

import logging
import random
import asyncio
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from functools import wraps
from app.core.config import settings

logger = logging.getLogger(__name__)


@dataclass
class SamplingConfig:
    """Configuration for trace sampling"""

    enabled: bool = True
    rate: float = 1.0  # 1.0 = 100%, 0.1 = 10%
    min_rate: float = 0.0  # Minimum 0% (allow disabling sampling)
    max_rate: float = 1.0  # Maximum 100%

    def __post_init__(self):
        """Validate sampling rate"""
        self.rate = max(self.min_rate, min(self.max_rate, self.rate))


@dataclass
class MetricBatch:
    """Batch of metrics to be logged"""

    trace_id: str
    metrics: Dict[str, Any]
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class SamplingManager:
    """Manages trace sampling for high-volume operations"""

    def __init__(self, config: Optional[SamplingConfig] = None):
        """
        Initialize sampling manager

        Args:
            config: Sampling configuration
        """
        self.config = config or SamplingConfig(
            enabled=getattr(settings, "opik_sampling_enabled", True),
            rate=getattr(settings, "opik_sampling_rate", 1.0),
        )

    def should_sample(self) -> bool:
        """
        Determine if current operation should be sampled

        Returns:
            bool: True if operation should be traced, False otherwise
        """
        if not self.config.enabled:
            return True

        return random.random() < self.config.rate

    def set_rate(self, rate: float) -> None:
        """
        Set sampling rate dynamically

        Args:
            rate: Sampling rate (0.0 to 1.0)
        """
        self.config.rate = max(self.config.min_rate, min(self.config.max_rate, rate))
        logger.info(f"Sampling rate updated to {self.config.rate * 100:.1f}%")

    def get_rate(self) -> float:
        """Get current sampling rate"""
        return self.config.rate


class MetricBatcher:
    """Batches metrics before sending to Opik to reduce overhead"""

    def __init__(
        self,
        batch_size: int = 10,
        flush_interval_seconds: float = 5.0,
    ):
        """
        Initialize metric batcher

        Args:
            batch_size: Number of metrics to batch before flushing
            flush_interval_seconds: Maximum time to hold metrics before flushing
        """
        self.batch_size = batch_size
        self.flush_interval_seconds = flush_interval_seconds
        self.batches: Dict[str, List[MetricBatch]] = {}
        self.last_flush: Dict[str, datetime] = {}

    def add_metric(self, trace_id: str, metrics: Dict[str, Any]) -> bool:
        """
        Add metric to batch

        Args:
            trace_id: ID of the trace
            metrics: Metrics to batch

        Returns:
            bool: True if batch should be flushed, False otherwise
        """
        if trace_id not in self.batches:
            self.batches[trace_id] = []
            self.last_flush[trace_id] = datetime.now(timezone.utc)

        batch = MetricBatch(trace_id=trace_id, metrics=metrics)
        self.batches[trace_id].append(batch)

        # Check if batch should be flushed
        should_flush = self._should_flush(trace_id)

        return should_flush

    def _should_flush(self, trace_id: str) -> bool:
        """
        Determine if batch should be flushed

        Args:
            trace_id: ID of the trace

        Returns:
            bool: True if batch should be flushed
        """
        batch = self.batches.get(trace_id, [])

        # Flush if batch size reached
        if len(batch) >= self.batch_size:
            return True

        # Flush if flush interval exceeded
        last_flush = self.last_flush.get(trace_id, datetime.now(timezone.utc))
        elapsed = (datetime.now(timezone.utc) - last_flush).total_seconds()
        if elapsed >= self.flush_interval_seconds:
            return True

        return False

    def get_batch(self, trace_id: str) -> Optional[List[MetricBatch]]:
        """
        Get batch for flushing

        Args:
            trace_id: ID of the trace

        Returns:
            List of metrics or None if no batch
        """
        batch = self.batches.get(trace_id)
        if batch:
            self.last_flush[trace_id] = datetime.now(timezone.utc)
            del self.batches[trace_id]
            return batch

        return None

    def get_all_batches(self) -> Dict[str, List[MetricBatch]]:
        """
        Get all pending batches

        Returns:
            Dictionary of trace_id -> list of metrics
        """
        all_batches = self.batches.copy()
        self.batches.clear()
        for trace_id in all_batches:
            self.last_flush[trace_id] = datetime.now(timezone.utc)
        return all_batches

    def get_pending_count(self) -> int:
        """Get count of pending metrics across all batches"""
        return sum(len(batch) for batch in self.batches.values())


class BackgroundTaskLogger:
    """Logs metrics in background tasks to avoid blocking critical paths"""

    def __init__(self, batcher: Optional[MetricBatcher] = None):
        """
        Initialize background task logger

        Args:
            batcher: Metric batcher instance
        """
        self.batcher = batcher or MetricBatcher()
        self.pending_tasks: List[asyncio.Task] = []

    async def log_metrics_async(
        self,
        trace_id: str,
        metrics: Dict[str, Any],
        callback: Optional[Callable] = None,
    ) -> None:
        """
        Log metrics asynchronously in background

        Args:
            trace_id: ID of the trace
            metrics: Metrics to log
            callback: Optional callback function to execute after logging
        """
        try:
            # Add to batch
            should_flush = self.batcher.add_metric(trace_id, metrics)

            # If batch should be flushed, do it in background
            if should_flush:
                batch = self.batcher.get_batch(trace_id)
                if batch:
                    # Create background task
                    task = asyncio.create_task(
                        self._flush_batch(trace_id, batch, callback)
                    )
                    self.pending_tasks.append(task)

                    # Clean up completed tasks
                    self.pending_tasks = [
                        t for t in self.pending_tasks if not t.done()
                    ]

        except Exception as e:
            logger.error(f"Failed to log metrics asynchronously: {e}")

    async def _flush_batch(
        self,
        trace_id: str,
        batch: List[MetricBatch],
        callback: Optional[Callable] = None,
    ) -> None:
        """
        Flush batch of metrics

        Args:
            trace_id: ID of the trace
            batch: Batch of metrics to flush
            callback: Optional callback function
        """
        try:
            logger.debug(f"Flushed {len(batch)} metrics for trace {trace_id}")

            # Execute callback if provided
            if callback:
                if asyncio.iscoroutinefunction(callback):
                    await callback(trace_id, batch)
                else:
                    callback(trace_id, batch)

        except Exception as e:
            logger.error(f"Failed to flush batch for trace {trace_id}: {e}")

    async def flush_all(self) -> None:
        """Flush all pending batches"""
        all_batches = self.batcher.get_all_batches()

        tasks = []
        for trace_id, batch in all_batches.items():
            task = asyncio.create_task(self._flush_batch(trace_id, batch))
            tasks.append(task)

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    def get_pending_count(self) -> int:
        """Get count of pending metrics"""
        return self.batcher.get_pending_count()


def sample_trace(sampling_manager: Optional[SamplingManager] = None):
    """
    Decorator to sample traces for high-volume operations

    Args:
        sampling_manager: Optional SamplingManager instance

    Example:
        @sample_trace()
        def high_volume_operation():
            pass
    """
    manager = sampling_manager or SamplingManager()

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            if not manager.should_sample():
                logger.debug(f"Skipping trace for {func.__name__} (sampling)")
                return func(*args, **kwargs)

            return func(*args, **kwargs)

        return wrapper

    return decorator


def batch_metrics(
    batcher: Optional[MetricBatcher] = None,
    flush_callback: Optional[Callable] = None,
):
    """
    Decorator to batch metrics for a function

    Args:
        batcher: Optional MetricBatcher instance
        flush_callback: Optional callback when batch is flushed

    Example:
        @batch_metrics()
        def operation_with_metrics():
            pass
    """
    batch_mgr = batcher or MetricBatcher()

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            result = func(*args, **kwargs)

            # If result contains metrics, batch them
            if isinstance(result, dict) and "metrics" in result:
                trace_id = result.get("trace_id", "unknown")
                metrics = result.get("metrics", {})

                should_flush = batch_mgr.add_metric(trace_id, metrics)
                if should_flush and flush_callback:
                    batch = batch_mgr.get_batch(trace_id)
                    if batch:
                        flush_callback(trace_id, batch)

            return result

        return wrapper

    return decorator


# Global instances
_sampling_manager: Optional[SamplingManager] = None
_metric_batcher: Optional[MetricBatcher] = None
_background_logger: Optional[BackgroundTaskLogger] = None


def get_sampling_manager() -> SamplingManager:
    """Get or create global sampling manager"""
    global _sampling_manager
    if _sampling_manager is None:
        _sampling_manager = SamplingManager()
    return _sampling_manager


def get_metric_batcher() -> MetricBatcher:
    """Get or create global metric batcher"""
    global _metric_batcher
    if _metric_batcher is None:
        _metric_batcher = MetricBatcher()
    return _metric_batcher


def get_background_logger() -> BackgroundTaskLogger:
    """Get or create global background task logger"""
    global _background_logger
    if _background_logger is None:
        _background_logger = BackgroundTaskLogger(get_metric_batcher())
    return _background_logger
