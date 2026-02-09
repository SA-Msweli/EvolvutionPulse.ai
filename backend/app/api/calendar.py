"""Calendar sync API endpoints

Handles:
- Calendar sync management
- Manual sync triggering
- Sync status tracking
- Offline queue processing

Requirements: 6.1, 6.2, 6.3, 6.4, 6.5
"""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, get_current_user
from app.models.user import User
from app.services.sync_scheduler import get_sync_scheduler
from app.services.calendar_sync_manager import CalendarSyncManager
from app.repositories.calendar_sync_repository import CalendarSyncRepository
from app.utils.response import generate_request_id, success_response, error_response
from app.utils.logger import Logger

logger = Logger(__name__)

router = APIRouter()


@router.post(
    "/sync/{calendar_type}",
    status_code=200,
    summary="Enable calendar sync",
    description="Enable calendar sync for a specific calendar type",
    response_model=dict,
)
async def enable_calendar_sync(
    calendar_type: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Enable calendar sync for a user.
    
    Supported calendar types:
    - ios: Apple Calendar
    - microsoft: Microsoft Outlook
    - android: Android Calendar
    
    Requirements: 1.1, 2.1, 3.1
    
    Args:
        calendar_type: Type of calendar (ios, microsoft, android)
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Success response with calendar sync details
    """
    request_id = generate_request_id()
    
    try:
        # Validate calendar type
        valid_types = ["ios", "microsoft", "android"]
        if calendar_type not in valid_types:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error_response(
                    code="INVALID_CALENDAR_TYPE",
                    message=f"Invalid calendar type. Must be one of: {', '.join(valid_types)}",
                    request_id=request_id,
                ).model_dump(),
            )

        # Create sync manager
        sync_manager = CalendarSyncManager(db)

        # Enable calendar sync
        calendar_sync = await sync_manager.enable_calendar_sync(
            user_id=current_user.id,
            calendar_type=calendar_type,
        )

        logger.info(f"Enabled calendar sync for user {current_user.id}, type {calendar_type}")

        return success_response(
            data={
                "id": str(calendar_sync.id),
                "calendar_type": calendar_sync.calendar_type,
                "enabled": calendar_sync.enabled,
                "sync_status": calendar_sync.sync_status,
                "last_sync_at": calendar_sync.last_sync_at.isoformat()
                if calendar_sync.last_sync_at
                else None,
            },
            request_id=request_id,
        ).model_dump()

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error enabling calendar sync: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=error_response(
                code="CALENDAR_SYNC_ERROR",
                message="Failed to enable calendar sync",
                request_id=request_id,
            ).model_dump(),
        )


@router.delete(
    "/sync/{calendar_type}",
    status_code=200,
    summary="Disable calendar sync",
    description="Disable calendar sync for a specific calendar type",
    response_model=dict,
)
async def disable_calendar_sync(
    calendar_type: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Disable calendar sync for a user.
    
    Requirements: 1.1, 2.1, 3.1
    
    Args:
        calendar_type: Type of calendar (ios, microsoft, android)
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Success response with calendar sync details
    """
    request_id = generate_request_id()
    
    try:
        # Validate calendar type
        valid_types = ["ios", "microsoft", "android"]
        if calendar_type not in valid_types:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error_response(
                    code="INVALID_CALENDAR_TYPE",
                    message=f"Invalid calendar type. Must be one of: {', '.join(valid_types)}",
                    request_id=request_id,
                ).model_dump(),
            )

        # Create sync manager
        sync_manager = CalendarSyncManager(db)

        # Disable calendar sync
        calendar_sync = await sync_manager.disable_calendar_sync(
            user_id=current_user.id,
            calendar_type=calendar_type,
        )

        logger.info(f"Disabled calendar sync for user {current_user.id}, type {calendar_type}")

        return success_response(
            data={
                "id": str(calendar_sync.id),
                "calendar_type": calendar_sync.calendar_type,
                "enabled": calendar_sync.enabled,
                "sync_status": calendar_sync.sync_status,
            },
            request_id=request_id,
        ).model_dump()

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error disabling calendar sync: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=error_response(
                code="CALENDAR_SYNC_ERROR",
                message="Failed to disable calendar sync",
                request_id=request_id,
            ).model_dump(),
        )


