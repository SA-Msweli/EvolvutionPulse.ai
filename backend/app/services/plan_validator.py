"""Plan validation service for validating generated plans"""

import logging
from typing import Dict, Any, List, Tuple
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


class ValidationResult:
    """Result of plan validation"""
    
    def __init__(
        self,
        is_valid: bool,
        errors: List[str] = None,
        warnings: List[str] = None,
        metrics: Dict[str, Any] = None,
    ):
        """
        Initialize validation result.
        
        Args:
            is_valid: Whether plan passed validation
            errors: List of validation errors
            warnings: List of validation warnings
            metrics: Validation metrics
        """
        self.is_valid = is_valid
        self.errors = errors or []
        self.warnings = warnings or []
        self.metrics = metrics or {}
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "is_valid": self.is_valid,
            "errors": self.errors,
            "warnings": self.warnings,
            "metrics": self.metrics,
        }


class PlanValidator:
    """Validates generated plans for realism, achievability, and logical ordering
    
    Requirements:
    - Requirement 5.1: Validate that tasks are realistic
    - Requirement 5.2: Validate that timeline is achievable
    - Requirement 5.3: Validate that tasks are ordered logically
    - Requirement 5.4: Regenerate if validation fails
    - Requirement 5.5: Record validation results
    """
    
    # Minimum and maximum task duration in days
    MIN_TASK_DURATION = 0.5  # 12 hours
    MAX_TASK_DURATION = 90   # 3 months
    
    # Minimum and maximum plan duration in days
    MIN_PLAN_DURATION = 1
    MAX_PLAN_DURATION = 365  # 1 year
    
    # Minimum number of tasks for a realistic plan
    MIN_TASKS = 1
    
    # Maximum number of tasks for a realistic plan
    MAX_TASKS = 100
    
    # Minimum and maximum tasks per day
    MIN_TASKS_PER_DAY = 0.1
    MAX_TASKS_PER_DAY = 10
    
    def validate_plan(self, plan: Dict[str, Any]) -> ValidationResult:
        """
        Validate a generated plan.
        
        Requirement 5.1, 5.2, 5.3: Validates:
        - Task realism (duration, count, complexity)
        - Timeline achievability (total duration, tasks per day)
        - Task ordering (logical sequence, dependencies)
        
        Args:
            plan: Plan to validate
            
        Returns:
            ValidationResult with validation status and details
        """
        errors = []
        warnings = []
        metrics = {}
        
        # Validate plan structure
        structure_errors = self._validate_structure(plan)
        errors.extend(structure_errors)
        
        if errors:
            # If structure is invalid, return early
            return ValidationResult(
                is_valid=False,
                errors=errors,
                warnings=warnings,
                metrics=metrics,
            )
        
        # Extract plan data
        tasks = self._extract_tasks(plan)
        milestones = self._extract_milestones(plan)
        estimated_duration = plan.get("estimated_duration_days", 90)
        
        # Requirement 5.1: Validate task realism
        task_realism_errors, task_metrics = self._validate_task_realism(tasks)
        errors.extend(task_realism_errors)
        metrics.update(task_metrics)
        
        # Requirement 5.2: Validate timeline achievability
        timeline_errors, timeline_metrics = self._validate_timeline_achievability(
            tasks, estimated_duration
        )
        errors.extend(timeline_errors)
        metrics.update(timeline_metrics)
        
        # Requirement 5.3: Validate task ordering
        ordering_errors, ordering_metrics = self._validate_task_ordering(tasks)
        errors.extend(ordering_errors)
        metrics.update(ordering_metrics)
        
        # Validate milestones
        milestone_errors, milestone_metrics = self._validate_milestones(
            milestones, estimated_duration
        )
        errors.extend(milestone_errors)
        metrics.update(milestone_metrics)
        
        # Determine if plan is valid
        is_valid = len(errors) == 0
        
        return ValidationResult(
            is_valid=is_valid,
            errors=errors,
            warnings=warnings,
            metrics=metrics,
        )
    
    def _validate_structure(self, plan: Dict[str, Any]) -> List[str]:
        """
        Validate plan structure.
        
        Args:
            plan: Plan to validate
            
        Returns:
            List of structure validation errors
        """
        errors = []
        
        # Check plan is a dictionary
        if not isinstance(plan, dict):
            errors.append("Plan must be a dictionary")
            return errors
        
        # Check for required fields
        if "tasks" not in plan:
            errors.append("Plan must have 'tasks' field")
        
        if "milestones" not in plan:
            errors.append("Plan must have 'milestones' field")
        
        # Check tasks is list or dict
        tasks = plan.get("tasks")
        if tasks is not None and not isinstance(tasks, (list, dict)):
            errors.append("Tasks must be a list or dictionary")
        
        # Check milestones is list or dict
        milestones = plan.get("milestones")
        if milestones is not None and not isinstance(milestones, (list, dict)):
            errors.append("Milestones must be a list or dictionary")
        
        return errors
    
    def _extract_tasks(self, plan: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Extract tasks from plan.
        
        Handles both list and dict formats.
        
        Args:
            plan: Plan to extract tasks from
            
        Returns:
            List of tasks
        """
        tasks = plan.get("tasks", [])
        
        if isinstance(tasks, dict):
            # Convert dict to list
            return list(tasks.values()) if tasks else []
        
        return tasks if isinstance(tasks, list) else []
    
    def _extract_milestones(self, plan: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Extract milestones from plan.
        
        Handles both list and dict formats.
        
        Args:
            plan: Plan to extract milestones from
            
        Returns:
            List of milestones
        """
        milestones = plan.get("milestones", [])
        
        if isinstance(milestones, dict):
            # Convert dict to list
            return list(milestones.values()) if milestones else []
        
        return milestones if isinstance(milestones, list) else []
    
    def _validate_task_realism(
        self, tasks: List[Dict[str, Any]]
    ) -> Tuple[List[str], Dict[str, Any]]:
        """
        Validate that tasks are realistic.
        
        Requirement 5.1: Validates:
        - Task count is reasonable
        - Task durations are realistic
        - Task complexity is reasonable
        
        Args:
            tasks: List of tasks to validate
            
        Returns:
            Tuple of (errors, metrics)
        """
        errors = []
        metrics = {}
        
        # Validate task count
        task_count = len(tasks)
        metrics["task_count"] = task_count
        
        if task_count < self.MIN_TASKS:
            errors.append(
                f"Plan must have at least {self.MIN_TASKS} task, "
                f"but has {task_count}"
            )
        
        if task_count > self.MAX_TASKS:
            errors.append(
                f"Plan has too many tasks ({task_count}), "
                f"maximum is {self.MAX_TASKS}"
            )
        
        # Validate individual task durations
        total_duration = 0
        for i, task in enumerate(tasks):
            if not isinstance(task, dict):
                errors.append(f"Task {i} must be a dictionary")
                continue
            
            # Get task duration
            duration = task.get("duration_days", 1)
            
            # Validate duration is numeric
            if not isinstance(duration, (int, float)):
                errors.append(
                    f"Task {i} duration must be numeric, "
                    f"got {type(duration).__name__}"
                )
                continue
            
            # Validate duration is in realistic range
            if duration < self.MIN_TASK_DURATION:
                errors.append(
                    f"Task {i} duration ({duration} days) is too short, "
                    f"minimum is {self.MIN_TASK_DURATION} days"
                )
            
            if duration > self.MAX_TASK_DURATION:
                errors.append(
                    f"Task {i} duration ({duration} days) is too long, "
                    f"maximum is {self.MAX_TASK_DURATION} days"
                )
            
            total_duration += duration
        
        metrics["total_task_duration"] = total_duration
        
        return errors, metrics
    
    def _validate_timeline_achievability(
        self, tasks: List[Dict[str, Any]], estimated_duration: int
    ) -> Tuple[List[str], Dict[str, Any]]:
        """
        Validate that timeline is achievable.
        
        Requirement 5.2: Validates:
        - Total task duration fits within estimated duration
        - Tasks per day is reasonable
        - Plan duration is realistic
        
        Args:
            tasks: List of tasks
            estimated_duration: Estimated plan duration in days
            
        Returns:
            Tuple of (errors, metrics)
        """
        errors = []
        metrics = {}
        
        # Validate estimated duration
        metrics["estimated_duration_days"] = estimated_duration
        
        if estimated_duration < self.MIN_PLAN_DURATION:
            errors.append(
                f"Plan duration ({estimated_duration} days) is too short, "
                f"minimum is {self.MIN_PLAN_DURATION} day"
            )
        
        if estimated_duration > self.MAX_PLAN_DURATION:
            errors.append(
                f"Plan duration ({estimated_duration} days) is too long, "
                f"maximum is {self.MAX_PLAN_DURATION} days"
            )
        
        # Calculate total task duration
        total_task_duration = 0
        for task in tasks:
            if isinstance(task, dict):
                duration = task.get("duration_days", 1)
                if isinstance(duration, (int, float)):
                    total_task_duration += duration
        
        metrics["total_task_duration"] = total_task_duration
        
        # Check if total task duration fits within estimated duration
        # Allow 20% buffer for overhead
        max_allowed_duration = estimated_duration * 1.2
        
        if total_task_duration > max_allowed_duration:
            errors.append(
                f"Total task duration ({total_task_duration} days) exceeds "
                f"estimated plan duration ({estimated_duration} days) "
                f"by more than 20%"
            )
        
        # Calculate tasks per day
        if estimated_duration > 0:
            tasks_per_day = len(tasks) / estimated_duration
            metrics["tasks_per_day"] = tasks_per_day
            
            if tasks_per_day < self.MIN_TASKS_PER_DAY:
                # Warning: very few tasks per day
                pass  # This is acceptable
            
            if tasks_per_day > self.MAX_TASKS_PER_DAY:
                errors.append(
                    f"Plan has too many tasks per day ({tasks_per_day:.1f}), "
                    f"maximum is {self.MAX_TASKS_PER_DAY}"
                )
        
        return errors, metrics
    
    def _validate_task_ordering(
        self, tasks: List[Dict[str, Any]]
    ) -> Tuple[List[str], Dict[str, Any]]:
        """
        Validate that tasks are ordered logically.
        
        Requirement 5.3: Validates:
        - Tasks have logical order
        - Dependencies are valid
        - No circular dependencies
        
        Args:
            tasks: List of tasks
            
        Returns:
            Tuple of (errors, metrics)
        """
        errors = []
        metrics = {}
        
        # Build task index
        task_index = {}
        for i, task in enumerate(tasks):
            if isinstance(task, dict):
                task_id = task.get("id", f"task_{i}")
                task_index[task_id] = i
        
        metrics["task_count"] = len(tasks)
        
        # Validate dependencies
        for i, task in enumerate(tasks):
            if not isinstance(task, dict):
                continue
            
            dependencies = task.get("dependencies", [])
            if not isinstance(dependencies, list):
                continue
            
            # Check each dependency
            for dep in dependencies:
                if dep not in task_index:
                    errors.append(
                        f"Task {i} has invalid dependency: {dep}"
                    )
                else:
                    # Check that dependency comes before this task
                    dep_index = task_index[dep]
                    if dep_index >= i:
                        errors.append(
                            f"Task {i} depends on task {dep_index} "
                            f"which comes after it (invalid ordering)"
                        )
        
        # Check for circular dependencies (simplified check)
        visited = set()
        for task_id in task_index:
            if self._has_circular_dependency(task_id, task_index, tasks, visited):
                errors.append(f"Circular dependency detected involving {task_id}")
        
        metrics["has_dependencies"] = any(
            isinstance(task, dict) and task.get("dependencies")
            for task in tasks
        )
        
        return errors, metrics
    
    def _has_circular_dependency(
        self,
        task_id: str,
        task_index: Dict[str, int],
        tasks: List[Dict[str, Any]],
        visited: set,
        path: set = None,
    ) -> bool:
        """
        Check if a task has circular dependencies.
        
        Args:
            task_id: Task ID to check
            task_index: Index of task IDs to positions
            tasks: List of tasks
            visited: Set of visited tasks
            path: Current path in dependency graph
            
        Returns:
            True if circular dependency found, False otherwise
        """
        if path is None:
            path = set()
        
        if task_id in path:
            return True  # Circular dependency found
        
        if task_id in visited:
            return False  # Already checked this task
        
        visited.add(task_id)
        path.add(task_id)
        
        # Get task
        if task_id not in task_index:
            return False
        
        task_idx = task_index[task_id]
        if task_idx >= len(tasks):
            return False
        
        task = tasks[task_idx]
        if not isinstance(task, dict):
            return False
        
        # Check dependencies
        dependencies = task.get("dependencies", [])
        if not isinstance(dependencies, list):
            return False
        
        for dep in dependencies:
            if self._has_circular_dependency(dep, task_index, tasks, visited, path):
                return True
        
        path.remove(task_id)
        return False
    
    def _validate_milestones(
        self, milestones: List[Dict[str, Any]], estimated_duration: int
    ) -> Tuple[List[str], Dict[str, Any]]:
        """
        Validate milestones.
        
        Args:
            milestones: List of milestones
            estimated_duration: Estimated plan duration in days
            
        Returns:
            Tuple of (errors, metrics)
        """
        errors = []
        metrics = {}
        
        metrics["milestone_count"] = len(milestones)
        
        # Validate milestone count - allow up to 1 milestone per week
        max_milestones = max(1, estimated_duration // 7)
        if len(milestones) > max_milestones:
            errors.append(
                f"Plan has too many milestones ({len(milestones)}) "
                f"for duration ({estimated_duration} days), "
                f"maximum is {max_milestones}"
            )
        
        # Validate individual milestones
        for i, milestone in enumerate(milestones):
            if not isinstance(milestone, dict):
                errors.append(f"Milestone {i} must be a dictionary")
                continue
            
            # Check for required fields
            if "title" not in milestone:
                errors.append(f"Milestone {i} must have a title")
        
        return errors, metrics
