"""Tasks API routes"""

from uuid import UUID
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.task import (
    TaskCreate,
    TaskUpdate,
    TaskResponse,
    TaskListResponse,
    TaskShareCreate,
    TaskShareResponse,
)
from app.schemas.reminder import (
    ReminderCreate,
    ReminderResponse,
)
from app.services.task_service import TaskService
from app.services.reminder_service import ReminderService
from app.utils.response import (
    generate_request_id,
    success_response,
    error_response,
    list_response,
)
from app.utils.logger import Logger

logger = Logger(__name__)

router = APIRouter(tags=["tasks"])


@router.post(
    "",
    status_code=201,
    summary="Create a task",
    description="Create a new task within a plan",
    response_model=dict,
)
async def create_task(
    plan_id: UUID,
    task_data: TaskCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Create a task.

    Requirements: 1.1, 1.2, 1.3, 1.4, 1.5

    - Assign unique ID and timestamp
    - Allow specifying title, description, due date
    - Allow specifying priority and estimated duration
    - Allow specifying dependencies
    - Set default status to "pending"
    """
    request_id = generate_request_id()

    try:
        # Verify plan exists and belongs to user
        from app.repositories.plan_repository import PlanRepository
        plan_repo = PlanRepository(db)
        plan = await plan_repo.get_plan_by_id(plan_id)

        if not plan:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Plan not found",
                    request_id=request_id,
                ).model_dump(),
            )

        if plan.user_id != current_user.id:
            raise HTTPException(
                status_code=403,
                detail=error_response(
                    code="FORBIDDEN",
                    message="Plan does not belong to current user",
                    request_id=request_id,
                ).model_dump(),
            )

        # Create task service
        task_service = TaskService(db)

        # Create task
        task = await task_service.create_task(
            user_id=current_user.id,
            plan_id=plan_id,
            task_data=task_data,
        )

        # Log successful creation
        logger.info(
            "Task created successfully",
            metadata={
                "task_id": str(task.id),
                "plan_id": str(plan_id),
                "user_id": str(current_user.id),
            },
        )

        # Convert to response
        task_response = TaskResponse.model_validate(task)

        # Return response
        return success_response(
            data=task_response.model_dump(),
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Validation error
        error_msg = str(e)
        logger.warning(
            "Task creation validation failed",
            metadata={
                "plan_id": str(plan_id),
                "user_id": str(current_user.id),
                "error": error_msg,
            },
        )
        raise HTTPException(
            status_code=400,
            detail=error_response(
                code="VALIDATION_ERROR",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except HTTPException:
        raise
    except Exception as e:
        # Unexpected error
        logger.error(
            "Task creation failed",
            error=e,
            metadata={
                "plan_id": str(plan_id),
                "user_id": str(current_user.id),
            },
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to create task",
                request_id=request_id,
            ).model_dump(),
        )


@router.get(
    "",
    status_code=200,
    summary="List user's tasks",
    description="Get user's tasks with optional filtering and sorting",
    response_model=dict,
)
async def list_tasks(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    status: Optional[str] = Query(None, description="Filter by status: pending, in_progress, completed, skipped"),
    priority: Optional[str] = Query(None, description="Filter by priority: high, medium, low"),
    plan_id: Optional[UUID] = Query(None, description="Filter by plan ID"),
):
    """
    List user's tasks.

    Requirements: 5.1, 5.2, 5.3, 5.4, 5.5

    - Return all tasks for user's plans
    - Filter by status
    - Filter by priority
    - Filter by due date
    - Return sorted by due date and priority
    """
    request_id = generate_request_id()

    try:
        # Create task service
        task_service = TaskService(db)

        # Calculate skip
        skip = (page - 1) * page_size

        # Get tasks
        tasks = await task_service.get_user_tasks(
            user_id=current_user.id,
            skip=skip,
            limit=page_size,
            status=status,
            priority=priority,
            plan_id=plan_id,
        )

        # Get total count
        total = await task_service.count_user_tasks(
            user_id=current_user.id,
            status=status,
            priority=priority,
            plan_id=plan_id,
        )

        # Convert to response
        tasks_data = [
            TaskListResponse.model_validate(task).model_dump() for task in tasks
        ]

        # Return response
        return list_response(
            data=tasks_data,
            request_id=request_id,
            page=page,
            page_size=page_size,
            total=total,
        ).model_dump()

    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to list tasks",
            error=e,
            metadata={
                "user_id": str(current_user.id),
            },
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to list tasks",
                request_id=request_id,
            ).model_dump(),
        )


@router.get(
    "/{task_id}",
    status_code=200,
    summary="Get task details",
    description="Get detailed information about a specific task",
    response_model=dict,
)
async def get_task(
    task_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Get task details.

    Requirements: 5.1

    - Return task details
    - Verify task belongs to user
    """
    request_id = generate_request_id()

    try:
        # Create task service
        task_service = TaskService(db)

        # Get task
        task = await task_service.get_task(
            user_id=current_user.id,
            task_id=task_id,
        )

        if not task:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Task not found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Convert to response
        task_response = TaskResponse.model_validate(task)

        # Return response
        return success_response(
            data=task_response.model_dump(),
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Authorization error
        error_msg = str(e)
        logger.warning(
            "Task access denied",
            metadata={
                "task_id": str(task_id),
                "user_id": str(current_user.id),
                "error": error_msg,
            },
        )
        raise HTTPException(
            status_code=403,
            detail=error_response(
                code="FORBIDDEN",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except HTTPException:
        raise
    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to get task",
            error=e,
            metadata={
                "task_id": str(task_id),
                "user_id": str(current_user.id),
            },
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to get task",
                request_id=request_id,
            ).model_dump(),
        )


@router.put(
    "/{task_id}",
    status_code=200,
    summary="Update a task",
    description="Update an existing task with new values",
    response_model=dict,
)
async def update_task(
    task_id: UUID,
    task_data: TaskUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Update a task.

    Requirements: 3.1, 3.2, 3.3, 3.4, 3.5

    - Update specified fields
    - Record update timestamp
    - Validate deadline doesn't conflict with dependencies
    - Recalculate plan timeline
    - Notify affected users if shared
    """
    request_id = generate_request_id()

    try:
        # Create task service
        task_service = TaskService(db)

        # Update task
        task = await task_service.update_task(
            user_id=current_user.id,
            task_id=task_id,
            task_data=task_data,
        )

        if not task:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Task not found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Log successful update
        logger.info(
            "Task updated successfully",
            metadata={
                "task_id": str(task.id),
                "user_id": str(current_user.id),
            },
        )

        # Convert to response
        task_response = TaskResponse.model_validate(task)

        # Return response
        return success_response(
            data=task_response.model_dump(),
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Validation or authorization error
        error_msg = str(e)
        logger.warning(
            "Task update failed",
            metadata={
                "task_id": str(task_id),
                "user_id": str(current_user.id),
                "error": error_msg,
            },
        )
        raise HTTPException(
            status_code=400 if "validation" in error_msg.lower() else 403,
            detail=error_response(
                code="VALIDATION_ERROR" if "validation" in error_msg.lower() else "FORBIDDEN",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except HTTPException:
        raise
    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to update task",
            error=e,
            metadata={
                "task_id": str(task_id),
                "user_id": str(current_user.id),
            },
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to update task",
                request_id=request_id,
            ).model_dump(),
        )


@router.post(
    "/{task_id}/complete",
    status_code=200,
    summary="Mark task as complete",
    description="Mark a task as completed and update progress",
    response_model=dict,
)
async def complete_task(
    task_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Mark task as complete.

    Requirements: 2.1, 2.2, 2.3, 2.4, 2.5

    - Update status to "completed"
    - Record completion timestamp
    - Calculate actual duration
    - Check for dependent tasks
    - Update plan progress
    """
    request_id = generate_request_id()

    try:
        # Create task service
        task_service = TaskService(db)

        # Complete task
        task = await task_service.complete_task(
            user_id=current_user.id,
            task_id=task_id,
        )

        if not task:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Task not found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Log successful completion
        logger.info(
            "Task completed successfully",
            metadata={
                "task_id": str(task.id),
                "user_id": str(current_user.id),
            },
        )

        # Convert to response
        task_response = TaskResponse.model_validate(task)

        # Return response
        return success_response(
            data=task_response.model_dump(),
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Validation or authorization error
        error_msg = str(e)
        logger.warning(
            "Task completion failed",
            metadata={
                "task_id": str(task_id),
                "user_id": str(current_user.id),
                "error": error_msg,
            },
        )
        raise HTTPException(
            status_code=400 if "cannot" in error_msg.lower() else 403,
            detail=error_response(
                code="VALIDATION_ERROR" if "cannot" in error_msg.lower() else "FORBIDDEN",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except HTTPException:
        raise
    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to complete task",
            error=e,
            metadata={
                "task_id": str(task_id),
                "user_id": str(current_user.id),
            },
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to complete task",
                request_id=request_id,
            ).model_dump(),
        )


@router.delete(
    "/{task_id}",
    status_code=204,
    summary="Delete a task",
    description="Soft delete a task (mark as deleted)",
)
async def delete_task(
    task_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Delete a task.

    Requirements: 4.1, 4.2, 4.3, 4.4, 4.5

    - Soft delete task
    - Record deletion timestamp
    - Update plan progress
    - Handle dependent tasks appropriately
    - Preserve historical data
    """
    request_id = generate_request_id()

    try:
        # Create task service
        task_service = TaskService(db)

        # Delete task
        success = await task_service.delete_task(
            user_id=current_user.id,
            task_id=task_id,
        )

        if not success:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Task not found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Log successful deletion
        logger.info(
            "Task deleted successfully",
            metadata={
                "task_id": str(task_id),
                "user_id": str(current_user.id),
            },
        )

        # Return 204 No Content
        return None

    except ValueError as e:
        # Authorization error
        error_msg = str(e)
        logger.warning(
            "Task deletion denied",
            metadata={
                "task_id": str(task_id),
                "user_id": str(current_user.id),
                "error": error_msg,
            },
        )
        raise HTTPException(
            status_code=403,
            detail=error_response(
                code="FORBIDDEN",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except HTTPException:
        raise
    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to delete task",
            error=e,
            metadata={
                "task_id": str(task_id),
                "user_id": str(current_user.id),
            },
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to delete task",
                request_id=request_id,
            ).model_dump(),
        )


# ============================================================================
# REMINDER ENDPOINTS
# ============================================================================


@router.post(
    "/{task_id}/reminders",
    status_code=201,
    summary="Create a reminder",
    description="Create a new reminder for a task",
    response_model=dict,
)
async def create_reminder(
    task_id: UUID,
    reminder_data: ReminderCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Create a reminder for a task.

    Requirements: 8.1, 8.2

    - Allow specifying reminder times
    - Send notification when reminder time arrives
    """
    request_id = generate_request_id()

    try:
        # Verify task exists and belongs to user
        task_service = TaskService(db)
        task = await task_service.get_task(
            user_id=current_user.id,
            task_id=task_id,
        )

        if not task:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Task not found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Create reminder service
        reminder_service = ReminderService(db)

        # Create reminder
        reminder = await reminder_service.create_reminder(
            user_id=current_user.id,
            task_id=task_id,
            reminder_data=reminder_data,
        )

        # Log successful creation
        logger.info(
            "Reminder created successfully",
            metadata={
                "reminder_id": str(reminder.id),
                "task_id": str(task_id),
                "user_id": str(current_user.id),
            },
        )

        # Convert to response
        reminder_response = ReminderResponse.model_validate(reminder)

        # Return response
        return success_response(
            data=reminder_response.model_dump(),
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Validation error
        error_msg = str(e)
        logger.warning(
            "Reminder creation validation failed",
            metadata={
                "task_id": str(task_id),
                "user_id": str(current_user.id),
                "error": error_msg,
            },
        )
        raise HTTPException(
            status_code=400,
            detail=error_response(
                code="VALIDATION_ERROR",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except HTTPException:
        raise
    except Exception as e:
        # Unexpected error
        logger.error(
            "Reminder creation failed",
            error=e,
            metadata={
                "task_id": str(task_id),
                "user_id": str(current_user.id),
            },
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to create reminder",
                request_id=request_id,
            ).model_dump(),
        )


@router.post(
    "/reminders/{reminder_id}/snooze",
    status_code=200,
    summary="Snooze a reminder",
    description="Reschedule a reminder to a later time",
    response_model=dict,
)
async def snooze_reminder(
    reminder_id: UUID,
    snooze_minutes: int = Query(15, ge=1, le=1440, description="Minutes to snooze (1-1440)"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Snooze a reminder.

    Requirements: 8.4

    - Reschedule reminder to later time
    - Validate snooze duration
    """
    request_id = generate_request_id()

    try:
        # Create reminder service
        reminder_service = ReminderService(db)

        # Snooze reminder
        reminder = await reminder_service.snooze_reminder(
            user_id=current_user.id,
            reminder_id=reminder_id,
            snooze_minutes=snooze_minutes,
        )

        if not reminder:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Reminder not found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Log successful snooze
        logger.info(
            "Reminder snoozed successfully",
            metadata={
                "reminder_id": str(reminder.id),
                "snooze_minutes": snooze_minutes,
                "user_id": str(current_user.id),
            },
        )

        # Convert to response
        reminder_response = ReminderResponse.model_validate(reminder)

        # Return response
        return success_response(
            data=reminder_response.model_dump(),
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Validation or authorization error
        error_msg = str(e)
        logger.warning(
            "Reminder snooze failed",
            metadata={
                "reminder_id": str(reminder_id),
                "user_id": str(current_user.id),
                "error": error_msg,
            },
        )
        raise HTTPException(
            status_code=400 if "duration" in error_msg.lower() or "cannot" in error_msg.lower() else 403,
            detail=error_response(
                code="VALIDATION_ERROR" if "duration" in error_msg.lower() or "cannot" in error_msg.lower() else "FORBIDDEN",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except HTTPException:
        raise
    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to snooze reminder",
            error=e,
            metadata={
                "reminder_id": str(reminder_id),
                "user_id": str(current_user.id),
            },
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to snooze reminder",
                request_id=request_id,
            ).model_dump(),
        )


@router.delete(
    "/reminders/{reminder_id}",
    status_code=204,
    summary="Cancel a reminder",
    description="Cancel and delete a reminder",
)
async def cancel_reminder(
    reminder_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Cancel a reminder.

    Requirements: 8.5

    - Cancel and delete reminder
    - Stop sending notifications
    """
    request_id = generate_request_id()

    try:
        # Create reminder service
        reminder_service = ReminderService(db)

        # Cancel reminder
        success = await reminder_service.cancel_reminder(
            user_id=current_user.id,
            reminder_id=reminder_id,
        )

        if not success:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Reminder not found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Log successful cancellation
        logger.info(
            "Reminder cancelled successfully",
            metadata={
                "reminder_id": str(reminder_id),
                "user_id": str(current_user.id),
            },
        )

        # Return 204 No Content
        return None

    except ValueError as e:
        # Authorization error
        error_msg = str(e)
        logger.warning(
            "Reminder cancellation denied",
            metadata={
                "reminder_id": str(reminder_id),
                "user_id": str(current_user.id),
                "error": error_msg,
            },
        )
        raise HTTPException(
            status_code=403,
            detail=error_response(
                code="FORBIDDEN",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except HTTPException:
        raise
    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to cancel reminder",
            error=e,
            metadata={
                "reminder_id": str(reminder_id),
                "user_id": str(current_user.id),
            },
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to cancel reminder",
                request_id=request_id,
            ).model_dump(),
        )


# ============================================================================
# TASK SHARING ENDPOINTS
# ============================================================================


@router.post(
    "/{task_id}/share",
    status_code=201,
    summary="Share a task",
    description="Share a task with another user",
    response_model=dict,
)
async def share_task(
    task_id: UUID,
    share_data: "TaskShareCreate",
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Share a task with another user.

    Requirements: 10.1, 10.2

    - Create a shareable link
    - Allow specifying permissions
    """
    request_id = generate_request_id()

    try:
        # Import here to avoid circular imports
        from app.services.task_share_service import TaskShareService
        from app.schemas.task import TaskShareResponse

        # Create task share service
        share_service = TaskShareService(db)

        # Share task
        share = await share_service.share_task(
            task_id=task_id,
            owner_id=current_user.id,
            shared_with_id=share_data.shared_with_id,
            permission=share_data.permission,
        )

        # Log successful share
        logger.info(
            "Task shared successfully",
            metadata={
                "task_id": str(task_id),
                "shared_with_id": str(share_data.shared_with_id),
                "permission": share_data.permission,
                "owner_id": str(current_user.id),
            },
        )

        # Convert to response
        share_response = TaskShareResponse.model_validate(share)

        # Return response
        return success_response(
            data=share_response.model_dump(),
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Validation or authorization error
        error_msg = str(e)
        logger.warning(
            "Task sharing failed",
            metadata={
                "task_id": str(task_id),
                "owner_id": str(current_user.id),
                "error": error_msg,
            },
        )
        raise HTTPException(
            status_code=400 if "already" in error_msg.lower() or "cannot" in error_msg.lower() else 403,
            detail=error_response(
                code="VALIDATION_ERROR" if "already" in error_msg.lower() or "cannot" in error_msg.lower() else "FORBIDDEN",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except HTTPException:
        raise
    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to share task",
            error=e,
            metadata={
                "task_id": str(task_id),
                "owner_id": str(current_user.id),
            },
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to share task",
                request_id=request_id,
            ).model_dump(),
        )


@router.delete(
    "/{task_id}/share/{share_id}",
    status_code=204,
    summary="Revoke task share",
    description="Revoke access to a shared task",
)
async def revoke_task_share(
    task_id: UUID,
    share_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Revoke a task share.

    Requirements: 10.5

    - Remove access for other users
    """
    request_id = generate_request_id()

    try:
        # Import here to avoid circular imports
        from app.services.task_share_service import TaskShareService

        # Create task share service
        share_service = TaskShareService(db)

        # Revoke share
        success = await share_service.revoke_share(
            share_id=share_id,
            owner_id=current_user.id,
        )

        if not success:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Share not found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Log successful revocation
        logger.info(
            "Task share revoked successfully",
            metadata={
                "task_id": str(task_id),
                "share_id": str(share_id),
                "owner_id": str(current_user.id),
            },
        )

        # Return 204 No Content
        return None

    except ValueError as e:
        # Authorization error
        error_msg = str(e)
        logger.warning(
            "Task share revocation denied",
            metadata={
                "task_id": str(task_id),
                "share_id": str(share_id),
                "owner_id": str(current_user.id),
                "error": error_msg,
            },
        )
        raise HTTPException(
            status_code=403,
            detail=error_response(
                code="FORBIDDEN",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except HTTPException:
        raise
    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to revoke task share",
            error=e,
            metadata={
                "task_id": str(task_id),
                "share_id": str(share_id),
                "owner_id": str(current_user.id),
            },
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to revoke task share",
                request_id=request_id,
            ).model_dump(),
        )
