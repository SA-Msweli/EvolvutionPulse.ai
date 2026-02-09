"""Templates API routes"""

from uuid import UUID
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.template import (
    TemplateResponse,
    TemplateListResponse,
    CreateTemplateRequest,
    PersonalizeTemplateRequest,
)
from app.services.template_manager import TemplateManager
from app.utils.response import (
    generate_request_id,
    success_response,
    error_response,
    list_response,
)
from app.utils.logger import Logger

logger = Logger(__name__)

router = APIRouter(tags=["templates"])


@router.get(
    "",
    status_code=200,
    summary="List all templates",
    description="Get list of all available plan templates",
    response_model=dict,
)
async def list_templates(
    category: Optional[str] = Query(None, description="Filter by category"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    List all available templates.

    Requirements: 3.1, 3.2

    - Return list of templates
    - Support filtering by category
    - Include template metadata
    """
    request_id = generate_request_id()

    try:
        # Create template manager
        template_manager = TemplateManager(db)

        # Get all templates
        templates = template_manager.list_templates()

        # Filter by category if provided
        if category:
            templates = [t for t in templates if t["category"] == category]

        # Convert to response
        templates_data = [
            TemplateListResponse.model_validate(t).model_dump() for t in templates
        ]

        # Return response
        return list_response(
            data=templates_data,
            request_id=request_id,
            page=1,
            page_size=len(templates_data),
            total=len(templates_data),
        ).model_dump()

    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to list templates",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to list templates",
                request_id=request_id,
            ).model_dump(),
        )


@router.get(
    "/{template_id}",
    status_code=200,
    summary="Get template details",
    description="Get detailed information about a specific template",
    response_model=dict,
)
async def get_template(
    template_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Get template details.

    Requirements: 3.1, 3.2

    - Return template details
    - Include all tasks and milestones
    """
    request_id = generate_request_id()

    try:
        # Create template manager
        template_manager = TemplateManager(db)

        # Get all templates
        templates = template_manager.list_templates()

        # Find template by ID
        template = None
        for t in templates:
            if t["id"] == template_id:
                # Get full template details
                category = t["category"]
                full_template = template_manager.get_template(category)
                if full_template and full_template["id"] == template_id:
                    template = full_template
                break

        if not template:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Template not found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Convert to response
        template_response = TemplateResponse.model_validate(template)

        # Return response
        return success_response(
            data=template_response.model_dump(),
            request_id=request_id,
        ).model_dump()

    except HTTPException:
        raise
    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to get template",
            error=e,
            metadata={
                "template_id": template_id,
                "user_id": str(current_user.id),
            },
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to get template",
                request_id=request_id,
            ).model_dump(),
        )


@router.post(
    "",
    status_code=201,
    summary="Create a custom template",
    description="Create a new custom plan template",
    response_model=dict,
)
async def create_template(
    template_data: CreateTemplateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Create a custom template.

    Requirements: 3.4, 3.5

    - Validate template input
    - Create template with unique ID
    - Store template for future use
    - Track template usage and effectiveness
    """
    request_id = generate_request_id()

    try:
        # Create template manager
        template_manager = TemplateManager(db)

        # Create template
        template = template_manager.create_template(
            category=template_data.category,
            name=template_data.name,
            description=template_data.description,
            tasks=[t.model_dump() for t in template_data.tasks],
            milestones=[m.model_dump() for m in template_data.milestones]
            if template_data.milestones
            else None,
            estimated_duration_days=template_data.estimated_duration_days,
            difficulty_level=template_data.difficulty_level,
        )

        # Log successful creation
        logger.info(
            "Template created successfully",
            metadata={
                "template_id": template.get("id"),
                "category": template_data.category,
                "user_id": str(current_user.id),
            },
        )

        # Convert to response
        template_response = TemplateResponse.model_validate(template)

        # Return response
        return success_response(
            data=template_response.model_dump(),
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Validation error
        error_msg = str(e)
        logger.warning(
            "Template creation validation failed",
            metadata={
                "error": error_msg,
                "user_id": str(current_user.id),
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
            "Failed to create template",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to create template",
                request_id=request_id,
            ).model_dump(),
        )


@router.post(
    "/{template_id}/personalize",
    status_code=200,
    summary="Personalize a template",
    description="Personalize a template based on user preferences",
    response_model=dict,
)
async def personalize_template(
    template_id: str,
    preferences: PersonalizeTemplateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Personalize a template.

    Requirements: 3.3, 3.5

    - Apply personalization preferences
    - Adjust duration based on multiplier
    - Adjust difficulty level
    - Skip or add tasks
    - Reorder tasks
    """
    request_id = generate_request_id()

    try:
        # Create template manager
        template_manager = TemplateManager(db)

        # Get all templates
        templates = template_manager.list_templates()

        # Find template by ID
        template = None
        for t in templates:
            if t["id"] == template_id:
                # Get full template details
                category = t["category"]
                full_template = template_manager.get_template(category)
                if full_template and full_template["id"] == template_id:
                    template = full_template
                break

        if not template:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Template not found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Personalize template
        personalized_plan = template_manager.personalize(
            template=template,
            preferences=preferences.model_dump(exclude_unset=True),
        )

        # Log successful personalization
        logger.info(
            "Template personalized successfully",
            metadata={
                "template_id": template_id,
                "user_id": str(current_user.id),
            },
        )

        # Return response
        return success_response(
            data=personalized_plan,
            request_id=request_id,
        ).model_dump()

    except HTTPException:
        raise
    except ValueError as e:
        # Validation error
        error_msg = str(e)
        logger.warning(
            "Template personalization validation failed",
            metadata={
                "template_id": template_id,
                "error": error_msg,
                "user_id": str(current_user.id),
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
            "Failed to personalize template",
            error=e,
            metadata={
                "template_id": template_id,
                "user_id": str(current_user.id),
            },
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to personalize template",
                request_id=request_id,
            ).model_dump(),
        )
