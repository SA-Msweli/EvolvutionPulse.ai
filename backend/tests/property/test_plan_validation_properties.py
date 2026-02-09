"""Property-based tests for plan validation

This module contains property-based tests that validate universal correctness
properties of the plan validation system across many generated inputs.

These tests validate the PlanValidator class to ensure it correctly identifies
valid and invalid plans according to the specification.

Validates:
- Property 5: Plan Validation Correctness (Requirements 5.1, 5.2, 5.3)
"""

import pytest
from hypothesis import given, strategies as st, settings, HealthCheck
from uuid import uuid4

from app.services.plan_validator import PlanValidator, ValidationResult


# Strategies for generating valid plan components

# Strategy for generating valid task titles
valid_task_title_strategy = st.text(
    alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -",
    min_size=1,
    max_size=100,
).filter(lambda x: len(x.strip()) >= 1)

# Strategy for generating valid task durations (in days)
valid_task_duration_strategy = st.floats(
    min_value=0.5,
    max_value=90,
    allow_nan=False,
    allow_infinity=False,
)

# Strategy for generating valid plan durations (in days)
valid_plan_duration_strategy = st.integers(min_value=1, max_value=365)

# Strategy for generating valid task counts
valid_task_count_strategy = st.integers(min_value=1, max_value=50)

# Strategy for generating valid tasks
def task_strategy(title=None, duration=None):
    """Generate a valid task"""
    return st.fixed_dictionaries({
        "title": title or valid_task_title_strategy,
        "description": st.text(max_size=200),
        "duration_days": duration or valid_task_duration_strategy,
        "priority": st.sampled_from(["low", "medium", "high"]),
        "dependencies": st.lists(st.text(max_size=20), max_size=3),
    })

# Strategy for generating valid milestones
def milestone_strategy():
    """Generate a valid milestone"""
    return st.fixed_dictionaries({
        "title": valid_task_title_strategy,
        "description": st.text(max_size=200),
        "target_date": st.text(max_size=20),
    })

