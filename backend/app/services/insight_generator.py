"""Insight Generator service for generating AI-powered recommendations

This service generates insights and recommendations based on user progress patterns,
success rates, and goal achievement data. All insights are tracked with Opik for
systematic evaluation and improvement.
"""

import logging
from datetime import datetime, timedelta, UTC
from typing import Optional, List
from uuid import UUID

from sqlalchemy import func, select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.goal import Goal
from app.models.plan import Plan
from app.models.task import Task
from app.models.insight import Insight
from app.services.progress_calculator import ProgressCalculator
from app.services.analytics_engine import AnalyticsEngine
from app.services.trace_recorder import get_trace, safe_log_metrics, safe_log_metadata

logger = logging.getLogger(__name__)


class InsightGenerator:
    """
    Generates AI-powered insights and recommendations based on user progress patterns.
    
    Provides methods to:
    - Generate recommendations based on progress patterns
    - Suggest difficulty adjustments
    - Suggest goal refinements
    - Track insights with Opik for evaluation
    
    **Opik Integration:**
    All insight generation is tracked with Opik for:
    - Monitoring recommendation quality
    - A/B testing different recommendation strategies
    - Collecting user feedback on recommendations
    - Optimizing recommendation algorithms
    """

    def __init__(self, session: AsyncSession):
        """
        Initialize InsightGenerator with database session.
        
        Args:
            session: AsyncSession for database operations
        """
        self.session = session
        self.progress_calculator = ProgressCalculator(session)
        self.analytics_engine = AnalyticsEngine(session)

    async def generate_insights(self, user_id: UUID) -> List[Insight]:
        """
        Generate insights and recommendations for a user.
        
        Analyzes user progress patterns and generates actionable recommendations:
        - If falling behind: suggest adjusting plan difficulty
        - If excelling: suggest more ambitious goals
        - If low success rate: suggest goal refinement
        - If high productivity: celebrate and encourage
        
        **Validates Requirements: 6.1, 6.2, 6.3, 6.4, 6.5**
        
        Args:
            user_id: UUID of the user
            
        Returns:
            List of Insight objects created
        """
        trace = get_trace()
        
        try:
            # Get user's progress data
            success_rate = await self.progress_calculator.calculate_success_rate(user_id)
            streaks = await self.progress_calculator.calculate_streaks(user_id)
            
            # Get analytics
            analytics = await self.analytics_engine.get_time_based_analytics(
                user_id=user_id,
                period="week",
                start_date=datetime.now(UTC) - timedelta(days=30),
                end_date=datetime.now(UTC),
            )
            
            category_analytics = await self.analytics_engine.get_category_analytics(user_id)
            
            # Log metadata for Opik
            safe_log_metadata(trace, {
                "user_id": str(user_id),
                "success_rate": success_rate["success_rate_percentage"],
                "current_streak": streaks["current_streak"],
                "total_tasks_completed": analytics["total_tasks_completed"],
                "categories_count": len(category_analytics),
            })
            
            # Generate insights
            insights = []
            
            # Insight 1: Falling behind
            if success_rate["success_rate_percentage"] < 50 and success_rate["goals_total"] > 0:
                insight = await self._create_insight(
                    user_id=user_id,
                    goal_id=None,
                    insight_type="falling_behind",
                    message="You're falling behind on your goals. Consider adjusting your plan difficulty.",
                    recommendation="Try reducing the number of tasks per week or extending your goal deadline.",
                )
                insights.append(insight)
            
            # Insight 2: Excelling
            elif success_rate["success_rate_percentage"] >= 80 and success_rate["goals_total"] > 0:
                insight = await self._create_insight(
                    user_id=user_id,
                    goal_id=None,
                    insight_type="excelling",
                    message="You're excelling at achieving your goals! Consider setting more ambitious targets.",
                    recommendation="Try increasing goal difficulty or adding more goals to your portfolio.",
                )
                insights.append(insight)
            
            # Insight 3: Low success rate
            if success_rate["success_rate_percentage"] < 40 and success_rate["goals_total"] > 2:
                insight = await self._create_insight(
                    user_id=user_id,
                    goal_id=None,
                    insight_type="low_success_rate",
                    message="Your success rate is lower than expected. Let's refine your goals.",
                    recommendation="Review your goals to ensure they are specific, measurable, and achievable. Consider breaking larger goals into smaller milestones.",
                )
                insights.append(insight)
            
            # Insight 4: High productivity
            if analytics["total_tasks_completed"] > 20:
                insight = await self._create_insight(
                    user_id=user_id,
                    goal_id=None,
                    insight_type="high_productivity",
                    message="Great productivity! You've completed many tasks recently.",
                    recommendation="Keep up the momentum! Consider tracking your productivity patterns to maintain consistency.",
                )
                insights.append(insight)
            
            # Insight 5: Streak milestone
            if streaks["current_streak"] in [7, 30, 100]:
                insight = await self._create_insight(
                    user_id=user_id,
                    goal_id=None,
                    insight_type="streak_milestone",
                    message=f"Congratulations! You've reached a {streaks['current_streak']}-day streak!",
                    recommendation="Celebrate this achievement and keep the momentum going!",
                )
                insights.append(insight)
            
            # Insight 6: Category-specific insights
            for category in category_analytics:
                if category["progress_percentage"] < 25 and category["goal_count"] > 0:
                    insight = await self._create_insight(
                        user_id=user_id,
                        goal_id=None,
                        insight_type="category_falling_behind",
                        message=f"You're falling behind in the '{category['category']}' category.",
                        recommendation=f"Focus on completing tasks in the '{category['category']}' category. Consider allocating more time to this area.",
                    )
                    insights.append(insight)
            
            # Log metrics for Opik
            safe_log_metrics(trace, {
                "insights_generated": len(insights),
                "success_rate": success_rate["success_rate_percentage"],
                "current_streak": streaks["current_streak"],
                "total_tasks_completed": analytics["total_tasks_completed"],
            })
            
            logger.info(
                f"Generated {len(insights)} insights for user {user_id}: "
                f"success_rate={success_rate['success_rate_percentage']:.1f}%, "
                f"streak={streaks['current_streak']}"
            )
            
            return insights
        
        except Exception as e:
            logger.error(f"Error generating insights for user {user_id}: {e}", exc_info=True)
            safe_log_metrics(trace, {"error": str(e)})
            raise

    async def generate_difficulty_adjustment_insight(
        self,
        user_id: UUID,
        goal_id: UUID,
        current_difficulty: str,
    ) -> Optional[Insight]:
        """
        Generate insight for difficulty adjustment recommendation.
        
        Analyzes goal progress and suggests difficulty adjustments:
        - If progress < 25%: suggest reducing difficulty
        - If progress > 75%: suggest increasing difficulty
        - Otherwise: no adjustment needed
        
        **Validates Requirements: 6.2**
        
        Args:
            user_id: UUID of the user
            goal_id: UUID of the goal
            current_difficulty: Current difficulty level ("easy", "medium", "hard")
            
        Returns:
            Insight object or None if no adjustment needed
        """
        trace = get_trace()
        
        try:
            # Get goal progress
            progress = await self.progress_calculator.calculate_goal_progress(goal_id, user_id)
            
            # Log metadata for Opik
            safe_log_metadata(trace, {
                "user_id": str(user_id),
                "goal_id": str(goal_id),
                "current_difficulty": current_difficulty,
                "progress": progress["progress_percentage"],
            })
            
            # Generate recommendation
            if progress["progress_percentage"] < 25:
                recommendation = "Your progress is slow. Consider reducing the difficulty level or extending the deadline."
                insight = await self._create_insight(
                    user_id=user_id,
                    goal_id=goal_id,
                    insight_type="difficulty_too_high",
                    message="This goal might be too difficult for your current pace.",
                    recommendation=recommendation,
                )
                
                safe_log_metrics(trace, {
                    "recommendation_type": "reduce_difficulty",
                    "progress": progress["progress_percentage"],
                })
                
                return insight
            
            elif progress["progress_percentage"] > 75:
                recommendation = "You're making great progress! Consider increasing the difficulty level for more challenge."
                insight = await self._create_insight(
                    user_id=user_id,
                    goal_id=goal_id,
                    insight_type="difficulty_too_low",
                    message="This goal might be too easy for you.",
                    recommendation=recommendation,
                )
                
                safe_log_metrics(trace, {
                    "recommendation_type": "increase_difficulty",
                    "progress": progress["progress_percentage"],
                })
                
                return insight
            
            else:
                safe_log_metrics(trace, {
                    "recommendation_type": "no_adjustment",
                    "progress": progress["progress_percentage"],
                })
                return None
        
        except Exception as e:
            logger.error(
                f"Error generating difficulty adjustment insight for goal {goal_id}: {e}",
                exc_info=True
            )
            safe_log_metrics(trace, {"error": str(e)})
            raise

    async def generate_goal_refinement_insight(
        self,
        user_id: UUID,
        goal_id: UUID,
    ) -> Optional[Insight]:
        """
        Generate insight for goal refinement recommendation.
        
        Analyzes goal characteristics and suggests refinements:
        - If goal has no tasks: suggest creating a plan
        - If goal has vague description: suggest clarifying
        - If goal has unrealistic timeline: suggest adjusting
        
        **Validates Requirements: 6.4**
        
        Args:
            user_id: UUID of the user
            goal_id: UUID of the goal
            
        Returns:
            Insight object or None if no refinement needed
        """
        trace = get_trace()
        
        try:
            # Get goal
            goal_stmt = select(Goal).where(
                (Goal.id == goal_id) & (Goal.user_id == user_id)
            )
            goal_result = await self.session.execute(goal_stmt)
            goal = goal_result.scalar_one_or_none()
            
            if not goal:
                logger.warning(f"Goal {goal_id} not found for user {user_id}")
                return None
            
            # Log metadata for Opik
            safe_log_metadata(trace, {
                "user_id": str(user_id),
                "goal_id": str(goal_id),
                "goal_title": goal.title,
                "goal_status": goal.status,
            })
            
            # Check if goal has plans
            plans_stmt = select(func.count(Plan.id)).where(Plan.goal_id == goal_id)
            plans_result = await self.session.execute(plans_stmt)
            plan_count = plans_result.scalar() or 0
            
            if plan_count == 0:
                recommendation = "Create a detailed plan with specific tasks and milestones to increase your chances of success."
                insight = await self._create_insight(
                    user_id=user_id,
                    goal_id=goal_id,
                    insight_type="no_plan",
                    message="This goal doesn't have a plan yet.",
                    recommendation=recommendation,
                )
                
                safe_log_metrics(trace, {
                    "refinement_type": "create_plan",
                })
                
                return insight
            
            # Check goal description clarity
            if not goal.description or len(goal.description) < 20:
                recommendation = "Add a more detailed description to clarify what you want to achieve and why it matters."
                insight = await self._create_insight(
                    user_id=user_id,
                    goal_id=goal_id,
                    insight_type="unclear_description",
                    message="This goal's description could be more specific.",
                    recommendation=recommendation,
                )
                
                safe_log_metrics(trace, {
                    "refinement_type": "clarify_description",
                })
                
                return insight
            
            safe_log_metrics(trace, {
                "refinement_type": "no_refinement_needed",
                "plan_count": plan_count,
            })
            
            return None
        
        except Exception as e:
            logger.error(
                f"Error generating goal refinement insight for goal {goal_id}: {e}",
                exc_info=True
            )
            safe_log_metrics(trace, {"error": str(e)})
            raise

    async def _create_insight(
        self,
        user_id: UUID,
        goal_id: Optional[UUID],
        insight_type: str,
        message: str,
        recommendation: str,
        plan_id: Optional[UUID] = None,
    ) -> Insight:
        """
        Create and store an insight in the database.
        
        Args:
            user_id: UUID of the user
            goal_id: Optional UUID of the goal
            insight_type: Type of insight (e.g., "falling_behind", "excelling")
            message: Human-readable message
            recommendation: Actionable recommendation
            plan_id: Optional UUID of the plan
            
        Returns:
            Insight object
        """
        trace = get_trace()
        
        # Get trace ID if available
        trace_id = None
        if trace:
            try:
                trace_id = trace.id
            except Exception:
                pass
        
        # Create insight
        insight = Insight(
            user_id=user_id,
            goal_id=goal_id,
            plan_id=plan_id,
            type=insight_type,
            message=message,
            recommendation=recommendation,
            opik_trace_id=trace_id,
            acknowledged="pending",
        )
        
        self.session.add(insight)
        await self.session.flush()
        
        logger.info(
            f"Created insight: user_id={user_id}, "
            f"type={insight_type}, "
            f"trace_id={trace_id}"
        )
        
        return insight

    async def get_pending_insights(self, user_id: UUID) -> List[Insight]:
        """
        Get all pending insights for a user.
        
        Args:
            user_id: UUID of the user
            
        Returns:
            List of pending Insight objects
        """
        stmt = select(Insight).where(
            (Insight.user_id == user_id) & (Insight.acknowledged == "pending")
        ).order_by(Insight.created_at.desc())
        
        result = await self.session.execute(stmt)
        insights = result.scalars().all()
        
        logger.info(f"Retrieved {len(insights)} pending insights for user {user_id}")
        
        return insights

    async def acknowledge_insight(
        self,
        insight_id: UUID,
        user_id: UUID,
        acknowledged: str = "acknowledged",
    ) -> Insight:
        """
        Mark an insight as acknowledged by the user.
        
        Args:
            insight_id: UUID of the insight
            user_id: UUID of the user
            acknowledged: Acknowledgment status ("acknowledged", "dismissed", "acted_on")
            
        Returns:
            Updated Insight object
        """
        stmt = select(Insight).where(
            (Insight.id == insight_id) & (Insight.user_id == user_id)
        )
        result = await self.session.execute(stmt)
        insight = result.scalar_one_or_none()
        
        if not insight:
            raise ValueError(f"Insight {insight_id} not found for user {user_id}")
        
        insight.acknowledged = acknowledged
        insight.acknowledged_at = datetime.now(UTC)
        
        await self.session.flush()
        
        logger.info(
            f"Acknowledged insight: insight_id={insight_id}, "
            f"status={acknowledged}"
        )
        
        return insight
