"""Notification API routes"""

from typing import Optional
from uuid import UUID
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.notification import (
    NotificationResponse,
    NotificationHistoryResponse,
    NotificationPreferenceResponse,
    NotificationPreferenceCreate,
    NotificationPreferenceUpdate,
)
from app.schemas.response import ApiResponse, ApiListResponse, ApiMetadata, PaginationMetadata
from app.services.notification_manager import NotificationManager
from app.core.database import get_db
from app.utils.logger import Logger
from app.utils.response import generate_request_id
from app.core.config import settings

logger = Logger(__name__)

router = APIRouter()


@router.get(
    "/history",
    response_model=ApiListResponse,
    summary="Get notification history",
    description="Get all notifications for the current user with optional filtering",
)
async def get_notification_history(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(20, ge=1, le=100, description="Number of records to return"),
    notification_type: Optional[str] = Query(None, description="Filter by notification type"),
    status: Optional[str] = Query(None, description="Filter by notification status"),
) -> ApiListResponse:
    """
    Get notification history for the current user.

    Query Parameters:
    - skip: Number of records to skip (default: 0)
    - limit: Number of records to return (default: 20, max: 100)
    - notification_type: Filter by notification type (optional)
    - status: Filter by notification status (optional)

    Returns:
    - List of notifications sorted by creation date (newest first)

    Requirements: 6.1, 6.2, 6.3, 6.4, 6.5
    """
    request_id = generate_request_id()
    try:
        notification_manager = NotificationManager(db)

        # Get notification history
        notifications = await notification_manager.getNotificationHistory(
            user_id=current_user.id,
            skip=skip,
            limit=limit,
            notification_type=notification_type,
            status=status,
        )

        # Get total count
        total = await notification_manager.countNotificationHistory(
            user_id=current_user.id,
            notification_type=notification_type,
            status=status,
        )

        # Convert to response schema
        notification_responses = [
            NotificationResponse.model_validate(n) for n in notifications
        ]

        page = skip // limit + 1
        total_pages = (total + limit - 1) // limit

        return ApiListResponse(
            success=True,
            data=notification_responses,
            error=None,
            metadata=ApiMetadata(
                request_id=request_id,
                api_version=settings.api_version,
                timestamp=datetime.now(timezone.utc),
            ),
            pagination=PaginationMetadata(
                page=page,
                page_size=limit,
                total=total,
                total_pages=total_pages,
            ),
        )
    except Exception as e:
        logger.error(f"Error getting notification history: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get notification history")


@router.get(
    "/delivery-history",
    response_model=ApiListResponse,
    summary="Get notification delivery history",
    description="Get detailed delivery history for notifications",
)
async def get_delivery_history(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(20, ge=1, le=100, description="Number of records to return"),
    channel: Optional[str] = Query(None, description="Filter by channel"),
    delivery_status: Optional[str] = Query(None, description="Filter by delivery status"),
) -> ApiListResponse:
    """
    Get detailed notification delivery history.

    Query Parameters:
    - skip: Number of records to skip (default: 0)
    - limit: Number of records to return (default: 20, max: 100)
    - channel: Filter by channel (push, email, sms, in_app)
    - delivery_status: Filter by delivery status (delivered, failed, pending)

    Returns:
    - List of delivery history records

    Requirements: 6.1, 6.2, 6.3, 6.4, 6.5
    """
    request_id = generate_request_id()
    try:
        notification_manager = NotificationManager(db)

        # Get delivery history
        history = await notification_manager.getNotificationDeliveryHistory(
            user_id=current_user.id,
            skip=skip,
            limit=limit,
            channel=channel,
            delivery_status=delivery_status,
        )

        # Get total count
        total = await notification_manager.countNotificationDeliveryHistory(
            user_id=current_user.id,
            channel=channel,
            delivery_status=delivery_status,
        )

        # Convert to response schema
        history_responses = [
            NotificationHistoryResponse.model_validate(h) for h in history
        ]

        page = skip // limit + 1
        total_pages = (total + limit - 1) // limit

        return ApiListResponse(
            success=True,
            data=history_responses,
            error=None,
            metadata=ApiMetadata(
                request_id=request_id,
                api_version=settings.api_version,
                timestamp=datetime.now(timezone.utc),
            ),
            pagination=PaginationMetadata(
                page=page,
                page_size=limit,
                total=total,
                total_pages=total_pages,
            ),
        )
    except Exception as e:
        logger.error(f"Error getting delivery history: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get delivery history")


