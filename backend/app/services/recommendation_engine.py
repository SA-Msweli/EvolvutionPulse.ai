"""Recommendation Engine for generating and tracking personalized recommendations with Opik integration"""

import logging
import time
from typing import Dict, Any, List, Optional
from uuid import UUID
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.recommendation import Recommendation
from app.models.goal import Goal
from app.models.task import Task
from app.models.user import User
from app.repositories.goal_repository import GoalRepository
from app.repositories.task_repository import TaskRepository
from app.services.trace_recorder import (
    safe_track,
    get_trace,
    safe_log_metrics,
    safe_log_metadata,
    create_span,
)
from app.services.opik_performance import (
    sample_trace,
    get_metric_batcher,
)
from app.core.gemini_client import GeminiClient

logger = logging.getLogger(__name__)


class RecommendationEngine:
    """Engine for generating and tracking personalized recommendations with Opik tracing"""
    
    def __init__(self, db: AsyncSession, gemini_client: GeminiClient):
        """
        Initialize RecommendationEngine.
        
        Args:
            db: AsyncSession for database operations
            gemini_client: Gemini AI client for generating recommendations
        """
        self.db = db
        self.gemini_client = gemini_client
        self.goal_repository = GoalRepository(db)
        self.task_repository = TaskRepository(db)
    
    @sample_trace(sampling_manager=None)  # Uses global sampling manager
    @safe_track(project_name="Recommendations")
    async def generate_recommendations(
        self,
        user_id: UUID,
    ) -> List[Dict[str, Any]]:
        """
        Generate personalized recommendations for a user based on their goals and progress.
        
        Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5
        
        Automatically tracked by Opik:
        - Function inputs (user_id)
        - Function output (recommendations)
        - Execution time
        - Any exceptions
        
        Args:
            user_id: ID of the user
            
        Returns:
            List of recommendation dictionaries with id, type, message, action, etc.
            
        Raises:
            Exception: If recommendation generation fails
        """
        trace = get_trace()
        start_time = time.time()
        batcher = get_metric_batcher()
        
        try:
            # Log metadata
            safe_log_metadata(trace, {
                "user_id": str(user_id),
                "operation": "generate_recommendations",
            })
            
            # Span 1: Fetch user goals and progress
            with create_span(trace, "fetch_user_data") as span:
                user_goals = await self.goal_repository.get_user_goals(
                    user_id=user_id,
                    skip=0,
                    limit=50,
                )
                
                # Get user's tasks to understand progress
                user_tasks = await self.task_repository.get_user_tasks(
                    user_id=user_id,
                    skip=0,
                    limit=100,
                )
                
                span.log_span_metrics({
                    "goals_count": len(user_goals),
                    "tasks_count": len(user_tasks),
                })
            
            # Span 2: Analyze user performance
            with create_span(trace, "analyze_user_performance") as span:
                performance_analysis = self._analyze_user_performance(
                    goals=user_goals,
                    tasks=user_tasks,
                )
                
                span.log_span_metrics({
                    "completion_rate": performance_analysis.get("completion_rate", 0),
                    "on_track_count": performance_analysis.get("on_track_count", 0),
                    "falling_behind_count": performance_analysis.get("falling_behind_count", 0),
                })
            
            # Span 3: Generate recommendation prompt
            with create_span(trace, "prepare_recommendation_prompt") as span:
                prompt = self._prepare_recommendation_prompt(
                    goals=user_goals,
                    performance_analysis=performance_analysis,
                )
                
                span.log_span_metrics({"prompt_length": len(prompt)})
            
            # Span 4: Call Gemini API with fallback
            with create_span(trace, "gemini_api_call") as span:
                api_start = time.time()
                try:
                    response = await GeminiClient.generate_with_fallback(prompt)
                    api_duration = time.time() - api_start
                    
                    # Extract text from response
                    recommendations_text = response["text"]
                    model_used = response.get("model_used", "unknown")
                    is_fallback = response.get("fallback", False)
                    
                    span.log_span_metrics({
                        "api_duration_ms": api_duration * 1000,
                        "response_length": len(recommendations_text),
                        "model_used": model_used,
                        "fallback_used": 1 if is_fallback else 0,
                        "api_success": 1,
                    })
                except Exception as e:
                    logger.error(f"Gemini API call failed: {e}")
                    span.log_span_metrics({
                        "api_success": 0,
                        "api_error": str(e),
                    })
                    raise
            
            # Span 5: Parse recommendations
            with create_span(trace, "parse_recommendations") as span:
                recommendations = self._parse_recommendations(recommendations_text)
                span.log_span_metrics({
                    "recommendations_count": len(recommendations),
                })
            
            # Span 6: Validate recommendations
            with create_span(trace, "validate_recommendations") as span:
                is_valid = self._validate_recommendations(recommendations)
                span.log_span_metrics({"is_valid": 1 if is_valid else 0})
                
                if not is_valid:
                    raise ValueError("Generated recommendations failed validation")
            
            # Span 7: Store recommendations in database
            with create_span(trace, "store_recommendations") as span:
                stored_recommendations = await self._store_recommendations(
                    user_id=user_id,
                    recommendations=recommendations,
                )
                
                span.log_span_metrics({
                    "stored_count": len(stored_recommendations),
                })
            
            # Calculate metrics
            total_duration = time.time() - start_time
            tokens_used = self._estimate_tokens(prompt, recommendations_text)
            
            # Prepare metrics for batching
            metrics = {
                "recommendations_count": len(stored_recommendations),
                "generation_time_ms": total_duration * 1000,
                "tokens_used": tokens_used,
                "success": 1,
                "completion_rate": performance_analysis.get("completion_rate", 0),
            }
            
            # Use batch metric logging to reduce Opik API calls
            trace_id = trace.id if trace else "unknown"
            should_flush = batcher.add_metric(trace_id, metrics)
            
            # Log metrics (batched)
            safe_log_metrics(trace, metrics)
            
            # If batch should be flushed, do it asynchronously
            if should_flush:
                batch = batcher.get_batch(trace_id)
                if batch:
                    logger.debug(f"Flushing {len(batch)} batched metrics for trace {trace_id}")
            
            return stored_recommendations
            
        except Exception as e:
            logger.error(f"Recommendation generation failed: {e}", exc_info=True)
            
            # Log failure metrics
            total_duration = time.time() - start_time
            failure_metrics = {
                "generation_time_ms": total_duration * 1000,
                "success": 0,
                "error": str(e),
            }
            
            trace_id = trace.id if trace else "unknown"
            batcher.add_metric(trace_id, failure_metrics)
            safe_log_metrics(trace, failure_metrics)
            
            raise
    
    @safe_track(project_name="Recommendations")
    async def rate_recommendation(
        self,
        recommendation_id: UUID,
        rating: int,
        comment: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Rate a recommendation and record user feedback.
        
        Validates: Requirements 3.1, 3.2
        
        Args:
            recommendation_id: ID of the recommendation to rate
            rating: Rating value (1-5)
            comment: Optional comment from user
            
        Returns:
            Updated recommendation with rating
            
        Raises:
            ValueError: If rating is invalid or recommendation not found
        """
        from sqlalchemy import select
        
        trace = get_trace()
        
        try:
            # Validate rating
            if not isinstance(rating, int) or rating < 1 or rating > 5:
                raise ValueError(f"Rating must be between 1 and 5, got {rating}")
            
            # Log metadata
            safe_log_metadata(trace, {
                "recommendation_id": str(recommendation_id),
                "rating": rating,
                "has_comment": comment is not None,
            })
            
            # Fetch recommendation
            stmt = select(Recommendation).where(Recommendation.id == recommendation_id)
            result = await self.db.execute(stmt)
            recommendation = result.scalar_one_or_none()
            
            if not recommendation:
                raise ValueError(f"Recommendation {recommendation_id} not found")
            
            # Update rating
            recommendation.rating = rating
            recommendation.updated_at = datetime.now(timezone.utc)
            
            # Store comment in meta_data if provided
            if comment:
                if not recommendation.meta_data:
                    recommendation.meta_data = {}
                recommendation.meta_data["user_comment"] = comment
            
            await self.db.flush()
            
            # Log metrics
            safe_log_metrics(trace, {
                "rating_recorded": 1,
                "rating_value": rating,
                "success": 1,
            })
            
            return {
                "id": str(recommendation.id),
                "rating": recommendation.rating,
                "updated_at": recommendation.updated_at.isoformat(),
            }
            
        except Exception as e:
            logger.error(f"Failed to rate recommendation: {e}", exc_info=True)
            safe_log_metrics(trace, {
                "success": 0,
                "error": str(e),
            })
            raise
    
    @safe_track(project_name="Recommendations")
    async def track_recommendation_effectiveness(
        self,
        recommendation_id: UUID,
        acted_upon: bool,
        effectiveness_score: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Track whether a recommendation was acted upon and its effectiveness.
        
        Validates: Requirements 3.3, 3.4, 3.5
        
        Args:
            recommendation_id: ID of the recommendation
            acted_upon: Whether user acted on the recommendation
            effectiveness_score: Optional effectiveness score (0-1)
            
        Returns:
            Updated recommendation with effectiveness tracking
            
        Raises:
            ValueError: If recommendation not found
        """
        from sqlalchemy import select
        
        trace = get_trace()
        
        try:
            # Validate effectiveness score if provided
            if effectiveness_score is not None:
                if not isinstance(effectiveness_score, (int, float)) or effectiveness_score < 0 or effectiveness_score > 1:
                    raise ValueError(f"Effectiveness score must be between 0 and 1, got {effectiveness_score}")
            
            # Log metadata
            safe_log_metadata(trace, {
                "recommendation_id": str(recommendation_id),
                "acted_upon": acted_upon,
                "has_effectiveness_score": effectiveness_score is not None,
            })
            
            # Fetch recommendation using proper SQLAlchemy ORM query
            stmt = select(Recommendation).where(Recommendation.id == recommendation_id)
            result = await self.db.execute(stmt)
            recommendation = result.scalar_one_or_none()
            
            if not recommendation:
                raise ValueError(f"Recommendation {recommendation_id} not found")
            
            # Update effectiveness tracking
            recommendation.is_acted_upon = "yes" if acted_upon else "no"
            recommendation.acted_upon_at = datetime.now(timezone.utc) if acted_upon else None
            
            if effectiveness_score is not None:
                recommendation.effectiveness_score = effectiveness_score
            
            recommendation.updated_at = datetime.now(timezone.utc)
            
            await self.db.flush()
            
            # Log metrics
            safe_log_metrics(trace, {
                "effectiveness_tracked": 1,
                "acted_upon": 1 if acted_upon else 0,
                "effectiveness_score": effectiveness_score or 0,
                "success": 1,
            })
            
            return {
                "id": str(recommendation.id),
                "acted_upon": acted_upon,
                "effectiveness_score": recommendation.effectiveness_score,
                "updated_at": recommendation.updated_at.isoformat(),
            }
            
        except Exception as e:
            logger.error(f"Failed to track recommendation effectiveness: {e}", exc_info=True)
            safe_log_metrics(trace, {
                "success": 0,
                "error": str(e),
            })
            raise
    
    def _analyze_user_performance(
        self,
        goals: List[Goal],
        tasks: List[Task],
    ) -> Dict[str, Any]:
        """
        Analyze user's performance based on goals and tasks.
        
        Args:
            goals: List of user's goals
            tasks: List of user's tasks
            
        Returns:
            Performance analysis dictionary
        """
        if not goals:
            return {
                "completion_rate": 0,
                "on_track_count": 0,
                "falling_behind_count": 0,
                "excelling_count": 0,
            }
        
        # Count goals by status
        on_track_count = sum(1 for g in goals if g.status == "active")
        completed_count = sum(1 for g in goals if g.status == "completed")
        
        # Calculate completion rate
        completion_rate = completed_count / len(goals) if goals else 0
        
        # Count tasks by status
        completed_tasks = sum(1 for t in tasks if t.status == "completed")
        total_tasks = len(tasks)
        task_completion_rate = completed_tasks / total_tasks if total_tasks > 0 else 0
        
        # Determine if user is falling behind or excelling
        falling_behind_count = sum(1 for g in goals if g.status == "active" and g.deadline and g.deadline < datetime.now(timezone.utc))
        excelling_count = sum(1 for g in goals if g.status == "completed" and completed_count > len(goals) * 0.5)
        
        return {
            "completion_rate": round(completion_rate, 2),
            "on_track_count": on_track_count,
            "falling_behind_count": falling_behind_count,
            "excelling_count": excelling_count,
            "task_completion_rate": round(task_completion_rate, 2),
        }
    
    def _prepare_recommendation_prompt(
        self,
        goals: List[Goal],
        performance_analysis: Dict[str, Any],
    ) -> str:
        """
        Prepare the prompt for recommendation generation.
        
        Args:
            goals: List of user's goals
            performance_analysis: Performance analysis
            
        Returns:
            Formatted prompt for Gemini
        """
        goals_str = "\n".join([f"- {g.title} (Status: {g.status})" for g in goals[:10]])
        completion_rate = performance_analysis.get("completion_rate", 0)
        falling_behind = performance_analysis.get("falling_behind_count", 0)
        
        return f"""Generate personalized recommendations for a user with the following profile:

Current Goals:
{goals_str}

Performance Metrics:
- Completion Rate: {completion_rate * 100:.1f}%
- Goals Falling Behind: {falling_behind}

Based on this profile, generate 3-5 specific, actionable recommendations to help the user:
1. If falling behind: Recommend adjusting schedule or breaking down tasks
2. If excelling: Recommend more ambitious goals
3. If low success rate: Recommend goal refinement
4. General: Provide motivational support

Format the response as JSON with the following structure:
{{
    "recommendations": [
        {{
            "type": "schedule_adjustment|goal_refinement|motivation|ambitious_goal",
            "message": "...",
            "action": "...",
            "priority": "high|medium|low",
            "reasoning": "..."
        }},
        ...
    ]
}}"""
    
    def _parse_recommendations(self, response: str) -> List[Dict[str, Any]]:
        """
        Parse the recommendations response from Gemini.
        
        Args:
            response: Response text from Gemini
            
        Returns:
            List of parsed recommendations
        """
        import json
        
        try:
            # Try to extract JSON from response
            start_idx = response.find("{")
            end_idx = response.rfind("}") + 1
            
            if start_idx >= 0 and end_idx > start_idx:
                json_str = response[start_idx:end_idx]
                data = json.loads(json_str)
                return data.get("recommendations", [])
            else:
                # Fallback: return empty list
                return []
        except json.JSONDecodeError:
            logger.warning("Failed to parse recommendations JSON, using fallback")
            return []
    
    def _validate_recommendations(self, recommendations: List[Dict[str, Any]]) -> bool:
        """
        Validate the generated recommendations.
        
        Args:
            recommendations: Recommendations to validate
            
        Returns:
            True if recommendations are valid, False otherwise
        """
        # Must have at least one recommendation
        if len(recommendations) == 0:
            return False
        
        # Each recommendation must have required fields
        required_fields = ["type", "message", "action"]
        for rec in recommendations:
            for field in required_fields:
                if field not in rec or not rec.get(field):
                    return False
        
        return True
    
    async def _store_recommendations(
        self,
        user_id: UUID,
        recommendations: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Store recommendations in the database.
        
        Args:
            user_id: ID of the user
            recommendations: List of recommendations to store
            
        Returns:
            List of stored recommendations with IDs
        """
        stored = []
        
        for rec in recommendations:
            recommendation = Recommendation(
                user_id=user_id,
                type=rec.get("type", "general"),
                message=rec.get("message", ""),
                action=rec.get("action", ""),
                context={
                    "priority": rec.get("priority", "medium"),
                    "reasoning": rec.get("reasoning", ""),
                },
                meta_data={
                    "generated_at": datetime.now(timezone.utc).isoformat(),
                },
            )
            
            self.db.add(recommendation)
            await self.db.flush()
            
            stored.append({
                "id": str(recommendation.id),
                "type": recommendation.type,
                "message": recommendation.message,
                "action": recommendation.action,
                "created_at": recommendation.created_at.isoformat(),
            })
        
        return stored
    
    def _estimate_tokens(self, prompt: str, response: str) -> int:
        """
        Estimate token usage for the API call.
        
        Args:
            prompt: Input prompt
            response: Response text
            
        Returns:
            Estimated total tokens
        """
        # Rough estimation: ~4 characters per token
        prompt_tokens = len(prompt) // 4
        response_tokens = len(response) // 4
        return prompt_tokens + response_tokens
