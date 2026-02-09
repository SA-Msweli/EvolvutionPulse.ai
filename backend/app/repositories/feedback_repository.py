"""Feedback repository for database operations on plan feedback"""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.plan_feedback import PlanFeedback


class FeedbackRepository:
    """Repository for plan feedback database operations"""

    def __init__(self, db: AsyncSession):
        """Initialize repository with database session"""
        self.db = db

    async def create_feedback(
        self,
        plan_id: UUID,
        user_id: UUID,
        rating: Optional[int] = None,
        comment: Optional[str] = None,
        effectiveness_score: Optional[int] = None,
        completion_status: Optional[str] = None,
        time_to_complete_days: Optional[int] = None,
        helpful: Optional[str] = None,
    ) -> PlanFeedback:
        """Create a new feedback record"""
        feedback = PlanFeedback(
            plan_id=plan_id,
            user_id=user_id,
            rating=rating,
            comment=comment,
            effectiveness_score=effectiveness_score,
            completion_status=completion_status,
            time_to_complete_days=time_to_complete_days,
            helpful=helpful,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        self.db.add(feedback)
        await self.db.flush()
        return feedback

    async def get_feedback_by_id(self, feedback_id: UUID) -> Optional[PlanFeedback]:
        """Get feedback by ID"""
        stmt = select(PlanFeedback).where(PlanFeedback.id == feedback_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_plan_feedback(
        self,
        plan_id: UUID,
        skip: int = 0,
        limit: int = 20,
    ) -> list[PlanFeedback]:
        """Get all feedback for a plan"""
        stmt = (
            select(PlanFeedback)
            .where(PlanFeedback.plan_id == plan_id)
            .order_by(PlanFeedback.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def get_user_feedback(
        self,
        user_id: UUID,
        skip: int = 0,
        limit: int = 20,
    ) -> list[PlanFeedback]:
        """Get all feedback from a user"""
        stmt = (
            select(PlanFeedback)
            .where(PlanFeedback.user_id == user_id)
            .order_by(PlanFeedback.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def get_plan_user_feedback(
        self,
        plan_id: UUID,
        user_id: UUID,
    ) -> Optional[PlanFeedback]:
        """Get feedback for a specific plan from a specific user"""
        stmt = select(PlanFeedback).where(
            and_(
                PlanFeedback.plan_id == plan_id,
                PlanFeedback.user_id == user_id,
            )
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def count_plan_feedback(self, plan_id: UUID) -> int:
        """Count feedback records for a plan"""
        stmt = select(PlanFeedback).where(PlanFeedback.plan_id == plan_id)
        result = await self.db.execute(stmt)
        return len(result.scalars().all())

    async def get_average_rating(self, plan_id: UUID) -> Optional[float]:
        """Get average rating for a plan"""
        stmt = select(PlanFeedback).where(PlanFeedback.plan_id == plan_id)
        result = await self.db.execute(stmt)
        feedback_list = result.scalars().all()

        if not feedback_list:
            return None

        ratings = [f.rating for f in feedback_list if f.rating is not None]
        if not ratings:
            return None

        return sum(ratings) / len(ratings)

    async def get_effectiveness_score(self, plan_id: UUID) -> Optional[float]:
        """Get average effectiveness score for a plan"""
        stmt = select(PlanFeedback).where(PlanFeedback.plan_id == plan_id)
        result = await self.db.execute(stmt)
        feedback_list = result.scalars().all()

        if not feedback_list:
            return None

        scores = [f.effectiveness_score for f in feedback_list if f.effectiveness_score is not None]
        if not scores:
            return None

        return sum(scores) / len(scores)

    async def update_feedback(
        self,
        feedback_id: UUID,
        updates: dict,
    ) -> Optional[PlanFeedback]:
        """Update feedback fields"""
        feedback = await self.get_feedback_by_id(feedback_id)
        if not feedback:
            return None

        # Update allowed fields
        allowed_fields = {
            "rating",
            "comment",
            "effectiveness_score",
            "completion_status",
            "time_to_complete_days",
            "helpful",
        }

        for field, value in updates.items():
            if field in allowed_fields:
                setattr(feedback, field, value)

        feedback.updated_at = datetime.now(timezone.utc)
        await self.db.flush()
        await self.db.refresh(feedback)

        return feedback

    async def delete_feedback(self, feedback_id: UUID) -> bool:
        """Delete a feedback record"""
        feedback = await self.get_feedback_by_id(feedback_id)
        if not feedback:
            return False

        await self.db.delete(feedback)
        await self.db.flush()
        return True
