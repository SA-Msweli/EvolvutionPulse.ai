"""Difficulty Adapter for adaptive task difficulty based on user performance

This adapter handles:
- Calculating performance scores based on task completion and timing
- Adjusting difficulty levels based on performance
- Regenerating plans with adjusted difficulty
- Tracking all operations with Opik

Requirements: 1.1, 1.2, 1.3, 1.4, 1.5
"""

import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any
from uuid import UUID
import json

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.models.plan import Plan
from app.models.task import Task
from app.models.progress_metric import ProgressMetric
from app.repositories.plan_repository import PlanRepository
from app.repositories.task_repository import TaskRepository
from app.services.trace_recorder import (
    safe_track,
    get_trace,
    safe_log_metrics,
    safe_log_metadata,
)
from app.core.gemini_client import GeminiClient

logger = logging.getLogger(__name__)


class DifficultyAdapter:
    """Adaptive difficulty adapter for adjusting task difficulty based on performance
    
    Handles:
    - Calculating performance scores from task completion data
    - Adjusting difficulty levels (easy, medium, hard)
    - Regenerating plans with new difficulty
    - Tracking all operations with Opik
    
    Requirements: 1.1, 1.2, 1.3, 1.4, 1.5
    """

    # Difficulty levels and their numeric values
    DIFFICULTY_LEVELS = {
        "easy": 1,
        "medium": 2,
        "hard": 3,
    }
    
    DIFFICULTY_NAMES = {
        1: "easy",
        2: "medium",
        3: "hard",
    }
    
    # Performance thresholds for difficulty adjustment
    PERFORMANCE_THRESHOLDS = {
        "increase": 0.85,  # If performance > 85%, increase difficulty
        "decrease": 0.60,  # If performance < 60%, decrease difficulty
        "maintain": (0.60, 0.85),  # If performance between 60-85%, maintain difficulty
    }
    
    # Time-based performance factors
    EARLY_COMPLETION_BONUS = 0.1  # +10% for completing early
    LATE_COMPLETION_PENALTY = -0.15  # -15% for completing late
    MISSED_DEADLINE_PENALTY = -0.25  # -25% for missing deadline

    def __init__(self, db: AsyncSession, gemini_client: Optional[GeminiClient] = None):
        """Initialize DifficultyAdapter with database session
        
        Args:
            db: AsyncSession for database operations
            gemini_client: Optional Gemini client for plan regeneration
        """
        self.db = db
        self.gemini_client = gemini_client or GeminiClient()
        self.plan_repo = PlanRepository(db)
        self.task_repo = TaskRepository(db)

    @safe_track(project_name="Difficulty Adapter")
    async def calculatePerformanceScore(
        self,
        user_id: UUID,
        plan_id: UUID,
        days_lookback: int = 30,
    ) -> float:
        """Calculate performance score for a user on a plan
        
        Performance score is calculated based on:
        - Task completion rate (0-100%)
        - Time-based performance (early/on-time/late/missed)
        - Recent performance trend
        
        Score range: 0.0 to 1.0 (0% to 100%)
        
        Args:
            user_id: ID of the user
            plan_id: ID of the plan to analyze
            days_lookback: Number of days to look back for performance data
            
        Returns:
            Performance score (0.0 to 1.0)
            
        Raises:
            ValueError: If plan not found or doesn't belong to user
            
        Requirement: 1.1 - Calculate performance score from task completion
        """
        trace = get_trace()
        
        try:
            # Verify plan exists and belongs to user
            plan = await self.plan_repo.get_by_id(plan_id)
            if not plan or plan.user_id != user_id:
                raise ValueError(f"Plan {plan_id} not found for user {user_id}")
            
            # Get all tasks for this plan from the lookback period
            lookback_date = datetime.now(timezone.utc) - timedelta(days=days_lookback)
            
            stmt = select(Task).where(
                (Task.plan_id == plan_id) &
                (Task.user_id == user_id) &
                (Task.created_at >= lookback_date) &
                (Task.deleted_at.is_(None))
            )
            result = await self.db.execute(stmt)
            tasks = result.scalars().all()
            
            if not tasks:
                # No tasks in lookback period, return neutral score
                logger.info(f"No tasks found for plan {plan_id} in last {days_lookback} days")
                safe_log_metrics(trace, {
                    "performance_score": 0.5,
                    "tasks_analyzed": 0,
                    "reason": "no_tasks_in_period",
                })
                return 0.5
            
            # Calculate completion rate
            completed_tasks = [t for t in tasks if t.completed_at is not None]
            completion_rate = len(completed_tasks) / len(tasks) if tasks else 0.0
            
            # Calculate time-based performance
            time_performance = self._calculateTimePerformance(completed_tasks)
            
            # Calculate overall performance score
            # Weight: 60% completion rate, 40% time performance
            performance_score = (completion_rate * 0.6) + (time_performance * 0.4)
            
            # Clamp to 0.0-1.0 range
            performance_score = max(0.0, min(1.0, performance_score))
            
            logger.info(
                f"Calculated performance score for plan {plan_id}: "
                f"score={performance_score:.2f}, "
                f"completion_rate={completion_rate:.2f}, "
                f"time_performance={time_performance:.2f}, "
                f"tasks_analyzed={len(tasks)}"
            )
            
            # Log metrics to Opik
            safe_log_metrics(trace, {
                "performance_score": performance_score,
                "completion_rate": completion_rate,
                "time_performance": time_performance,
                "tasks_analyzed": len(tasks),
                "tasks_completed": len(completed_tasks),
                "plan_id": str(plan_id),
                "user_id": str(user_id),
            })
            
            return performance_score
            
        except Exception as e:
            logger.error(f"Error calculating performance score for plan {plan_id}: {str(e)}")
            safe_log_metrics(trace, {
                "error": str(e),
                "plan_id": str(plan_id),
            })
            raise

    def _calculateTimePerformance(self, completed_tasks: list) -> float:
        """Calculate time-based performance from completed tasks
        
        Evaluates how well tasks were completed relative to due dates:
        - Early completion: +10%
        - On-time completion: 0%
        - Late completion: -15%
        - Missed deadline: -25%
        
        Args:
            completed_tasks: List of completed Task objects
            
        Returns:
            Time performance score (0.0 to 1.0)
        """
        if not completed_tasks:
            return 0.5  # Neutral score if no completed tasks
        
        time_scores = []
        
        for task in completed_tasks:
            if not task.due_date or not task.completed_at:
                # No due date or completion date, skip
                continue
            
            # Calculate days difference
            days_diff = (task.completed_at.date() - task.due_date.date()).days
            
            if days_diff < 0:
                # Completed early
                score = 1.0 + self.EARLY_COMPLETION_BONUS
            elif days_diff == 0:
                # Completed on time
                score = 1.0
            elif days_diff <= 3:
                # Completed late but within 3 days
                score = 1.0 + self.LATE_COMPLETION_PENALTY
            else:
                # Completed very late or missed deadline
                score = 1.0 + self.MISSED_DEADLINE_PENALTY
            
            # Clamp to 0.0-1.0 range
            score = max(0.0, min(1.0, score))
            time_scores.append(score)
        
        # Return average time performance
        return sum(time_scores) / len(time_scores) if time_scores else 0.5

    @safe_track(project_name="Difficulty Adapter")
    async def adjustDifficulty(
        self,
        user_id: UUID,
        plan_id: UUID,
        current_difficulty: str = "medium",
    ) -> str:
        """Adjust difficulty level based on performance
        
        Adjusts difficulty according to performance thresholds:
        - Performance > 85%: Increase difficulty
        - Performance < 60%: Decrease difficulty
        - Performance 60-85%: Maintain difficulty
        
        Args:
            user_id: ID of the user
            plan_id: ID of the plan
            current_difficulty: Current difficulty level (easy, medium, hard)
            
        Returns:
            New difficulty level (easy, medium, hard)
            
        Raises:
            ValueError: If plan not found or invalid difficulty
            
        Requirement: 1.2 - Adjust difficulty based on performance
        """
        trace = get_trace()
        
        try:
            # Validate current difficulty
            if current_difficulty not in self.DIFFICULTY_LEVELS:
                raise ValueError(f"Invalid difficulty level: {current_difficulty}")
            
            # Calculate performance score
            performance_score = await self.calculatePerformanceScore(user_id, plan_id)
            
            # Get current difficulty numeric value
            current_difficulty_value = self.DIFFICULTY_LEVELS[current_difficulty]
            
            # Determine new difficulty
            if performance_score > self.PERFORMANCE_THRESHOLDS["increase"]:
                # Increase difficulty
                new_difficulty_value = min(3, current_difficulty_value + 1)
                adjustment = "increase"
            elif performance_score < self.PERFORMANCE_THRESHOLDS["decrease"]:
                # Decrease difficulty
                new_difficulty_value = max(1, current_difficulty_value - 1)
                adjustment = "decrease"
            else:
                # Maintain difficulty
                new_difficulty_value = current_difficulty_value
                adjustment = "maintain"
            
            new_difficulty = self.DIFFICULTY_NAMES[new_difficulty_value]
            
            logger.info(
                f"Adjusted difficulty for plan {plan_id}: "
                f"{current_difficulty} -> {new_difficulty} "
                f"(performance={performance_score:.2f}, adjustment={adjustment})"
            )
            
            # Log metrics to Opik
            safe_log_metrics(trace, {
                "performance_score": performance_score,
                "current_difficulty": current_difficulty,
                "new_difficulty": new_difficulty,
                "adjustment": adjustment,
                "plan_id": str(plan_id),
                "user_id": str(user_id),
            })
            
            return new_difficulty
            
        except Exception as e:
            logger.error(f"Error adjusting difficulty for plan {plan_id}: {str(e)}")
            safe_log_metrics(trace, {
                "error": str(e),
                "plan_id": str(plan_id),
            })
            raise

    @safe_track(project_name="Difficulty Adapter")
    async def regeneratePlanWithDifficulty(
        self,
        user_id: UUID,
        plan_id: UUID,
        new_difficulty: str,
    ) -> Dict[str, Any]:
        """Regenerate plan with adjusted difficulty
        
        Regenerates the plan with new difficulty level by:
        1. Fetching the original goal
        2. Calling Gemini to generate new plan with new difficulty
        3. Updating plan in database
        4. Tracking with Opik
        
        Args:
            user_id: ID of the user
            plan_id: ID of the plan to regenerate
            new_difficulty: New difficulty level (easy, medium, hard)
            
        Returns:
            Updated plan as dictionary
            
        Raises:
            ValueError: If plan not found or invalid difficulty
            
        Requirement: 1.3 - Regenerate plan with new difficulty
        """
        trace = get_trace()
        
        try:
            # Validate difficulty
            if new_difficulty not in self.DIFFICULTY_LEVELS:
                raise ValueError(f"Invalid difficulty level: {new_difficulty}")
            
            # Get plan
            plan = await self.plan_repo.get_by_id(plan_id)
            if not plan or plan.user_id != user_id:
                raise ValueError(f"Plan {plan_id} not found for user {user_id}")
            
            # Get goal to regenerate plan
            from app.repositories.goal_repository import GoalRepository
            goal_repo = GoalRepository(self.db)
            goal = await goal_repo.get_by_id(plan.goal_id)
            if not goal:
                raise ValueError(f"Goal {plan.goal_id} not found")
            
            # Generate new plan with Gemini
            prompt = f"""
            Regenerate a plan for the following goal with {new_difficulty} difficulty:
            
            Goal: {goal.title}
            Description: {goal.description}
            Duration: {plan.estimated_duration_days} days
            Difficulty: {new_difficulty}
            
            Return a JSON object with:
            - tasks: array of task objects with title, description, duration_hours, priority
            - milestones: array of milestone objects
            - estimated_duration_days: number
            - difficulty_level: "{new_difficulty}"
            """
            
            response = await self.gemini_client.generate(prompt)
            
            # Parse response
            try:
                plan_data = json.loads(response.get("text", "{}"))
            except json.JSONDecodeError:
                logger.error(f"Failed to parse Gemini response for plan {plan_id}")
                raise ValueError("Failed to parse plan generation response")
            
            # Update plan in database
            plan.tasks = plan_data.get("tasks", [])
            plan.milestones = plan_data.get("milestones", [])
            plan.difficulty_level = new_difficulty
            plan.version = plan.version + 1
            
            await self.db.flush()
            
            logger.info(
                f"Regenerated plan {plan_id} with difficulty {new_difficulty}, "
                f"version {plan.version}"
            )
            
            # Log metrics to Opik
            safe_log_metrics(trace, {
                "plan_id": str(plan_id),
                "user_id": str(user_id),
                "new_difficulty": new_difficulty,
                "plan_version": plan.version,
                "tasks_count": len(plan.tasks),
                "milestones_count": len(plan.milestones),
            })
            
            return {
                "id": str(plan.id),
                "goal_id": str(plan.goal_id),
                "difficulty_level": plan.difficulty_level,
                "version": plan.version,
                "tasks": plan.tasks,
                "milestones": plan.milestones,
                "estimated_duration_days": plan.estimated_duration_days,
            }
            
        except Exception as e:
            logger.error(f"Error regenerating plan {plan_id}: {str(e)}")
            safe_log_metrics(trace, {
                "error": str(e),
                "plan_id": str(plan_id),
            })
            raise

    @safe_track(project_name="Difficulty Adapter")
    async def trackEarlyCompletion(
        self,
        user_id: UUID,
        task_id: UUID,
        days_early: int,
    ) -> Dict[str, Any]:
        """Track when a user completes a task early
        
        Records early completion for performance tracking.
        
        Args:
            user_id: ID of the user
            task_id: ID of the completed task
            days_early: Number of days early
            
        Returns:
            Tracking result
            
        Requirement: 1.4 - Note improved performance for early completion
        """
        trace = get_trace()
        
        try:
            task = await self.task_repo.get_by_id(task_id)
            if not task or task.user_id != user_id:
                raise ValueError(f"Task {task_id} not found for user {user_id}")
            
            logger.info(
                f"Tracked early completion: task_id={task_id}, "
                f"days_early={days_early}"
            )
            
            safe_log_metrics(trace, {
                "task_id": str(task_id),
                "user_id": str(user_id),
                "days_early": days_early,
                "performance_boost": self.EARLY_COMPLETION_BONUS,
            })
            
            return {
                "task_id": str(task_id),
                "days_early": days_early,
                "performance_boost": self.EARLY_COMPLETION_BONUS,
            }
            
        except Exception as e:
            logger.error(f"Error tracking early completion for task {task_id}: {str(e)}")
            safe_log_metrics(trace, {
                "error": str(e),
                "task_id": str(task_id),
            })
            raise

    @safe_track(project_name="Difficulty Adapter")
    async def trackMissedDeadline(
        self,
        user_id: UUID,
        task_id: UUID,
        days_late: int,
    ) -> Dict[str, Any]:
        """Track when a user misses a task deadline
        
        Records missed deadline for performance tracking.
        
        Args:
            user_id: ID of the user
            task_id: ID of the task with missed deadline
            days_late: Number of days late
            
        Returns:
            Tracking result
            
        Requirement: 1.5 - Note performance issues for missed deadlines
        """
        trace = get_trace()
        
        try:
            task = await self.task_repo.get_by_id(task_id)
            if not task or task.user_id != user_id:
                raise ValueError(f"Task {task_id} not found for user {user_id}")
            
            logger.info(
                f"Tracked missed deadline: task_id={task_id}, "
                f"days_late={days_late}"
            )
            
            safe_log_metrics(trace, {
                "task_id": str(task_id),
                "user_id": str(user_id),
                "days_late": days_late,
                "performance_penalty": self.MISSED_DEADLINE_PENALTY,
            })
            
            return {
                "task_id": str(task_id),
                "days_late": days_late,
                "performance_penalty": self.MISSED_DEADLINE_PENALTY,
            }
            
        except Exception as e:
            logger.error(f"Error tracking missed deadline for task {task_id}: {str(e)}")
            safe_log_metrics(trace, {
                "error": str(e),
                "task_id": str(task_id),
            })
            raise

    async def get_difficulty_status(
        self,
        user_id: UUID,
        plan_id: UUID,
    ) -> Dict[str, Any]:
        """Get current difficulty status for a plan
        
        Returns the current difficulty level and performance metrics.
        
        Args:
            user_id: ID of the user
            plan_id: ID of the plan
            
        Returns:
            Dictionary with difficulty status information
        """
        try:
            plan = await self.plan_repo.get_by_id(plan_id)
            if not plan or plan.user_id != user_id:
                raise ValueError(f"Plan {plan_id} not found for user {user_id}")
            
            performance_score = await self.calculatePerformanceScore(user_id, plan_id)
            
            return {
                "plan_id": str(plan_id),
                "current_difficulty": plan.difficulty_level,
                "performance_score": performance_score,
                "plan_version": plan.version,
            }
            
        except Exception as e:
            logger.error(f"Error getting difficulty status for plan {plan_id}: {str(e)}")
            raise
