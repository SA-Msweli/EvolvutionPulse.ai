"""Goal Refiner for suggesting goal refinements and checking goal alignment

This module implements the GoalRefiner class which provides:
- Goal refinement suggestions (make goals more specific, achievable, etc.)
- Goal alignment checking (detect conflicts and synergies between goals)
- Goal breakdown suggestions (break ambitious goals into sub-goals)

All operations are tracked with Opik for quality measurement.
"""

import logging
import time
import json
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.services.trace_recorder import (
    safe_track,
    get_trace,
    safe_log_metrics,
    safe_log_metadata,
    create_span,
)
from app.core.gemini_client import GeminiClient
from app.models.goal import Goal
from app.models.user import User

logger = logging.getLogger(__name__)


class GoalRefiner:
    """Goal Refiner for suggesting goal refinements and checking alignment
    
    Provides three main capabilities:
    1. Goal refinement - Suggest how to make goals more specific and achievable
    2. Goal alignment - Detect conflicts and synergies between goals
    3. Goal breakdown - Suggest breaking ambitious goals into sub-goals
    
    All operations are tracked with Opik for quality measurement.
    
    Validates Requirements:
    - 5.1, 5.2, 5.3, 5.4, 5.5 (Goal Refinement)
    - 9.1, 9.2, 9.3, 9.4, 9.5 (Goal Alignment)
    """
    
    def __init__(self, gemini_client: GeminiClient, db_session: AsyncSession):
        """Initialize GoalRefiner
        
        Args:
            gemini_client: Gemini AI client for generating refinements
            db_session: Database session for persistence
        """
        self.gemini_client = gemini_client
        self.db_session = db_session

    @safe_track(project_name="Goal Refinement")
    async def suggestRefinements(
        self,
        goal: Goal,
        user_id: str,
    ) -> Dict[str, Any]:
        """Suggest refinements for a goal
        
        Validates Requirements 5.1-5.5:
        - 5.1: WHEN a user creates a vague goal, suggest refinements
        - 5.2: WHEN a user's goal is too ambitious, suggest breaking it down
        - 5.3: WHEN a user's goal is too easy, suggest making it more challenging
        - 5.4: WHEN a user refines a goal, regenerate the plan
        - 5.5: WHEN a goal is refined, track the refinement with Opik
        
        Args:
            goal: Goal to refine
            user_id: ID of the user
            
        Returns:
            Refinement suggestions with specific recommendations
            
        Raises:
            Exception: If refinement generation fails
        """
        trace = get_trace()
        start_time = time.time()
        
        try:
            # Log metadata
            safe_log_metadata(trace, {
                "user_id": str(user_id),
                "goal_id": str(goal.id),
                "goal_title": goal.title,
                "goal_category": goal.category,
            })
            
            # Span 1: Analyze goal
            with create_span(trace, "analyze_goal") as span:
                goal_analysis = self._analyze_goal(goal)
                if span:
                    safe_log_metrics(span, {
                        "vagueness_score": goal_analysis.get("vagueness_score", 0),
                        "ambition_level": goal_analysis.get("ambition_level", "medium"),
                        "clarity_score": goal_analysis.get("clarity_score", 0),
                    })
            
            # Span 2: Prepare refinement prompt
            with create_span(trace, "prepare_refinement_prompt") as span:
                prompt = self._prepare_refinement_prompt(goal, goal_analysis)
                if span:
                    safe_log_metrics(span, {"prompt_length": len(prompt)})
            
            # Span 3: Generate refinements with Gemini
            with create_span(trace, "generate_refinements") as span:
                api_start = time.time()
                response = await GeminiClient.generate_with_fallback(
                    prompt,
                    stage="goal_refiner"
                )
                api_duration = time.time() - api_start
                refinement_text = response["text"]
                model_used = response.get("model_used", "unknown")
                
                if span:
                    safe_log_metrics(span, {
                        "api_duration_ms": api_duration * 1000,
                        "model_used": model_used,
                        "response_length": len(refinement_text),
                    })
            
            # Span 4: Parse and validate refinements
            with create_span(trace, "parse_refinements") as span:
                refinements = self._parse_refinements(refinement_text)
                if span:
                    safe_log_metrics(span, {
                        "refinement_count": len(refinements),
                        "has_specificity_suggestions": any(
                            r.get("type") == "specificity" for r in refinements
                        ),
                        "has_ambition_suggestions": any(
                            r.get("type") == "ambition" for r in refinements
                        ),
                    })
            
            # Log final metrics
            duration = time.time() - start_time
            safe_log_metrics(trace, {
                "total_duration_ms": duration * 1000,
                "refinement_count": len(refinements),
                "success": True,
            })
            
            return {
                "goal_id": str(goal.id),
                "refinements": refinements,
                "analysis": goal_analysis,
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }
            
        except Exception as e:
            logger.error(f"Error suggesting refinements: {e}", exc_info=True)
            safe_log_metrics(trace, {
                "error": str(e),
                "success": False,
            })
            raise

    @safe_track(project_name="Goal Alignment")
    async def checkAlignment(
        self,
        goals: List[Goal],
        user_id: str,
    ) -> Dict[str, Any]:
        """Check alignment between multiple goals
        
        Validates Requirements 9.1-9.5:
        - 9.1: WHEN a user creates multiple goals, identify relationships
        - 9.2: WHEN a user creates conflicting goals, alert them
        - 9.3: WHEN a user creates synergistic goals, highlight the synergy
        - 9.4: WHEN a user updates a goal, check for alignment issues
        - 9.5: WHEN alignment issues are found, suggest resolutions
        
        Args:
            goals: List of goals to check for alignment
            user_id: ID of the user
            
        Returns:
            Alignment analysis with conflicts, synergies, and suggestions
            
        Raises:
            Exception: If alignment check fails
        """
        trace = get_trace()
        start_time = time.time()
        
        try:
            # Log metadata
            safe_log_metadata(trace, {
                "user_id": str(user_id),
                "goal_count": len(goals),
                "goal_ids": [str(g.id) for g in goals],
            })
            
            # Span 1: Prepare alignment prompt
            with create_span(trace, "prepare_alignment_prompt") as span:
                prompt = self._prepare_alignment_prompt(goals)
                if span:
                    safe_log_metrics(span, {
                        "prompt_length": len(prompt),
                        "goal_count": len(goals),
                    })
            
            # Span 2: Generate alignment analysis with Gemini
            with create_span(trace, "generate_alignment_analysis") as span:
                api_start = time.time()
                response = await GeminiClient.generate_with_fallback(
                    prompt,
                    stage="goal_refiner"
                )
                api_duration = time.time() - api_start
                analysis_text = response["text"]
                model_used = response.get("model_used", "unknown")
                
                if span:
                    safe_log_metrics(span, {
                        "api_duration_ms": api_duration * 1000,
                        "model_used": model_used,
                        "response_length": len(analysis_text),
                    })
            
            # Span 3: Parse and validate alignment analysis
            with create_span(trace, "parse_alignment_analysis") as span:
                alignment_data = self._parse_alignment_analysis(analysis_text)
                if span:
                    safe_log_metrics(span, {
                        "conflict_count": len(alignment_data.get("conflicts", [])),
                        "synergy_count": len(alignment_data.get("synergies", [])),
                        "issue_count": len(alignment_data.get("issues", [])),
                    })
            
            # Log final metrics
            duration = time.time() - start_time
            safe_log_metrics(trace, {
                "total_duration_ms": duration * 1000,
                "conflict_count": len(alignment_data.get("conflicts", [])),
                "synergy_count": len(alignment_data.get("synergies", [])),
                "success": True,
            })
            
            return {
                "goal_count": len(goals),
                "conflicts": alignment_data.get("conflicts", []),
                "synergies": alignment_data.get("synergies", []),
                "issues": alignment_data.get("issues", []),
                "suggestions": alignment_data.get("suggestions", []),
                "analyzed_at": datetime.now(timezone.utc).isoformat(),
            }
            
        except Exception as e:
            logger.error(f"Error checking alignment: {e}", exc_info=True)
            safe_log_metrics(trace, {
                "error": str(e),
                "success": False,
            })
            raise

    @safe_track(project_name="Goal Refinement")
    async def suggestBreakdown(
        self,
        goal: Goal,
        user_id: str,
    ) -> Dict[str, Any]:
        """Suggest breaking down a goal into sub-goals
        
        Validates Requirements 5.2 and 9.1:
        - 5.2: WHEN a user's goal is too ambitious, suggest breaking it down
        - 9.1: WHEN a user creates multiple goals, identify relationships
        
        Args:
            goal: Goal to break down
            user_id: ID of the user
            
        Returns:
            Breakdown suggestions with sub-goals and milestones
            
        Raises:
            Exception: If breakdown generation fails
        """
        trace = get_trace()
        start_time = time.time()
        
        try:
            # Log metadata
            safe_log_metadata(trace, {
                "user_id": str(user_id),
                "goal_id": str(goal.id),
                "goal_title": goal.title,
            })
            
            # Span 1: Analyze goal for breakdown
            with create_span(trace, "analyze_goal_for_breakdown") as span:
                breakdown_analysis = self._analyze_goal_for_breakdown(goal)
                if span:
                    safe_log_metrics(span, {
                        "complexity_score": breakdown_analysis.get("complexity_score", 0),
                        "suggested_phases": breakdown_analysis.get("suggested_phases", 0),
                    })
            
            # Span 2: Prepare breakdown prompt
            with create_span(trace, "prepare_breakdown_prompt") as span:
                prompt = self._prepare_breakdown_prompt(goal, breakdown_analysis)
                if span:
                    safe_log_metrics(span, {"prompt_length": len(prompt)})
            
            # Span 3: Generate breakdown with Gemini
            with create_span(trace, "generate_breakdown") as span:
                api_start = time.time()
                response = await GeminiClient.generate_with_fallback(
                    prompt,
                    stage="goal_refiner"
                )
                api_duration = time.time() - api_start
                breakdown_text = response["text"]
                model_used = response.get("model_used", "unknown")
                
                if span:
                    safe_log_metrics(span, {
                        "api_duration_ms": api_duration * 1000,
                        "model_used": model_used,
                        "response_length": len(breakdown_text),
                    })
            
            # Span 4: Parse and validate breakdown
            with create_span(trace, "parse_breakdown") as span:
                breakdown_data = self._parse_breakdown(breakdown_text)
                if span:
                    safe_log_metrics(span, {
                        "sub_goal_count": len(breakdown_data.get("sub_goals", [])),
                        "milestone_count": len(breakdown_data.get("milestones", [])),
                    })
            
            # Log final metrics
            duration = time.time() - start_time
            safe_log_metrics(trace, {
                "total_duration_ms": duration * 1000,
                "sub_goal_count": len(breakdown_data.get("sub_goals", [])),
                "success": True,
            })
            
            return {
                "goal_id": str(goal.id),
                "sub_goals": breakdown_data.get("sub_goals", []),
                "milestones": breakdown_data.get("milestones", []),
                "timeline": breakdown_data.get("timeline"),
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }
            
        except Exception as e:
            logger.error(f"Error suggesting breakdown: {e}", exc_info=True)
            safe_log_metrics(trace, {
                "error": str(e),
                "success": False,
            })
            raise

    # Helper methods for analysis and prompt preparation
    
    def _analyze_goal(self, goal: Goal) -> Dict[str, Any]:
        """Analyze a goal for refinement opportunities
        
        Args:
            goal: Goal to analyze
            
        Returns:
            Analysis with vagueness, ambition, and clarity scores
        """
        # Calculate vagueness score (0-100)
        # More vague if title is short or lacks specific metrics
        title_length = len(goal.title) if goal.title else 0
        has_description = bool(goal.description and len(goal.description) > 20)
        has_deadline = bool(goal.deadline)
        
        vagueness_score = 100
        if title_length > 20:
            vagueness_score -= 20
        if has_description:
            vagueness_score -= 30
        if has_deadline:
            vagueness_score -= 20
        
        vagueness_score = max(0, min(100, vagueness_score))
        
        # Determine ambition level
        ambition_level = "medium"
        if goal.priority == "high":
            ambition_level = "high"
        elif goal.priority == "low":
            ambition_level = "low"
        
        # Calculate clarity score
        clarity_score = 100 - vagueness_score
        
        return {
            "vagueness_score": vagueness_score,
            "ambition_level": ambition_level,
            "clarity_score": clarity_score,
            "has_description": has_description,
            "has_deadline": has_deadline,
        }
    
    def _analyze_goal_for_breakdown(self, goal: Goal) -> Dict[str, Any]:
        """Analyze a goal to determine if it should be broken down
        
        Args:
            goal: Goal to analyze
            
        Returns:
            Analysis with complexity score and suggested phases
        """
        # Calculate complexity score based on goal characteristics
        complexity_score = 0
        
        # Long title suggests complexity
        if goal.title and len(goal.title) > 30:
            complexity_score += 20
        
        # Long description suggests complexity
        if goal.description and len(goal.description) > 200:
            complexity_score += 30
        
        # High priority suggests importance/complexity
        if goal.priority == "high":
            complexity_score += 20
        
        # Long deadline suggests complexity
        if goal.deadline:
            from datetime import datetime, timezone
            days_until_deadline = (goal.deadline - datetime.now(timezone.utc)).days
            if days_until_deadline > 180:
                complexity_score += 30
        
        complexity_score = min(100, complexity_score)
        
        # Suggest phases based on complexity
        suggested_phases = 1
        if complexity_score > 60:
            suggested_phases = 3
        elif complexity_score > 40:
            suggested_phases = 2
        
        return {
            "complexity_score": complexity_score,
            "suggested_phases": suggested_phases,
        }
    
    def _prepare_refinement_prompt(
        self,
        goal: Goal,
        analysis: Dict[str, Any],
    ) -> str:
        """Prepare a prompt for generating goal refinements
        
        Args:
            goal: Goal to refine
            analysis: Analysis of the goal
            
        Returns:
            Prompt for Gemini
        """
        prompt = f"""Analyze this goal and suggest refinements to make it more specific, measurable, and achievable.

Goal Title: {goal.title}
Goal Description: {goal.description or 'Not provided'}
Category: {goal.category or 'Not specified'}
Priority: {goal.priority or 'medium'}
Deadline: {goal.deadline.isoformat() if goal.deadline else 'Not set'}

Analysis:
- Vagueness Score: {analysis.get('vagueness_score', 0)}/100
- Clarity Score: {analysis.get('clarity_score', 0)}/100
- Ambition Level: {analysis.get('ambition_level', 'medium')}

Please provide:
1. Specific refinement suggestions (make the goal more concrete)
2. Measurable criteria (how to measure success)
3. Achievability assessment (is it realistic?)
4. Timeline recommendations
5. Potential challenges and how to address them

Format your response as JSON with the following structure:
{{
  "refinements": [
    {{
      "type": "specificity|measurability|achievability|timeline|challenges",
      "suggestion": "specific suggestion",
      "rationale": "why this matters",
      "example": "example of how to apply this"
    }}
  ],
  "overall_assessment": "brief assessment of the goal",
  "priority_actions": ["action 1", "action 2", "action 3"]
}}"""
        return prompt
    
    def _prepare_alignment_prompt(self, goals: List[Goal]) -> str:
        """Prepare a prompt for checking goal alignment
        
        Args:
            goals: List of goals to check
            
        Returns:
            Prompt for Gemini
        """
        goals_text = "\n".join([
            f"- {g.title} (Category: {g.category}, Priority: {g.priority})"
            for g in goals
        ])
        
        prompt = f"""Analyze these goals for alignment, conflicts, and synergies.

User's Goals:
{goals_text}

Please identify:
1. Conflicting goals (goals that work against each other)
2. Synergistic goals (goals that support each other)
3. Alignment issues (goals that need adjustment)
4. Suggested resolutions for conflicts
5. Ways to leverage synergies

Format your response as JSON with the following structure:
{{
  "conflicts": [
    {{
      "goal_1": "goal title",
      "goal_2": "goal title",
      "conflict_type": "time|resource|priority|other",
      "severity": "low|medium|high",
      "description": "description of the conflict"
    }}
  ],
  "synergies": [
    {{
      "goal_1": "goal title",
      "goal_2": "goal title",
      "synergy_type": "complementary|sequential|reinforcing",
      "benefit": "how they support each other"
    }}
  ],
  "issues": [
    {{
      "goal": "goal title",
      "issue": "description of the issue",
      "impact": "how it affects other goals"
    }}
  ],
  "suggestions": [
    {{
      "action": "specific action to take",
      "rationale": "why this helps",
      "affected_goals": ["goal 1", "goal 2"]
    }}
  ]
}}"""
        return prompt
    
    def _prepare_breakdown_prompt(
        self,
        goal: Goal,
        analysis: Dict[str, Any],
    ) -> str:
        """Prepare a prompt for generating goal breakdown
        
        Args:
            goal: Goal to break down
            analysis: Analysis of the goal
            
        Returns:
            Prompt for Gemini
        """
        prompt = f"""Break down this ambitious goal into smaller, manageable sub-goals and milestones.

Goal Title: {goal.title}
Goal Description: {goal.description or 'Not provided'}
Category: {goal.category or 'Not specified'}
Deadline: {goal.deadline.isoformat() if goal.deadline else 'Not set'}

Analysis:
- Complexity Score: {analysis.get('complexity_score', 0)}/100
- Suggested Phases: {analysis.get('suggested_phases', 1)}

Please provide:
1. Sub-goals that break down the main goal
2. Milestones to track progress
3. Timeline for each phase
4. Dependencies between sub-goals
5. Success criteria for each sub-goal

Format your response as JSON with the following structure:
{{
  "sub_goals": [
    {{
      "title": "sub-goal title",
      "description": "description",
      "phase": 1,
      "duration_days": 30,
      "success_criteria": ["criterion 1", "criterion 2"],
      "dependencies": ["other sub-goal title"]
    }}
  ],
  "milestones": [
    {{
      "name": "milestone name",
      "description": "description",
      "target_date": "relative to start (e.g., 'Week 2')",
      "success_indicators": ["indicator 1", "indicator 2"]
    }}
  ],
  "timeline": {{
    "total_duration_days": 90,
    "phases": [
      {{
        "phase": 1,
        "name": "phase name",
        "duration_days": 30,
        "focus": "what to focus on"
      }}
    ]
  }}
}}"""
        return prompt
    
    def _parse_refinements(self, response_text: str) -> List[Dict[str, Any]]:
        """Parse refinement suggestions from Gemini response
        
        Args:
            response_text: Response from Gemini
            
        Returns:
            List of refinement suggestions
        """
        try:
            # Extract JSON from response
            json_start = response_text.find("{")
            json_end = response_text.rfind("}") + 1
            if json_start >= 0 and json_end > json_start:
                json_str = response_text[json_start:json_end]
                data = json.loads(json_str)
                return data.get("refinements", [])
        except (json.JSONDecodeError, ValueError) as e:
            logger.warning(f"Failed to parse refinements: {e}")
        
        return []
    
    def _parse_alignment_analysis(self, response_text: str) -> Dict[str, Any]:
        """Parse alignment analysis from Gemini response
        
        Args:
            response_text: Response from Gemini
            
        Returns:
            Alignment analysis data
        """
        try:
            # Extract JSON from response
            json_start = response_text.find("{")
            json_end = response_text.rfind("}") + 1
            if json_start >= 0 and json_end > json_start:
                json_str = response_text[json_start:json_end]
                data = json.loads(json_str)
                return data
        except (json.JSONDecodeError, ValueError) as e:
            logger.warning(f"Failed to parse alignment analysis: {e}")
        
        return {
            "conflicts": [],
            "synergies": [],
            "issues": [],
            "suggestions": [],
        }
    
    def _parse_breakdown(self, response_text: str) -> Dict[str, Any]:
        """Parse goal breakdown from Gemini response
        
        Args:
            response_text: Response from Gemini
            
        Returns:
            Breakdown data with sub-goals and milestones
        """
        try:
            # Extract JSON from response
            json_start = response_text.find("{")
            json_end = response_text.rfind("}") + 1
            if json_start >= 0 and json_end > json_start:
                json_str = response_text[json_start:json_end]
                data = json.loads(json_str)
                return data
        except (json.JSONDecodeError, ValueError) as e:
            logger.warning(f"Failed to parse breakdown: {e}")
        
        return {
            "sub_goals": [],
            "milestones": [],
            "timeline": {},
        }
    
    def _classify_context(self, context: str) -> str:
        """Classify the type of context
        
        Args:
            context: Context string
            
        Returns:
            Classification of context type
        """
        context_lower = context.lower()
        if "deadline" in context_lower or "miss" in context_lower:
            return "deadline_risk"
        elif "procrastinat" in context_lower:
            return "procrastination"
        elif "overwhelm" in context_lower:
            return "overwhelmed"
        elif "bored" in context_lower or "easy" in context_lower:
            return "boredom"
        return "general"
