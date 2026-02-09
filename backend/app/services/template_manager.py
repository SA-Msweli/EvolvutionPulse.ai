"""Template manager for plan templates"""

import logging
from typing import Dict, Any, Optional, List
from uuid import UUID
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class TemplateManager:
    """Manager for plan templates with personalization support"""
    
    def __init__(self, db: AsyncSession):
        """
        Initialize TemplateManager.
        
        Args:
            db: Database session for persistence
        """
        self.db = db
        self._templates = self._initialize_templates()
    
    def _initialize_templates(self) -> Dict[str, Dict[str, Any]]:
        """
        Initialize built-in templates for common goal categories.
        
        Requirements:
        - Requirement 3.1: Include templates for common goal categories
        - Requirement 3.2: Use as starting point
        
        Returns:
            Dictionary of templates by category
        """
        return {
            "health": {
                "id": "template-health-001",
                "category": "health",
                "name": "Health & Fitness Goal",
                "description": "Template for health and fitness goals including exercise, nutrition, and wellness",
                "tasks": [
                    {
                        "title": "Assess Current Health Status",
                        "description": "Get baseline measurements and health assessment",
                        "order": 1,
                        "estimated_duration_days": 3,
                        "priority": "high",
                        "dependencies": []
                    },
                    {
                        "title": "Create Exercise Plan",
                        "description": "Design workout routine based on fitness level",
                        "order": 2,
                        "estimated_duration_days": 5,
                        "priority": "high",
                        "dependencies": ["Assess Current Health Status"]
                    },
                    {
                        "title": "Plan Nutrition Changes",
                        "description": "Develop meal plan and nutrition strategy",
                        "order": 3,
                        "estimated_duration_days": 5,
                        "priority": "high",
                        "dependencies": ["Assess Current Health Status"]
                    },
                    {
                        "title": "Start Exercise Routine",
                        "description": "Begin implementing the exercise plan",
                        "order": 4,
                        "estimated_duration_days": 30,
                        "priority": "high",
                        "dependencies": ["Create Exercise Plan"]
                    },
                    {
                        "title": "Implement Nutrition Plan",
                        "description": "Start following the nutrition strategy",
                        "order": 5,
                        "estimated_duration_days": 30,
                        "priority": "high",
                        "dependencies": ["Plan Nutrition Changes"]
                    },
                    {
                        "title": "Track Progress",
                        "description": "Monitor health metrics and adjust as needed",
                        "order": 6,
                        "estimated_duration_days": 60,
                        "priority": "medium",
                        "dependencies": ["Start Exercise Routine", "Implement Nutrition Plan"]
                    }
                ],
                "milestones": [
                    {
                        "title": "Initial Assessment Complete",
                        "description": "Baseline health metrics established",
                        "target_date": "week_1"
                    },
                    {
                        "title": "Routine Established",
                        "description": "Exercise and nutrition routines in place",
                        "target_date": "week_2"
                    },
                    {
                        "title": "First Progress Check",
                        "description": "Review progress and adjust plans",
                        "target_date": "week_4"
                    },
                    {
                        "title": "Habit Formation",
                        "description": "New habits becoming automatic",
                        "target_date": "week_8"
                    }
                ],
                "estimated_duration_days": 90,
                "difficulty_level": "medium",
                "usage_count": 0,
                "effectiveness_score": 0.0,
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
            "career": {
                "id": "template-career-001",
                "category": "career",
                "name": "Career Development Goal",
                "description": "Template for career advancement, skill development, and professional growth",
                "tasks": [
                    {
                        "title": "Define Career Goals",
                        "description": "Clarify short-term and long-term career objectives",
                        "order": 1,
                        "estimated_duration_days": 5,
                        "priority": "high",
                        "dependencies": []
                    },
                    {
                        "title": "Identify Required Skills",
                        "description": "Determine skills needed for career advancement",
                        "order": 2,
                        "estimated_duration_days": 5,
                        "priority": "high",
                        "dependencies": ["Define Career Goals"]
                    },
                    {
                        "title": "Research Learning Resources",
                        "description": "Find courses, mentors, and learning materials",
                        "order": 3,
                        "estimated_duration_days": 7,
                        "priority": "high",
                        "dependencies": ["Identify Required Skills"]
                    },
                    {
                        "title": "Enroll in Training",
                        "description": "Register for courses or training programs",
                        "order": 4,
                        "estimated_duration_days": 3,
                        "priority": "high",
                        "dependencies": ["Research Learning Resources"]
                    },
                    {
                        "title": "Complete Training",
                        "description": "Finish all courses and training programs",
                        "order": 5,
                        "estimated_duration_days": 60,
                        "priority": "high",
                        "dependencies": ["Enroll in Training"]
                    },
                    {
                        "title": "Build Portfolio/Projects",
                        "description": "Create work samples demonstrating new skills",
                        "order": 6,
                        "estimated_duration_days": 30,
                        "priority": "medium",
                        "dependencies": ["Complete Training"]
                    },
                    {
                        "title": "Network and Connect",
                        "description": "Build professional relationships in target field",
                        "order": 7,
                        "estimated_duration_days": 30,
                        "priority": "medium",
                        "dependencies": ["Define Career Goals"]
                    },
                    {
                        "title": "Apply for Opportunities",
                        "description": "Submit applications for target positions",
                        "order": 8,
                        "estimated_duration_days": 14,
                        "priority": "high",
                        "dependencies": ["Build Portfolio/Projects", "Network and Connect"]
                    }
                ],
                "milestones": [
                    {
                        "title": "Goals and Skills Defined",
                        "description": "Clear understanding of career path",
                        "target_date": "week_2"
                    },
                    {
                        "title": "Training Started",
                        "description": "Enrolled in learning programs",
                        "target_date": "week_3"
                    },
                    {
                        "title": "Training Completed",
                        "description": "All courses and training finished",
                        "target_date": "week_12"
                    },
                    {
                        "title": "Portfolio Ready",
                        "description": "Work samples and projects completed",
                        "target_date": "week_16"
                    },
                    {
                        "title": "Opportunities Pursued",
                        "description": "Applications submitted to target positions",
                        "target_date": "week_20"
                    }
                ],
                "estimated_duration_days": 150,
                "difficulty_level": "hard",
                "usage_count": 0,
                "effectiveness_score": 0.0,
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
            "finance": {
                "id": "template-finance-001",
                "category": "finance",
                "name": "Financial Goal",
                "description": "Template for financial goals including saving, investing, and debt management",
                "tasks": [
                    {
                        "title": "Assess Financial Situation",
                        "description": "Review income, expenses, and current financial status",
                        "order": 1,
                        "estimated_duration_days": 3,
                        "priority": "high",
                        "dependencies": []
                    },
                    {
                        "title": "Set Financial Goals",
                        "description": "Define specific, measurable financial targets",
                        "order": 2,
                        "estimated_duration_days": 3,
                        "priority": "high",
                        "dependencies": ["Assess Financial Situation"]
                    },
                    {
                        "title": "Create Budget",
                        "description": "Develop detailed budget aligned with goals",
                        "order": 3,
                        "estimated_duration_days": 5,
                        "priority": "high",
                        "dependencies": ["Set Financial Goals"]
                    },
                    {
                        "title": "Reduce Unnecessary Expenses",
                        "description": "Identify and eliminate wasteful spending",
                        "order": 4,
                        "estimated_duration_days": 14,
                        "priority": "high",
                        "dependencies": ["Create Budget"]
                    },
                    {
                        "title": "Set Up Savings Plan",
                        "description": "Establish automatic savings transfers",
                        "order": 5,
                        "estimated_duration_days": 3,
                        "priority": "high",
                        "dependencies": ["Create Budget"]
                    },
                    {
                        "title": "Research Investment Options",
                        "description": "Learn about investment vehicles and strategies",
                        "order": 6,
                        "estimated_duration_days": 10,
                        "priority": "medium",
                        "dependencies": ["Set Up Savings Plan"]
                    },
                    {
                        "title": "Start Investing",
                        "description": "Begin investment strategy execution",
                        "order": 7,
                        "estimated_duration_days": 30,
                        "priority": "medium",
                        "dependencies": ["Research Investment Options"]
                    },
                    {
                        "title": "Monitor and Adjust",
                        "description": "Track progress and rebalance as needed",
                        "order": 8,
                        "estimated_duration_days": 60,
                        "priority": "medium",
                        "dependencies": ["Start Investing"]
                    }
                ],
                "milestones": [
                    {
                        "title": "Financial Assessment Complete",
                        "description": "Current financial situation understood",
                        "target_date": "week_1"
                    },
                    {
                        "title": "Budget Implemented",
                        "description": "Budget created and spending tracked",
                        "target_date": "week_2"
                    },
                    {
                        "title": "Savings Started",
                        "description": "Automatic savings transfers in place",
                        "target_date": "week_3"
                    },
                    {
                        "title": "Investment Strategy Active",
                        "description": "Investments started and being monitored",
                        "target_date": "week_6"
                    },
                    {
                        "title": "Financial Goal Progress",
                        "description": "Measurable progress toward financial targets",
                        "target_date": "week_12"
                    }
                ],
                "estimated_duration_days": 90,
                "difficulty_level": "medium",
                "usage_count": 0,
                "effectiveness_score": 0.0,
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
            "personal": {
                "id": "template-personal-001",
                "category": "personal",
                "name": "Personal Development Goal",
                "description": "Template for personal growth, learning, and self-improvement",
                "tasks": [
                    {
                        "title": "Define Personal Vision",
                        "description": "Clarify personal values and desired outcomes",
                        "order": 1,
                        "estimated_duration_days": 5,
                        "priority": "high",
                        "dependencies": []
                    },
                    {
                        "title": "Identify Growth Areas",
                        "description": "Determine specific areas for personal development",
                        "order": 2,
                        "estimated_duration_days": 5,
                        "priority": "high",
                        "dependencies": ["Define Personal Vision"]
                    },
                    {
                        "title": "Research Learning Methods",
                        "description": "Find books, courses, and resources for growth",
                        "order": 3,
                        "estimated_duration_days": 7,
                        "priority": "high",
                        "dependencies": ["Identify Growth Areas"]
                    },
                    {
                        "title": "Create Learning Schedule",
                        "description": "Plan dedicated time for personal development",
                        "order": 4,
                        "estimated_duration_days": 3,
                        "priority": "high",
                        "dependencies": ["Research Learning Methods"]
                    },
                    {
                        "title": "Begin Learning Activities",
                        "description": "Start reading, courses, or practice activities",
                        "order": 5,
                        "estimated_duration_days": 60,
                        "priority": "high",
                        "dependencies": ["Create Learning Schedule"]
                    },
                    {
                        "title": "Practice New Skills",
                        "description": "Apply learning through regular practice",
                        "order": 6,
                        "estimated_duration_days": 30,
                        "priority": "high",
                        "dependencies": ["Begin Learning Activities"]
                    },
                    {
                        "title": "Reflect and Adjust",
                        "description": "Evaluate progress and refine approach",
                        "order": 7,
                        "estimated_duration_days": 14,
                        "priority": "medium",
                        "dependencies": ["Practice New Skills"]
                    },
                    {
                        "title": "Share Knowledge",
                        "description": "Help others with what you've learned",
                        "order": 8,
                        "estimated_duration_days": 14,
                        "priority": "medium",
                        "dependencies": ["Practice New Skills"]
                    }
                ],
                "milestones": [
                    {
                        "title": "Vision Clarified",
                        "description": "Personal vision and values defined",
                        "target_date": "week_1"
                    },
                    {
                        "title": "Learning Started",
                        "description": "Learning activities and schedule in place",
                        "target_date": "week_2"
                    },
                    {
                        "title": "Progress Checkpoint",
                        "description": "Review learning progress and adjust",
                        "target_date": "week_6"
                    },
                    {
                        "title": "Skills Developing",
                        "description": "New skills becoming more proficient",
                        "target_date": "week_12"
                    },
                    {
                        "title": "Transformation Evident",
                        "description": "Noticeable personal growth and development",
                        "target_date": "week_16"
                    }
                ],
                "estimated_duration_days": 120,
                "difficulty_level": "medium",
                "usage_count": 0,
                "effectiveness_score": 0.0,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        }
    
    def get_template(self, category: str) -> Optional[Dict[str, Any]]:
        """
        Get a template by category.
        
        Requirements:
        - Requirement 3.1: Include templates for common goal categories
        - Requirement 3.2: Use as starting point
        
        Args:
            category: Category of template (health, career, finance, personal)
            
        Returns:
            Template dictionary if found, None otherwise
        """
        template = self._templates.get(category)
        if template:
            # Increment usage count
            template["usage_count"] = template.get("usage_count", 0) + 1
        return template
    
    def list_templates(self) -> List[Dict[str, Any]]:
        """
        List all available templates.
        
        Requirements:
        - Requirement 3.1: Include templates for common goal categories
        
        Returns:
            List of template summaries
        """
        templates = []
        for category, template in self._templates.items():
            templates.append({
                "id": template["id"],
                "category": template["category"],
                "name": template["name"],
                "description": template["description"],
                "estimated_duration_days": template["estimated_duration_days"],
                "difficulty_level": template["difficulty_level"],
                "usage_count": template.get("usage_count", 0),
                "effectiveness_score": template.get("effectiveness_score", 0.0),
            })
        return templates
    
    def create_template(
        self,
        category: str,
        name: str,
        description: str,
        tasks: List[Dict[str, Any]],
        milestones: Optional[List[Dict[str, Any]]] = None,
        estimated_duration_days: Optional[int] = None,
        difficulty_level: str = "medium",
    ) -> Dict[str, Any]:
        """
        Create a custom template.
        
        Requirements:
        - Requirement 3.4: Support creating custom templates
        - Requirement 3.5: Track template usage and effectiveness
        
        Args:
            category: Category for the template
            name: Template name
            description: Template description
            tasks: List of tasks in the template
            milestones: Optional list of milestones
            estimated_duration_days: Estimated duration in days
            difficulty_level: Difficulty level (easy, medium, hard)
            
        Returns:
            Created template dictionary
        """
        from uuid import uuid4
        
        template_id = f"template-{category}-{str(uuid4())[:8]}"
        
        # Calculate estimated duration if not provided
        if estimated_duration_days is None:
            estimated_duration_days = sum(
                task.get("estimated_duration_days", 1) for task in tasks
            )
        
        template = {
            "id": template_id,
            "category": category,
            "name": name,
            "description": description,
            "tasks": tasks,
            "milestones": milestones or [],
            "estimated_duration_days": estimated_duration_days,
            "difficulty_level": difficulty_level,
            "usage_count": 0,
            "effectiveness_score": 0.0,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        
        # Store custom template
        self._templates[f"{category}-custom-{str(uuid4())[:8]}"] = template
        
        return template
    
    def personalize(
        self,
        template: Dict[str, Any],
        preferences: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Personalize a template based on user preferences.
        
        Requirements:
        - Requirement 3.3: Personalize template based on user preferences
        
        Personalization options:
        - duration_multiplier: Multiply estimated durations (0.5 to 2.0)
        - difficulty_adjustment: Adjust difficulty level (easy, medium, hard)
        - skip_tasks: List of task titles to skip
        - add_tasks: List of additional tasks to add
        - reorder_tasks: Custom task ordering
        
        Args:
            template: Template to personalize
            preferences: Personalization preferences
            
        Returns:
            Personalized plan dictionary
        """
        personalized = {
            "title": template["name"],
            "description": template["description"],
            "tasks": [],
            "milestones": template.get("milestones", []),
            "estimated_duration_days": template["estimated_duration_days"],
            "difficulty_level": template["difficulty_level"],
        }
        
        # Apply duration multiplier
        duration_multiplier = preferences.get("duration_multiplier", 1.0)
        if duration_multiplier != 1.0:
            personalized["estimated_duration_days"] = int(
                personalized["estimated_duration_days"] * duration_multiplier
            )
        
        # Apply difficulty adjustment
        difficulty_adjustment = preferences.get("difficulty_adjustment")
        if difficulty_adjustment:
            personalized["difficulty_level"] = difficulty_adjustment
        
        # Get tasks to skip
        skip_tasks = set(preferences.get("skip_tasks", []))
        
        # Process tasks
        tasks = template.get("tasks", [])
        for task in tasks:
            # Skip if in skip list
            if task.get("title") in skip_tasks:
                continue
            
            # Clone task and apply personalization
            personalized_task = task.copy()
            
            # Apply duration multiplier to individual tasks
            if "estimated_duration_days" in personalized_task and duration_multiplier != 1.0:
                personalized_task["estimated_duration_days"] = int(
                    personalized_task["estimated_duration_days"] * duration_multiplier
                )
            
            personalized["tasks"].append(personalized_task)
        
        # Add additional tasks if provided
        additional_tasks = preferences.get("add_tasks", [])
        if additional_tasks:
            # Assign order numbers to new tasks
            max_order = max(
                (t.get("order", 0) for t in personalized["tasks"]),
                default=0
            )
            for i, task in enumerate(additional_tasks, start=1):
                task["order"] = max_order + i
                personalized["tasks"].append(task)
        
        # Apply custom task ordering if provided
        custom_order = preferences.get("reorder_tasks")
        if custom_order:
            # Reorder tasks based on provided order
            task_map = {t.get("title"): t for t in personalized["tasks"]}
            reordered = []
            for i, title in enumerate(custom_order, start=1):
                if title in task_map:
                    task = task_map[title].copy()
                    task["order"] = i
                    reordered.append(task)
            personalized["tasks"] = reordered
        
        return personalized
