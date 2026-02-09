"""Goal repository for database operations on goals"""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.goal import Goal


class GoalRepository:
    """Repository for goal database operations"""

    def __init__(self, db: AsyncSession):
        """Initialize repository with database session"""
        self.db = db

    async def create_goal(
        self,
        user_id: UUID,
        title: str,
        description: Optional[str] = None,
        category: Optional[str] = None,
        priority: str = "medium",
        deadline: Optional[datetime] = None,
        parent_goal_id: Optional[UUID] = None,
        tags: Optional[list[str]] = None,
    ) -> Goal:
        """Create a new goal"""
        goal = Goal(
            user_id=user_id,
            title=title,
            description=description,
            category=category,
            priority=priority,
            deadline=deadline,
            parent_goal_id=parent_goal_id,
            tags=tags or [],
            status="active",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        self.db.add(goal)
        await self.db.flush()
        return goal

    async def get_goal_by_id(self, goal_id: UUID) -> Optional[Goal]:
        """Get goal by ID (excludes deleted goals)"""
        stmt = select(Goal).where(
            and_(
                Goal.id == goal_id,
                Goal.deleted_at.is_(None),
            )
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_user_goals(
        self,
        user_id: UUID,
        skip: int = 0,
        limit: int = 20,
        status: Optional[str] = None,
        category: Optional[str] = None,
        priority: Optional[str] = None,
    ) -> list[Goal]:
        """Get user's goals with optional filtering"""
        conditions = [
            Goal.user_id == user_id,
            Goal.deleted_at.is_(None),
        ]

        if status:
            conditions.append(Goal.status == status)
        if category:
            conditions.append(Goal.category == category)
        if priority:
            conditions.append(Goal.priority == priority)

        stmt = (
            select(Goal)
            .where(and_(*conditions))
            .order_by(Goal.priority.desc(), Goal.deadline.asc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def count_user_goals(
        self,
        user_id: UUID,
        status: Optional[str] = None,
        category: Optional[str] = None,
    ) -> int:
        """Count user's goals with optional filtering"""
        conditions = [
            Goal.user_id == user_id,
            Goal.deleted_at.is_(None),
        ]

        if status:
            conditions.append(Goal.status == status)
        if category:
            conditions.append(Goal.category == category)

        stmt = select(Goal).where(and_(*conditions))
        result = await self.db.execute(stmt)
        return len(result.scalars().all())

    async def update_goal(
        self,
        goal_id: UUID,
        updates: dict,
    ) -> Optional[Goal]:
        """Update goal fields"""
        goal = await self.get_goal_by_id(goal_id)
        if not goal:
            return None

        # Update allowed fields
        allowed_fields = {
            "title",
            "description",
            "category",
            "status",
            "priority",
            "deadline",
            "parent_goal_id",
            "tags",
            "completed_at",
        }

        for field, value in updates.items():
            if field in allowed_fields:
                setattr(goal, field, value)

        goal.updated_at = datetime.now(timezone.utc)
        await self.db.flush()
        
        # Refresh the object to ensure it's synchronized with the database
        await self.db.refresh(goal)
        
        return goal

    async def delete_goal(self, goal_id: UUID) -> bool:
        """Soft delete a goal"""
        goal = await self.get_goal_by_id(goal_id)
        if not goal:
            return False

        goal.deleted_at = datetime.now(timezone.utc)
        goal.updated_at = datetime.now(timezone.utc)
        await self.db.flush()
        return True

    async def search_goals(
        self,
        user_id: UUID,
        query: str,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Goal]:
        """Search goals by title or description"""
        # Simple text search - can be enhanced with full-text search later
        search_term = f"%{query}%"
        stmt = (
            select(Goal)
            .where(
                and_(
                    Goal.user_id == user_id,
                    Goal.deleted_at.is_(None),
                    or_(
                        Goal.title.ilike(search_term),
                        Goal.description.ilike(search_term),
                    ),
                )
            )
            .order_by(Goal.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def get_goals_by_tag(
        self,
        user_id: UUID,
        tag: str,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Goal]:
        """Get goals by tag (case-insensitive)"""
        from sqlalchemy import func, text, or_
        
        # Create a case-insensitive search by checking each tag
        # We'll use a raw SQL approach with ILIKE for array elements
        stmt = (
            select(Goal)
            .where(
                and_(
                    Goal.user_id == user_id,
                    Goal.deleted_at.is_(None),
                    text(f"EXISTS (SELECT 1 FROM unnest(goals.tags) AS t WHERE LOWER(t) = LOWER(:tag))").bindparams(tag=tag),
                )
            )
            .order_by(Goal.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def get_goal_with_deleted(self, goal_id: UUID) -> Optional[Goal]:
        """Get goal by ID including deleted goals (for admin purposes)"""
        stmt = select(Goal).where(Goal.id == goal_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def count_search_results(
        self,
        user_id: UUID,
        query: str,
    ) -> int:
        """Count search results for a query"""
        search_term = f"%{query}%"
        stmt = select(Goal).where(
            and_(
                Goal.user_id == user_id,
                Goal.deleted_at.is_(None),
                or_(
                    Goal.title.ilike(search_term),
                    Goal.description.ilike(search_term),
                ),
            )
        )
        result = await self.db.execute(stmt)
        return len(result.scalars().all())

    async def count_goals_by_tag(
        self,
        user_id: UUID,
        tag: str,
    ) -> int:
        """Count goals with a specific tag (case-insensitive)"""
        from sqlalchemy import text
        
        stmt = select(Goal).where(
            and_(
                Goal.user_id == user_id,
                Goal.deleted_at.is_(None),
                text(f"EXISTS (SELECT 1 FROM unnest(goals.tags) AS t WHERE LOWER(t) = LOWER(:tag))").bindparams(tag=tag),
            )
        )
        result = await self.db.execute(stmt)
        return len(result.scalars().all())

    async def get_child_goals(
        self,
        user_id: UUID,
        parent_goal_id: UUID,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Goal]:
        """Get all child goals for a parent goal"""
        stmt = (
            select(Goal)
            .where(
                and_(
                    Goal.user_id == user_id,
                    Goal.parent_goal_id == parent_goal_id,
                    Goal.deleted_at.is_(None),
                )
            )
            .order_by(Goal.priority.desc(), Goal.deadline.asc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def count_child_goals(
        self,
        user_id: UUID,
        parent_goal_id: UUID,
    ) -> int:
        """Count child goals for a parent goal"""
        stmt = select(Goal).where(
            and_(
                Goal.user_id == user_id,
                Goal.parent_goal_id == parent_goal_id,
                Goal.deleted_at.is_(None),
            )
        )
        result = await self.db.execute(stmt)
        return len(result.scalars().all())

    async def get_parent_goal(
        self,
        user_id: UUID,
        goal_id: UUID,
    ) -> Optional[Goal]:
        """Get the parent goal for a given goal"""
        # First get the goal to find its parent_goal_id
        goal = await self.get_goal_by_id(goal_id)
        if not goal or not goal.parent_goal_id:
            return None

        # Then get the parent goal
        stmt = select(Goal).where(
            and_(
                Goal.id == goal.parent_goal_id,
                Goal.user_id == user_id,
                Goal.deleted_at.is_(None),
            )
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_goal_hierarchy(
        self,
        user_id: UUID,
        goal_id: UUID,
    ) -> dict:
        """Get the complete hierarchy for a goal (parent chain and children)"""
        goal = await self.get_goal_by_id(goal_id)
        if not goal or goal.user_id != user_id:
            return {}

        # Get parent chain (all ancestors)
        parent_chain = []
        current_goal = goal
        while current_goal.parent_goal_id:
            parent = await self.get_goal_by_id(current_goal.parent_goal_id)
            if not parent or parent.user_id != user_id:
                break
            parent_chain.insert(0, parent)
            current_goal = parent

        # Get all children (direct children only, not recursive)
        children = await self.get_child_goals(user_id, goal_id, skip=0, limit=100)

        return {
            "goal": goal,
            "parent_chain": parent_chain,
            "children": children,
        }

    async def get_all_descendants(
        self,
        user_id: UUID,
        goal_id: UUID,
    ) -> list[Goal]:
        """Get all descendant goals (recursive) for a given goal"""
        descendants = []

        # Get direct children
        children = await self.get_child_goals(user_id, goal_id, skip=0, limit=100)
        descendants.extend(children)

        # Recursively get descendants of each child
        for child in children:
            child_descendants = await self.get_all_descendants(user_id, child.id)
            descendants.extend(child_descendants)

        return descendants

    async def get_root_goals(
        self,
        user_id: UUID,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Goal]:
        """Get all root goals (goals with no parent) for a user"""
        stmt = (
            select(Goal)
            .where(
                and_(
                    Goal.user_id == user_id,
                    Goal.parent_goal_id.is_(None),
                    Goal.deleted_at.is_(None),
                )
            )
            .order_by(Goal.priority.desc(), Goal.deadline.asc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def count_root_goals(
        self,
        user_id: UUID,
    ) -> int:
        """Count root goals (goals with no parent) for a user"""
        stmt = select(Goal).where(
            and_(
                Goal.user_id == user_id,
                Goal.parent_goal_id.is_(None),
                Goal.deleted_at.is_(None),
            )
        )
        result = await self.db.execute(stmt)
        return len(result.scalars().all())
