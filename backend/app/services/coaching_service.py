"""AI coaching service with Opik tracing and performance optimization"""

import logging
import time
from typing import Dict, Any, Optional
from app.services.trace_recorder import (
    safe_track,
    get_trace,
    safe_log_metrics,
    safe_log_metadata,
    create_span,
)
from app.services.opik_performance import (
    sample_trace,
    get_sampling_manager,
    get_metric_batcher,
    get_background_logger,
)
from app.core.gemini_client import GeminiClient

logger = logging.getLogger(__name__)


class CoachingService:
    """Service for providing AI coaching recommendations with Opik tracing"""
    
    def __init__(self, gemini_client: GeminiClient):
        """
        Initialize CoachingService.
        
        Args:
            gemini_client: Gemini AI client for generating recommendations
        """
        # Use stage-specific API key for coaching
        self.api_key = GeminiClient.get_api_key_for_stage("coach")
        self.gemini_client = gemini_client
    
    @sample_trace(sampling_manager=None)  # Uses global sampling manager
    @safe_track(project_name="AI Coach")
    async def get_coaching_recommendation(
        self,
        user_id: str,
        goal_id: str,
        goal_title: str,
        current_progress: float,
        context: str,
        difficulty_level: str = "medium",
    ) -> Dict[str, Any]:
        """
        Get AI coaching recommendation with Opik tracing and performance optimization.
        
        Performance optimizations:
        - Sampling: Only traces percentage of requests (configurable)
        - Batch metric logging: Batches metrics before sending to Opik
        - Background logging: Logs metrics asynchronously
        
        Automatically tracked by Opik:
        - Function inputs (user_id, goal_id, context, etc.)
        - Function output (recommendation)
        - Execution time
        - Any exceptions
        
        Args:
            user_id: ID of the user
            goal_id: ID of the goal
            goal_title: Title of the goal
            current_progress: Current progress (0-100)
            context: Additional context about the user's situation
            difficulty_level: Current difficulty level
            
        Returns:
            Coaching recommendation with type, advice, and adjustments
            
        Raises:
            Exception: If recommendation generation fails
        """
        trace = get_trace()
        start_time = time.time()
        batcher = get_metric_batcher()
        
        try:
            # Log metadata
            safe_log_metadata(trace, {
                "user_id": user_id,
                "goal_id": goal_id,
                "goal_title": goal_title,
                "current_progress": current_progress,
                "difficulty_level": difficulty_level,
            })
            
            # Span 1: Analyze user context
            with create_span(trace, "analyze_context") as span:
                analysis = self._analyze_context(
                    current_progress=current_progress,
                    context=context,
                    difficulty_level=difficulty_level,
                )
                span.log_span_metrics({
                    "context_length": len(context),
                    "analysis_type": analysis.get("type", "unknown"),
                })
            
            # Span 2: Generate coaching prompt
            with create_span(trace, "prepare_coaching_prompt") as span:
                prompt = self._prepare_coaching_prompt(
                    goal_title=goal_title,
                    current_progress=current_progress,
                    context=context,
                    analysis=analysis,
                )
                span.log_span_metrics({"prompt_length": len(prompt)})
            
            # Span 3: Call Gemini API with fallback
            with create_span(trace, "gemini_api_call") as span:
                api_start = time.time()
                response = await GeminiClient.generate_with_fallback(prompt, api_key=self.api_key)
                api_duration = time.time() - api_start
                recommendation_text = response["text"]
                model_used = response.get("model_used", "unknown")
                is_fallback = response.get("fallback", False)
                span.log_span_metrics({
                    "api_duration_ms": api_duration * 1000,
                    "response_length": len(recommendation_text),
                    "model_used": model_used,
                    "fallback_used": 1 if is_fallback else 0,
                })
            
            # Span 4: Parse recommendation
            with create_span(trace, "parse_recommendation") as span:
                recommendation = self._parse_recommendation(recommendation_text)
                span.log_span_metrics({
                    "recommendation_type": recommendation.get("type", "unknown"),
                    "has_difficulty_adjustment": "difficulty_adjustment" in recommendation,
                })
            
            # Span 5: Validate recommendation
            with create_span(trace, "validate_recommendation") as span:
                is_valid = self._validate_recommendation(recommendation)
                span.log_span_metrics({"is_valid": 1 if is_valid else 0})
                
                if not is_valid:
                    raise ValueError("Generated recommendation failed validation")
            
            # Calculate metrics
            total_duration = time.time() - start_time
            tokens_used = self._estimate_tokens(prompt, recommendation_text)
            confidence_score = self._calculate_confidence(recommendation, analysis)
            
            # Prepare metrics for batching
            metrics = {
                "recommendation_type": recommendation.get("type", "unknown"),
                "difficulty_adjustment": recommendation.get("difficulty_adjustment", 0),
                "confidence_score": confidence_score,
                "generation_time_ms": total_duration * 1000,
                "tokens_used": tokens_used,
                "success": 1,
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
            
            # Add metadata to recommendation
            recommendation["id"] = f"rec-{goal_id}-{int(time.time())}"
            recommendation["user_id"] = user_id
            recommendation["goal_id"] = goal_id
            recommendation["generation_time_ms"] = total_duration * 1000
            recommendation["tokens_used"] = tokens_used
            recommendation["confidence"] = confidence_score
            
            return recommendation
            
        except Exception as e:
            logger.error(f"Coaching recommendation generation failed: {e}", exc_info=True)
            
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
    
    def _analyze_context(
        self,
        current_progress: float,
        context: str,
        difficulty_level: str,
    ) -> Dict[str, Any]:
        """
        Analyze user context to determine coaching needs.
        
        Args:
            current_progress: Current progress (0-100)
            context: Additional context
            difficulty_level: Current difficulty level
            
        Returns:
            Analysis dictionary
        """
        analysis_type = "maintenance"
        
        if current_progress < 25:
            analysis_type = "struggling"
        elif current_progress < 50:
            analysis_type = "slow_progress"
        elif current_progress < 75:
            analysis_type = "on_track"
        else:
            analysis_type = "accelerating"
        
        return {
            "type": analysis_type,
            "progress_level": current_progress,
            "difficulty_level": difficulty_level,
            "context_provided": len(context) > 0,
        }
    
    def _prepare_coaching_prompt(
        self,
        goal_title: str,
        current_progress: float,
        context: str,
        analysis: Dict[str, Any],
    ) -> str:
        """
        Prepare the prompt for coaching recommendation.
        
        Args:
            goal_title: Title of the goal
            current_progress: Current progress
            context: Additional context
            analysis: Context analysis
            
        Returns:
            Formatted prompt for Gemini
        """
        return f"""Provide coaching advice for someone working on the following goal:

Goal: {goal_title}
Current Progress: {current_progress}%
Progress Status: {analysis.get("type", "unknown")}
Difficulty Level: {analysis.get("difficulty_level", "medium")}

Additional Context:
{context}

Provide:
1. Specific, actionable advice for the next steps
2. Encouragement and motivation
3. Potential difficulty adjustment (increase, maintain, or decrease)
4. Estimated time to next milestone

Format the response as JSON with the following structure:
{{
    "type": "motivation|adjustment|strategy|milestone",
    "advice": "...",
    "difficulty_adjustment": -1|0|1,
    "next_milestone": "...",
    "estimated_days_to_milestone": 7,
    "confidence": 0.85
}}"""
    
    def _parse_recommendation(self, response: str) -> Dict[str, Any]:
        """
        Parse the recommendation response from Gemini.
        
        Args:
            response: Response text from Gemini
            
        Returns:
            Parsed recommendation dictionary
        """
        import json
        
        try:
            # Try to extract JSON from response
            start_idx = response.find("{")
            end_idx = response.rfind("}") + 1
            
            if start_idx >= 0 and end_idx > start_idx:
                json_str = response[start_idx:end_idx]
                recommendation = json.loads(json_str)
                return recommendation
            else:
                # Fallback: create basic recommendation structure
                return {
                    "type": "strategy",
                    "advice": response,
                    "difficulty_adjustment": 0,
                    "confidence": 0.5,
                }
        except json.JSONDecodeError:
            logger.warning("Failed to parse recommendation JSON, using fallback structure")
            return {
                "type": "strategy",
                "advice": response,
                "difficulty_adjustment": 0,
                "confidence": 0.5,
            }
    
    def _validate_recommendation(self, recommendation: Dict[str, Any]) -> bool:
        """
        Validate the generated recommendation.
        
        Args:
            recommendation: Recommendation to validate
            
        Returns:
            True if recommendation is valid, False otherwise
        """
        # Basic validation
        if not isinstance(recommendation, dict):
            return False
        
        # Check for required fields
        required_fields = ["type", "advice"]
        for field in required_fields:
            if field not in recommendation:
                return False
        
        # Validate type
        valid_types = ["motivation", "adjustment", "strategy", "milestone"]
        if recommendation.get("type") not in valid_types:
            return False
        
        # Validate advice is not empty
        if not recommendation.get("advice") or len(str(recommendation.get("advice", ""))) == 0:
            return False
        
        return True
    
    def _calculate_confidence(
        self,
        recommendation: Dict[str, Any],
        analysis: Dict[str, Any],
    ) -> float:
        """
        Calculate confidence score for the recommendation.
        
        Args:
            recommendation: Generated recommendation
            analysis: Context analysis
            
        Returns:
            Confidence score (0-1)
        """
        base_confidence = recommendation.get("confidence", 0.7)
        
        # Adjust based on analysis
        if analysis.get("type") == "on_track":
            base_confidence = min(1.0, base_confidence + 0.1)
        elif analysis.get("type") == "struggling":
            base_confidence = max(0.5, base_confidence - 0.1)
        
        return round(base_confidence, 2)
    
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
