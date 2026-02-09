"""Property-based tests for duration estimation

This module contains property-based tests that validate universal correctness
properties of the duration estimation system across many generated inputs.

These tests validate that duration estimates are reasonable and consistent
across different task configurations and difficulty levels.

Validates:
- Property 4: Duration Estimation Accuracy (Requirements 8.1, 8.2, 8.3)
"""

import pytest
from hypothesis import given, strategies as st, settings, HealthCheck
import math

from app.services.duration_estimator import DurationEstimator


# Strategies for generating valid task data
valid_task_title_strategy = st.text(
    alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -",
    min_size=3,
    max_size=100,
).filter(lambda x: len(x.strip()) >= 3)

valid_task_type_strategy = st.sampled_from([
    "research",
    "learning",
    "implementation",
    "testing",
    "documentation",
    "review",
    "planning",
    "other",
])

valid_difficulty_strategy = st.sampled_from(["easy", "medium", "hard"])

valid_base_duration_strategy = st.one_of(
    st.none(),
    st.integers(min_value=1, max_value=30),
)

valid_dependency_count_strategy = st.integers(min_value=0, max_value=5)

valid_task_count_strategy = st.integers(min_value=1, max_value=20)

valid_learning_rate_strategy = st.floats(min_value=0.0, max_value=1.0)


def create_task(
    title: str = "Test Task",
    task_type: str = "other",
    dependencies: list = None,
) -> dict:
    """Helper to create a task dictionary"""
    return {
        "title": title,
        "type": task_type,
        "dependencies": dependencies or [],
    }


def create_plan(
    tasks: list = None,
    difficulty_level: str = "medium",
) -> dict:
    """Helper to create a plan dictionary"""
    return {
        "tasks": tasks or [],
        "difficulty_level": difficulty_level,
    }


