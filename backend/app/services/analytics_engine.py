"""Analytics Engine service for generating analytics and insights"""

import logging
from datetime import datetime, timedelta, UTC, date
from typing import Optional, List, Dict, Any
from uuid import UUID

from sqlalchemy import func, select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.goal import Goal
from app.models.plan import Plan
from app.models.task import Task
from app.models.progress_metric import ProgressMetric

logger = logging.getLogger(__name__)


class AnalyticsEngine:
    """
    Generates analytics and insights from progress data.
    
    Provides methods to:
    - Calculate time-based analytics (daily, weekly, monthly)
    - Calculate category-based analytics
    - Generate comparative analytics across time periods
    """

    def __init__(self, session: AsyncSession):
        """
        Initialize AnalyticsEngine with database session.
        
        Args:
            session: AsyncSession for database operations
        """
        self.session = session

    async def get_time_based_analytics(
        self,
        user_id: UUID,
        period: str = "month",
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> dict:
        """
        Get time-based analytics for a user.
        
        Calculates tasks completed per day, week, or month, average completion time,
        and trends over time.
        
        Args:
            user_id: UUID of the user
            period: "day", "week", or "month" (default: "month")
            start_date: Optional start date for filtering (default: 30 days ago)
            end_date: Optional end date for filtering (default: today)
            
        Returns:
            dict with keys:
                - period: str (the requested period)
                - start_date: datetime
                - end_date: datetime
                - tasks_completed_per_period: list of dicts with date and count
                - average_completion_time_hours: float
                - total_tasks_completed: int
                - trend: str ("improving", "declining", "stable")
                - user_id: UUID
                
        Raises:
            ValueError: If period is invalid
        """
        if period not in ("day", "week", "month"):
            raise ValueError(f"Invalid period: {period}. Must be 'day', 'week', or 'month'")
        
        # Set default date range
        if end_date is None:
            end_date = datetime.now(UTC)
        if start_date is None:
            start_date = end_date - timedelta(days=30)
        
        # Get completed tasks in date range
        tasks_stmt = select(Task).where(
            and_(
                Task.user_id == user_id,
                Task.completed_at.isnot(None),
                Task.completed_at >= start_date,
                Task.completed_at <= end_date,
                Task.deleted_at.is_(None),
            )
        ).order_by(Task.completed_at)
        
        result = await self.session.execute(tasks_stmt)
        completed_tasks = result.scalars().all()
        
        # Group tasks by period
        tasks_by_period: Dict[str, int] = {}
        total_completion_time = 0
        completion_count = 0
        
        for task in completed_tasks:
            # Calculate period key
            if period == "day":
                period_key = task.completed_at.date().isoformat()
            elif period == "week":
                # ISO week format: YYYY-W##
                week_date = task.completed_at.date()
                iso_calendar = week_date.isocalendar()
                period_key = f"{iso_calendar[0]}-W{iso_calendar[1]:02d}"
            else:  # month
                period_key = task.completed_at.strftime("%Y-%m")
            
            tasks_by_period[period_key] = tasks_by_period.get(period_key, 0) + 1
            
            # Calculate average completion time
            if task.actual_duration_hours:
                total_completion_time += task.actual_duration_hours
                completion_count += 1
        
        # Convert to list format
        tasks_per_period = [
            {"period": k, "tasks_completed": v}
            for k, v in sorted(tasks_by_period.items())
        ]
        
        # Calculate average completion time
        avg_completion_time = (
            total_completion_time / completion_count if completion_count > 0 else 0.0
        )
        
        # Calculate trend
        trend = self._calculate_trend(tasks_per_period)
        
        logger.info(
            f"Generated time-based analytics: user_id={user_id}, "
            f"period={period}, tasks_completed={len(completed_tasks)}"
        )
        
        return {
            "period": period,
            "start_date": start_date,
            "end_date": end_date,
            "tasks_completed_per_period": tasks_per_period,
            "average_completion_time_hours": avg_completion_time,
            "total_tasks_completed": len(completed_tasks),
            "trend": trend,
            "user_id": user_id,
        }

    async def get_category_analytics(
        self,
        user_id: UUID,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> List[dict]:
        """
        Get analytics by goal category.
        
        Calculates progress, success rate, time spent, and task count per category.
        
        Args:
            user_id: UUID of the user
            start_date: Optional start date for filtering (default: 30 days ago)
            end_date: Optional end date for filtering (default: today)
            
        Returns:
            list of dicts with keys:
                - category: str
                - progress_percentage: float
                - success_rate_percentage: float
                - time_spent_hours: float
                - task_count: int
                - completed_task_count: int
                - goal_count: int
                - completed_goal_count: int
        """
        # Set default date range
        if end_date is None:
            end_date = datetime.now(UTC)
        if start_date is None:
            start_date = end_date - timedelta(days=30)
        
        # Get all goals for user with categories
        goals_stmt = select(Goal).where(
            and_(
                Goal.user_id == user_id,
                Goal.deleted_at.is_(None),
            )
        )
        
        result = await self.session.execute(goals_stmt)
        goals = result.scalars().all()
        
        # Group by category
        categories: Dict[str, Dict[str, Any]] = {}
        
        for goal in goals:
            category = goal.category or "uncategorized"
            
            if category not in categories:
                categories[category] = {
                    "category": category,
                    "goals": [],
                    "tasks": [],
                    "completed_tasks": [],
                }
            
            categories[category]["goals"].append(goal)
            
            # Get tasks for this goal
            tasks_stmt = select(Task).where(
                and_(
                    Task.user_id == user_id,
                    Task.plan_id.in_(
                        select(Plan.id).where(Plan.goal_id == goal.id)
                    ),
                    Task.deleted_at.is_(None),
                )
            )
            
            tasks_result = await self.session.execute(tasks_stmt)
            tasks = tasks_result.scalars().all()
            
            for task in tasks:
                categories[category]["tasks"].append(task)
                if task.completed_at and task.completed_at >= start_date and task.completed_at <= end_date:
                    categories[category]["completed_tasks"].append(task)
        
        # Calculate analytics per category
        category_analytics = []
        
        for category, data in categories.items():
            goals = data["goals"]
            tasks = data["tasks"]
            completed_tasks = data["completed_tasks"]
            
            # Calculate progress
            total_tasks = len(tasks)
            completed_count = len(completed_tasks)
            progress_percentage = (
                (completed_count / total_tasks * 100) if total_tasks > 0 else 0.0
            )
            
            # Calculate success rate
            completed_goals = sum(1 for g in goals if g.status == "completed")
            total_goals = len(goals)
            success_rate_percentage = (
                (completed_goals / total_goals * 100) if total_goals > 0 else 0.0
            )
            
            # Calculate time spent
            time_spent_hours = sum(
                task.actual_duration_hours or 0
                for task in completed_tasks
            )
            
            category_analytics.append({
                "category": category,
                "progress_percentage": progress_percentage,
                "success_rate_percentage": success_rate_percentage,
                "time_spent_hours": time_spent_hours,
                "task_count": total_tasks,
                "completed_task_count": completed_count,
                "goal_count": total_goals,
                "completed_goal_count": completed_goals,
            })
        
        logger.info(
            f"Generated category analytics: user_id={user_id}, "
            f"categories={len(category_analytics)}"
        )
        
        return sorted(category_analytics, key=lambda x: x["category"])

    async def get_comparative_analytics(
        self,
        user_id: UUID,
        period1_start: datetime,
        period1_end: datetime,
        period2_start: datetime,
        period2_end: datetime,
    ) -> dict:
        """
        Get comparative analytics between two time periods.
        
        Compares progress, success rate, and productivity between periods.
        
        Args:
            user_id: UUID of the user
            period1_start: Start date for first period
            period1_end: End date for first period
            period2_start: Start date for second period
            period2_end: End date for second period
            
        Returns:
            dict with keys:
                - period1: dict with analytics for first period
                - period2: dict with analytics for second period
                - comparison: dict with improvements and areas needing attention
                - user_id: UUID
        """
        # Get analytics for both periods
        period1_analytics = await self._get_period_analytics(
            user_id, period1_start, period1_end
        )
        period2_analytics = await self._get_period_analytics(
            user_id, period2_start, period2_end
        )
        
        # Calculate comparison
        comparison = {
            "tasks_completed_change": period2_analytics["total_tasks_completed"] - period1_analytics["total_tasks_completed"],
            "success_rate_change": period2_analytics["success_rate_percentage"] - period1_analytics["success_rate_percentage"],
            "productivity_change": period2_analytics["average_completion_time_hours"] - period1_analytics["average_completion_time_hours"],
            "improvements": [],
            "areas_needing_attention": [],
        }
        
        # Identify improvements
        if comparison["tasks_completed_change"] > 0:
            comparison["improvements"].append(
                f"Completed {comparison['tasks_completed_change']} more tasks"
            )
        
        if comparison["success_rate_change"] > 0:
            comparison["improvements"].append(
                f"Success rate improved by {comparison['success_rate_change']:.1f}%"
            )
        
        if comparison["productivity_change"] < 0:
            comparison["improvements"].append(
                f"Average completion time decreased by {abs(comparison['productivity_change']):.1f} hours"
            )
        
        # Identify areas needing attention
        if comparison["tasks_completed_change"] < 0:
            comparison["areas_needing_attention"].append(
                f"Completed {abs(comparison['tasks_completed_change'])} fewer tasks"
            )
        
        if comparison["success_rate_change"] < 0:
            comparison["areas_needing_attention"].append(
                f"Success rate declined by {abs(comparison['success_rate_change']):.1f}%"
            )
        
        if comparison["productivity_change"] > 0:
            comparison["areas_needing_attention"].append(
                f"Average completion time increased by {comparison['productivity_change']:.1f} hours"
            )
        
        logger.info(
            f"Generated comparative analytics: user_id={user_id}, "
            f"period1_tasks={period1_analytics['total_tasks_completed']}, "
            f"period2_tasks={period2_analytics['total_tasks_completed']}"
        )
        
        return {
            "period1": {
                "start_date": period1_start,
                "end_date": period1_end,
                **period1_analytics,
            },
            "period2": {
                "start_date": period2_start,
                "end_date": period2_end,
                **period2_analytics,
            },
            "comparison": comparison,
            "user_id": user_id,
        }

    async def _get_period_analytics(
        self,
        user_id: UUID,
        start_date: datetime,
        end_date: datetime,
    ) -> dict:
        """
        Get analytics for a specific time period.
        
        Args:
            user_id: UUID of the user
            start_date: Start date for period
            end_date: End date for period
            
        Returns:
            dict with analytics for the period
        """
        # Get completed tasks in period
        tasks_stmt = select(Task).where(
            and_(
                Task.user_id == user_id,
                Task.completed_at.isnot(None),
                Task.completed_at >= start_date,
                Task.completed_at <= end_date,
                Task.deleted_at.is_(None),
            )
        )
        
        result = await self.session.execute(tasks_stmt)
        completed_tasks = result.scalars().all()
        
        # Calculate average completion time
        total_completion_time = sum(
            task.actual_duration_hours or 0
            for task in completed_tasks
        )
        avg_completion_time = (
            total_completion_time / len(completed_tasks)
            if completed_tasks
            else 0.0
        )
        
        # Get completed goals in period
        goals_stmt = select(Goal).where(
            and_(
                Goal.user_id == user_id,
                Goal.status == "completed",
                Goal.completed_at.isnot(None),
                Goal.completed_at >= start_date,
                Goal.completed_at <= end_date,
                Goal.deleted_at.is_(None),
            )
        )
        
        goals_result = await self.session.execute(goals_stmt)
        completed_goals = goals_result.scalars().all()
        
        # Get total goals
        total_goals_stmt = select(func.count(Goal.id)).where(
            and_(
                Goal.user_id == user_id,
                Goal.deleted_at.is_(None),
            )
        )
        
        total_goals_result = await self.session.execute(total_goals_stmt)
        total_goals = total_goals_result.scalar() or 0
        
        # Calculate success rate
        success_rate_percentage = (
            (len(completed_goals) / total_goals * 100) if total_goals > 0 else 0.0
        )
        
        return {
            "total_tasks_completed": len(completed_tasks),
            "average_completion_time_hours": avg_completion_time,
            "success_rate_percentage": success_rate_percentage,
            "goals_completed": len(completed_goals),
            "total_goals": total_goals,
        }

    def _calculate_trend(self, data_points: List[dict]) -> str:
        """
        Calculate trend from data points.
        
        Args:
            data_points: List of dicts with "period" and "tasks_completed" keys
            
        Returns:
            str: "improving", "declining", or "stable"
        """
        if len(data_points) < 2:
            return "stable"
        
        # Get first half and second half averages
        mid_point = len(data_points) // 2
        first_half = data_points[:mid_point]
        second_half = data_points[mid_point:]
        
        if not first_half or not second_half:
            return "stable"
        
        first_avg = sum(p["tasks_completed"] for p in first_half) / len(first_half)
        second_avg = sum(p["tasks_completed"] for p in second_half) / len(second_half)
        
        # Calculate percentage change
        if first_avg == 0:
            return "stable"
        
        change_percent = ((second_avg - first_avg) / first_avg) * 100
        
        if change_percent > 10:
            return "improving"
        elif change_percent < -10:
            return "declining"
        else:
            return "stable"
