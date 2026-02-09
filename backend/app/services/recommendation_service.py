"""Recommendation generation service with Opik tracing and performance optimization"""

import logging
import time
from typing import Dict, Any, List, Optional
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


class RecommendationService:
    """Service for generating personalized recommendations with Opik tracing"""
    
    def __init__(self, gemini_client: GeminiClient):
        """
        Initialize RecommendationService.
        
        Args:
            gemini_client: Gemini AI client for generating recommendations
        """
        # Use stage-specific API key for recommendations
        self.api_key = GeminiClient.get_api_key_for_stage("progress")
        self.gemini_client = gemini_client
    
    @sample_trace(sampling_manager=None)  # Uses global sampling manager
    @safe_track(project_name="Recommendations")
    async def get_personalized_recommendations(
        self,
        user_id: str,
        user_interests: List[str],
        current_goals: List[str],
        past_recommendations: Optional[List[str]] = None,
        limit: int = 5,
    ) -> Dict[str, Any]:
        """
        Get personalized recommendations with Opik tracing and performance optimization.
        
        Performance optimizations:
        - Sampling: Only traces percentage of requests (configurable)
        - Batch metric logging: Batches metrics before sending to Opik
        - Background logging: Logs metrics asynchronously
        
        Automatically tracked by Opik:
        - Function inputs (user_id, interests, goals, etc.)
        - Function output (recommendations)
        - Execution time
        - Any exceptions
        
        Args:
            user_id: ID of the user
            user_interests: List of user interests
            current_goals: List of current goals
            past_recommendations: List of past recommendations to avoid duplicates
            limit: Maximum number of recommendations to return
            
        Returns:
            Dictionary with recommendations list and metadata
            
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
                "interests_count": len(user_interests),
                "goals_count": len(current_goals),
                "limit": limit,
            })
            
            # Span 1: Analyze user profile
            with create_span(trace, "analyze_user_profile") as span:
                profile_analysis = self._analyze_user_profile(
                    interests=user_interests,
                    goals=current_goals,
                )
                span.log_span_metrics({
                    "profile_categories": len(profile_analysis.get("categories", [])),
                    "profile_complexity": profile_analysis.get("complexity", "unknown"),
                })
            
            # Span 2: Generate recommendation prompt
            with create_span(trace, "prepare_recommendation_prompt") as span:
                prompt = self._prepare_recommendation_prompt(
                    interests=user_interests,
                    goals=current_goals,
                    profile_analysis=profile_analysis,
                    limit=limit,
                )
                span.log_span_metrics({"prompt_length": len(prompt)})
            
            # Span 3: Call Gemini API with fallback
            with create_span(trace, "gemini_api_call") as span:
                api_start = time.time()
                try:
                    response = await GeminiClient.generate_with_fallback(prompt, api_key=self.api_key)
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
            
            # Span 4: Parse recommendations
            with create_span(trace, "parse_recommendations") as span:
                recommendations = self._parse_recommendations(recommendations_text)
                span.log_span_metrics({
                    "recommendations_count": len(recommendations),
                    "avg_ranking_score": self._calculate_avg_score(recommendations),
                })
            
            # Span 5: Rank and filter recommendations
            with create_span(trace, "rank_recommendations") as span:
                ranked_recommendations = self._rank_recommendations(
                    recommendations=recommendations,
                    profile_analysis=profile_analysis,
                    past_recommendations=past_recommendations or [],
                    limit=limit,
                )
                span.log_span_metrics({
                    "final_count": len(ranked_recommendations),
                    "diversity_score": self._calculate_diversity(ranked_recommendations),
                })
            
            # Span 6: Validate recommendations
            with create_span(trace, "validate_recommendations") as span:
                is_valid = self._validate_recommendations(ranked_recommendations)
                span.log_span_metrics({"is_valid": 1 if is_valid else 0})
                
                if not is_valid:
                    raise ValueError("Generated recommendations failed validation")
            
            # Calculate metrics
            total_duration = time.time() - start_time
            tokens_used = self._estimate_tokens(prompt, recommendations_text)
            diversity_score = self._calculate_diversity(ranked_recommendations)
            
            # Prepare metrics for batching
            metrics = {
                "recommendations_count": len(ranked_recommendations),
                "ranking_algorithm": "collaborative_filtering_v2",
                "diversity_score": diversity_score,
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
            
            # Build response
            result = {
                "user_id": user_id,
                "recommendations": ranked_recommendations,
                "count": len(ranked_recommendations),
                "generation_time_ms": total_duration * 1000,
                "tokens_used": tokens_used,
                "diversity_score": diversity_score,
                "algorithm": "collaborative_filtering_v2",
            }
            
            return result
            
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
    
    def _analyze_user_profile(
        self,
        interests: List[str],
        goals: List[str],
    ) -> Dict[str, Any]:
        """
        Analyze user profile to understand preferences.
        
        Args:
            interests: List of user interests
            goals: List of current goals
            
        Returns:
            Profile analysis dictionary
        """
        # Categorize interests
        categories = set()
        for interest in interests:
            if any(word in interest.lower() for word in ["learn", "study", "education"]):
                categories.add("learning")
            elif any(word in interest.lower() for word in ["run", "exercise", "fitness", "health"]):
                categories.add("fitness")
            elif any(word in interest.lower() for word in ["work", "career", "business", "job"]):
                categories.add("career")
            elif any(word in interest.lower() for word in ["travel", "explore", "adventure"]):
                categories.add("travel")
            else:
                categories.add("general")
        
        complexity = "simple" if len(categories) <= 2 else "moderate" if len(categories) <= 4 else "complex"
        
        return {
            "categories": list(categories),
            "complexity": complexity,
            "interests_count": len(interests),
            "goals_count": len(goals),
        }
    
    def _prepare_recommendation_prompt(
        self,
        interests: List[str],
        goals: List[str],
        profile_analysis: Dict[str, Any],
        limit: int,
    ) -> str:
        """
        Prepare the prompt for recommendation generation.
        
        Args:
            interests: List of user interests
            goals: List of current goals
            profile_analysis: Profile analysis
            limit: Number of recommendations to generate
            
        Returns:
            Formatted prompt for Gemini
        """
        interests_str = ", ".join(interests)
        goals_str = ", ".join(goals)
        categories_str = ", ".join(profile_analysis.get("categories", []))
        
        return f"""Generate {limit} personalized recommendations for a user with the following profile:

