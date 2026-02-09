"""AI Integration service for plan generation with Opik tracking

This module provides the AIIntegration class that handles:
- LLM API calls for plan generation
- Prompt engineering for plan generation
- Error handling and retries with exponential backoff
- Opik tracking for all AI operations
"""

import logging
import time
import asyncio
from typing import Dict, Any, Optional
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)
from app.core.gemini_client import GeminiClient
from app.services.trace_recorder import (
    get_trace,
    safe_log_metrics,
    safe_log_metadata,
    create_span,
)

logger = logging.getLogger(__name__)


class AIIntegrationError(Exception):
    """Base exception for AI integration errors
    
    Raised when AI model integration fails, including:
    - API connection errors
    - Invalid responses
    - Rate limiting
    - Authentication failures
    """


class AIIntegration:
    """
    Handles AI model integration for plan generation with Opik tracking.
    
    Responsibilities:
    - Call AI models (Gemini) for plan generation
    - Parse AI responses
    - Handle AI errors with retries
    - Track all operations with Opik
    - Validate AI outputs
    
    Features:
    - Exponential backoff retry logic
    - Comprehensive error handling
    - Opik tracing for all operations
    - Metric collection and logging
    """
    
    # Retry configuration
    MAX_RETRIES = 3
    INITIAL_WAIT_SECONDS = 1
    MAX_WAIT_SECONDS = 10
    
    def __init__(self, gemini_client: GeminiClient):
        """
        Initialize AIIntegration.
        
        Args:
            gemini_client: Gemini AI client for API calls
        """
        # Use stage-specific API keys for different operations
        self.api_key_plans = GeminiClient.get_api_key_for_stage("plans")
        self.api_key_tasks = GeminiClient.get_api_key_for_stage("tasks")
        self.api_key_progress = GeminiClient.get_api_key_for_stage("progress")
        self.gemini_client = gemini_client
    
    @retry(
        stop=stop_after_attempt(MAX_RETRIES),
        wait=wait_exponential(
            multiplier=INITIAL_WAIT_SECONDS,
            max=MAX_WAIT_SECONDS,
        ),
        retry=retry_if_exception_type((
            TimeoutError,
            ConnectionError,
            Exception,  # Catch all for now, can be more specific
        )),
        reraise=True,
    )
    async def generate_plan_from_goal(
        self,
        goal_title: str,
        goal_description: str,
        duration_days: int = 90,
        difficulty: str = "medium",
    ) -> Dict[str, Any]:
        """
        Generate a plan from a goal using AI with Opik tracking.
        
        Implements retry logic with exponential backoff:
        - Retries up to 3 times on transient errors
        - Waits 1s, 2s, 4s between retries (exponential backoff)
        - Maximum wait time of 10 seconds
        
        Tracked with Opik:
        - Prompt preparation time
        - API call duration
        - Response parsing time
        - Validation results
        - Token usage and cost
        
        Args:
            goal_title: Title of the goal
            goal_description: Description of the goal
            duration_days: Estimated duration in days (default: 90)
            difficulty: Difficulty level - 'easy', 'medium', or 'hard' (default: 'medium')
            
        Returns:
            Dictionary containing:
            - tasks: List of task dictionaries
            - milestones: List of milestone dictionaries
            - resources: List of required resources
            - summary: Summary of the plan
            - metadata: Generation metadata (duration, tokens, cost)
            
        Raises:
            AIIntegrationError: If plan generation fails after retries
            ValueError: If inputs are invalid
        """
        trace = get_trace()
        start_time = time.time()
        
        try:
            # Validate inputs
            self._validate_inputs(goal_title, goal_description, difficulty)
            
            # Log metadata
            safe_log_metadata(trace, {
                "goal_title": goal_title,
                "goal_description": goal_description,
                "duration_days": duration_days,
                "difficulty": difficulty,
                "operation": "generate_plan_from_goal",
            })
            
            # Span 1: Prepare prompt
            with create_span(trace, "prepare_prompt") as span:
                prompt = self._prepare_plan_prompt(
                    goal_title=goal_title,
                    goal_description=goal_description,
                    duration_days=duration_days,
                    difficulty=difficulty,
                )
                span.log_span_metrics({
                    "prompt_length": len(prompt),
                    "goal_title_length": len(goal_title),
                })
            
            # Span 2: Call Gemini API with fallback
            with create_span(trace, "gemini_api_call") as span:
                api_start = time.time()
                try:
                    response = await GeminiClient.generate_with_fallback(prompt, api_key=self.api_key_plans)
                    api_duration = time.time() - api_start
                    
                    # Extract text from response
                    plan_text = response["text"]
                    model_used = response.get("model_used", "unknown")
                    is_fallback = response.get("fallback", False)
                    
                    span.log_span_metrics({
                        "api_duration_ms": api_duration * 1000,
                        "response_length": len(plan_text),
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
                    raise AIIntegrationError(f"Gemini API call failed: {e}") from e
            
            # Span 3: Parse response
            with create_span(trace, "parse_response") as span:
                try:
                    plan = self._parse_plan_response(plan_text)
                    span.log_span_metrics({
                        "tasks_count": len(plan.get("tasks", [])),
                        "milestones_count": len(plan.get("milestones", [])),
                        "resources_count": len(plan.get("resources", [])),
                        "parse_success": 1,
                    })
                except Exception as e:
                    logger.error(f"Failed to parse plan response: {e}")
                    span.log_span_metrics({
                        "parse_success": 0,
                        "parse_error": str(e),
                    })
                    raise AIIntegrationError(f"Failed to parse plan response: {e}") from e
            
            # Span 4: Validate plan
            with create_span(trace, "validate_plan") as span:
                try:
                    is_valid = self._validate_plan(plan)
                    span.log_span_metrics({
                        "is_valid": 1 if is_valid else 0,
                        "validation_success": 1,
                    })
                    
                    if not is_valid:
                        raise AIIntegrationError("Generated plan failed validation")
                except Exception as e:
                    logger.error(f"Plan validation failed: {e}")
                    span.log_span_metrics({
                        "validation_success": 0,
                        "validation_error": str(e),
                    })
                    raise
            
            # Calculate metrics
            total_duration = time.time() - start_time
            tokens_used = self._estimate_tokens(prompt, plan_text)
            cost_usd = self._estimate_cost(tokens_used)
            
            # Add metadata to plan
            plan["metadata"] = {
                "generation_time_ms": total_duration * 1000,
                "tokens_used": tokens_used,
                "cost_usd": cost_usd,
                "model": "gemini",
                "difficulty": difficulty,
                "duration_days": duration_days,
            }
            
            # Log final metrics
            metrics = {
                "tasks_count": len(plan.get("tasks", [])),
                "milestones_count": len(plan.get("milestones", [])),
                "resources_count": len(plan.get("resources", [])),
                "generation_time_ms": total_duration * 1000,
                "tokens_used": tokens_used,
                "cost_usd": cost_usd,
                "success": 1,
            }
            safe_log_metrics(trace, metrics)
            
            logger.info(
                f"Plan generated successfully: "
                f"{len(plan.get('tasks', []))} tasks, "
                f"{total_duration:.2f}s, "
                f"{tokens_used} tokens"
            )
            
            return plan
            
        except AIIntegrationError:
            # Re-raise AI integration errors
            raise
        except Exception as e:
            logger.error(f"Unexpected error in plan generation: {e}", exc_info=True)
            
            # Log failure metrics
            total_duration = time.time() - start_time
            failure_metrics = {
                "generation_time_ms": total_duration * 1000,
                "success": 0,
                "error": str(e),
            }
            safe_log_metrics(trace, failure_metrics)
            
            raise AIIntegrationError(f"Plan generation failed: {e}") from e
    
    async def validate_plan(self, plan: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate a plan using AI.
        
        Uses AI to check if a plan is realistic, achievable, and logically ordered.
        
        Tracked with Opik:
        - Validation prompt preparation
        - API call duration
        - Validation results
        
        Args:
            plan: Plan to validate
            
        Returns:
            Dictionary containing:
            - is_valid: Boolean indicating if plan is valid
            - issues: List of identified issues
            - suggestions: List of suggestions for improvement
            - confidence: Confidence score (0-1)
            
        Raises:
            AIIntegrationError: If validation fails
        """
        trace = get_trace()
        start_time = time.time()
        
        try:
            # Log metadata
            safe_log_metadata(trace, {
                "operation": "validate_plan",
                "tasks_count": len(plan.get("tasks", [])),
            })
            
            # Prepare validation prompt
            with create_span(trace, "prepare_validation_prompt") as span:
                prompt = self._prepare_validation_prompt(plan)
                span.log_span_metrics({"prompt_length": len(prompt)})
            
            # Call Gemini API for validation
            with create_span(trace, "gemini_validation_call") as span:
                api_start = time.time()
                try:
                    response = await GeminiClient.generate_with_fallback(prompt, api_key=self.api_key_tasks)
                    api_duration = time.time() - api_start
                    
                    # Extract text from response
                    validation_text = response["text"]
                    model_used = response.get("model_used", "unknown")
                    is_fallback = response.get("fallback", False)
                    
                    span.log_span_metrics({
                        "api_duration_ms": api_duration * 1000,
                        "response_length": len(validation_text),
                        "model_used": model_used,
                        "fallback_used": 1 if is_fallback else 0,
                    })
                except Exception as e:
                    logger.error(f"Validation API call failed: {e}")
                    raise AIIntegrationError(f"Validation API call failed: {e}") from e
            
            # Parse validation response
            with create_span(trace, "parse_validation") as span:
                validation_result = self._parse_validation_response(validation_text)
                span.log_span_metrics({
                    "is_valid": 1 if validation_result["is_valid"] else 0,
                    "issues_count": len(validation_result.get("issues", [])),
                    "suggestions_count": len(validation_result.get("suggestions", [])),
                })
            
            # Log metrics
            total_duration = time.time() - start_time
            metrics = {
                "validation_time_ms": total_duration * 1000,
                "is_valid": 1 if validation_result["is_valid"] else 0,
                "issues_count": len(validation_result.get("issues", [])),
                "confidence": validation_result.get("confidence", 0),
                "success": 1,
            }
            safe_log_metrics(trace, metrics)
            
            return validation_result
            
        except AIIntegrationError:
            raise
        except Exception as e:
            logger.error(f"Plan validation failed: {e}", exc_info=True)
            
            total_duration = time.time() - start_time
            failure_metrics = {
                "validation_time_ms": total_duration * 1000,
                "success": 0,
                "error": str(e),
            }
            safe_log_metrics(trace, failure_metrics)
            
            raise AIIntegrationError(f"Plan validation failed: {e}") from e
    
    async def estimate_duration(self, tasks: list) -> Dict[str, Any]:
        """
        Estimate duration for a list of tasks using AI.
        
        Uses AI to provide realistic time estimates for tasks.
        
        Tracked with Opik:
        - Estimation prompt preparation
        - API call duration
        - Estimation results
        
        Args:
            tasks: List of task dictionaries
            
        Returns:
            Dictionary containing:
            - total_duration_days: Total estimated duration
            - task_durations: List of estimated durations per task
            - confidence: Confidence score (0-1)
            
        Raises:
            AIIntegrationError: If estimation fails
        """
        trace = get_trace()
        start_time = time.time()
        
        try:
            # Log metadata
            safe_log_metadata(trace, {
                "operation": "estimate_duration",
                "tasks_count": len(tasks),
            })
            
            # Prepare estimation prompt
            with create_span(trace, "prepare_estimation_prompt") as span:
                prompt = self._prepare_estimation_prompt(tasks)
                span.log_span_metrics({"prompt_length": len(prompt)})
            
            # Call Gemini API for estimation
            with create_span(trace, "gemini_estimation_call") as span:
                api_start = time.time()
                try:
                    response = await GeminiClient.generate_with_fallback(prompt, api_key=self.api_key_progress)
                    api_duration = time.time() - api_start
                    
                    # Extract text from response
                    estimation_text = response["text"]
                    model_used = response.get("model_used", "unknown")
                    is_fallback = response.get("fallback", False)
                    
                    span.log_span_metrics({
                        "api_duration_ms": api_duration * 1000,
                        "response_length": len(estimation_text),
                        "model_used": model_used,
                        "fallback_used": 1 if is_fallback else 0,
                    })
                except Exception as e:
                    logger.error(f"Estimation API call failed: {e}")
                    raise AIIntegrationError(f"Estimation API call failed: {e}") from e
            
            # Parse estimation response
            with create_span(trace, "parse_estimation") as span:
                estimation_result = self._parse_estimation_response(estimation_text)
                span.log_span_metrics({
                    "total_duration_days": estimation_result.get("total_duration_days", 0),
                    "task_durations_count": len(estimation_result.get("task_durations", [])),
                })
            
            # Log metrics
            total_duration = time.time() - start_time
            metrics = {
                "estimation_time_ms": total_duration * 1000,
                "total_duration_days": estimation_result.get("total_duration_days", 0),
                "confidence": estimation_result.get("confidence", 0),
                "success": 1,
            }
            safe_log_metrics(trace, metrics)
            
            return estimation_result
            
        except AIIntegrationError:
            raise
        except Exception as e:
            logger.error(f"Duration estimation failed: {e}", exc_info=True)
            
            total_duration = time.time() - start_time
            failure_metrics = {
                "estimation_time_ms": total_duration * 1000,
                "success": 0,
                "error": str(e),
            }
            safe_log_metrics(trace, failure_metrics)
            
            raise AIIntegrationError(f"Duration estimation failed: {e}") from e
    
    # Private helper methods
    
    def _validate_inputs(
        self,
        goal_title: str,
        goal_description: str,
        difficulty: str,
    ) -> None:
        """
        Validate input parameters.
        
        Args:
            goal_title: Title of the goal
            goal_description: Description of the goal
            difficulty: Difficulty level
            
        Raises:
            ValueError: If inputs are invalid
        """
        if not goal_title or not isinstance(goal_title, str):
            raise ValueError("goal_title must be a non-empty string")
        
        if not goal_description or not isinstance(goal_description, str):
            raise ValueError("goal_description must be a non-empty string")
        
        if difficulty not in ("easy", "medium", "hard"):
            raise ValueError("difficulty must be 'easy', 'medium', or 'hard'")
    
    def _prepare_plan_prompt(
        self,
        goal_title: str,
        goal_description: str,
        duration_days: int,
        difficulty: str,
    ) -> str:
        """
        Prepare the prompt for plan generation.
        
        Args:
            goal_title: Title of the goal
            goal_description: Description of the goal
            duration_days: Estimated duration in days
            difficulty: Difficulty level
            
        Returns:
            Formatted prompt for Gemini
        """
        return f"""Create a detailed plan for the following goal:

Goal: {goal_title}
Description: {goal_description}
Duration: {duration_days} days
Difficulty: {difficulty}

Requirements:
1. Break down into specific, actionable tasks
2. Estimate time for each task
3. Identify dependencies between tasks
4. Suggest resources needed
5. Include milestones for progress tracking

Format the response as JSON with the following structure:
{{
    "tasks": [
        {{"title": "...", "description": "...", "duration_days": 5, "priority": "high", "dependencies": []}},
        ...
    ],
    "milestones": [
        {{"title": "...", "target_date": "...", "description": "..."}},
        ...
    ],
    "resources": ["..."],
    "summary": "..."
}}"""
    
    def _prepare_validation_prompt(self, plan: Dict[str, Any]) -> str:
        """
        Prepare the prompt for plan validation.
        
        Args:
            plan: Plan to validate
            
        Returns:
            Formatted prompt for Gemini
        """
        import json
        
        plan_json = json.dumps(plan, indent=2)
        
        return f"""Validate the following plan for realism and achievability:

{plan_json}

Evaluate:
1. Are the tasks realistic and achievable?
2. Is the timeline reasonable?
3. Are tasks ordered logically?
4. Are dependencies correctly identified?
5. Are resources adequate?

Format the response as JSON:
{{
    "is_valid": true/false,
    "issues": ["issue1", "issue2"],
    "suggestions": ["suggestion1", "suggestion2"],
    "confidence": 0.85
}}"""
    
    def _prepare_estimation_prompt(self, tasks: list) -> str:
        """
        Prepare the prompt for duration estimation.
        
        Args:
            tasks: List of tasks to estimate
            
        Returns:
            Formatted prompt for Gemini
        """
        import json
        
        tasks_json = json.dumps(tasks, indent=2)
        
        return f"""Estimate realistic durations for the following tasks:

{tasks_json}

Provide realistic time estimates based on:
1. Task complexity
2. Required resources
3. Potential obstacles
4. Learning curve

Format the response as JSON:
{{
    "total_duration_days": 90,
    "task_durations": [5, 10, 7, ...],
    "confidence": 0.85,
    "notes": "..."
}}"""
    
    def _parse_plan_response(self, response: str) -> Dict[str, Any]:
        """
        Parse the plan response from Gemini.
        
        Args:
            response: Response text from Gemini
            
        Returns:
            Parsed plan dictionary
        """
        import json
        
        try:
            # Try to extract JSON from response
            start_idx = response.find("{")
            end_idx = response.rfind("}") + 1
            
            if start_idx >= 0 and end_idx > start_idx:
                json_str = response[start_idx:end_idx]
                plan = json.loads(json_str)
                return plan
            else:
                # Fallback: create basic plan structure
                return {
                    "tasks": [],
                    "milestones": [],
                    "resources": [],
                    "summary": response,
                }
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse plan JSON: {e}")
            return {
                "tasks": [],
                "milestones": [],
                "resources": [],
                "summary": response,
            }
    
    def _parse_validation_response(self, response: str) -> Dict[str, Any]:
        """
        Parse the validation response from Gemini.
        
        Args:
            response: Response text from Gemini
            
        Returns:
            Parsed validation result
        """
        import json
        
        try:
            start_idx = response.find("{")
            end_idx = response.rfind("}") + 1
            
            if start_idx >= 0 and end_idx > start_idx:
                json_str = response[start_idx:end_idx]
                result = json.loads(json_str)
                return result
            else:
                return {
                    "is_valid": True,
                    "issues": [],
                    "suggestions": [],
                    "confidence": 0.5,
                }
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse validation JSON: {e}")
            return {
                "is_valid": True,
                "issues": [],
                "suggestions": [],
                "confidence": 0.5,
            }
    
    def _parse_estimation_response(self, response: str) -> Dict[str, Any]:
        """
        Parse the estimation response from Gemini.
        
        Args:
            response: Response text from Gemini
            
        Returns:
            Parsed estimation result
        """
        import json
        
        try:
            start_idx = response.find("{")
            end_idx = response.rfind("}") + 1
            
            if start_idx >= 0 and end_idx > start_idx:
                json_str = response[start_idx:end_idx]
                result = json.loads(json_str)
                return result
            else:
                return {
                    "total_duration_days": 90,
                    "task_durations": [],
                    "confidence": 0.5,
                }
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse estimation JSON: {e}")
            return {
                "total_duration_days": 90,
                "task_durations": [],
                "confidence": 0.5,
            }
    
    def _validate_plan(self, plan: Dict[str, Any]) -> bool:
        """
        Validate the generated plan structure.
        
        Args:
            plan: Plan to validate
            
        Returns:
            True if plan is valid, False otherwise
        """
        # Basic validation
        if not isinstance(plan, dict):
            return False
        
        # Check for required fields
        if "tasks" not in plan or "milestones" not in plan:
            return False
        
        # Check that tasks is a list
        if not isinstance(plan.get("tasks"), list):
            return False
        
        # At least one task is required
        if len(plan.get("tasks", [])) == 0:
            return False
        
        return True
    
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
    
    def _estimate_cost(self, tokens_used: int) -> float:
        """
        Estimate cost for the API call.
        
        Args:
            tokens_used: Number of tokens used
            
        Returns:
            Estimated cost in USD
        """
        # Gemini pricing: ~$0.00001 per token (approximate)
        cost_per_token = 0.00001
        return tokens_used * cost_per_token