@router.get(
    "/sync/status",
    status_code=200,
    summary="Get sync status",
    description="Get sync status for all calendars",
    response_model=dict,
)
async def get_sync_status(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get sync status for all calendars for the current user.
    
    Returns status information for each enabled calendar sync.
    
    Requirements: 5.1, 5.2, 5.3, 5.4, 5.5
    
    Args:
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Success response with sync status information
    """
    request_id = generate_request_id()
    
    try:
        # Create sync manager
        sync_manager = CalendarSyncManager(db)

        # Get sync status
        status_info = await sync_manager.get_sync_status(current_user.id)

        logger.info(f"Retrieved sync status for user {current_user.id}")

        return success_response(
            data=status_info,
            request_id=request_id,
        ).model_dump()

    except Exception as e:
        logger.error(f"Error getting sync status: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=error_response(
                code="SYNC_STATUS_ERROR",
                message="Failed to get sync status",
                request_id=request_id,
            ).model_dump(),
        )


@router.post(
    "/sync/manual",
    status_code=200,
    summary="Trigger manual sync",
    description="Manually trigger calendar sync",
    response_model=dict,
)
async def trigger_manual_sync(
    calendar_type: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Manually trigger calendar sync for the current user.
    
    Allows users to manually trigger sync immediately instead of waiting
    for the automatic 5-minute interval.
    
    Requirements: 6.4
    
    Args:
        calendar_type: Optional specific calendar type to sync
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Success response with sync results
    """
    request_id = generate_request_id()
    
    try:
        # Validate calendar type if provided
        if calendar_type:
            valid_types = ["ios", "microsoft", "android"]
            if calendar_type not in valid_types:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=error_response(
                        code="INVALID_CALENDAR_TYPE",
                        message=f"Invalid calendar type. Must be one of: {', '.join(valid_types)}",
                        request_id=request_id,
                    ).model_dump(),
                )

        # Get sync scheduler
        scheduler = get_sync_scheduler()

        # Trigger manual sync
        result = await scheduler.trigger_manual_sync(
            user_id=current_user.id,
            calendar_type=calendar_type,
            db=db,
        )

        if not result.get("success"):
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=error_response(
                    code="MANUAL_SYNC_ERROR",
                    message=result.get("error", "Failed to trigger manual sync"),
                    request_id=request_id,
                ).model_dump(),
            )

        logger.info(f"Triggered manual sync for user {current_user.id}")

        return success_response(
            data=result,
            request_id=request_id,
        ).model_dump()

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error triggering manual sync: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=error_response(
                code="MANUAL_SYNC_ERROR",
                message="Failed to trigger manual sync",
                request_id=request_id,
            ).model_dump(),
        )


@router.post(
    "/sync/process-queue",
    status_code=200,
    summary="Process offline queue",
    description="Process queued sync operations when coming online",
    response_model=dict,
)
async def process_offline_queue(
    calendar_type: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Process queued sync operations when coming online.
    
    When a user comes online, process all queued operations that were
    created while offline.
    
    Requirements: 6.2, 6.3
    
    Args:
        calendar_type: Optional specific calendar type to process
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Success response with processed operations
    """
    request_id = generate_request_id()
    
    try:
        # Validate calendar type if provided
        if calendar_type:
            valid_types = ["ios", "microsoft", "android"]
            if calendar_type not in valid_types:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=error_response(
                        code="INVALID_CALENDAR_TYPE",
                        message=f"Invalid calendar type. Must be one of: {', '.join(valid_types)}",
                        request_id=request_id,
                    ).model_dump(),
                )

        # Get sync scheduler
        scheduler = get_sync_scheduler()

        # Process offline queue
        processed_ops = await scheduler.process_offline_queue(
            user_id=current_user.id,
            calendar_type=calendar_type,
            db=db,
        )

        logger.info(f"Processed {len(processed_ops)} offline operations for user {current_user.id}")

        return success_response(
            data={
                "processed_count": len(processed_ops),
                "operations": [
                    {
                        "id": str(op.id),
                        "operation_type": op.operation_type,
                        "entity_type": op.entity_type,
                        "entity_id": str(op.entity_id),
                        "calendar_type": op.calendar_type,
                    }
                    for op in processed_ops
                ],
            },
            request_id=request_id,
        ).model_dump()

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing offline queue: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=error_response(
                code="QUEUE_PROCESSING_ERROR",
                message="Failed to process offline queue",
                request_id=request_id,
            ).model_dump(),
        )


@router.get(
    "/scheduler/status",
    status_code=200,
    summary="Get scheduler status",
    description="Get current sync scheduler status",
    response_model=dict,
)
async def get_scheduler_status(
    current_user: User = Depends(get_current_user),
):
    """
    Get current sync scheduler status.
    
    Returns information about the scheduler's current state.
    
    Requirements: 6.1
    
    Args:
        current_user: Current authenticated user
        
    Returns:
        Success response with scheduler status
    """
    request_id = generate_request_id()
    
    try:
        # Get sync scheduler
        scheduler = get_sync_scheduler()

        # Get scheduler status
        status_info = await scheduler.get_scheduler_status()

        return success_response(
            data=status_info,
            request_id=request_id,
        ).model_dump()

    except Exception as e:
        logger.error(f"Error getting scheduler status: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=error_response(
                code="SCHEDULER_STATUS_ERROR",
                message="Failed to get scheduler status",
                request_id=request_id,
            ).model_dump(),
        )
