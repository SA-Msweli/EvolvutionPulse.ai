"""Feedback collection and management for Opik integration"""

import logging
from typing import Optional, List, Literal
from datetime import datetime, timezone
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import Depends

from app.core.config import settings
from app.core.database import get_db
from app.services.opik_client import OpikClientManager
from app.repositories.feedback_repository import FeedbackRepository

logger = logging.getLogger(__name__)

FeedbackType = Literal["rating", "binary", "text"]


class FeedbackCollector:
    """Manages feedback collection and retrieval via Opik and database"""

    def __init__(self, db: Optional[AsyncSession] = None):
        """Initialize FeedbackCollector with Opik client and optional database session
        
        IMPORTANT: Opik client initialization is deferred to first use
        to avoid hanging on import. The client is only initialized when
        actually needed, not at import time.
        """
        # Defer Opik client initialization to first use
        self._client = None
        self._is_available = None
        self.db = db
        self.feedback_repo = FeedbackRepository(db) if db else None

    @property
    def client(self):
        """Lazily initialize and return Opik client"""
        if self._client is None and self._is_available is None:
            self._client = OpikClientManager.get_client()
            self._is_available = OpikClientManager.is_available()
        return self._client

    @property
    def is_available(self):
        """Lazily check if Opik is available"""
        if self._is_available is None:
            self._is_available = OpikClientManager.is_available()
        return self._is_available

    def record_feedback(
        self,
        trace_id: str,
        feedback_type: FeedbackType,
        value: Optional[int | str | bool] = None,
        comment: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> bool:
        """
        Record feedback for a trace

        Args:
            trace_id: ID of the trace to record feedback for
            feedback_type: Type of feedback ("rating", "binary", "text")
            value: Feedback value (1-5 for rating, 0/1 for binary, text for text)
            comment: Optional comment or explanation
            metadata: Optional additional metadata

        Returns:
            bool: True if feedback was recorded successfully, False otherwise

        Requirements: 7.1, 7.2, 7.3
        """
        if not self.is_available or not self.client:
            logger.warning("Opik client not available - feedback not recorded")
            return False

        try:
            # Validate feedback type
            if feedback_type not in ("rating", "binary", "text"):
                logger.error(f"Invalid feedback type: {feedback_type}")
                return False

            # Validate value based on feedback type
            if feedback_type == "rating":
                if not isinstance(value, int) or value < 1 or value > 5:
                    logger.error(f"Invalid rating value: {value}. Must be 1-5")
                    return False
            elif feedback_type == "binary":
                if not isinstance(value, (int, bool)) or value not in (0, 1, True, False):
                    logger.error(f"Invalid binary value: {value}. Must be 0/1 or True/False")
                    return False
            elif feedback_type == "text":
                if not isinstance(value, str):
                    logger.error(f"Invalid text value: {value}. Must be string")
                    return False

            # Record feedback via Opik
            self.client.log_feedback(
                trace_id=trace_id,
                feedback_type=feedback_type,
                value=value,
                comment=comment,
            )

            logger.info(
                f"Feedback recorded successfully",
                extra={
                    "trace_id": trace_id,
                    "feedback_type": feedback_type,
                    "value": value,
                },
            )
            return True

        except Exception as e:
            logger.error(
                f"Failed to record feedback: {e}",
                extra={
                    "trace_id": trace_id,
                    "feedback_type": feedback_type,
                },
            )
            return False

    def get_feedback(
        self,
        trace_id: str,
    ) -> Optional[List[dict]]:
        """
        Retrieve feedback for a trace

        Args:
            trace_id: ID of the trace to retrieve feedback for

        Returns:
            List of feedback records or None if retrieval failed

        Requirements: 7.1, 7.2
        """
        if not self.is_available or not self.client:
            logger.warning("Opik client not available - feedback not retrieved")
            return None

        try:
            # Retrieve feedback via Opik SDK
            # The Opik SDK provides get_feedback method for retrieving feedback by trace_id
            feedback_list = self.client.get_feedback(trace_id=trace_id)

            logger.info(
                f"Feedback retrieved successfully",
                extra={
                    "trace_id": trace_id,
                    "feedback_count": len(feedback_list) if feedback_list else 0,
                },
            )
            return feedback_list

        except AttributeError:
            # If get_feedback is not available in Opik SDK, log and return None
            logger.warning(
                "Opik SDK does not support get_feedback method - returning None"
            )
            return None
        except Exception as e:
            logger.error(
                f"Failed to retrieve feedback: {e}",
                extra={"trace_id": trace_id},
            )
            return None

    async def record_plan_feedback(
        self,
        plan_id: UUID,
        user_id: UUID,
        trace_id: str,
        rating: int,
        comment: Optional[str] = None,
        effectiveness_score: Optional[int] = None,
        completion_status: Optional[str] = None,
        time_to_complete_days: Optional[int] = None,
    ) -> bool:
        """
        Record feedback on a generated plan

        Args:
            plan_id: ID of the plan
            user_id: ID of the user providing feedback
            trace_id: ID of the trace that generated the plan
            rating: User rating (1-5)
            comment: Optional comment
            effectiveness_score: Optional effectiveness score (1-5)
            completion_status: Optional completion status (completed, abandoned, in_progress)
            time_to_complete_days: Optional actual time to complete in days

        Returns:
            bool: True if feedback was recorded successfully

        Requirements: 9.1, 9.2, 9.3, 9.4, 9.5
        """
        # Record to Opik
        opik_success = self.record_feedback(
            trace_id=trace_id,
            feedback_type="rating",
            value=rating,
            comment=comment,
            metadata={
                "plan_id": str(plan_id),
                "user_id": str(user_id),
                "effectiveness_score": effectiveness_score,
                "completion_status": completion_status,
                "time_to_complete_days": time_to_complete_days,
            },
        )

        # Record to database if available
        db_success = True
        if self.feedback_repo:
            try:
                await self.feedback_repo.create_feedback(
                    plan_id=plan_id,
                    user_id=user_id,
                    rating=rating,
                    comment=comment,
                    effectiveness_score=effectiveness_score,
                    completion_status=completion_status,
                    time_to_complete_days=time_to_complete_days,
                    helpful="yes" if rating >= 4 else "no" if rating <= 2 else "neutral",
                )
                logger.info(
                    f"Plan feedback recorded to database",
                    extra={
                        "plan_id": str(plan_id),
                        "user_id": str(user_id),
                        "rating": rating,
                    },
                )
            except Exception as e:
                logger.error(
                    f"Failed to record plan feedback to database: {e}",
                    extra={
                        "plan_id": str(plan_id),
                        "user_id": str(user_id),
                    },
                )
                db_success = False

        return opik_success and db_success

    async def get_plan_feedback(
        self,
        plan_id: UUID,
        skip: int = 0,
        limit: int = 20,
    ) -> Optional[dict]:
        """
        Retrieve feedback for a plan

        Args:
            plan_id: ID of the plan
            skip: Number of records to skip
            limit: Maximum number of records to return

        Returns:
            dict with feedback data or None if retrieval failed

        Requirements: 9.1, 9.2, 9.3
        """
        if not self.feedback_repo:
            logger.warning("Database not available - feedback not retrieved")
            return None

        try:
            feedback_list = await self.feedback_repo.get_plan_feedback(
                plan_id=plan_id,
                skip=skip,
                limit=limit,
            )

            average_rating = await self.feedback_repo.get_average_rating(plan_id)
            effectiveness_score = await self.feedback_repo.get_effectiveness_score(plan_id)
            total_count = await self.feedback_repo.count_plan_feedback(plan_id)

            logger.info(
                f"Plan feedback retrieved successfully",
                extra={
                    "plan_id": str(plan_id),
                    "feedback_count": len(feedback_list),
                    "average_rating": average_rating,
                },
            )

            return {
                "plan_id": str(plan_id),
                "total_count": total_count,
                "average_rating": average_rating,
                "effectiveness_score": effectiveness_score,
                "feedback": [
                    {
                        "id": str(f.id),
                        "user_id": str(f.user_id),
                        "rating": f.rating,
                        "comment": f.comment,
                        "effectiveness_score": f.effectiveness_score,
                        "completion_status": f.completion_status,
                        "time_to_complete_days": f.time_to_complete_days,
                        "helpful": f.helpful,
                        "created_at": f.created_at.isoformat() if f.created_at else None,
                    }
                    for f in feedback_list
                ],
            }

        except Exception as e:
            logger.error(
                f"Failed to retrieve plan feedback: {e}",
                extra={"plan_id": str(plan_id)},
            )
            return None

    async def record_recommendation_feedback(
        self,
        recommendation_id: UUID,
        user_id: UUID,
        trace_id: str,
        helpful: bool,
        reason: Optional[str] = None,
    ) -> bool:
        """
        Record feedback on a recommendation

        Args:
            recommendation_id: ID of the recommendation
            user_id: ID of the user providing feedback
            trace_id: ID of the trace that generated the recommendation
            helpful: Whether the recommendation was helpful
            reason: Optional reason for the feedback

        Returns:
            bool: True if feedback was recorded successfully

        Requirements: 9.1, 9.2, 9.3
        """
        return self.record_feedback(
            trace_id=trace_id,
            feedback_type="binary",
            value=1 if helpful else 0,
            comment=reason,
            metadata={
                "recommendation_id": str(recommendation_id),
                "user_id": str(user_id),
            },
        )

    async def record_coaching_feedback(
        self,
        coaching_id: UUID,
        user_id: UUID,
        trace_id: str,
        rating: int,
        comment: Optional[str] = None,
    ) -> bool:
        """
        Record feedback on a coaching recommendation

        Args:
            coaching_id: ID of the coaching recommendation
            user_id: ID of the user providing feedback
            trace_id: ID of the trace that generated the coaching
            rating: User rating (1-5)
            comment: Optional comment

        Returns:
            bool: True if feedback was recorded successfully

        Requirements: 9.1, 9.2, 9.3
        """
        return self.record_feedback(
            trace_id=trace_id,
            feedback_type="rating",
            value=rating,
            comment=comment,
            metadata={
                "coaching_id": str(coaching_id),
                "user_id": str(user_id),
            },
        )

    def health_check(self) -> dict:
        """
        Check if feedback collection is available

        Returns:
            dict: Health check result
        """
        return {
            "available": self.is_available,
            "status": "healthy" if self.is_available else "unavailable",
        }


def get_feedback_collector(db: Optional[AsyncSession] = Depends(get_db)) -> FeedbackCollector:
    """Dependency injection function to get FeedbackCollector instance
    
    Args:
        db: Database session for storing feedback
        
    Returns:
        FeedbackCollector instance
    """
    return FeedbackCollector(db=db)

