"""AI Coaching Agent for providing personalized coaching and motivation

This module implements the CoachingAgent class which provides:
- Contextual coaching based on user performance and situation
- Motivational support for goal achievement
- Performance analysis with AI-generated insights

All operations are tracked with Opik for quality measurement.
"""

import logging
import time
import json
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.services.trace_recorder import (
    safe_track,
    get_trace,
    safe_log_metrics,
    safe_log_metadata,
    create_span,
)
from app.core.gemini_client import GeminiClient
from app.models.coaching_message import CoachingMessage
from app.models.performance_analysis import PerformanceAnalysis
from app.models.goal import Goal
from app.models.plan import Plan
from app.models.task import Task
from app.models.user import User

logger = logging.getLogger(__name__)


class CoachingAgent:
    """AI Coaching Agent for providing personalized coaching and motivation
    
    Provides three main capabilities:
    1. Contextual coaching - Advice relevant to user's current situation
    2. Motivational support - Encouragement and celebration of achievements
    3. Performance analysis - AI-generated insights about user patterns
    
    All operations are tracked with Opik for quality measurement.
    
    Validates Requirements:
    - 4.1, 4.2, 4.3, 4.4, 4.5 (Motivational Support)
    - 8.1, 8.2, 8.3, 8.4, 8.5 (Contextual Coaching)
    """
    
    def __init__(self, gemini_client: GeminiClient, db_session: AsyncSession):
        """Initialize CoachingAgent
        
        Args:
            gemini_client: Gemini AI client for generating coaching
            db_session: Database session for persistence
        """
        self.gemini_client = gemini_client
        self.db_session = db_session

    @safe_track(project_name="AI Coach")
    async def provideCoaching(
        self,
        user_id: str,
        context: str,
        goal_id: Optional[str] = None,
        plan_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Provide contextual coaching based on user's situation
        
        Validates Requirements 8.1-8.5:
        - 8.1: WHEN a user is about to miss a deadline, provide coaching
        - 8.2: WHEN a user is procrastinating, provide motivation
        - 8.3: WHEN a user is overwhelmed, suggest breaking tasks down
        - 8.4: WHEN a user is bored, suggest more challenging tasks
        - 8.5: WHEN coaching is provided, track it with Opik
        
        Args:
            user_id: ID of the user
            context: Context about user's situation (deadline risk, procrastination, etc.)
            goal_id: Optional ID of the goal
            plan_id: Optional ID of the plan
            
        Returns:
            Coaching message with advice and recommendations
            
        Raises:
            Exception: If coaching generation fails
        """
        trace = get_trace()
        start_time = time.time()
        
        try:
            # Log metadata
            safe_log_metadata(trace, {
                "user_id": str(user_id),
                "goal_id": str(goal_id) if goal_id else None,
                "plan_id": str(plan_id) if plan_id else None,
                "context_type": self._classify_context(context),
            })
            
            # Span 1: Analyze situation
            with create_span(trace, "analyze_coaching_situation") as span:
                situation = self._analyze_coaching_situation(context)
                if span:
                    safe_log_metrics(span, {
                        "situation_type": situation.get("type", "unknown"),
                        "urgency_level": situation.get("urgency", "normal"),
                    })
            
            # Span 2: Prepare coaching prompt
            with create_span(trace, "prepare_coaching_prompt") as span:
                prompt = self._prepare_coaching_prompt(
                    context=context,
                    situation=situation,
                    goal_id=goal_id,
                )
                if span:
                    safe_log_metrics(span, {"prompt_length": len(prompt)})
            
            # Span 3: Generate coaching with Gemini
            with create_span(trace, "generate_coaching") as span:
                api_start = time.time()
                response = await GeminiClient.generate_with_fallback(
                    prompt,
                    stage="coach"
                )
                api_duration = time.time() - api_start
                coaching_text = response["text"]
                model_used = response.get("model_used", "unknown")
                
                if span:
                    safe_log_metrics(span, {
                        "api_duration_ms": api_duration * 1000,
                        "model_used": model_used,
                        "response_length": len(coaching_text),
                    })
            
            # Span 4: Parse and validate coaching
            with create_span(trace, "parse_coaching_response") as span:
                coaching_data = self._parse_coaching_response(coaching_text)
                if span:
                    safe_log_metrics(span, {
                        "has_advice": bool(coaching_data.get("advice")),
                        "has_action": bool(coaching_data.get("action")),
                    })
            
            # Span 5: Store coaching message
            with create_span(trace, "store_coaching_message") as span:
                coaching_message = await self._store_coaching_message(
                    user_id=user_id,
                    goal_id=goal_id,
                    plan_id=plan_id,
                    coaching_data=coaching_data,
                    context=context,
                )
                if span:
                    safe_log_metrics(span, {
                        "message_id": str(coaching_message.id),
                        "message_type": coaching_message.type,
                    })
            
            # Log final metrics
            duration = time.time() - start_time
            safe_log_metrics(trace, {
                "total_duration_ms": duration * 1000,
                "coaching_type": coaching_data.get("type", "general"),
                "success": True,
            })
            
            return {
                "id": str(coaching_message.id),
                "message": coaching_text,
                "advice": coaching_data.get("advice"),
                "action": coaching_data.get("action"),
                "type": coaching_data.get("type", "general"),
                "tone": coaching_message.tone,
                "created_at": coaching_message.created_at.isoformat(),
            }
            
        except Exception as e:
            logger.error(f"Error providing coaching: {e}", exc_info=True)
            safe_log_metrics(trace, {
                "error": str(e),
                "success": False,
            })
            raise

    @safe_track(project_name="AI Coach")
    async def provideMotivation(
        self,
        user_id: str,
        situation: str,
        goal_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Provide motivational support to user
        
        Validates Requirements 4.1-4.5:
        - 4.1: WHEN a user completes a task, provide encouragement
        - 4.2: WHEN a user reaches a milestone, celebrate the achievement
        - 4.3: WHEN a user is struggling, provide motivational support
        - 4.4: WHEN a user's streak is at risk, provide encouragement
        - 4.5: WHEN a user completes a goal, celebrate the success
        
        Args:
            user_id: ID of the user
            situation: Description of the situation (task completion, milestone, etc.)
            goal_id: Optional ID of the goal
            
        Returns:
            Motivational message with encouragement
            
        Raises:
            Exception: If motivation generation fails
        """
        trace = get_trace()
        start_time = time.time()
        
        try:
            # Log metadata
            safe_log_metadata(trace, {
                "user_id": str(user_id),
                "goal_id": str(goal_id) if goal_id else None,
                "situation_type": self._classify_motivation_situation(situation),
            })
            
            # Span 1: Analyze motivation need
            with create_span(trace, "analyze_motivation_need") as span:
                motivation_type = self._classify_motivation_situation(situation)
                if span:
                    safe_log_metrics(span, {"motivation_type": motivation_type})
            
            # Span 2: Prepare motivation prompt
            with create_span(trace, "prepare_motivation_prompt") as span:
                prompt = self._prepare_motivation_prompt(
                    situation=situation,
                    motivation_type=motivation_type,
                )
                if span:
                    safe_log_metrics(span, {"prompt_length": len(prompt)})
            
            # Span 3: Generate motivation with Gemini
            with create_span(trace, "generate_motivation") as span:
                api_start = time.time()
                response = await GeminiClient.generate_with_fallback(
                    prompt,
                    stage="coach"
                )
                api_duration = time.time() - api_start
                motivation_text = response["text"]
                model_used = response.get("model_used", "unknown")
                
                if span:
                    safe_log_metrics(span, {
                        "api_duration_ms": api_duration * 1000,
                        "model_used": model_used,
                    })
            
            # Span 4: Store motivation message
            with create_span(trace, "store_motivation_message") as span:
                coaching_message = await self._store_coaching_message(
                    user_id=user_id,
                    goal_id=goal_id,
                    plan_id=None,
                    coaching_data={
                        "type": "motivation",
                        "motivation_type": motivation_type,
                        "message": motivation_text,
                    },
                    context=situation,
                    tone="encouraging",
                )
                if span:
                    safe_log_metrics(span, {"message_id": str(coaching_message.id)})
            
            # Log final metrics
            duration = time.time() - start_time
            safe_log_metrics(trace, {
                "total_duration_ms": duration * 1000,
                "motivation_type": motivation_type,
                "success": True,
            })
            
            return {
                "id": str(coaching_message.id),
                "message": motivation_text,
                "type": "motivation",
                "motivation_type": motivation_type,
                "tone": "encouraging",
                "created_at": coaching_message.created_at.isoformat(),
            }
            
        except Exception as e:
            logger.error(f"Error providing motivation: {e}", exc_info=True)
            safe_log_metrics(trace, {
                "error": str(e),
                "success": False,
            })
            raise

    @safe_track(project_name="AI Coach")
    async def analyzePerformance(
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
                    stage="coach"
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

    # Helper methods
    
    def _classify_context(self, context: str) -> str:
        """Classify the coaching context type"""
        context_lower = context.lower()
        
        if "deadline" in context_lower or "miss" in context_lower:
            return "deadline_risk"
        elif "procrastinat" in context_lower or "delay" in context_lower:
            return "procrastination"
        elif "overwhelm" in context_lower or "too much" in context_lower:
            return "overwhelmed"
        elif "bor" in context_lower or "easy" in context_lower:
            return "boredom"
        else:
            return "general"
    
    def _classify_motivation_situation(self, situation: str) -> str:
        """Classify the motivation situation type"""
        situation_lower = situation.lower()
        
        if "complet" in situation_lower and "task" in situation_lower:
            return "task_completion"
        elif "milestone" in situation_lower or "reach" in situation_lower:
            return "milestone"
        elif "struggle" in situation_lower or "difficult" in situation_lower:
            return "struggling"
        elif "streak" in situation_lower or "break" in situation_lower:
            return "streak_risk"
        elif "goal" in situation_lower and "complet" in situation_lower:
            return "goal_completion"
        else:
            return "general"
    
    def _analyze_coaching_situation(self, context: str) -> Dict[str, Any]:
        """Analyze the coaching situation"""
        context_type = self._classify_context(context)
        
        urgency_map = {
            "deadline_risk": "high",
            "procrastination": "high",
            "overwhelmed": "medium",
            "boredom": "low",
            "general": "medium",
        }
        
        return {
            "type": context_type,
            "urgency": urgency_map.get(context_type, "medium"),
            "context": context,
        }
    
    def _prepare_coaching_prompt(
        self,
        context: str,
        situation: Dict[str, Any],
        goal_id: Optional[str] = None,
    ) -> str:
        """Prepare the coaching prompt for Gemini"""
        situation_type = situation.get("type", "general")
        urgency = situation.get("urgency", "medium")
        
        prompt = f"""You are an expert life coach providing personalized coaching advice.

Situation Type: {situation_type}
Urgency Level: {urgency}
Context: {context}

Provide coaching advice that:
1. Is specific and actionable
2. Addresses the immediate situation
3. Suggests concrete next steps
4. Is encouraging and supportive

Format your response as JSON with these fields:
- type: coaching type (e.g., "deadline_coaching", "motivation", "planning")
- advice: specific advice for this situation
- action: concrete action to take now
- tone: tone of the message (e.g., "supportive", "urgent", "encouraging")
- difficulty_adjustment: suggested difficulty change (-2 to +2, or null)

Respond with valid JSON only."""
        
        return prompt
    
    def _prepare_motivation_prompt(
        self,
        situation: str,
        motivation_type: str,
    ) -> str:
        """Prepare the motivation prompt for Gemini"""
        prompt = f"""You are an expert motivational coach providing encouragement and support.

Situation: {situation}
Motivation Type: {motivation_type}

Provide a motivational message that:
1. Celebrates the achievement or acknowledges the struggle
2. Reinforces positive behavior
3. Provides encouragement for continued effort
4. Is warm, genuine, and personal

Format your response as a motivational message (2-3 sentences).
Be authentic and specific to the situation."""
        
        return prompt
    
    def _prepare_analysis_prompt(
        self,
        performance_data: Dict[str, Any],
        days: int,
    ) -> str:
        """Prepare the performance analysis prompt for Gemini"""
        prompt = f"""You are an expert performance analyst providing insights about user productivity and success patterns.

Performance Data (Last {days} days):
- Tasks Completed: {performance_data.get('tasks_completed', 0)} / {performance_data.get('tasks_total', 0)}
- On-Time Completion: {performance_data.get('on_time_percentage', 0)}%
- Average Task Duration: {performance_data.get('avg_task_duration_hours', 0)} hours
- Completion Rate: {performance_data.get('completion_rate', 0)}%
- Productivity Score: {performance_data.get('productivity_score', 0)}/10

Analyze this data and provide:
1. Overall performance score (0-10)
2. Productivity patterns (what times/days are most productive)
3. Success patterns (what types of tasks are completed successfully)
4. Failure patterns (what causes task failures)
5. Specific recommendations for improvement
6. Key strengths to leverage
7. Key weaknesses to address

Format your response as JSON with these fields:
- overall_score: number 0-10
- productivity_pattern: string describing patterns
- success_pattern: string describing success patterns
- failure_pattern: string describing failure patterns
- recommendations: array of specific recommendations
- strengths: array of identified strengths
- weaknesses: array of identified weaknesses

Respond with valid JSON only."""
        
        return prompt
    
    def _parse_coaching_response(self, response_text: str) -> Dict[str, Any]:
        """Parse coaching response from Gemini"""
        try:
            # Try to extract JSON from response
            json_start = response_text.find("{")
            json_end = response_text.rfind("}") + 1
            
            if json_start >= 0 and json_end > json_start:
                json_str = response_text[json_start:json_end]
                return json.loads(json_str)
        except (json.JSONDecodeError, ValueError):
            pass
        
        # Fallback: return structured response
        return {
            "type": "general",
            "advice": response_text,
            "action": "Review the advice above and take action",
            "tone": "supportive",
        }
    
    def _parse_analysis_response(self, response_text: str) -> Dict[str, Any]:
        """Parse analysis response from Gemini"""
        try:
            # Try to extract JSON from response
            json_start = response_text.find("{")
            json_end = response_text.rfind("}") + 1
            
            if json_start >= 0 and json_end > json_start:
                json_str = response_text[json_start:json_end]
                return json.loads(json_str)
        except (json.JSONDecodeError, ValueError):
            pass
        
        # Fallback: return structured response
        return {
            "overall_score": 5.0,
            "productivity_pattern": response_text,
            "success_pattern": "Unable to determine",
            "failure_pattern": "Unable to determine",
            "recommendations": ["Review the analysis above"],
            "strengths": [],
            "weaknesses": [],
        }

    async def _store_coaching_message(
        self,
        user_id: str,
        goal_id: Optional[str],
        plan_id: Optional[str],
        coaching_data: Dict[str, Any],
        context: str,
        tone: str = "supportive",
    ) -> CoachingMessage:
        """Store coaching message in database"""
        # Convert difficulty_adjustment to string (database expects VARCHAR)
        difficulty_adjustment = coaching_data.get("difficulty_adjustment")
        if difficulty_adjustment is not None:
            difficulty_adjustment = str(difficulty_adjustment)
        
        coaching_message = CoachingMessage(
            user_id=user_id,
            goal_id=goal_id,
            plan_id=plan_id,
            type=coaching_data.get("type", "general"),
            message=coaching_data.get("message") or coaching_data.get("advice", ""),
            context={"original_context": context},
            tone=tone,
            difficulty_adjustment=difficulty_adjustment,
            confidence_score=str(coaching_data.get("confidence_score", 0.8)),
            meta_data={
                "coaching_type": coaching_data.get("type"),
                "action": coaching_data.get("action"),
            },
        )
        
        self.db_session.add(coaching_message)
        await self.db_session.flush()
        
        return coaching_message
    
    async def _gather_performance_data(
        self,
        user_id: str,
        goal_id: Optional[str],
        days: int,
    ) -> Dict[str, Any]:
        """Gather performance data for analysis"""
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        
        # Query tasks
        query = select(Task).where(
            Task.user_id == user_id,
            Task.created_at >= cutoff_date,
            Task.deleted_at.is_(None),
        )
        
        if goal_id:
            query = query.where(Task.goal_id == goal_id)
        
        result = await self.db_session.execute(query)
        tasks = result.scalars().all()
        
        # Calculate metrics
        total_tasks = len(tasks)
        completed_tasks = sum(1 for t in tasks if t.completed_at is not None)
        on_time_tasks = sum(
            1 for t in tasks
            if t.completed_at and t.due_date and t.completed_at <= t.due_date
        )
        
        on_time_percentage = (on_time_tasks / total_tasks * 100) if total_tasks > 0 else 0
        completion_rate = (completed_tasks / total_tasks * 100) if total_tasks > 0 else 0
        
        # Calculate average duration
        durations = []
        for task in tasks:
            if task.completed_at and task.created_at:
                duration = (task.completed_at - task.created_at).total_seconds() / 3600
                durations.append(duration)
        
        avg_duration = sum(durations) / len(durations) if durations else 0
        
        # Calculate productivity score (0-10)
        productivity_score = min(10, (completion_rate / 100 * 5) + (on_time_percentage / 100 * 5))
        
        return {
            "tasks_completed": completed_tasks,
            "tasks_total": total_tasks,
            "on_time_percentage": round(on_time_percentage, 1),
            "completion_rate": round(completion_rate, 1),
            "avg_task_duration_hours": round(avg_duration, 1),
            "productivity_score": round(productivity_score, 1),
        }
    
    async def _store_performance_analysis(
        self,
        user_id: str,
        goal_id: Optional[str],
        analysis_data: Dict[str, Any],
        performance_data: Dict[str, Any],
    ) -> PerformanceAnalysis:
        """Store performance analysis in database"""
        now = datetime.utcnow()
        cutoff_date = now - timedelta(days=30)
        
        perf_analysis = PerformanceAnalysis(
            user_id=user_id,
            goal_id=goal_id,
            plan_id=None,
            overall_score=analysis_data.get("overall_score", 5.0),
            productivity_pattern=analysis_data.get("productivity_pattern", ""),
            success_pattern=analysis_data.get("success_pattern", ""),
            failure_pattern=analysis_data.get("failure_pattern", ""),
            recommendations=analysis_data.get("recommendations", []),
            strengths=analysis_data.get("strengths", []),
            weaknesses=analysis_data.get("weaknesses", []),
            analysis_period_start=cutoff_date,
            analysis_period_end=now,
            meta_data={
                "performance_data": performance_data,
            },
        )
        
        self.db_session.add(perf_analysis)
        await self.db_session.flush()
        
        return perf_analysis
