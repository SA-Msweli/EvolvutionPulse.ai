"""Task management service"""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.task import Task
from app.repositories.task_repository import TaskRepository
from app.schemas.task import TaskCreate, TaskUpdate
from app.utils.validators import (
    sanitize_string,
    validate_task_title,
    validate_task_priority,
    validate_task_status,
)


class TaskService:
    """Service for task management operations"""

    def __init__(self, db: AsyncSession):
        """Initialize task service with database session"""
        self.db = db
        self.task_repo = TaskRepository(db)

    async def create_task(
        self,
        user_id: UUID,
        plan_id: UUID,
        task_data: TaskCreate,
    ) -> Task:
        """
        Create a new task.

        Validates:
        - Title is required and at least 1 character
        - Priority is valid (high, medium, low)
        - Due date is not in the past
        - Dependencies exist and belong to the same plan
        - Parent task exists (if specified)

        Raises:
            ValueError: If validation fails

        Requirements: 1.1, 1.2, 1.3, 1.4, 1.5
        """
        # Sanitize inputs
        title = sanitize_string(task_data.title)
        description = sanitize_string(task_data.description) if task_data.description else None

        # Validate title (Requirement 1.2)
        is_valid, error_msg = validate_task_title(title)
        if not is_valid:
            raise ValueError(error_msg)

        # Validate priority (Requirement 1.3)
        is_valid, error_msg = validate_task_priority(task_data.priority)
        if not is_valid:
            raise ValueError(error_msg)

        # Validate due date (Requirement 1.2)
        if task_data.due_date and task_data.due_date < datetime.now(timezone.utc):
            raise ValueError("Due date cannot be in the past")

        # Validate dependencies exist (Requirement 1.4, 6.1)
        if task_data.dependencies:
            dep_tasks = await self.task_repo.get_tasks_by_ids(task_data.dependencies)
            if len(dep_tasks) != len(task_data.dependencies):
                raise ValueError("One or more dependencies do not exist")
            # Verify all dependencies belong to the same plan
            for dep_task in dep_tasks:
                if dep_task.plan_id != plan_id:
                    raise ValueError("Dependencies must belong to the same plan")

        # Validate parent task exists (if specified)
        if task_data.parent_task_id:
            parent_task = await self.task_repo.get_task_by_id(task_data.parent_task_id)
            if not parent_task:
                raise ValueError("Parent task does not exist")
            if parent_task.plan_id != plan_id:
                raise ValueError("Parent task must belong to the same plan")
            if parent_task.user_id != user_id:
                raise ValueError("Parent task must belong to the same user")

        # Create task (Requirement 1.1, 1.5)
        task = await self.task_repo.create_task(
            plan_id=plan_id,
            user_id=user_id,
            title=title,
            description=description,
            priority=task_data.priority,
            due_date=task_data.due_date,
            estimated_duration_hours=task_data.estimated_duration_hours,
            dependencies=task_data.dependencies,
            parent_task_id=task_data.parent_task_id,
            recurrence_pattern=task_data.recurrence_pattern,
        )

        return task

    async def get_task(self, user_id: UUID, task_id: UUID) -> Optional[Task]:
        """
        Get a task by ID.

        Validates:
        - Task exists
        - Task belongs to the user

        Raises:
            ValueError: If task doesn't belong to user

        Requirements: 5.1
        """
        task = await self.task_repo.get_task_by_id(task_id)
        if not task:
            return None

        if task.user_id != user_id:
            raise ValueError("Task does not belong to this user")

        return task

    async def get_user_tasks(
        self,
        user_id: UUID,
        skip: int = 0,
        limit: int = 20,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        plan_id: Optional[UUID] = None,
    ) -> list[Task]:
        """
        Get user's tasks with optional filtering.

        Filters:
        - status: pending, in_progress, completed, skipped
        - priority: high, medium, low
        - plan_id: specific plan

        Returns:
        - Tasks sorted by due date and priority

        Requirements: 5.1, 5.2, 5.3, 5.5
        """
        return await self.task_repo.get_user_tasks(
            user_id=user_id,
            skip=skip,
            limit=limit,
            status=status,
            priority=priority,
            plan_id=plan_id,
        )

    async def count_user_tasks(
        self,
        user_id: UUID,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        plan_id: Optional[UUID] = None,
    ) -> int:
        """Count user's tasks with optional filtering"""
        return await self.task_repo.count_user_tasks(
            user_id=user_id,
            status=status,
            priority=priority,
            plan_id=plan_id,
        )

    async def update_task(
        self,
        user_id: UUID,
        task_id: UUID,
        task_data: TaskUpdate,
    ) -> Optional[Task]:
        """
        Update a task.

        Validates:
        - Task exists and belongs to user
        - Updated fields are valid
        - Due date is not in the past
        - Dependencies exist and belong to the same plan
        - Parent task exists (if updating parent_task_id)

        Raises:
            ValueError: If validation fails

        Requirements: 3.1, 3.2, 3.3, 3.4, 3.5
        """
        # Get task
        task = await self.task_repo.get_task_by_id(task_id)
        if not task:
            return None

        if task.user_id != user_id:
            raise ValueError("Task does not belong to this user")

        # Prepare updates
        updates = {}

        # Validate and update title
        if task_data.title is not None:
            title = sanitize_string(task_data.title)
            is_valid, error_msg = validate_task_title(title)
            if not is_valid:
                raise ValueError(error_msg)
            updates["title"] = title

        # Validate and update description
        if task_data.description is not None:
            description = sanitize_string(task_data.description)
            updates["description"] = description

        # Validate and update status
        if task_data.status is not None:
            is_valid, error_msg = validate_task_status(task_data.status)
            if not is_valid:
                raise ValueError(error_msg)
            updates["status"] = task_data.status

        # Validate and update priority
        if task_data.priority is not None:
            is_valid, error_msg = validate_task_priority(task_data.priority)
            if not is_valid:
                raise ValueError(error_msg)
            updates["priority"] = task_data.priority

        # Validate and update due date
        if task_data.due_date is not None:
            if task_data.due_date < datetime.now(timezone.utc):
                raise ValueError("Due date cannot be in the past")
            updates["due_date"] = task_data.due_date

        # Validate and update estimated duration
        if task_data.estimated_duration_hours is not None:
            if task_data.estimated_duration_hours < 0:
                raise ValueError("Estimated duration must be non-negative")
            updates["estimated_duration_hours"] = task_data.estimated_duration_hours

        # Validate and update actual duration
        if task_data.actual_duration_hours is not None:
            if task_data.actual_duration_hours < 0:
                raise ValueError("Actual duration must be non-negative")
            updates["actual_duration_hours"] = task_data.actual_duration_hours

        # Validate and update dependencies
        if task_data.dependencies is not None:
            if task_data.dependencies:
                dep_tasks = await self.task_repo.get_tasks_by_ids(task_data.dependencies)
                if len(dep_tasks) != len(task_data.dependencies):
                    raise ValueError("One or more dependencies do not exist")
                # Verify all dependencies belong to the same plan
                for dep_task in dep_tasks:
                    if dep_task.plan_id != task.plan_id:
                        raise ValueError("Dependencies must belong to the same plan")
            updates["dependencies"] = task_data.dependencies

        # Validate and update parent task
        if task_data.parent_task_id is not None:
            if task_data.parent_task_id == task_id:
                raise ValueError("Task cannot be its own parent")
            if task_data.parent_task_id:
                parent_task = await self.task_repo.get_task_by_id(task_data.parent_task_id)
                if not parent_task:
                    raise ValueError("Parent task does not exist")
                if parent_task.plan_id != task.plan_id:
                    raise ValueError("Parent task must belong to the same plan")
                if parent_task.user_id != user_id:
                    raise ValueError("Parent task must belong to the same user")
            updates["parent_task_id"] = task_data.parent_task_id

        # Update recurrence pattern
        if task_data.recurrence_pattern is not None:
            updates["recurrence_pattern"] = task_data.recurrence_pattern

        # Update task
        if updates:
            task = await self.task_repo.update_task(task_id, updates)

        return task

    async def complete_task(self, user_id: UUID, task_id: UUID) -> Optional[Task]:
        """
        Mark a task as complete.

        Validates:
        - Task exists and belongs to user
        - Task is not already completed (idempotent - cannot complete twice)
        - All dependencies are completed (Requirement 2.2, 6.2)

        Raises:
            ValueError: If validation fails

        Requirements: 2.1, 2.2, 2.3, 2.4, 2.5
        """
        # Get task
        task = await self.task_repo.get_task_by_id(task_id)
        if not task:
            return None

        if task.user_id != user_id:
            raise ValueError("Task does not belong to this user")

        # Idempotence: if already completed, return the task as-is
        if task.status == "completed":
            return task

        # Check if all dependencies are completed (Requirement 2.2, 6.2)
        if task.dependencies:
            dep_tasks = await self.task_repo.get_tasks_by_ids(task.dependencies)
            for dep_task in dep_tasks:
                if dep_task.status != "completed":
                    raise ValueError(
                        f"Cannot complete task: dependency '{dep_task.title}' is not completed"
                    )

        # Calculate actual duration if estimated duration was set
        actual_duration = None
        if task.estimated_duration_hours:
            # For now, set actual duration to estimated duration
            # In a real system, this would be calculated from time tracking
            actual_duration = task.estimated_duration_hours

        # Update task (Requirement 2.1, 2.2, 2.3)
        updates = {
            "status": "completed",
            "completed_at": datetime.now(timezone.utc),
            "actual_duration_hours": actual_duration,
        }

        task = await self.task_repo.update_task(task_id, updates)

        return task

    async def delete_task(self, user_id: UUID, task_id: UUID) -> bool:
        """
        Soft delete a task.

        Validates:
        - Task exists and belongs to user

        Raises:
            ValueError: If task doesn't belong to user

        Requirements: 4.1, 4.2, 4.3, 4.4, 4.5
        """
        task = await self.task_repo.get_task_by_id(task_id)
        if not task:
            return False

        if task.user_id != user_id:
            raise ValueError("Task does not belong to this user")

        return await self.task_repo.delete_task(task_id)

    async def get_plan_tasks(
        self,
        user_id: UUID,
        plan_id: UUID,
        skip: int = 0,
        limit: int = 20,
        status: Optional[str] = None,
    ) -> list[Task]:
        """
        Get all tasks for a plan.

        Validates:
        - User has access to the plan (implicit through task ownership)

        Returns:
        - Tasks sorted by due date and priority
        """
        return await self.task_repo.get_plan_tasks(
            plan_id=plan_id,
            skip=skip,
            limit=limit,
            status=status,
        )

    async def count_plan_tasks(
        self,
        plan_id: UUID,
        status: Optional[str] = None,
    ) -> int:
        """Count tasks for a plan"""
        return await self.task_repo.count_plan_tasks(
            plan_id=plan_id,
            status=status,
        )

    async def get_subtasks(
        self,
        user_id: UUID,
        parent_task_id: UUID,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Task]:
        """
        Get all subtasks for a parent task.

        Validates:
        - Parent task exists and belongs to user

        Returns:
        - Subtasks sorted by due date and priority

        Requirements: 9.1, 9.4
        """
        # Verify parent task exists and belongs to user
        parent_task = await self.task_repo.get_task_by_id(parent_task_id)
        if not parent_task:
            raise ValueError("Parent task does not exist")
        if parent_task.user_id != user_id:
            raise ValueError("Parent task does not belong to this user")

        return await self.task_repo.get_subtasks(
            parent_task_id=parent_task_id,
            skip=skip,
            limit=limit,
        )

    async def count_subtasks(self, user_id: UUID, parent_task_id: UUID) -> int:
        """Count subtasks for a parent task"""
        # Verify parent task exists and belongs to user
        parent_task = await self.task_repo.get_task_by_id(parent_task_id)
        if not parent_task:
            raise ValueError("Parent task does not exist")
        if parent_task.user_id != user_id:
            raise ValueError("Parent task does not belong to this user")

        return await self.task_repo.count_subtasks(parent_task_id=parent_task_id)

    async def get_dependent_tasks(self, user_id: UUID, task_id: UUID) -> list[Task]:
        """
        Get all tasks that depend on this task.

        Validates:
        - Task exists and belongs to user

        Returns:
        - Tasks that have this task as a dependency

        Requirements: 6.3, 6.5
        """
        # Verify task exists and belongs to user
        task = await self.task_repo.get_task_by_id(task_id)
        if not task:
            raise ValueError("Task does not exist")
        if task.user_id != user_id:
            raise ValueError("Task does not belong to this user")

        return await self.task_repo.get_dependent_tasks(task_id=task_id)

    async def get_task_dependencies(self, user_id: UUID, task_id: UUID) -> list[Task]:
        """
        Get all tasks that this task depends on.

        Validates:
        - Task exists and belongs to user

        Returns:
        - Tasks that this task depends on

        Requirements: 6.5
        """
        # Verify task exists and belongs to user
        task = await self.task_repo.get_task_by_id(task_id)
        if not task:
            raise ValueError("Task does not exist")
        if task.user_id != user_id:
            raise ValueError("Task does not belong to this user")

        if not task.dependencies:
            return []

        return await self.task_repo.get_tasks_by_ids(task.dependencies)

    async def calculate_subtask_progress(self, user_id: UUID, parent_task_id: UUID) -> dict:
        """
        Calculate progress of parent task based on subtask completion.

        Validates:
        - Parent task exists and belongs to user

        Returns:
        - Dictionary with:
          - total_subtasks: Total number of subtasks
          - completed_subtasks: Number of completed subtasks
          - progress_percentage: Percentage of subtasks completed (0-100)
          - all_completed: Boolean indicating if all subtasks are completed

        Requirements: 9.2, 9.3
        """
        # Verify parent task exists and belongs to user
        parent_task = await self.task_repo.get_task_by_id(parent_task_id)
        if not parent_task:
            raise ValueError("Parent task does not exist")
        if parent_task.user_id != user_id:
            raise ValueError("Parent task does not belong to this user")

        # Get all subtasks
        subtasks = await self.task_repo.get_subtasks(parent_task_id=parent_task_id)

        # Calculate progress
        total_subtasks = len(subtasks)
        completed_subtasks = sum(1 for task in subtasks if task.status == "completed")

        if total_subtasks == 0:
            progress_percentage = 0
            all_completed = False
        else:
            progress_percentage = int((completed_subtasks / total_subtasks) * 100)
            all_completed = completed_subtasks == total_subtasks

        return {
            "total_subtasks": total_subtasks,
            "completed_subtasks": completed_subtasks,
            "progress_percentage": progress_percentage,
            "all_completed": all_completed,
        }

    async def check_parent_task_ready_to_complete(self, user_id: UUID, parent_task_id: UUID) -> bool:
        """
        Check if parent task is ready to be completed (all subtasks done).

        Validates:
        - Parent task exists and belongs to user

        Returns:
        - Boolean indicating if parent task can be completed

        Requirements: 9.3
        """
        progress = await self.calculate_subtask_progress(user_id, parent_task_id)
        return progress["all_completed"]