# Strategy for generating valid plans
@st.composite
def plan_strategy(draw, task_count=None, task_duration=None, plan_duration=None, milestone_count=None):
    """Generate a valid plan with achievable timeline"""
    # Generate task count
    actual_task_count = draw(st.integers(min_value=1, max_value=10)) if task_count is None else task_count
    
    # Generate task duration
    actual_task_duration = draw(st.floats(
        min_value=0.5, max_value=10, allow_nan=False, allow_infinity=False
    )) if task_duration is None else task_duration
    
    # Calculate total task duration
    total_task_duration = actual_task_count * actual_task_duration
    
    # Generate plan duration that accommodates tasks (with 20% buffer)
    min_plan_duration = int(total_task_duration * 1.2) + 1
    actual_plan_duration = draw(st.integers(
        min_value=min_plan_duration, max_value=365
    )) if plan_duration is None else max(plan_duration, min_plan_duration)
    
    # Generate tasks
    tasks = []
    for i in range(actual_task_count):
        tasks.append({
            "title": f"Task {i}",
            "description": "Test task",
            "duration_days": actual_task_duration,
            "priority": "medium",
            "dependencies": [],
        })
    
    # Generate milestones - max 1 per week
    max_milestones = max(1, actual_plan_duration // 7)
    milestone_count_val = draw(st.integers(min_value=0, max_value=max_milestones)) if milestone_count is None else milestone_count
    milestones = []
    for i in range(milestone_count_val):
        milestones.append({
            "title": f"Milestone {i}",
            "description": "Test milestone",
            "target_date": "2024-12-31",
        })
    
    return {
        "tasks": tasks,
        "milestones": milestones,
        "estimated_duration_days": actual_plan_duration,
        "summary": "Test plan",
    }


class TestPlanValidationCorrectness:
    """Property 5: Plan Validation Correctness - Validates: Requirements 5.1, 5.2, 5.3"""

    @given(plan=plan_strategy())
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_valid_plan_passes_validation(self, plan):
        """Property: Valid plans pass validation
        
        **Validates: Requirements 5.1, 5.2, 5.3**
        
        For any plan with:
        - Reasonable task count (1-50)
        - Realistic task durations (0.5-90 days)
        - Achievable timeline (total duration fits in estimated duration)
        - Logical task ordering
        
        The validator should return is_valid=True.
        """
        validator = PlanValidator()
        result = validator.validate_plan(plan)
        
        # Valid plan should pass validation
        assert isinstance(result, ValidationResult)
        assert result.is_valid is True
        assert len(result.errors) == 0

    @given(
        task_count=st.integers(min_value=1, max_value=10),
        task_duration=st.floats(min_value=0.5, max_value=10, allow_nan=False, allow_infinity=False),
        plan_duration=st.integers(min_value=10, max_value=100),
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_plan_with_realistic_tasks_passes(
        self, task_count, task_duration, plan_duration
    ):
        """Property: Plans with realistic tasks pass validation
        
        **Validates: Requirement 5.1**
        
        For any plan with:
        - Reasonable task count
        - Realistic task durations
        
        The validator should accept the plan as having realistic tasks.
        """
        validator = PlanValidator()
        
        # Ensure plan duration is sufficient for tasks
        total_task_duration = task_count * task_duration
        min_plan_duration = int(total_task_duration * 1.2) + 1
        actual_plan_duration = max(plan_duration, min_plan_duration)
        
        plan = {
            "tasks": [
                {
                    "title": f"Task {i}",
                    "description": "Test task",
                    "duration_days": task_duration,
                    "priority": "medium",
                    "dependencies": [],
                }
                for i in range(task_count)
            ],
            "milestones": [],
            "estimated_duration_days": actual_plan_duration,
            "summary": "Test plan",
        }
        
        result = validator.validate_plan(plan)
        
        # Should pass validation
        assert result.is_valid is True
        
        # Should have correct metrics
        assert result.metrics["task_count"] == task_count
        assert result.metrics["total_task_duration"] == pytest.approx(
            task_count * task_duration, rel=0.01
        )

    @given(
        task_count=st.integers(min_value=1, max_value=10),
        task_duration=st.floats(min_value=0.5, max_value=10, allow_nan=False, allow_infinity=False),
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_plan_with_achievable_timeline_passes(
        self, task_count, task_duration
    ):
        """Property: Plans with achievable timelines pass validation
        
        **Validates: Requirement 5.2**
        
        For any plan where total task duration fits within estimated duration,
        the validator should accept the timeline as achievable.
        """
        validator = PlanValidator()
        total_duration = task_count * task_duration
        # Add 20% buffer to ensure achievability
        plan_duration = int(total_duration * 1.2) + 1
        
        plan = {
            "tasks": [
                {
                    "title": f"Task {i}",
                    "description": "Test task",
                    "duration_days": task_duration,
                    "priority": "medium",
                    "dependencies": [],
                }
                for i in range(task_count)
            ],
            "milestones": [],
            "estimated_duration_days": plan_duration,
            "summary": "Test plan",
        }
        
        result = validator.validate_plan(plan)
        
        # Should pass validation
        assert result.is_valid is True
        
        # Should have correct metrics
        assert result.metrics["estimated_duration_days"] == plan_duration
        assert result.metrics["total_task_duration"] == pytest.approx(
            total_duration, rel=0.01
        )

    @given(
        task_count=st.integers(min_value=1, max_value=10),
        task_duration=st.floats(min_value=0.5, max_value=10, allow_nan=False, allow_infinity=False),
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_plan_with_logical_ordering_passes(
        self, task_count, task_duration
    ):
        """Property: Plans with logical task ordering pass validation
        
        **Validates: Requirement 5.3**
        
        For any plan where tasks are ordered logically (dependencies come before dependents),
        the validator should accept the ordering.
        """
        validator = PlanValidator()
        total_duration = task_count * task_duration
        plan_duration = int(total_duration * 1.2) + 1
        
        # Create tasks with logical dependencies
        tasks = []
        for i in range(task_count):
            task = {
                "title": f"Task {i}",
                "description": "Test task",
                "duration_days": task_duration,
                "priority": "medium",
                "dependencies": [],
            }
            
            # Add dependency to previous task if not first task
            if i > 0:
                task["dependencies"] = [f"task_{i-1}"]
            
            tasks.append(task)
        
        plan = {
            "tasks": tasks,
            "milestones": [],
            "estimated_duration_days": plan_duration,
            "summary": "Test plan",
        }
        
        result = validator.validate_plan(plan)
        
        # Should pass validation
        assert result.is_valid is True
        
        # Should have correct metrics
        assert result.metrics["task_count"] == task_count
        assert result.metrics["has_dependencies"] == (task_count > 1)

    def test_invalid_plan_structure_fails(self):
        """Property: Plans with invalid structure fail validation
        
        **Validates: Requirements 5.1, 5.2, 5.3**
        
        For any plan with invalid structure (missing required fields),
        the validator should return is_valid=False.
        """
        validator = PlanValidator()
        # Plan missing tasks field
        invalid_plan = {
            "milestones": [],
            "estimated_duration_days": 90,
        }
        
        result = validator.validate_plan(invalid_plan)
        
        # Should fail validation
        assert result.is_valid is False
        assert len(result.errors) > 0

    def test_plan_with_too_many_tasks_fails(self):
        """Property: Plans with too many tasks fail validation
        
        **Validates: Requirement 5.1**
        
        For any plan with more than MAX_TASKS tasks,
        the validator should reject it as unrealistic.
        """
        validator = PlanValidator()
        # Create plan with too many tasks
        plan = {
            "tasks": [
                {
                    "title": f"Task {i}",
                    "description": "Test task",
                    "duration_days": 1,
                    "priority": "medium",
                    "dependencies": [],
                }
                for i in range(validator.MAX_TASKS + 1)
            ],
            "milestones": [],
            "estimated_duration_days": 365,
            "summary": "Test plan",
        }
        
        result = validator.validate_plan(plan)
        
        # Should fail validation
        assert result.is_valid is False
        assert any("too many tasks" in error.lower() for error in result.errors)

    def test_plan_with_unrealistic_task_duration_fails(self):
        """Property: Plans with unrealistic task durations fail validation
        
        **Validates: Requirement 5.1**
        
        For any plan with task duration outside realistic range,
        the validator should reject it.
        """
        validator = PlanValidator()
        # Create plan with task duration too long
        plan = {
            "tasks": [
                {
                    "title": "Task 1",
                    "description": "Test task",
                    "duration_days": validator.MAX_TASK_DURATION + 1,
                    "priority": "medium",
                    "dependencies": [],
                }
            ],
            "milestones": [],
            "estimated_duration_days": 365,
            "summary": "Test plan",
        }
        
        result = validator.validate_plan(plan)
        
        # Should fail validation
        assert result.is_valid is False
        assert any("too long" in error.lower() for error in result.errors)

    def test_plan_with_unachievable_timeline_fails(self):
        """Property: Plans with unachievable timelines fail validation
        
        **Validates: Requirement 5.2**
        
        For any plan where total task duration exceeds estimated duration by more than 20%,
        the validator should reject it as unachievable.
        """
        validator = PlanValidator()
        # Create plan with unachievable timeline
        plan = {
            "tasks": [
                {
                    "title": f"Task {i}",
                    "description": "Test task",
                    "duration_days": 30,
                    "priority": "medium",
                    "dependencies": [],
                }
                for i in range(5)  # 150 days total
            ],
            "milestones": [],
            "estimated_duration_days": 30,  # Only 30 days estimated
            "summary": "Test plan",
        }
        
        result = validator.validate_plan(plan)
        
        # Should fail validation
        assert result.is_valid is False
        assert any("exceeds" in error.lower() for error in result.errors)

    def test_plan_with_invalid_dependencies_fails(self):
        """Property: Plans with invalid dependencies fail validation
        
        **Validates: Requirement 5.3**
        
        For any plan with dependencies that reference non-existent tasks,
        the validator should reject it.
        """
        validator = PlanValidator()
        # Create plan with invalid dependency
        plan = {
            "tasks": [
                {
                    "title": "Task 1",
                    "description": "Test task",
                    "duration_days": 5,
                    "priority": "medium",
                    "dependencies": ["nonexistent_task"],
                }
            ],
            "milestones": [],
            "estimated_duration_days": 30,
            "summary": "Test plan",
        }
        
        result = validator.validate_plan(plan)
        
        # Should fail validation
        assert result.is_valid is False
        assert any("invalid dependency" in error.lower() for error in result.errors)

    def test_plan_with_circular_dependencies_fails(self):
        """Property: Plans with circular dependencies fail validation
        
        **Validates: Requirement 5.3**
        
        For any plan with circular dependencies,
        the validator should reject it.
        """
        validator = PlanValidator()
        # Create plan with circular dependency
        plan = {
            "tasks": [
                {
                    "title": "Task 1",
                    "description": "Test task",
                    "duration_days": 5,
                    "priority": "medium",
                    "dependencies": ["task_2"],
                },
                {
                    "title": "Task 2",
                    "description": "Test task",
                    "duration_days": 5,
                    "priority": "medium",
                    "dependencies": ["task_1"],
                },
            ],
            "milestones": [],
            "estimated_duration_days": 30,
            "summary": "Test plan",
        }
        
        result = validator.validate_plan(plan)
        
        # Should fail validation
        assert result.is_valid is False
        assert any("circular" in error.lower() for error in result.errors)

    def test_validation_result_has_metrics(self):
        """Property: Validation results include metrics
        
        **Validates: Requirements 5.1, 5.2, 5.3**
        
        For any plan, the validation result should include metrics
        about the plan's characteristics.
        """
        validator = PlanValidator()
        plan = {
            "tasks": [
                {
                    "title": "Task 1",
                    "description": "Test task",
                    "duration_days": 5,
                    "priority": "medium",
                    "dependencies": [],
                }
            ],
            "milestones": [],
            "estimated_duration_days": 30,
            "summary": "Test plan",
        }
        
        result = validator.validate_plan(plan)
        
        # Should have metrics
        assert result.metrics is not None
        assert isinstance(result.metrics, dict)
        assert "task_count" in result.metrics
        assert "total_task_duration" in result.metrics
        assert "estimated_duration_days" in result.metrics

    def test_validation_result_to_dict(self):
        """Property: Validation results can be converted to dict
        
        **Validates: Requirements 5.1, 5.2, 5.3**
        
        For any plan, the validation result should be convertible to a dictionary.
        """
        validator = PlanValidator()
        plan = {
            "tasks": [
                {
                    "title": "Task 1",
                    "description": "Test task",
                    "duration_days": 5,
                    "priority": "medium",
                    "dependencies": [],
                }
            ],
            "milestones": [],
            "estimated_duration_days": 30,
            "summary": "Test plan",
        }
        
        result = validator.validate_plan(plan)
        result_dict = result.to_dict()
        
        # Should have required fields
        assert "is_valid" in result_dict
        assert "errors" in result_dict
        assert "warnings" in result_dict
        assert "metrics" in result_dict

    @given(
        task_count=st.integers(min_value=1, max_value=10),
        task_duration=st.floats(min_value=0.5, max_value=10, allow_nan=False, allow_infinity=False),
        plan_duration=st.integers(min_value=10, max_value=100),
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_validation_is_deterministic(
        self, task_count, task_duration, plan_duration
    ):
        """Property: Validation is deterministic
        
        **Validates: Requirements 5.1, 5.2, 5.3**
        
        For any plan, validating it multiple times should produce the same result.
        """
        validator = PlanValidator()
        plan = {
            "tasks": [
                {
                    "title": f"Task {i}",
                    "description": "Test task",
                    "duration_days": task_duration,
                    "priority": "medium",
                    "dependencies": [],
                }
                for i in range(task_count)
            ],
            "milestones": [],
            "estimated_duration_days": plan_duration,
            "summary": "Test plan",
        }
        
        # Validate multiple times
        result1 = validator.validate_plan(plan)
        result2 = validator.validate_plan(plan)
        result3 = validator.validate_plan(plan)
        
        # All results should be identical
        assert result1.is_valid == result2.is_valid == result3.is_valid
        assert result1.errors == result2.errors == result3.errors
        assert result1.metrics == result2.metrics == result3.metrics