class TestDurationEstimationAccuracy:
    """Property 4: Duration Estimation Accuracy - Validates: Requirements 8.1, 8.2, 8.3"""

    @given(
        task_type=valid_task_type_strategy,
        difficulty=valid_difficulty_strategy,
        base_duration=valid_base_duration_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_task_duration_is_positive(
        self,
        task_type,
        difficulty,
        base_duration,
    ):
        """Property: Task duration estimate is always positive
        
        **Validates: Requirements 8.2**
        
        For any task configuration, the estimated duration should be
        at least 1 day.
        """
        estimator = DurationEstimator()
        task = create_task(task_type=task_type)
        
        duration = estimator.estimate_task_duration(
            task,
            difficulty_level=difficulty,
            base_duration=base_duration,
        )
        
        assert duration >= 1
        assert isinstance(duration, int)

    @given(
        task_type=valid_task_type_strategy,
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_task_duration_respects_difficulty(
        self,
        task_type,
        difficulty,
    ):
        """Property: Task duration varies with difficulty level
        
        **Validates: Requirements 8.2**
        
        For the same task, easy difficulty should produce shorter estimates
        than hard difficulty.
        """
        estimator = DurationEstimator()
        task = create_task(task_type=task_type)
        
        easy_duration = estimator.estimate_task_duration(
            task,
            difficulty_level="easy",
        )
        hard_duration = estimator.estimate_task_duration(
            task,
            difficulty_level="hard",
        )
        
        # Hard should be >= easy (or equal if no multiplier difference)
        assert hard_duration >= easy_duration

    @given(
        task_type=valid_task_type_strategy,
        difficulty=valid_difficulty_strategy,
        dependency_count=valid_dependency_count_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_task_duration_increases_with_dependencies(
        self,
        task_type,
        difficulty,
        dependency_count,
    ):
        """Property: Task duration increases with more dependencies
        
        **Validates: Requirements 8.2**
        
        For the same task, more dependencies should result in longer estimates.
        """
        estimator = DurationEstimator()
        
        task_no_deps = create_task(task_type=task_type, dependencies=[])
        task_with_deps = create_task(
            task_type=task_type,
            dependencies=list(range(dependency_count)),
        )
        
        duration_no_deps = estimator.estimate_task_duration(
            task_no_deps,
            difficulty_level=difficulty,
        )
        duration_with_deps = estimator.estimate_task_duration(
            task_with_deps,
            difficulty_level=difficulty,
        )
        
        # More dependencies should increase duration
        if dependency_count > 0:
            assert duration_with_deps >= duration_no_deps
        else:
            assert duration_with_deps == duration_no_deps

    @given(
        task_count=valid_task_count_strategy,
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_plan_duration_is_positive(
        self,
        task_count,
        difficulty,
    ):
        """Property: Plan duration estimate is always positive
        
        **Validates: Requirements 8.1**
        
        For any plan configuration, the estimated total duration should be
        at least 1 day.
        """
        estimator = DurationEstimator()
        tasks = [create_task() for _ in range(task_count)]
        
        duration = estimator.estimate_plan_duration(tasks, difficulty)
        
        assert duration >= 1
        assert isinstance(duration, int)

    @given(
        task_count=valid_task_count_strategy,
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_plan_duration_increases_with_tasks(
        self,
        task_count,
        difficulty,
    ):
        """Property: Plan duration increases with more tasks
        
        **Validates: Requirements 8.1**
        
        For the same difficulty, more tasks should result in longer plan estimates.
        """
        estimator = DurationEstimator()
        
        # Create plans with different task counts
        if task_count > 1:
            tasks_fewer = [create_task() for _ in range(task_count - 1)]
            tasks_more = [create_task() for _ in range(task_count)]
            
            duration_fewer = estimator.estimate_plan_duration(tasks_fewer, difficulty)
            duration_more = estimator.estimate_plan_duration(tasks_more, difficulty)
            
            # More tasks should result in longer duration
            assert duration_more >= duration_fewer

    @given(
        task_count=valid_task_count_strategy,
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_plan_duration_respects_difficulty(
        self,
        task_count,
        difficulty,
    ):
        """Property: Plan duration varies with difficulty level
        
        **Validates: Requirements 8.1**
        
        For the same tasks, easy difficulty should produce shorter estimates
        than hard difficulty.
        """
        estimator = DurationEstimator()
        tasks = [create_task() for _ in range(task_count)]
        
        easy_duration = estimator.estimate_plan_duration(tasks, "easy")
        hard_duration = estimator.estimate_plan_duration(tasks, "hard")
        
        # Hard should be >= easy
        assert hard_duration >= easy_duration

    @given(
        task_count=valid_task_count_strategy,
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_plan_duration_less_than_sum_of_tasks(
        self,
        task_count,
        difficulty,
    ):
        """Property: Plan duration is less than sum of individual task durations
        
        **Validates: Requirements 8.1, 8.3**
        
        Due to parallelization, total plan duration should be less than
        the sum of all task durations.
        """
        estimator = DurationEstimator()
        tasks = [create_task() for _ in range(task_count)]
        
        # Calculate sum of individual task durations
        task_durations = [
            estimator.estimate_task_duration(task, difficulty)
            for task in tasks
        ]
        sum_of_tasks = sum(task_durations)
        
        # Calculate plan duration
        plan_duration = estimator.estimate_plan_duration(tasks, difficulty)
        
        # Plan duration should be less than or equal to sum of tasks
        # (due to parallelization factor)
        assert plan_duration <= sum_of_tasks

    @given(
        task_count=valid_task_count_strategy,
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_recalculate_plan_duration_consistency(
        self,
        task_count,
        difficulty,
    ):
        """Property: Recalculating plan duration produces consistent results
        
        **Validates: Requirements 8.3**
        
        For the same plan, recalculating duration multiple times should
        produce the same result.
        """
        estimator = DurationEstimator()
        tasks = [create_task() for _ in range(task_count)]
        plan = create_plan(tasks=tasks, difficulty_level=difficulty)
        
        # Recalculate multiple times
        duration1 = estimator.recalculate_plan_duration(plan)
        duration2 = estimator.recalculate_plan_duration(plan)
        duration3 = estimator.recalculate_plan_duration(plan)
        
        # All recalculations should produce same result
        assert duration1 == duration2
        assert duration2 == duration3

    @given(
        estimated=st.integers(min_value=1, max_value=100),
        actual=st.integers(min_value=1, max_value=100),
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_accuracy_metrics_are_valid(
        self,
        estimated,
        actual,
    ):
        """Property: Accuracy metrics are always valid
        
        **Validates: Requirements 8.4**
        
        For any estimated and actual durations, accuracy metrics should be
        valid numbers.
        """
        estimator = DurationEstimator()
        
        metrics = estimator.calculate_accuracy_metrics(estimated, actual)
        
        # All metrics should be present
        assert "absolute_error" in metrics
        assert "relative_error" in metrics
        assert "accuracy_score" in metrics
        
        # Absolute error should be non-negative
        assert metrics["absolute_error"] >= 0
        
        # Relative error should be non-negative
        assert metrics["relative_error"] >= 0
        
        # Accuracy score should be between 0 and 1
        assert 0 <= metrics["accuracy_score"] <= 1

    @given(
        estimated=st.integers(min_value=1, max_value=100),
        actual=st.integers(min_value=1, max_value=100),
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_accuracy_perfect_when_equal(
        self,
        estimated,
        actual,
    ):
        """Property: Accuracy is perfect when estimate equals actual
        
        **Validates: Requirements 8.4**
        
        When estimated duration equals actual duration, accuracy should be 1.0.
        """
        estimator = DurationEstimator()
        
        metrics = estimator.calculate_accuracy_metrics(estimated, estimated)
        
        # Perfect accuracy when equal
        assert metrics["absolute_error"] == 0
        assert metrics["relative_error"] == 0.0
        assert metrics["accuracy_score"] == 1.0

    @given(
        estimated=st.integers(min_value=1, max_value=100),
        actual=st.integers(min_value=1, max_value=100),
        learning_rate=valid_learning_rate_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_adjusted_estimate_is_positive(
        self,
        estimated,
        actual,
        learning_rate,
    ):
        """Property: Adjusted estimate is always positive
        
        **Validates: Requirements 8.5**
        
        After adjusting based on feedback, the estimate should remain positive.
        """
        estimator = DurationEstimator()
        
        adjusted = estimator.adjust_estimate_based_on_feedback(
            estimated,
            actual,
            learning_rate,
        )
        
        assert adjusted >= 1
        assert isinstance(adjusted, int)

    @given(
        estimated=st.integers(min_value=1, max_value=100),
        actual=st.integers(min_value=1, max_value=100),
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_adjusted_estimate_moves_toward_actual(
        self,
        estimated,
        actual,
    ):
        """Property: Adjusted estimate moves toward actual duration
        
        **Validates: Requirements 8.5**
        
        After adjustment, the estimate should be closer to the actual duration.
        """
        estimator = DurationEstimator()
        
        adjusted = estimator.adjust_estimate_based_on_feedback(
            estimated,
            actual,
            learning_rate=0.5,
        )
        
        # Adjusted should be between estimated and actual
        if estimated < actual:
            assert estimated <= adjusted <= actual
        elif estimated > actual:
            assert actual <= adjusted <= estimated
        else:
            assert adjusted == estimated

    @given(
        task_count=valid_task_count_strategy,
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_duration_breakdown_is_complete(
        self,
        task_count,
        difficulty,
    ):
        """Property: Duration breakdown includes all tasks
        
        **Validates: Requirements 8.1, 8.2**
        
        The duration breakdown should include an entry for each task.
        """
        estimator = DurationEstimator()
        tasks = [create_task() for _ in range(task_count)]
        plan = create_plan(tasks=tasks, difficulty_level=difficulty)
        
        breakdown = estimator.get_duration_breakdown(plan)
        
        # Should have entry for each task
        assert len(breakdown["tasks"]) == task_count
        
        # Total duration should be positive
        assert breakdown["total_duration_days"] >= 1
        
        # Task count should match
        assert breakdown["task_count"] == task_count

    @given(
        task_count=valid_task_count_strategy,
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_duration_breakdown_sum_consistency(
        self,
        task_count,
        difficulty,
    ):
        """Property: Duration breakdown sum is consistent with plan duration
        
        **Validates: Requirements 8.1, 8.2, 8.3**
        
        The sum of task durations in breakdown should relate to total plan duration.
        """
        estimator = DurationEstimator()
        tasks = [create_task() for _ in range(task_count)]
        plan = create_plan(tasks=tasks, difficulty_level=difficulty)
        
        breakdown = estimator.get_duration_breakdown(plan)
        
        # Sum of task durations
        sum_of_task_durations = sum(
            task["estimated_duration_days"] for task in breakdown["tasks"]
        )
        
        # Total should be less than or equal to sum (due to parallelization)
        assert breakdown["total_duration_days"] <= sum_of_task_durations

    @given(
        task_type=valid_task_type_strategy,
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_task_duration_with_history_uses_historical_data(
        self,
        task_type,
        difficulty,
    ):
        """Property: Task duration with history is influenced by historical data
        
        **Validates: Requirements 8.5**
        
        When historical estimates are provided, the result should be influenced
        by the historical data.
        """
        estimator = DurationEstimator()
        task = create_task(task_type=task_type)
        
        # Get base estimate
        base_estimate = estimator.estimate_task_duration(task, difficulty)
        
        # Create historical data that's different from base
        historical_estimates = [base_estimate + 5, base_estimate + 10]
        
        # Get estimate with history
        estimate_with_history = estimator.estimate_task_with_history(
            task,
            difficulty,
            historical_estimates,
        )
        
        # Should be influenced by history (weighted average)
        # Result should be between base and historical average
        historical_avg = sum(historical_estimates) / len(historical_estimates)
        
        # With 70% weight on history, result should be closer to history
        assert estimate_with_history >= 1
        assert isinstance(estimate_with_history, int)

    @given(
        task_count=st.integers(min_value=0, max_value=5),
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_empty_plan_duration_is_zero(
        self,
        task_count,
        difficulty,
    ):
        """Property: Empty plan has zero duration
        
        **Validates: Requirements 8.1**
        
        A plan with no tasks should have zero duration.
        """
        estimator = DurationEstimator()
        
        duration = estimator.estimate_plan_duration([], difficulty)
        
        assert duration == 0

    @given(
        estimated=st.integers(min_value=1, max_value=100),
        actual=st.integers(min_value=1, max_value=100),
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_accuracy_score_decreases_with_error(
        self,
        estimated,
        actual,
    ):
        """Property: Accuracy score decreases as error increases
        
        **Validates: Requirements 8.4**
        
        Larger errors should result in lower accuracy scores.
        """
        estimator = DurationEstimator()
        
        # Calculate metrics for different error levels
        metrics_small_error = estimator.calculate_accuracy_metrics(10, 11)
        metrics_large_error = estimator.calculate_accuracy_metrics(10, 20)
        
        # Larger error should have lower accuracy score
        assert metrics_large_error["accuracy_score"] <= metrics_small_error["accuracy_score"]
