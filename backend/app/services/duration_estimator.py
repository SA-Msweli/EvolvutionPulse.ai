"""Duration estimation service for plan tasks

This module provides functionality to estimate task and plan durations
based on task complexity, dependencies, and historical data.

Requirements:
- Requirement 8.1: Estimate total duration
- Requirement 8.2: Estimate duration for each task
- Requirement 8.3: Recalculate on updates
- Requirement 8.4: Track actual duration vs. estimate
- Requirement 8.5: Learn and adjust future estimates
"""

import logging
from typing import Dict, List, Any, Optional
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


class DurationEstimator:
    """Service for estimating task and plan durations
    
    Provides methods to:
    - Estimate individual task durations based on complexity
    - Calculate total plan duration from tasks
    - Recalculate durations when tasks are updated
    - Track actual vs. estimated durations for learning
    """
    
    # Default duration estimates by difficulty level (in days)
    DEFAULT_TASK_DURATIONS = {
        "easy": 1,
        "medium": 3,
        "hard": 7,
    }
    
    # Complexity multipliers for different task types
    COMPLEXITY_MULTIPLIERS = {
        "research": 1.5,
        "learning": 2.0,
        "implementation": 2.5,
        "testing": 1.5,
        "documentation": 1.0,
        "review": 0.5,
        "planning": 1.0,
        "other": 1.0,
    }
    
    # Dependency overhead (additional days per dependency)
    DEPENDENCY_OVERHEAD = 0.5
    
    def __init__(self):
        """Initialize DurationEstimator with default configuration"""
        # Default task durations and complexity multipliers are defined as class constants
        # No instance-level configuration needed
    
    def estimate_task_duration(
        self,
        task: Dict[str, Any],
        difficulty_level: str = "medium",
        base_duration: Optional[int] = None,
    ) -> int:
        """
        Estimate duration for a single task.
        
        Requirement 8.2: Estimate duration for each task
        
        Factors considered:
        - Task complexity/type
        - Difficulty level
        - Dependencies
        - Base duration if provided
        
        Args:
            task: Task dictionary with fields like title, description, type
            difficulty_level: Overall plan difficulty (easy, medium, hard)
            base_duration: Optional base duration in days to use instead of calculating
            
        Returns:
            Estimated duration in days
        """
        # If base duration provided, use it as starting point
        if base_duration is not None:
            estimated_days = base_duration
        else:
            # Get default duration for difficulty level
            estimated_days = self.DEFAULT_TASK_DURATIONS.get(
                difficulty_level,
                self.DEFAULT_TASK_DURATIONS["medium"]
            )
        
        # Apply complexity multiplier based on task type
        task_type = task.get("type", "other").lower()
        multiplier = self.COMPLEXITY_MULTIPLIERS.get(task_type, 1.0)
        estimated_days = int(estimated_days * multiplier)
        
        # Add overhead for dependencies
        dependencies = task.get("dependencies", [])
        if dependencies:
            dependency_count = len(dependencies) if isinstance(dependencies, list) else 0
            estimated_days += int(dependency_count * self.DEPENDENCY_OVERHEAD)
        
        # Ensure minimum of 1 day
        return max(1, estimated_days)
    
    def estimate_plan_duration(
        self,
        tasks: List[Dict[str, Any]],
        difficulty_level: str = "medium",
    ) -> int:
        """
        Estimate total duration for a plan.
        
        Requirement 8.1: Estimate total duration
        
        Calculates total duration by:
        - Estimating each task duration
        - Accounting for task dependencies
        - Adding buffer for integration/testing
        
        Args:
            tasks: List of task dictionaries
            difficulty_level: Overall plan difficulty level
            
        Returns:
            Estimated total duration in days
        """
        if not tasks:
            return 0
        
        # Estimate duration for each task
        task_durations = []
        for task in tasks:
            duration = self.estimate_task_duration(task, difficulty_level)
            task_durations.append(duration)
        
        # Calculate total duration
        # For sequential tasks, sum all durations
        # For parallel tasks, we'd need more info about parallelization
        # For now, assume sequential with some parallelization benefit
        total_duration = sum(task_durations)
        
        # Apply parallelization factor (assume 20% of tasks can be done in parallel)
        parallelization_factor = 0.8
        total_duration = int(total_duration * parallelization_factor)
        
        # Add buffer for integration and testing (10% of total)
        buffer = int(total_duration * 0.1)
        total_duration += buffer
        
        # Ensure minimum of 1 day
        return max(1, total_duration)
    
    def recalculate_plan_duration(
        self,
        plan: Dict[str, Any],
    ) -> int:
        """
        Recalculate plan duration when tasks are updated.
        
        Requirement 8.3: Recalculate on updates
        
        This method is called when:
        - Tasks are added or removed
        - Task durations are updated
        - Task dependencies change
        
        Args:
            plan: Plan dictionary with tasks and difficulty_level
            
        Returns:
            Recalculated total duration in days
        """
        tasks = plan.get("tasks", [])
        difficulty_level = plan.get("difficulty_level", "medium")
        
        # Recalculate total duration
        new_duration = self.estimate_plan_duration(tasks, difficulty_level)
        
        return new_duration
    
    def calculate_accuracy_metrics(
        self,
        estimated_duration: int,
        actual_duration: int,
    ) -> Dict[str, float]:
        """
        Calculate accuracy metrics for duration estimation.
        
        Requirement 8.4: Track actual duration vs. estimate
        
        Metrics calculated:
        - Absolute error (days)
        - Relative error (percentage)
        - Accuracy score (0-1, where 1 is perfect)
        
        Args:
            estimated_duration: Estimated duration in days
            actual_duration: Actual duration in days
            
        Returns:
            Dictionary with accuracy metrics
        """
        if estimated_duration == 0:
            return {
                "absolute_error": actual_duration,
                "relative_error": float('inf') if actual_duration > 0 else 0.0,
                "accuracy_score": 0.0,
            }
        
        absolute_error = abs(estimated_duration - actual_duration)
        relative_error = (absolute_error / estimated_duration) * 100
        
        # Accuracy score: 1.0 if perfect, decreases with error
        # Using exponential decay: accuracy = e^(-error/estimate)
        import math
        accuracy_score = math.exp(-absolute_error / estimated_duration)
        
        return {
            "absolute_error": absolute_error,
            "relative_error": relative_error,
            "accuracy_score": accuracy_score,
        }
    
    def adjust_estimate_based_on_feedback(
        self,
        estimated_duration: int,
        actual_duration: int,
        learning_rate: float = 0.1,
    ) -> int:
        """
        Adjust future estimates based on actual duration feedback.
        
        Requirement 8.5: Learn and adjust future estimates
        
        Uses exponential smoothing to adjust estimates:
        new_estimate = old_estimate + learning_rate * (actual - estimate)
        
        Args:
            estimated_duration: Original estimated duration
            actual_duration: Actual duration that occurred
            learning_rate: How much to adjust (0.0-1.0)
            
        Returns:
            Adjusted estimate for future use
        """
        # Ensure learning rate is between 0 and 1
        learning_rate = max(0.0, min(1.0, learning_rate))
        
        # Calculate adjustment
        error = actual_duration - estimated_duration
        adjustment = error * learning_rate
        
        # Apply adjustment
        adjusted_estimate = int(estimated_duration + adjustment)
        
        # Ensure minimum of 1 day
        return max(1, adjusted_estimate)
    
    def estimate_task_with_history(
        self,
        task: Dict[str, Any],
        difficulty_level: str = "medium",
        historical_estimates: Optional[List[int]] = None,
    ) -> int:
        """
        Estimate task duration using historical data if available.
        
        Requirement 8.5: Learn and adjust future estimates
        
        If historical estimates are provided, uses average of historical
        data weighted with current estimate.
        
        Args:
            task: Task dictionary
            difficulty_level: Plan difficulty level
            historical_estimates: List of previous estimates for similar tasks
            
        Returns:
            Estimated duration in days
        """
        # Get base estimate
        base_estimate = self.estimate_task_duration(task, difficulty_level)
        
        # If no historical data, return base estimate
        if not historical_estimates or len(historical_estimates) == 0:
            return base_estimate
        
        # Calculate average of historical estimates
        historical_average = sum(historical_estimates) / len(historical_estimates)
        
        # Weight: 70% historical, 30% current estimate
        weighted_estimate = (0.7 * historical_average) + (0.3 * base_estimate)
        
        return int(weighted_estimate)
    
    def get_duration_breakdown(
        self,
        plan: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Get detailed breakdown of plan duration by task.
        
        Useful for understanding where time is being spent in a plan.
        
        Args:
            plan: Plan dictionary with tasks
            
        Returns:
            Dictionary with duration breakdown
        """
        tasks = plan.get("tasks", [])
        difficulty_level = plan.get("difficulty_level", "medium")
        
        task_durations = []
        for task in tasks:
            duration = self.estimate_task_duration(task, difficulty_level)
            task_durations.append({
                "task_title": task.get("title", "Untitled"),
                "estimated_duration_days": duration,
                "task_type": task.get("type", "other"),
            })
        
        total_duration = self.estimate_plan_duration(tasks, difficulty_level)
        
        return {
            "total_duration_days": total_duration,
            "task_count": len(tasks),
            "tasks": task_durations,
            "average_task_duration": int(total_duration / len(tasks)) if tasks else 0,
        }