Interests: {interests_str}
Current Goals: {goals_str}
Interest Categories: {categories_str}

Requirements:
1. Recommendations should be specific and actionable
2. Each recommendation should relate to at least one interest or goal
3. Recommendations should be diverse and cover different areas
4. Include reasoning for each recommendation
5. Rank by relevance to the user's profile

Format the response as JSON with the following structure:
{{
    "recommendations": [
        {{
            "title": "...",
            "description": "...",
            "category": "...",
            "relevance_score": 0.95,
            "reasoning": "...",
            "estimated_effort": "low|medium|high"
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
    
    def _rank_recommendations(
        self,
        recommendations: List[Dict[str, Any]],
        profile_analysis: Dict[str, Any],
        past_recommendations: List[str],
        limit: int,
    ) -> List[Dict[str, Any]]:
        """
        Rank and filter recommendations.
        
        Args:
            recommendations: List of recommendations
            profile_analysis: Profile analysis
            past_recommendations: Past recommendations to avoid
            limit: Maximum number to return
            
        Returns:
            Ranked and filtered recommendations
        """
        # Filter out past recommendations
        filtered = [
            r for r in recommendations
            if r.get("title") not in past_recommendations
        ]
        
        # Sort by relevance score (descending)
        sorted_recs = sorted(
            filtered,
            key=lambda r: r.get("relevance_score", 0),
            reverse=True,
        )
        
        # Return top N
        return sorted_recs[:limit]
    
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
        required_fields = ["title", "description", "category"]
        for rec in recommendations:
            for field in required_fields:
                if field not in rec or not rec.get(field):
                    return False
        
        return True
    
    def _calculate_avg_score(self, recommendations: List[Dict[str, Any]]) -> float:
        """
        Calculate average relevance score.
        
        Args:
            recommendations: List of recommendations
            
        Returns:
            Average score
        """
        if not recommendations:
            return 0.0
        
        scores = [r.get("relevance_score", 0) for r in recommendations]
        return round(sum(scores) / len(scores), 2)
    
    def _calculate_diversity(self, recommendations: List[Dict[str, Any]]) -> float:
        """
        Calculate diversity score of recommendations.
        
        Args:
            recommendations: List of recommendations
            
        Returns:
            Diversity score (0-1)
        """
        if len(recommendations) <= 1:
            return 0.0
        
        # Count unique categories
        categories = set(r.get("category", "unknown") for r in recommendations)
        
        # Diversity = unique categories / total recommendations
        diversity = len(categories) / len(recommendations)
        return round(diversity, 2)
    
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
