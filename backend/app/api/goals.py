"""Goals API routes"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.goal import (
    GoalCreate,
    GoalUpdate,
    GoalResponse,
    GoalListResponse,
    GoalHierarchyResponse,
)
from app.schemas.share import (
    ShareCreate,
    ShareResponse,
    SharedGoalResponse,
)
from app.services.goal_service import GoalService
from app.services.share_service import ShareService
from app.utils.response import (
    generate_request_id,
    success_response,
    error_response,
    list_response,
)
from app.utils.logger import Logger

logger = Logger(__name__)

router = APIRouter(tags=["goals"])


@router.post(
    "",
    status_code=201,
    summary="Create a new goal",
    description="Create a new goal for the authenticated user",
    response_model=dict,
)
async def create_goal(
    goal_data: GoalCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Create a new goal.

    Requirements: 1.1, 1.2, 1.3, 1.4, 1.5

    - Validate goal input
    - Create goal with unique ID and timestamp
    - Set default status to "active"
    - Return created goal
    """
    request_id = generate_request_id()

    try:
        # Create goal service
        goal_service = GoalService(db)

        # Create goal
        goal = await goal_service.create_goal(
            user_id=current_user.id,
            goal_data=goal_data,
        )

        # Log successful creation
        logger.info(
            "Goal created successfully",
            metadata={"goal_id": str(goal.id), "user_id": str(current_user.id)},
        )

        # Return response
        response_data = GoalResponse.model_validate(goal)
        return success_response(
            data=response_data.model_dump(),
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Validation error
        error_msg = str(e)
        logger.warning(
            "Goal creation validation failed",
            metadata={"error": error_msg, "user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=400,
            detail=error_response(
                code="VALIDATION_ERROR",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except Exception as e:
        # Unexpected error
        logger.error(
            "Goal creation failed",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to create goal",
                request_id=request_id,
            ).model_dump(),
        )


@router.get(
    "",
    status_code=200,
    summary="List user's goals",
    description="Get a paginated list of the authenticated user's goals with optional filtering",
    response_model=dict,
)
async def list_goals(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    status: str = Query(None, description="Filter by status: active, completed, archived, abandoned"),
    category: str = Query(None, description="Filter by category"),
    priority: str = Query(None, description="Filter by priority: high, medium, low"),
):
    """
    List user's goals with optional filtering.

    Requirements: 2.1, 2.2, 2.3, 2.4, 2.5

    - Return all goals for the user
    - Support filtering by status, category, priority
    - Support pagination
    - Sort by priority and deadline
    """
    request_id = generate_request_id()

    try:
        # Create goal service
        goal_service = GoalService(db)

        # Calculate skip
        skip = (page - 1) * page_size

        # Get goals
        goals = await goal_service.get_user_goals(
            user_id=current_user.id,
            skip=skip,
            limit=page_size,
            status=status,
            category=category,
            priority=priority,
        )

        # Get total count
        total = await goal_service.count_user_goals(
            user_id=current_user.id,
            status=status,
            category=category,
        )

        # Convert to response
        goals_data = [GoalListResponse.model_validate(goal).model_dump() for goal in goals]

        # Return response
        return list_response(
            data=goals_data,
            request_id=request_id,
            page=page,
            page_size=page_size,
            total=total,
        ).model_dump()

    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to list goals",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to list goals",
                request_id=request_id,
            ).model_dump(),
        )


@router.get(
    "/{goal_id}",
    status_code=200,
    summary="Get goal details",
    description="Get detailed information about a specific goal",
    response_model=dict,
)
async def get_goal(
    goal_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Get goal details.

    Requirements: 2.1, 2.2

    - Return goal details
    - Include related goals (parent and children)
    """
    request_id = generate_request_id()

    try:
        # Create goal service
        goal_service = GoalService(db)

        # Get goal
        goal = await goal_service.get_goal(
            user_id=current_user.id,
            goal_id=goal_id,
        )

        if not goal:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Goal not found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Get goal hierarchy
        hierarchy = await goal_service.get_goal_hierarchy(
            user_id=current_user.id,
            goal_id=goal_id,
        )

        # Convert to response
        goal_response = GoalResponse.model_validate(goal)
        parent_chain = [GoalResponse.model_validate(g).model_dump() for g in hierarchy.get("parent_chain", [])]
        children = [GoalResponse.model_validate(g).model_dump() for g in hierarchy.get("children", [])]

        response_data = {
            "goal": goal_response.model_dump(),
            "parent_chain": parent_chain,
            "children": children,
        }

        # Return response
        return success_response(
            data=response_data,
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Authorization error
        error_msg = str(e)
        logger.warning(
            "Goal access denied",
            metadata={"goal_id": str(goal_id), "user_id": str(current_user.id), "error": error_msg},
        )
        raise HTTPException(
            status_code=403,
            detail=error_response(
                code="FORBIDDEN",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to get goal",
            error=e,
            metadata={"goal_id": str(goal_id), "user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to get goal",
                request_id=request_id,
            ).model_dump(),
        )


@router.put(
    "/{goal_id}",
    status_code=200,
    summary="Update a goal",
    description="Update an existing goal",
    response_model=dict,
)
async def update_goal(
    goal_id: UUID,
    goal_data: GoalUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Update a goal.

    Requirements: 3.1, 3.2, 3.3, 3.4, 3.5

    - Validate goal exists and belongs to user
    - Validate updates
    - Record update timestamp
    - Return updated goal
    """
    request_id = generate_request_id()

    try:
        # Create goal service
        goal_service = GoalService(db)

        # Update goal
        goal = await goal_service.update_goal(
            user_id=current_user.id,
            goal_id=goal_id,
            goal_data=goal_data,
        )

        if not goal:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Goal not found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Log successful update
        logger.info(
            "Goal updated successfully",
            metadata={"goal_id": str(goal.id), "user_id": str(current_user.id)},
        )

        # Return response
        response_data = GoalResponse.model_validate(goal)
        return success_response(
            data=response_data.model_dump(),
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Validation or authorization error
        error_msg = str(e)
        logger.warning(
            "Goal update failed",
            metadata={"goal_id": str(goal_id), "user_id": str(current_user.id), "error": error_msg},
        )
        raise HTTPException(
            status_code=400 if "validation" in error_msg.lower() else 403,
            detail=error_response(
                code="VALIDATION_ERROR" if "validation" in error_msg.lower() else "FORBIDDEN",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to update goal",
            error=e,
            metadata={"goal_id": str(goal_id), "user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to update goal",
                request_id=request_id,
            ).model_dump(),
        )


@router.delete(
    "/{goal_id}",
    status_code=204,
    summary="Delete a goal",
    description="Soft delete a goal (mark as deleted, preserve data)",
)
async def delete_goal(
    goal_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Soft delete a goal.

    Requirements: 4.1, 4.2, 4.3, 4.4, 4.5

    - Soft delete goal (mark as deleted, not remove from database)
    - Record deletion timestamp
    - Prevent from appearing in normal goal lists
    - Preserve associated plans and tasks
    """
    request_id = generate_request_id()

    try:
        # Create goal service
        goal_service = GoalService(db)

        # Delete goal
        success = await goal_service.delete_goal(
            user_id=current_user.id,
            goal_id=goal_id,
        )

        if not success:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Goal not found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Log successful deletion
        logger.info(
            "Goal deleted successfully",
            metadata={"goal_id": str(goal_id), "user_id": str(current_user.id)},
        )

        # Return 204 No Content
        return None

    except ValueError as e:
        # Authorization error
        error_msg = str(e)
        logger.warning(
            "Goal deletion denied",
            metadata={"goal_id": str(goal_id), "user_id": str(current_user.id), "error": error_msg},
        )
        raise HTTPException(
            status_code=403,
            detail=error_response(
                code="FORBIDDEN",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to delete goal",
            error=e,
            metadata={"goal_id": str(goal_id), "user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to delete goal",
                request_id=request_id,
            ).model_dump(),
        )


@router.post(
    "/{goal_id}/archive",
    status_code=200,
    summary="Archive a goal",
    description="Move a goal to archived status",
    response_model=dict,
)
async def archive_goal(
    goal_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Archive a goal.

    Requirements: 8.1, 8.2, 8.3, 8.4, 8.5

    - Move goal to archived status
    - Preserve all data
    - Exclude from active goal lists
    """
    request_id = generate_request_id()

    try:
        # Create goal service
        goal_service = GoalService(db)

        # Archive goal
        goal = await goal_service.archive_goal(
            user_id=current_user.id,
            goal_id=goal_id,
        )

        if not goal:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Goal not found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Log successful archival
        logger.info(
            "Goal archived successfully",
            metadata={"goal_id": str(goal.id), "user_id": str(current_user.id)},
        )

        # Return response
        response_data = GoalResponse.model_validate(goal)
        return success_response(
            data=response_data.model_dump(),
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Authorization error
        error_msg = str(e)
        logger.warning(
            "Goal archival denied",
            metadata={"goal_id": str(goal_id), "user_id": str(current_user.id), "error": error_msg},
        )
        raise HTTPException(
            status_code=403,
            detail=error_response(
                code="FORBIDDEN",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to archive goal",
            error=e,
            metadata={"goal_id": str(goal_id), "user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to archive goal",
                request_id=request_id,
            ).model_dump(),
        )


@router.get(
    "/search",
    status_code=200,
    summary="Search goals",
    description="Search goals by title and description",
    response_model=dict,
)
async def search_goals(
    q: str = Query(..., min_length=1, description="Search query"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
):
    """
    Search goals by title and description.

    Requirements: 7.1, 7.2, 7.3, 7.4, 7.5

    - Search goals by title and description
    - Support partial text matching
    - Return results sorted by relevance
    - Support pagination
    """
    request_id = generate_request_id()

    try:
        # Create goal service
        goal_service = GoalService(db)

        # Calculate skip
        skip = (page - 1) * page_size

        # Search goals
        goals = await goal_service.search_goals(
            user_id=current_user.id,
            query=q,
            skip=skip,
            limit=page_size,
        )

        # Get total count
        total = await goal_service.goal_repo.count_search_results(
            user_id=current_user.id,
            query=q,
        )

        # Convert to response
        goals_data = [GoalListResponse.model_validate(goal).model_dump() for goal in goals]

        # Log search
        logger.info(
            "Goals searched",
            metadata={
                "query": q,
                "results_count": len(goals_data),
                "user_id": str(current_user.id),
            },
        )

        # Return response
        return list_response(
            data=goals_data,
            request_id=request_id,
            page=page,
            page_size=page_size,
            total=total,
        ).model_dump()

    except ValueError as e:
        # Validation error
        error_msg = str(e)
        logger.warning(
            "Goal search validation failed",
            metadata={"query": q, "error": error_msg, "user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=400,
            detail=error_response(
                code="VALIDATION_ERROR",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except Exception as e:
        # Unexpected error
        logger.error(
            "Goal search failed",
            error=e,
            metadata={"query": q, "user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to search goals",
                request_id=request_id,
            ).model_dump(),
        )


@router.get(
    "/tags/{tag}",
    status_code=200,
    summary="Get goals by tag",
    description="Get goals filtered by a specific tag",
    response_model=dict,
)
async def get_goals_by_tag(
    tag: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
):
    """
    Get goals by tag.

    Requirements: 7.5

    - Get goals with the specified tag
    - Support pagination
    - Return sorted by creation date
    """
    request_id = generate_request_id()

    try:
        # Create goal service
        goal_service = GoalService(db)

        # Calculate skip
        skip = (page - 1) * page_size

        # Get goals by tag
        goals = await goal_service.get_goals_by_tag(
            user_id=current_user.id,
            tag=tag,
            skip=skip,
            limit=page_size,
        )

        # Get total count
        total = await goal_service.goal_repo.count_goals_by_tag(
            user_id=current_user.id,
            tag=tag,
        )

        # Convert to response
        goals_data = [GoalListResponse.model_validate(goal).model_dump() for goal in goals]

        # Log tag filter
        logger.info(
            "Goals filtered by tag",
            metadata={
                "tag": tag,
                "results_count": len(goals_data),
                "user_id": str(current_user.id),
            },
        )

        # Return response
        return list_response(
            data=goals_data,
            request_id=request_id,
            page=page,
            page_size=page_size,
            total=total,
        ).model_dump()

    except ValueError as e:
        # Validation error
        error_msg = str(e)
        logger.warning(
            "Goal tag filter validation failed",
            metadata={"tag": tag, "error": error_msg, "user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=400,
            detail=error_response(
                code="VALIDATION_ERROR",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except Exception as e:
        # Unexpected error
        logger.error(
            "Goal tag filter failed",
            error=e,
            metadata={"tag": tag, "user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to get goals by tag",
                request_id=request_id,
            ).model_dump(),
        )



@router.post(
    "/{goal_id}/share",
    status_code=201,
    summary="Create a goal share",
    description="Create a share link for a goal with specified permissions",
    response_model=dict,
)
async def share_goal(
    goal_id: UUID,
    share_data: ShareCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Create a goal share.

    Requirements: 10.1, 10.2

    - Create share link with unique token
    - Set permissions (read or read-write)
    - Optional expiration date
    - Return share details with token
    """
    request_id = generate_request_id()

    try:
        # Create share service
        share_service = ShareService(db)

        # Share goal
        share = await share_service.share_goal(
            goal_id=goal_id,
            user_id=current_user.id,
            permissions=share_data.permissions,
            shared_with_user_id=share_data.shared_with_user_id,
            expires_in_days=share_data.expires_in_days,
        )

        # Log successful share creation
        logger.info(
            "Goal shared successfully",
            metadata={
                "goal_id": str(goal_id),
                "share_id": str(share.id),
                "user_id": str(current_user.id),
                "permissions": share_data.permissions,
            },
        )

        # Return response
        response_data = ShareResponse.model_validate(share)
        return success_response(
            data=response_data.model_dump(),
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Validation or authorization error
        error_msg = str(e)
        logger.warning(
            "Goal share creation failed",
            metadata={
                "goal_id": str(goal_id),
                "user_id": str(current_user.id),
                "error": error_msg,
            },
        )
        raise HTTPException(
            status_code=400 if "invalid" in error_msg.lower() else 403,
            detail=error_response(
                code="VALIDATION_ERROR" if "invalid" in error_msg.lower() else "FORBIDDEN",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to share goal",
            error=e,
            metadata={"goal_id": str(goal_id), "user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to share goal",
                request_id=request_id,
            ).model_dump(),
        )


@router.get(
    "/shared/{share_token}",
    status_code=200,
    summary="Access a shared goal",
    description="Access a goal using a share token",
    response_model=dict,
)
async def get_shared_goal(
    share_token: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Access a shared goal.

    Requirements: 10.3

    - Retrieve goal using share token
    - Enforce permission restrictions
    - Check share expiration
    - Return goal details
    """
    request_id = generate_request_id()

    try:
        # Create share service
        share_service = ShareService(db)

        # Get shared goal
        goal = await share_service.get_shared_goal(share_token)

        if not goal:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Shared goal not found or share has expired",
                    request_id=request_id,
                ).model_dump(),
            )

        # Log access
        logger.info(
            "Shared goal accessed",
            metadata={
                "goal_id": str(goal.id),
                "share_token": share_token[:10] + "...",
            },
        )

        # Return response
        response_data = SharedGoalResponse.model_validate(goal)
        return success_response(
            data=response_data.model_dump(),
            request_id=request_id,
        ).model_dump()

    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to access shared goal",
            error=e,
            metadata={"share_token": share_token[:10] + "..."},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to access shared goal",
                request_id=request_id,
            ).model_dump(),
        )


@router.post(
    "/{goal_id}/plans",
    status_code=201,
    summary="Generate a plan from a goal",
    description="Generate an AI-powered plan from a goal with Opik tracking",
    response_model=dict,
)
async def generate_plan_from_goal(
    goal_id: UUID,
    request_data: dict = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Generate a plan from a goal.

    Requirements: 1.1, 1.2, 1.3, 1.4, 1.5

    - Call AI model with goal details
    - Structure plan with tasks and milestones
    - Store plan with unique ID and timestamp
    - Include estimated duration
    - Include difficulty level assessment
    - Track with Opik
    """
    request_id = generate_request_id()

    try:
        # Get goal
        goal_service = GoalService(db)
        goal = await goal_service.get_goal(
            user_id=current_user.id,
            goal_id=goal_id,
        )

        if not goal:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Goal not found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Parse request data
        duration_days = 90
        difficulty = "medium"
        if request_data:
            duration_days = request_data.get("duration_days", 90)
            difficulty = request_data.get("difficulty", "medium")

        # Create plan service
        from app.core.gemini_client import GeminiClient
        from app.services.plan_service import PlanService
        
        gemini_client = GeminiClient(api_key="")  # API key from config
        plan_service = PlanService(gemini_client, db)

        # Generate plan with Opik tracking
        plan = await plan_service.generate_plan(
            goal_id=str(goal_id),
            user_id=str(current_user.id),
            goal_title=goal.title,
            goal_description=goal.description or "",
            duration_days=duration_days,
            difficulty=difficulty,
        )

        # Log successful generation
        logger.info(
            "Plan generated successfully",
            metadata={
                "plan_id": plan.get("id"),
                "goal_id": str(goal_id),
                "user_id": str(current_user.id),
            },
        )

        # Return response
        return success_response(
            data=plan,
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Validation error
        error_msg = str(e)
        logger.warning(
            "Plan generation validation failed",
            metadata={
                "goal_id": str(goal_id),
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

    except Exception as e:
        # Unexpected error
        logger.error(
            "Plan generation failed",
            error=e,
            metadata={
                "goal_id": str(goal_id),
                "user_id": str(current_user.id),
            },
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to generate plan",
                request_id=request_id,
            ).model_dump(),
        )



