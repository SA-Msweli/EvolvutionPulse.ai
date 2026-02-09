"""Performance Analytics Service for identifying patterns and generating insights"""

import time
from uuid import UUID
from datetime import datetime, timedelta, UTC
from typing import Dict, List, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_

from app.models.task import Task
from app.models.goal import Goal
from app.models.plan import Plan
from app.models.performance_analysis import PerformanceAnalysis
from app.models.coaching_message import CoachingMessage
from app.models.recommendation import Recommendation
from app.utils.logger import Logger
from app.services.opik_client import get_opik_client
from app.core.gemini_client import GeminiClient

logger = Logger(__name__)


def get_trace():
    """Get current Opik trace if available"""
    try:
        from opik import get_current_trace
        return get_current_trace()
    except Exception:
        return None


def safe_log_metadata(trace, metadata: Dict[str, Any]) -> None:
    """Safely log metadata to trace"""
    if trace:
        try:
            trace.log_metadata(metadata)
        except Exception as e:
            logger.warning(f"Failed to log metadata to Opik: {e}")


def safe_log_metrics(trace, metrics: Dict[str, Any]) -> None:
    """Safely log metrics to trace"""
    if trace:
        try:
            trace.log_metrics(metrics)
        except Exception as e:
            logger.warning(f"Failed to log metrics to Opik: {e}")


def create_span(trace, name: str):
    """Create a span in the trace"""
    if trace:
        try:
            return trace.span(name=name)
        except Exception as e:
            logger.warning(f"Failed to create span {name}: {e}")
            return None
    return None


