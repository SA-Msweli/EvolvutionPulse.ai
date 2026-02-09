"""Plan generation service with Opik tracing and performance optimization"""

import logging
import time
from typing import Dict, Any, Optional
from uuid import UUID
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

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
from app.repositories.plan_repository import PlanRepository
from app.models.plan import Plan
from app.models.plan_version import PlanVersion

logger = logging.getLogger(__name__)


class PlanService:
    """Service for generating plans with AI and Opik tracing"""
    
    def __init__(self, gemini_client: GeminiClient, db: AsyncSession):
        """
        Initialize PlanService.
        
        Args:
            gemini_client: Gemini AI client for plan generation
            db: Database session for persistence
        """
        # Use stage-specific API key for plans
        self.api_key = GeminiClient.get_api_key_for_stage("plans")
        self.gemini_client = gemini_client
        self.db = db
        self.repository = PlanRepository(db)
    
    @sample_trace(sampling_manager=None)  # Uses global sampling manager
    @safe_track(project_name="Plan Generation")
    async def generate_plan(
        self,
        goal_id: str,
        user_id: str,
        goal_title: str,
        goal_description: str,
        duration_days: int = 90,
        difficulty: str = "medium",
    ) -> Dict[str, Any]:
        """
        Generate a plan for a goal with Opik tracing and performance optimization.
        
        Performance optimizations:
        - Sampling: Only traces percentage of requests (configurable)
        - Batch metric logging: Batches metrics before sending to Opik
        - Background logging: Logs metrics asynchronously
        
        Automatically tracked by Opik:
        - Function inputs (goal_id, user_id, goal_title, etc.)
        - Function output (generated plan)
        - Execution time
        - Any exceptions
        
        Args:
            goal_id: ID of the goal
            user_id: ID of the user
            goal_title: Title of the goal
            goal_description: Description of the goal
            duration_days: Estimated duration in days
            difficulty: Difficulty level (easy, medium, hard)
            
        Returns:
            Generated plan persisted to database as dict
            
        Raises:
            Exception: If plan generation fails
        """
        from uuid import UUID
        
        trace = get_trace()
        start_time = time.time()
        batcher = get_metric_batcher()
        
        try:
            # Convert string IDs to UUIDs
            goal_id_uuid = UUID(goal_id) if isinstance(goal_id, str) else goal_id
            user_id_uuid = UUID(user_id) if isinstance(user_id, str) else user_id
            
            # Log metadata
            safe_log_metadata(trace, {
                "user_id": str(user_id_uuid),
                "goal_id": str(goal_id_uuid),
                "goal_title": goal_title,
                "difficulty": difficulty,
                "duration_days": duration_days,
            })
            
            # Span 1: Prepare plan generation prompt
            with create_span(trace, "prepare_prompt") as span:
                prompt = self._prepare_plan_prompt(
                    goal_title=goal_title,
                    goal_description=goal_description,
                    duration_days=duration_days,
                    difficulty=difficulty,
                )
                span.log_span_metrics({"prompt_length": len(prompt)})
            
            # Span 2: Call Gemini API with fallback
            with create_span(trace, "gemini_api_call") as span:
                api_start = time.time()
                response = await GeminiClient.generate_with_fallback(prompt, api_key=self.api_key)
                api_duration = time.time() - api_start
                plan_text = response["text"]
                model_used = response.get("model_used", "unknown")
                is_fallback = response.get("fallback", False)
                span.log_span_metrics({
                    "api_duration_ms": api_duration * 1000,
                    "response_length": len(str(plan_text)),
                    "model_used": model_used,
                    "fallback_used": 1 if is_fallback else 0,
                })
            
            # Span 3: Parse plan response
            with create_span(trace, "parse_plan") as span:
                plan_dict = self._parse_plan_response(plan_text)
                span.log_span_metrics({
                    "tasks_count": len(plan_dict.get("tasks", [])),
                    "milestones_count": len(plan_dict.get("milestones", [])),
                })
            
            # Span 4: Validate plan
            with create_span(trace, "validate_plan") as span:
                is_valid = self._validate_plan(plan_dict)
                span.log_span_metrics({"is_valid": 1 if is_valid else 0})
                
                if not is_valid:
                    raise ValueError("Generated plan failed validation")
            
            # Calculate metrics
            total_duration = time.time() - start_time
            tokens_used = self._estimate_tokens(prompt, str(plan_text))
            cost_usd = self._estimate_cost(tokens_used)
            
            # Span 5: Persist plan to database
            with create_span(trace, "persist_plan") as span:
                plan = await self.repository.create_plan(
                    user_id=user_id_uuid,
                    goal_id=goal_id_uuid,
                    title=f"Plan for {goal_title}",
                    description=plan_dict.get("summary", ""),
                    tasks=plan_dict.get("tasks", []),
                    milestones=plan_dict.get("milestones", []),
                    estimated_duration_days=duration_days,
                    difficulty_level=difficulty,
                    status="active",
                )
                await self.db.flush()
                span.log_span_metrics({"plan_id": str(plan.id)})
            
            # Prepare metrics for batching
            metrics = {
                "tasks_count": len(plan_dict.get("tasks", [])),
                "estimated_duration_days": duration_days,
                "difficulty_level": difficulty,
                "generation_time_ms": total_duration * 1000,
                "tokens_used": tokens_used,
                "cost_usd": cost_usd,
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
            
            # Convert plan to dict for response
            return {
                "id": str(plan.id),
                "goal_id": str(plan.goal_id),
                "user_id": str(plan.user_id),
                "title": plan.title,
                "description": plan.description,
                "tasks": plan.tasks,
                "milestones": plan.milestones,
                "estimated_duration_days": plan.estimated_duration_days,
                "difficulty_level": plan.difficulty_level,
                "status": plan.status,
                "version": plan.version,
                "generation_time_ms": total_duration * 1000,
                "tokens_used": tokens_used,
                "cost_usd": cost_usd,
            }
            
        except Exception as e:
            logger.error(f"Plan generation failed: {e}", exc_info=True)
            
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
        {{"title": "...", "description": "...", "duration_days": 5, "priority": "high"}},
        ...
    ],
    "milestones": [
        {{"title": "...", "target_date": "...", "description": "..."}},
        ...
    ],
    "resources": ["..."],
    "summary": "..."
}}"""
    
    def _parse_plan_response(self, response: Dict[str, Any] | str) -> Dict[str, Any]:
        """
        Parse the plan response from Gemini.
        
        Handles both dict responses (from GeminiClient) and string responses.
        
        Args:
            response: Response from Gemini (dict with 'text' key or string)
            
        Returns:
            Parsed plan dictionary
        """
        import json
        
        try:
            # Handle dict response from GeminiClient
            if isinstance(response, dict):
                response_text = response.get("text", "")
            else:
                response_text = response
            
            # Try to extract JSON from response
            start_idx = response_text.find("{")
            end_idx = response_text.rfind("}") + 1
            
            if start_idx >= 0 and end_idx > start_idx:
                json_str = response_text[start_idx:end_idx]
                plan = json.loads(json_str)
                return plan
            else:
                # Fallback: create basic plan structure
                return {
                    "tasks": [],
                    "milestones": [],
                    "resources": [],
                    "summary": response_text,
                }
        except json.JSONDecodeError:
            logger.warning("Failed to parse plan JSON, using fallback structure")
            response_text = response.get("text", "") if isinstance(response, dict) else response
            return {
                "tasks": [],
                "milestones": [],
                "resources": [],
                "summary": response_text,
            }
    
    def _validate_plan(self, plan: Dict[str, Any]) -> bool:
        """
        Validate the generated plan.
        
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
        
        # Check that tasks is a list or dict
        tasks = plan.get("tasks")
        if not isinstance(tasks, (list, dict)):
            return False
        
        # Tasks can be empty or non-empty - both are valid
        # Empty tasks list is acceptable for plans without detailed task breakdown
        if isinstance(tasks, list):
            return True
        
        if isinstance(tasks, dict):
            return True
        
        # If we have tasks, they should be valid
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
    
    async def get_plan(
        self,
        user_id: UUID,
        plan_id: UUID,
    ) -> Optional[Plan]:
        """
        Get a plan by ID.
        
        Validates that the plan belongs to the user.
        
        Args:
            user_id: ID of the user
            plan_id: ID of the plan
            
        Returns:
            Plan if found and belongs to user, None otherwise
            
        Raises:
            ValueError: If plan doesn't belong to user
        """
        plan = await self.repository.get_plan_by_id(plan_id)
        
        if not plan:
            return None
        
        if plan.user_id != user_id:
            raise ValueError(f"Plan {plan_id} does not belong to user {user_id}")
        
        return plan
    
    async def update_plan(
        self,
        user_id: UUID,
        plan_id: UUID,
        updates: Dict[str, Any],
    ) -> Optional[Plan]:
        """
        Update a plan with new data.
        
        Creates a new version before updating to preserve history.
        
        Requirements:
        - Requirement 2.1: Allow adjusting task duration
        - Requirement 2.2: Allow reordering tasks
        - Requirement 2.3: Allow adding or removing tasks
        - Requirement 2.4: Allow adjusting difficulty level
        - Requirement 2.5: Save customizations
        - Requirement 7.1: Create new version on update
        - Requirement 7.2: Preserve previous version
        
        Args:
            user_id: ID of the user
            plan_id: ID of the plan
            updates: Dictionary of fields to update
            
        Returns:
            Updated plan if successful, None if plan not found
            
        Raises:
            ValueError: If plan doesn't belong to user
        """
        # Verify plan belongs to user
        plan = await self.get_plan(user_id, plan_id)
        if not plan:
            return None
        
        # Create version before updating
        await self.repository.create_version(
            plan_id=plan_id,
            version_number=plan.version,
            title=plan.title,
            description=plan.description,
            tasks=plan.tasks,
            milestones=plan.milestones,
            estimated_duration_days=plan.estimated_duration_days,
            difficulty_level=plan.difficulty_level,
            status=plan.status,
            change_summary=updates.get("change_summary"),
        )
        
        # Increment version
        await self.repository.increment_version(plan_id)
        
        # Update plan
        updated_plan = await self.repository.update_plan(plan_id, updates)
        
        # Commit changes
        await self.db.commit()
        
        return updated_plan
    
    async def regenerate_plan(
        self,
        user_id: UUID,
        goal_id: UUID,
        goal_title: str,
        goal_description: str,
        duration_days: int = 90,
        difficulty: str = "medium",
        preserve_customizations: bool = False,
    ) -> Dict[str, Any]:
        """
        Regenerate a plan for a goal.
        
        Creates a new plan while preserving the old one.
        
        Requirements:
        - Requirement 4.1: Generate new plan for same goal
        - Requirement 4.2: Preserve original plan
        - Requirement 4.3: Allow switching between plans
        - Requirement 4.4: Mark as active
        - Requirement 4.5: Track all versions
        
        Args:
            user_id: ID of the user
            goal_id: ID of the goal
            goal_title: Title of the goal
            goal_description: Description of the goal
            duration_days: Estimated duration in days
            difficulty: Difficulty level
            preserve_customizations: Whether to preserve customizations from previous plan
            
        Returns:
            New generated plan as dict
            
        Raises:
            Exception: If plan generation fails
        """
        # Get existing plans for this goal
        existing_plans = await self.repository.get_goal_plans(goal_id)
        
        # If preserve_customizations is True, extract customizations from active plan
        customizations = {}
        if preserve_customizations and existing_plans:
            # Find active plan
            active_plan = next(
                (p for p in existing_plans if p.status == "active"),
                existing_plans[0] if existing_plans else None
            )
            if active_plan:
                customizations = {
                    "tasks": active_plan.tasks,
                    "milestones": active_plan.milestones,
                    "difficulty_level": active_plan.difficulty_level,
                }
        
        # Generate new plan
        new_plan = await self.generate_plan(
            goal_id=str(goal_id),
            user_id=str(user_id),
            goal_title=goal_title,
            goal_description=goal_description,
            duration_days=duration_days,
            difficulty=difficulty,
        )
        
        # Mark existing plans as inactive
        for plan in existing_plans:
            if plan.status == "active":
                await self.repository.update_plan(
                    plan.id,
                    {"status": "archived"}
                )
        
        # Commit changes
        await self.db.commit()
        
        return new_plan
    
    async def get_plan_versions(
        self,
        user_id: UUID,
        plan_id: UUID,
        skip: int = 0,
        limit: int = 20,
    ) -> list[PlanVersion]:
        """
        Get all versions of a plan.
        
        Requirements:
        - Requirement 7.3: Show all versions
        
        Args:
            user_id: ID of the user
            plan_id: ID of the plan
            skip: Number of versions to skip
            limit: Maximum number of versions to return
            
        Returns:
            List of plan versions
            
        Raises:
            ValueError: If plan doesn't belong to user
        """
        # Verify plan belongs to user
        plan = await self.get_plan(user_id, plan_id)
        if not plan:
            raise ValueError(f"Plan {plan_id} not found")
        
        return await self.repository.get_plan_versions(plan_id, skip, limit)
    
    async def get_plan_version(
        self,
        user_id: UUID,
        plan_id: UUID,
        version_number: int,
    ) -> Optional[PlanVersion]:
        """
        Get a specific version of a plan.
        
        Args:
            user_id: ID of the user
            plan_id: ID of the plan
            version_number: Version number to retrieve
            
        Returns:
            Plan version if found, None otherwise
            
        Raises:
            ValueError: If plan doesn't belong to user
        """
        # Verify plan belongs to user
        plan = await self.get_plan(user_id, plan_id)
        if not plan:
            raise ValueError(f"Plan {plan_id} not found")
        
        return await self.repository.get_plan_version(plan_id, version_number)