@router.get(
    "/preferences",
    response_model=ApiResponse,
    summary="Get notification preferences",
    description="Get the current user's notification preferences",
)
async def get_preferences(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ApiResponse:
    """
    Get notification preferences for the current user.

    Returns:
    - User's notification preferences

    Requirements: 5.1, 5.2, 5.3, 5.4, 5.5
    """
    request_id = generate_request_id()
    try:
        notification_manager = NotificationManager(db)

        # Get preferences
        preferences = await notification_manager.getPreferences(current_user.id)

        if not preferences:
            raise HTTPException(status_code=404, detail="Preferences not found")

        # Convert to response schema
        pref_response = NotificationPreferenceResponse.model_validate(preferences)

        return ApiResponse(
            success=True,
            data=pref_response,
            error=None,
            metadata=ApiMetadata(
                request_id=request_id,
                api_version=settings.api_version,
                timestamp=datetime.now(timezone.utc),
            ),
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting preferences: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get preferences")


@router.put(
    "/preferences",
    response_model=ApiResponse,
    summary="Update notification preferences",
    description="Update the current user's notification preferences",
)
async def update_preferences(
    preferences_data: NotificationPreferenceUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ApiResponse:
    """
    Update notification preferences for the current user.

    Request Body:
    - enabled: Enable/disable notifications
    - channels: List of enabled channels (push, email, sms, in_app)
    - quiet_hours_start: Quiet hours start time (HH:MM format)
    - quiet_hours_end: Quiet hours end time (HH:MM format)
    - notification_types: Notification type preferences
    - frequency: Notification frequency (immediate, hourly, daily, weekly)
    - timezone: User timezone
    - language: Notification language

    Returns:
    - Updated preferences

    Requirements: 5.1, 5.2, 5.3, 5.4, 5.5
    """
    request_id = generate_request_id()
    try:
        notification_manager = NotificationManager(db)

        # Update preferences
        preferences = await notification_manager.updatePreferences(
            current_user.id,
            preferences_data,
        )

        # Commit changes
        await db.commit()

        # Convert to response schema
        pref_response = NotificationPreferenceResponse.model_validate(preferences)

        return ApiResponse(
            success=True,
            data=pref_response,
            error=None,
            metadata=ApiMetadata(
                request_id=request_id,
                api_version=settings.api_version,
                timestamp=datetime.now(timezone.utc),
            ),
        )
    except ValueError as e:
        logger.warning(f"Validation error updating preferences: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error updating preferences: {str(e)}")
        await db.rollback()
        raise HTTPException(status_code=500, detail="Failed to update preferences")


@router.get(
    "/history/count",
    response_model=ApiResponse,
    summary="Count notification history",
    description="Get count of notifications for the current user",
)
async def count_notification_history(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    notification_type: Optional[str] = Query(None, description="Filter by notification type"),
    status: Optional[str] = Query(None, description="Filter by notification status"),
) -> ApiResponse:
    """
    Get count of notifications for the current user.

    Query Parameters:
    - notification_type: Filter by notification type (optional)
    - status: Filter by notification status (optional)

    Returns:
    - Count of notifications

    Requirements: 6.1, 6.2, 6.3, 6.4, 6.5
    """
    request_id = generate_request_id()
    try:
        notification_manager = NotificationManager(db)

        # Get count
        count = await notification_manager.countNotificationHistory(
            user_id=current_user.id,
            notification_type=notification_type,
            status=status,
        )

        return ApiResponse(
            success=True,
            data={"count": count},
            error=None,
            metadata=ApiMetadata(
                request_id=request_id,
                api_version=settings.api_version,
                timestamp=datetime.now(timezone.utc),
            ),
        )
    except Exception as e:
        logger.error(f"Error counting notification history: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to count notification history")


@router.get(
    "/delivery-history/count",
    response_model=ApiResponse,
    summary="Count delivery history",
    description="Get count of delivery history records for the current user",
)
async def count_delivery_history(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    channel: Optional[str] = Query(None, description="Filter by channel"),
    delivery_status: Optional[str] = Query(None, description="Filter by delivery status"),
) -> ApiResponse:
    """
    Get count of delivery history records for the current user.

    Query Parameters:
    - channel: Filter by channel (optional)
    - delivery_status: Filter by delivery status (optional)

    Returns:
    - Count of delivery history records

    Requirements: 6.1, 6.2, 6.3, 6.4, 6.5
    """
    request_id = generate_request_id()
    try:
        notification_manager = NotificationManager(db)

        # Get count
        count = await notification_manager.countNotificationDeliveryHistory(
            user_id=current_user.id,
            channel=channel,
            delivery_status=delivery_status,
        )

        return ApiResponse(
            success=True,
            data={"count": count},
            error=None,
            metadata=ApiMetadata(
                request_id=request_id,
                api_version=settings.api_version,
                timestamp=datetime.now(timezone.utc),
            ),
        )
    except Exception as e:
        logger.error(f"Error counting delivery history: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to count delivery history")


@router.post(
    "/{notification_id}/snooze",
    response_model=ApiResponse,
    summary="Snooze a notification",
    description="Snooze a notification to be resent later",
)
async def snooze_notification(
    notification_id: UUID,
    snooze_data: dict,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ApiResponse:
    """
    Snooze a notification to be resent later.

    Request Body:
    - duration_minutes: Duration to snooze in minutes (required, >= 1)

    Returns:
    - Updated notification

    Requirements: 4.1, 4.2, 4.3, 4.4, 4.5
    """
    request_id = generate_request_id()
    try:
        from app.schemas.notification import NotificationSnooze

        # Validate snooze data
        duration_minutes = snooze_data.get("duration_minutes")
        if not duration_minutes or duration_minutes < 1:
            raise HTTPException(status_code=400, detail="duration_minutes must be >= 1")

        snooze_obj = NotificationSnooze(duration_minutes=duration_minutes)
        notification_manager = NotificationManager(db)

        # Snooze notification
        snoozed = await notification_manager.snoozeNotification(
            current_user.id,
            notification_id,
            snooze_obj,
        )

        if not snoozed:
            raise HTTPException(status_code=404, detail="Notification not found")

        # Commit changes
        await db.commit()

        # Convert to response schema
        notification_response = NotificationResponse.model_validate(snoozed)

        return ApiResponse(
            success=True,
            data=notification_response,
            error=None,
            metadata=ApiMetadata(
                request_id=request_id,
                api_version=settings.api_version,
                timestamp=datetime.now(timezone.utc),
            ),
        )
    except HTTPException:
        raise
    except ValueError as e:
        logger.warning(f"Validation error snoozing notification: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error snoozing notification: {str(e)}")
        await db.rollback()
        raise HTTPException(status_code=500, detail="Failed to snooze notification")


@router.post(
    "/{notification_id}/action",
    response_model=ApiResponse,
    summary="Handle notification action",
    description="Handle a notification action button click",
)
async def handle_notification_action(
    notification_id: UUID,
    action_data: dict,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ApiResponse:
    """
    Handle a notification action button click.

    Request Body:
    - action: Action to perform (e.g., 'complete_task', 'snooze_notification', 'view_task')
    - action_data: Data for the action (optional)

    Returns:
    - Result of the action

    Requirements: 9.1, 9.2, 9.3, 9.4, 9.5
    """
    request_id = generate_request_id()
    try:
        action = action_data.get("action")
        if not action:
            raise HTTPException(status_code=400, detail="action is required")

        action_params = action_data.get("action_data", {})

        notification_manager = NotificationManager(db)

        # Handle action
        result = await notification_manager.handle_notification_action(
            current_user.id,
            notification_id,
            action,
            action_params,
        )

        if not result.get("success"):
            # Return 404 if notification not found, 400 for other errors
            error_msg = result.get("error", "Action failed")
            status_code = 404 if "not found" in error_msg.lower() else 400
            raise HTTPException(status_code=status_code, detail=error_msg)

        # Commit changes if needed
        await db.commit()

        return ApiResponse(
            success=True,
            data=result,
            error=None,
            metadata=ApiMetadata(
                request_id=request_id,
                api_version=settings.api_version,
                timestamp=datetime.now(timezone.utc),
            ),
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error handling notification action: {str(e)}")
        await db.rollback()
        raise HTTPException(status_code=500, detail="Failed to handle notification action")