class PerformanceAnalytics:
    """Service for analyzing user performance and generating insights
    
    Validates Requirements 6.1-6.5:
    - 6.1: WHEN a user views analytics, provide AI-generated insights
    - 6.2: WHEN a user views analytics, identify productivity patterns
    - 6.3: WHEN a user views analytics, identify success patterns
    - 6.4: WHEN a user views analytics, identify failure patterns
    - 6.5: WHEN analytics are generated, track them with Opik
    """

    def __init__(self, db: AsyncSession, gemini_client: GeminiClient):
        """Initialize PerformanceAnalytics service
        
        Args:
            db: Database session
            gemini_client: Gemini client for AI analysis
        """
        self.db = db
        self.gemini_client = gemini_client

    async def analyze_performance(
        self,
        user_id: str,
        goal_id: Optional[str] = None,
        days: int = 30,
    ) -> Dict[str, Any]:
        """Analyze user performance and generate insights
        
        Validates Requirements 6.1-6.5:
        - 6.1: WHEN a user views analytics, provide AI-generated insights
        - 6.2: WHEN a user views analytics, identify productivity patterns
        - 6.3: WHEN a user views analytics, identify success patterns
        - 6.4: WHEN a user views analytics, identify failure patterns
        - 6.5: WHEN analytics are generated, track them with Opik
        
        Args:
            user_id: ID of the user
            goal_id: Optional ID of the goal to analyze
            days: Number of days to analyze (default 30)
            
        Returns:
            Performance analysis with insights and recommendations
            
        Raises:
            Exception: If analysis generation fails
        """
        trace = get_trace()
        start_time = time.time()
        
        try:
            # Log metadata
            safe_log_metadata(trace, {
                "user_id": str(user_id),
                "goal_id": str(goal_id) if goal_id else None,
                "analysis_days": days,
            })
            
            # Span 1: Gather performance data
            with create_span(trace, "gather_performance_data") as span:
                perf_data = await self._gather_performance_data(
                    user_id=user_id,
                    goal_id=goal_id,
                    days=days,
                )
                if span:
                    safe_log_metrics(span, {
                        "tasks_completed": perf_data.get("tasks_completed", 0),
                        "tasks_total": perf_data.get("tasks_total", 0),
                        "on_time_percentage": perf_data.get("on_time_percentage", 0),
                    })
            
            # Span 2: Prepare analysis prompt
            with create_span(trace, "prepare_analysis_prompt") as span:
                prompt = self._prepare_analysis_prompt(
                    performance_data=perf_data,
                    days=days,
                )
                if span:
                    safe_log_metrics(span, {"prompt_length": len(prompt)})
            
            # Span 3: Generate analysis with Gemini
            with create_span(trace, "generate_analysis") as span:
                api_start = time.time()
                response = await GeminiClient.generate_with_fallback(
                    prompt,
                    stage="analytics"
                )
                api_duration = time.time() - api_start
                analysis_text = response["text"]
                model_used = response.get("model_used", "unknown")
                
                if span:
                    safe_log_metrics(span, {
                        "api_duration_ms": api_duration * 1000,
                        "model_used": model_used,
                    })
            
            # Span 4: Parse analysis
            with create_span(trace, "parse_analysis_response") as span:
                analysis_data = self._parse_analysis_response(analysis_text)
                if span:
                    safe_log_metrics(span, {
                        "has_patterns": bool(analysis_data.get("patterns")),
                        "has_recommendations": bool(analysis_data.get("recommendations")),
                    })
            
            # Span 5: Store performance analysis
            with create_span(trace, "store_performance_analysis") as span:
                perf_analysis = await self._store_performance_analysis(
                    user_id=user_id,
                    goal_id=goal_id,
                    analysis_data=analysis_data,
                    performance_data=perf_data,
                )
                if span:
                    safe_log_metrics(span, {
                        "analysis_id": str(perf_analysis.id),
                        "overall_score": perf_analysis.overall_score,
                    })
            
            # Log final metrics
            duration = time.time() - start_time
            safe_log_metrics(trace, {
                "total_duration_ms": duration * 1000,
                "overall_score": perf_analysis.overall_score,
                "success": True,
            })
            
            return {
                "id": str(perf_analysis.id),
                "overall_score": perf_analysis.overall_score,
                "productivity_pattern": perf_analysis.productivity_pattern,
                "success_pattern": perf_analysis.success_pattern,
                "failure_pattern": perf_analysis.failure_pattern,
                "recommendations": perf_analysis.recommendations or [],
                "strengths": perf_analysis.strengths or [],
                "weaknesses": perf_analysis.weaknesses or [],
                "analysis_period_start": perf_analysis.analysis_period_start.isoformat() if perf_analysis.analysis_period_start else None,
                "analysis_period_end": perf_analysis.analysis_period_end.isoformat() if perf_analysis.analysis_period_end else None,
                "created_at": perf_analysis.created_at.isoformat(),
            }
            
        except Exception as e:
            logger.error(f"Error analyzing performance: {e}", exc_info=True)
            safe_log_metrics(trace, {
                "error": str(e),
                "success": False,
            })
            raise

    async def _gather_performance_data(
        self,
        user_id: str,
        goal_id: Optional[str] = None,
        days: int = 30,
    ) -> Dict[str, Any]:
        """Gather performance data for analysis
        
        Args:
            user_id: ID of the user
            goal_id: Optional ID of the goal
            days: Number of days to analyze
            
        Returns:
            Dictionary with performance metrics
        """
        try:
            user_id_uuid = UUID(user_id) if isinstance(user_id, str) else user_id
            goal_id_uuid = UUID(goal_id) if goal_id and isinstance(goal_id, str) else goal_id
            
            # Calculate date range
            end_date = datetime.now(UTC)
            start_date = end_date - timedelta(days=days)
            
            # Build query for tasks
            query = select(Task).where(
                and_(
                    Task.user_id == user_id_uuid,
                    Task.created_at >= start_date,
                    Task.created_at <= end_date,
                )
            )
            
            if goal_id_uuid:
                # Get plan IDs for this goal
                plan_query = select(Plan.id).where(Plan.goal_id == goal_id_uuid)
                plans = await self.db.execute(plan_query)
                plan_ids = [p[0] for p in plans.fetchall()]
                
                if plan_ids:
                    query = query.where(Task.plan_id.in_(plan_ids))
                else:
                    # No plans for this goal
                    return {
                        "tasks_completed": 0,
                        "tasks_total": 0,
                        "on_time_percentage": 0,
                        "on_time_count": 0,
                        "late_count": 0,
                        "early_count": 0,
                        "completion_rate": 0,
                        "average_completion_time_hours": 0,
                    }
            
            # Execute query
            result = await self.db.execute(query)
            tasks = result.scalars().all()
            
            # Calculate metrics
            total_tasks = len(tasks)
            completed_tasks = [t for t in tasks if t.status == "completed"]
            completed_count = len(completed_tasks)
            
            # Calculate on-time metrics
            on_time_count = 0
            late_count = 0
            early_count = 0
            
            for task in completed_tasks:
                if task.due_date and task.completed_at:
                    if task.completed_at <= task.due_date:
                        on_time_count += 1
                    else:
                        late_count += 1
                elif task.completed_at:
                    early_count += 1
            
            on_time_percentage = (on_time_count / completed_count * 100) if completed_count > 0 else 0
            completion_rate = (completed_count / total_tasks * 100) if total_tasks > 0 else 0
            
            # Calculate average completion time
            total_hours = 0
            for task in completed_tasks:
                if task.actual_duration_hours:
                    total_hours += task.actual_duration_hours
            
            average_completion_time = (total_hours / completed_count) if completed_count > 0 else 0
            
            return {
                "tasks_completed": completed_count,
                "tasks_total": total_tasks,
                "on_time_percentage": on_time_percentage,
                "on_time_count": on_time_count,
                "late_count": late_count,
                "early_count": early_count,
                "completion_rate": completion_rate,
                "average_completion_time_hours": average_completion_time,
            }
            
        except Exception as e:
            logger.error(f"Error gathering performance data: {e}", exc_info=True)
            raise

    def _prepare_analysis_prompt(
        self,
        performance_data: Dict[str, Any],
        days: int,
    ) -> str:
        """Prepare prompt for performance analysis
        
        Args:
            performance_data: Performance metrics
            days: Number of days analyzed
            
        Returns:
            Prompt for Gemini API
        """
        prompt = f"""Analyze the following user performance data and provide insights about their productivity, success patterns, and failure patterns.

Performance Data (Last {days} days):
- Tasks Completed: {performance_data.get('tasks_completed', 0)} out of {performance_data.get('tasks_total', 0)}
- Completion Rate: {performance_data.get('completion_rate', 0):.1f}%
- On-Time Completion: {performance_data.get('on_time_percentage', 0):.1f}%
- On-Time Tasks: {performance_data.get('on_time_count', 0)}
- Late Tasks: {performance_data.get('late_count', 0)}
- Early Tasks: {performance_data.get('early_count', 0)}
- Average Completion Time: {performance_data.get('average_completion_time_hours', 0):.1f} hours

Based on this data, provide a JSON response with the following structure:
{{
  "overall_score": <number 0-100>,
  "productivity_pattern": "<description of productivity pattern>",
  "success_pattern": "<description of what's working well>",
  "failure_pattern": "<description of challenges>",
  "strengths": ["<strength1>", "<strength2>", ...],
  "weaknesses": ["<weakness1>", "<weakness2>", ...],
  "recommendations": ["<recommendation1>", "<recommendation2>", ...]
}}

Ensure the response is valid JSON that can be parsed."""
        
        return prompt

    def _parse_analysis_response(self, response_text: str) -> Dict[str, Any]:
        """Parse analysis response from Gemini
        
        Args:
            response_text: Response text from Gemini API
            
        Returns:
            Parsed analysis data
        """
        try:
            import json
            
            # Try to extract JSON from response
            start_idx = response_text.find('{')
            end_idx = response_text.rfind('}') + 1
            
            if start_idx >= 0 and end_idx > start_idx:
                json_str = response_text[start_idx:end_idx]
                data = json.loads(json_str)
                
                return {
                    "overall_score": data.get("overall_score", 50),
                    "productivity_pattern": data.get("productivity_pattern", ""),
                    "success_pattern": data.get("success_pattern", ""),
                    "failure_pattern": data.get("failure_pattern", ""),
                    "strengths": data.get("strengths", []),
                    "weaknesses": data.get("weaknesses", []),
                    "recommendations": data.get("recommendations", []),
                    "patterns": {
                        "productivity": data.get("productivity_pattern", ""),
                        "success": data.get("success_pattern", ""),
                        "failure": data.get("failure_pattern", ""),
                    }
                }
            else:
                # Fallback if JSON not found
                return {
                    "overall_score": 50,
                    "productivity_pattern": response_text[:200],
                    "success_pattern": "",
                    "failure_pattern": "",
                    "strengths": [],
                    "weaknesses": [],
                    "recommendations": [],
                    "patterns": {}
                }
                
        except Exception as e:
            logger.error(f"Error parsing analysis response: {e}", exc_info=True)
            return {
                "overall_score": 50,
                "productivity_pattern": "",
                "success_pattern": "",
                "failure_pattern": "",
                "strengths": [],
                "weaknesses": [],
                "recommendations": [],
                "patterns": {}
            }

    async def _store_performance_analysis(
        self,
        user_id: str,
        goal_id: Optional[str],
        analysis_data: Dict[str, Any],
        performance_data: Dict[str, Any],
    ) -> PerformanceAnalysis:
        """Store performance analysis in database
        
        Args:
            user_id: ID of the user
            goal_id: Optional ID of the goal
            analysis_data: Analysis data from Gemini
            performance_data: Performance metrics
            
        Returns:
            Stored PerformanceAnalysis object
        """
        try:
            user_id_uuid = UUID(user_id) if isinstance(user_id, str) else user_id
            goal_id_uuid = UUID(goal_id) if goal_id and isinstance(goal_id, str) else goal_id
            
            # Create performance analysis record
            perf_analysis = PerformanceAnalysis(
                user_id=user_id_uuid,
                goal_id=goal_id_uuid,
                overall_score=analysis_data.get("overall_score", 50),
                productivity_pattern=analysis_data.get("productivity_pattern", ""),
                success_pattern=analysis_data.get("success_pattern", ""),
                failure_pattern=analysis_data.get("failure_pattern", ""),
                strengths=analysis_data.get("strengths", []),
                weaknesses=analysis_data.get("weaknesses", []),
                recommendations=analysis_data.get("recommendations", []),
                analysis_period_start=datetime.now(UTC) - timedelta(days=30),
                analysis_period_end=datetime.now(UTC),
                meta_data={
                    "tasks_completed": performance_data.get("tasks_completed", 0),
                    "tasks_total": performance_data.get("tasks_total", 0),
                    "completion_rate": performance_data.get("completion_rate", 0),
                    "on_time_percentage": performance_data.get("on_time_percentage", 0),
                }
            )
            
            self.db.add(perf_analysis)
            await self.db.flush()
            
            return perf_analysis
            
        except Exception as e:
            logger.error(f"Error storing performance analysis: {e}", exc_info=True)
            raise
