"""Feedback effectiveness tracking for learning from feedback

This service tracks the effectiveness of recommendations and feedback,
making data available for model retraining and continuous improvement.

Requirements: 3.1, 3.2, 3.3, 3.4, 3.5
"""

import logging
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone, timedelta
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func

from app.models.recommendation import Recommendation
from app.models.plan_feedback import PlanFeedback
from app.repositories.feedback_repository import FeedbackRepository
from app.services.opik_client import OpikClientManager
from app.services.trace_recorder import safe_track, get_trace, safe_log_metrics

logger = logging.getLogger(__name__)


class FeedbackEffectivenessTracker:
    """Tracks effectiveness of recommendations and feedback for model improvement
    
    This service:
    1. Collects feedback on recommendations (Requirement 3.1, 3.2)
    2. Tracks effectiveness of recommendations (Requirement 3.3)
    3. Makes feedback available for model retraining (Requirement 3.4)
    4. Analyzes what worked when goals are completed (Requirement 3.5)
    """

    def __init__(self, db: AsyncSession):
        """Initialize effectiveness tracker with database session
        
        Args:
            db: Database session for storing and retrieving feedback
        """
        self.db = db
        self.feedback_repo = FeedbackRepository(db)
        self._opik_client = None

    @property
    def opik_client(self):
        """Lazily initialize Opik client"""
        if self._opik_client is None:
            self._opik_client = OpikClientManager.get_client()
        return self._opik_client

    @safe_track(project_name="Feedback Effectiveness")
    async def track_recommendation_effectiveness(
        self,
        recommendation_id: UUID,
        user_id: UUID,
        rating: int,
        acted_upon: bool = False,
        outcome: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Track the effectiveness of a recommendation
        
        Requirement 3.3: Track effectiveness of recommendations
        
        Args:
            recommendation_id: ID of the recommendation
            user_id: ID of the user
            rating: User rating of the recommendation (1-5)
            acted_upon: Whether the user acted on the recommendation
            outcome: Optional outcome description
            
        Returns:
            Dictionary with effectiveness tracking result
        """
        trace = get_trace()
        
        try:
            # Get the recommendation
            stmt = select(Recommendation).where(
                and_(
                    Recommendation.id == recommendation_id,
                    Recommendation.user_id == user_id,
                )
            )
            result = await self.db.execute(stmt)
            recommendation = result.scalar_one_or_none()
            
            if not recommendation:
                logger.warning(
                    f"Recommendation not found: {recommendation_id}",
                    extra={"user_id": str(user_id)},
                )
                return {
                    "success": False,
                    "message": "Recommendation not found",
                }
            
            # Update recommendation with effectiveness data
            recommendation.rating = rating
            recommendation.is_acted_upon = "yes" if acted_upon else "no"
            recommendation.acted_upon_at = datetime.now(timezone.utc) if acted_upon else None
            
            # Calculate effectiveness score (0-1)
            # Higher rating + acted upon = higher effectiveness
            effectiveness_score = (rating / 5.0) * (1.0 if acted_upon else 0.5)
            recommendation.effectiveness_score = effectiveness_score
            
            # Store outcome in metadata
            if outcome:
                if not recommendation.meta_data:
                    recommendation.meta_data = {}
                recommendation.meta_data["outcome"] = outcome
            
            await self.db.flush()
            
            # Log metrics to Opik
            safe_log_metrics(trace, {
                "recommendation_id": str(recommendation_id),
                "rating": rating,
                "acted_upon": 1 if acted_upon else 0,
                "effectiveness_score": effectiveness_score,
                "recommendation_type": recommendation.type,
            })
            
            logger.info(
                f"Recommendation effectiveness tracked",
                extra={
                    "recommendation_id": str(recommendation_id),
                    "user_id": str(user_id),
                    "rating": rating,
                    "effectiveness_score": effectiveness_score,
                },
            )
            
            return {
                "success": True,
                "recommendation_id": str(recommendation_id),
                "effectiveness_score": effectiveness_score,
                "acted_upon": acted_upon,
            }
            
        except Exception as e:
            logger.error(
                f"Failed to track recommendation effectiveness: {e}",
                extra={"recommendation_id": str(recommendation_id)},
            )
            return {
                "success": False,
                "message": f"Failed to track effectiveness: {str(e)}",
            }

    @safe_track(project_name="Feedback Effectiveness")
    async def get_recommendation_effectiveness_data(
        self,
        recommendation_type: Optional[str] = None,
        min_rating: int = 1,
        max_rating: int = 5,
        days_back: int = 30,
        limit: int = 100,
    ) -> Dict[str, Any]:
        """
        Get recommendation effectiveness data for model retraining
        
        Requirement 3.4: Make feedback available for model retraining
        
        Args:
            recommendation_type: Optional filter by recommendation type
            min_rating: Minimum rating to include
            max_rating: Maximum rating to include
            days_back: Number of days to look back
            limit: Maximum number of records to return
            
        Returns:
            Dictionary with effectiveness data for retraining
        """
        trace = get_trace()
        
        try:
            # Build query
            cutoff_date = datetime.now(timezone.utc) - timedelta(days=days_back)
            
            stmt = select(Recommendation).where(
                and_(
                    Recommendation.rating.isnot(None),
                    Recommendation.rating >= min_rating,
                    Recommendation.rating <= max_rating,
                    Recommendation.created_at >= cutoff_date,
                )
            )
            
            if recommendation_type:
                stmt = stmt.where(Recommendation.type == recommendation_type)
            
            stmt = stmt.order_by(Recommendation.created_at.desc()).limit(limit)
            
            result = await self.db.execute(stmt)
            recommendations = result.scalars().all()
            
            # Prepare data for retraining
            training_data = []
            for rec in recommendations:
                training_data.append({
                    "id": str(rec.id),
                    "type": rec.type,
                    "message": rec.message,
                    "rating": rec.rating,
                    "effectiveness_score": rec.effectiveness_score,
                    "acted_upon": rec.is_acted_upon == "yes",
                    "context": rec.context,
                    "created_at": rec.created_at.isoformat() if rec.created_at else None,
                })
            
            # Calculate aggregate metrics
            ratings = [rec.rating for rec in recommendations if rec.rating]
            effectiveness_scores = [
                rec.effectiveness_score for rec in recommendations
                if rec.effectiveness_score is not None
            ]
            acted_upon_count = sum(
                1 for rec in recommendations if rec.is_acted_upon == "yes"
            )
            
            avg_rating = sum(ratings) / len(ratings) if ratings else None
            avg_effectiveness = (
                sum(effectiveness_scores) / len(effectiveness_scores)
                if effectiveness_scores
                else None
            )
            
            # Log metrics
            safe_log_metrics(trace, {
                "training_data_count": len(training_data),
                "average_rating": avg_rating or 0,
                "average_effectiveness": avg_effectiveness or 0,
                "acted_upon_percentage": (acted_upon_count / len(recommendations) * 100)
                if recommendations
                else 0,
                "days_back": days_back,
            })
            
            logger.info(
                f"Recommendation effectiveness data retrieved for retraining",
                extra={
                    "data_count": len(training_data),
                    "average_rating": avg_rating,
                    "average_effectiveness": avg_effectiveness,
                },
            )
            
            return {
                "success": True,
                "training_data": training_data,
                "metrics": {
                    "total_records": len(training_data),
                    "average_rating": avg_rating,
                    "average_effectiveness": avg_effectiveness,
                    "acted_upon_count": acted_upon_count,
                    "acted_upon_percentage": (acted_upon_count / len(recommendations) * 100)
                    if recommendations
                    else 0,
                },
            }
            
        except Exception as e:
            logger.error(
                f"Failed to get recommendation effectiveness data: {e}",
            )
            return {
                "success": False,
                "message": f"Failed to retrieve data: {str(e)}",
            }

    @safe_track(project_name="Feedback Effectiveness")
    async def analyze_goal_completion_feedback(
        self,
        goal_id: UUID,
        user_id: UUID,
        completion_status: str,
        time_to_complete_days: int,
        plan_feedback: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Analyze feedback when a goal is completed
        
        Requirement 3.5: Analyze what worked when goals are completed
        
        Args:
            goal_id: ID of the completed goal
            user_id: ID of the user
            completion_status: Status of completion (completed, abandoned, in_progress)
            time_to_complete_days: Actual time to complete
            plan_feedback: Optional feedback on the plan
            
        Returns:
            Dictionary with analysis results
        """
        trace = get_trace()
        
        try:
            # Get all plan feedback for this goal
            stmt = select(PlanFeedback).where(
                and_(
                    PlanFeedback.user_id == user_id,
                )
            )
            result = await self.db.execute(stmt)
            feedback_records = result.scalars().all()
            
            # Analyze feedback
            analysis = {
                "goal_id": str(goal_id),
                "user_id": str(user_id),
                "completion_status": completion_status,
                "time_to_complete_days": time_to_complete_days,
                "feedback_count": len(feedback_records),
                "average_rating": None,
                "average_effectiveness": None,
                "success_factors": [],
                "improvement_areas": [],
            }
            
            if feedback_records:
                # Calculate averages
                ratings = [f.rating for f in feedback_records if f.rating]
                effectiveness_scores = [
                    f.effectiveness_score for f in feedback_records
                    if f.effectiveness_score is not None
                ]
                
                if ratings:
                    analysis["average_rating"] = sum(ratings) / len(ratings)
                
                if effectiveness_scores:
                    analysis["average_effectiveness"] = (
                        sum(effectiveness_scores) / len(effectiveness_scores)
                    )
                
                # Identify success factors (high ratings + completed)
                if completion_status == "completed":
                    high_rating_feedback = [
                        f for f in feedback_records if f.rating and f.rating >= 4
                    ]
                    if high_rating_feedback:
                        analysis["success_factors"] = [
                            f.comment for f in high_rating_feedback if f.comment
                        ]
                
                # Identify improvement areas (low ratings)
                low_rating_feedback = [
                    f for f in feedback_records if f.rating and f.rating <= 2
                ]
                if low_rating_feedback:
                    analysis["improvement_areas"] = [
                        f.comment for f in low_rating_feedback if f.comment
                    ]
            
            # Log metrics
            safe_log_metrics(trace, {
                "goal_id": str(goal_id),
                "completion_status": completion_status,
                "time_to_complete_days": time_to_complete_days,
                "average_rating": analysis["average_rating"] or 0,
                "average_effectiveness": analysis["average_effectiveness"] or 0,
                "success_factors_count": len(analysis["success_factors"]),
                "improvement_areas_count": len(analysis["improvement_areas"]),
            })
            
            logger.info(
                f"Goal completion feedback analyzed",
                extra={
                    "goal_id": str(goal_id),
                    "user_id": str(user_id),
                    "completion_status": completion_status,
                    "average_rating": analysis["average_rating"],
                },
            )
            
            return {
                "success": True,
                "analysis": analysis,
            }
            
        except Exception as e:
            logger.error(
                f"Failed to analyze goal completion feedback: {e}",
                extra={"goal_id": str(goal_id)},
            )
            return {
                "success": False,
                "message": f"Failed to analyze feedback: {str(e)}",
            }

    @safe_track(project_name="Feedback Effectiveness")
    async def get_low_performing_recommendations(
        self,
        effectiveness_threshold: float = 0.3,
        limit: int = 50,
    ) -> Dict[str, Any]:
        """
        Get low-performing recommendations for improvement
        
        Requirement 3.4: Identify low-performing recommendations
        
        Args:
            effectiveness_threshold: Threshold below which recommendations are considered low-performing
            limit: Maximum number of records to return
            
        Returns:
            Dictionary with low-performing recommendations
        """
        trace = get_trace()
        
        try:
            # Get low-performing recommendations
            stmt = (
                select(Recommendation)
                .where(
                    and_(
                        Recommendation.effectiveness_score.isnot(None),
                        Recommendation.effectiveness_score < effectiveness_threshold,
                    )
                )
                .order_by(Recommendation.effectiveness_score.asc())
                .limit(limit)
            )
            
            result = await self.db.execute(stmt)
            recommendations = result.scalars().all()
            
            # Prepare data
            low_performing = []
            for rec in recommendations:
                low_performing.append({
                    "id": str(rec.id),
                    "type": rec.type,
                    "message": rec.message,
                    "effectiveness_score": rec.effectiveness_score,
                    "rating": rec.rating,
                    "acted_upon": rec.is_acted_upon == "yes",
                    "context": rec.context,
                })
            
            # Log metrics
            safe_log_metrics(trace, {
                "low_performing_count": len(low_performing),
                "effectiveness_threshold": effectiveness_threshold,
            })
            
            logger.info(
                f"Low-performing recommendations retrieved",
                extra={
                    "count": len(low_performing),
                    "threshold": effectiveness_threshold,
                },
            )
            
            return {
                "success": True,
                "low_performing_recommendations": low_performing,
                "count": len(low_performing),
            }
            
        except Exception as e:
            logger.error(
                f"Failed to get low-performing recommendations: {e}",
            )
            return {
                "success": False,
                "message": f"Failed to retrieve recommendations: {str(e)}",
            }
