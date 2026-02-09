"""Unit tests for TemplateManager"""

import pytest
from app.services.template_manager import TemplateManager


@pytest.fixture
def template_manager():
    """Create a TemplateManager instance for testing
    
    TemplateManager is an in-memory service that doesn't require a database session.
    It manages templates locally and doesn't persist to the database.
    """
    return TemplateManager(db=None)


class TestTemplateManagerGetTemplate:
    """Tests for get_template method"""
    
    def test_get_health_template(self, template_manager):
        """Test retrieving health template"""
        template = template_manager.get_template("health")
        
        assert template is not None
        assert template["category"] == "health"
        assert template["name"] == "Health & Fitness Goal"
        assert len(template["tasks"]) > 0
        assert template["estimated_duration_days"] == 90
        assert template["difficulty_level"] == "medium"
    
    def test_get_career_template(self, template_manager):
        """Test retrieving career template"""
        template = template_manager.get_template("career")
        
        assert template is not None
        assert template["category"] == "career"
        assert template["name"] == "Career Development Goal"
        assert len(template["tasks"]) > 0
        assert template["estimated_duration_days"] == 150
        assert template["difficulty_level"] == "hard"
    
    def test_get_finance_template(self, template_manager):
        """Test retrieving finance template"""
        template = template_manager.get_template("finance")
        
        assert template is not None
        assert template["category"] == "finance"
        assert template["name"] == "Financial Goal"
        assert len(template["tasks"]) > 0
        assert template["estimated_duration_days"] == 90
        assert template["difficulty_level"] == "medium"
    
    def test_get_personal_template(self, template_manager):
        """Test retrieving personal template"""
        template = template_manager.get_template("personal")
        
        assert template is not None
        assert template["category"] == "personal"
        assert template["name"] == "Personal Development Goal"
        assert len(template["tasks"]) > 0
        assert template["estimated_duration_days"] == 120
        assert template["difficulty_level"] == "medium"
    
    def test_get_nonexistent_template(self, template_manager):
        """Test retrieving non-existent template"""
        template = template_manager.get_template("nonexistent")
        
        assert template is None
    
    def test_get_template_increments_usage(self, template_manager):
        """Test that getting template increments usage count"""
        initial_usage = template_manager._templates["health"]["usage_count"]
        
        template_manager.get_template("health")
        
        assert template_manager._templates["health"]["usage_count"] == initial_usage + 1


class TestTemplateManagerListTemplates:
    """Tests for list_templates method"""
    
    def test_list_templates_returns_all(self, template_manager):
        """Test listing all templates"""
        templates = template_manager.list_templates()
        
        assert len(templates) == 4
        categories = {t["category"] for t in templates}
        assert categories == {"health", "career", "finance", "personal"}
    
    def test_list_templates_has_required_fields(self, template_manager):
        """Test that list templates includes required fields"""
        templates = template_manager.list_templates()
        
        for template in templates:
            assert "id" in template
            assert "category" in template
            assert "name" in template
            assert "description" in template
            assert "estimated_duration_days" in template
            assert "difficulty_level" in template
            assert "usage_count" in template
            assert "effectiveness_score" in template


class TestTemplateManagerCreateTemplate:
    """Tests for create_template method"""
    
    def test_create_custom_template(self, template_manager):
        """Test creating a custom template"""
        tasks = [
            {
                "title": "Task 1",
                "description": "First task",
                "order": 1,
                "estimated_duration_days": 5,
                "priority": "high",
                "dependencies": []
            },
            {
                "title": "Task 2",
                "description": "Second task",
                "order": 2,
                "estimated_duration_days": 10,
                "priority": "medium",
                "dependencies": ["Task 1"]
            }
        ]
        
        template = template_manager.create_template(
            category="learning",
            name="Custom Learning Template",
            description="A custom template for learning goals",
            tasks=tasks,
            estimated_duration_days=20,
            difficulty_level="medium"
        )
        
        assert template is not None
        assert template["category"] == "learning"
        assert template["name"] == "Custom Learning Template"
        assert len(template["tasks"]) == 2
        assert template["estimated_duration_days"] == 20
        assert template["difficulty_level"] == "medium"
        assert template["usage_count"] == 0
    
    def test_create_template_calculates_duration(self, template_manager):
        """Test that create_template calculates duration if not provided"""
        tasks = [
            {
                "title": "Task 1",
                "order": 1,
                "estimated_duration_days": 5
            },
            {
                "title": "Task 2",
                "order": 2,
                "estimated_duration_days": 10
            }
        ]
        
        template = template_manager.create_template(
            category="test",
            name="Test Template",
            description="Test template",
            tasks=tasks
        )
        
        assert template["estimated_duration_days"] == 15


class TestTemplateManagerPersonalize:
    """Tests for personalize method"""
    
    def test_personalize_with_duration_multiplier(self, template_manager):
        """Test personalizing template with duration multiplier"""
        template = template_manager.get_template("health")
        
        personalized = template_manager.personalize(
            template,
            {"duration_multiplier": 0.5}
        )
        
        assert personalized["estimated_duration_days"] == 45  # 90 * 0.5
    
    def test_personalize_with_difficulty_adjustment(self, template_manager):
        """Test personalizing template with difficulty adjustment"""
        template = template_manager.get_template("health")
        
        personalized = template_manager.personalize(
            template,
            {"difficulty_adjustment": "hard"}
        )
        
        assert personalized["difficulty_level"] == "hard"
    
    def test_personalize_with_skip_tasks(self, template_manager):
        """Test personalizing template by skipping tasks"""
        template = template_manager.get_template("health")
        original_task_count = len(template["tasks"])
        
        personalized = template_manager.personalize(
            template,
            {"skip_tasks": ["Assess Current Health Status"]}
        )
        
        assert len(personalized["tasks"]) == original_task_count - 1
        task_titles = {t["title"] for t in personalized["tasks"]}
        assert "Assess Current Health Status" not in task_titles
    
    def test_personalize_with_add_tasks(self, template_manager):
        """Test personalizing template by adding tasks"""
        template = template_manager.get_template("health")
        original_task_count = len(template["tasks"])
        
        new_tasks = [
            {
                "title": "New Task",
                "description": "A new task",
                "order": 99,
                "estimated_duration_days": 5
            }
        ]
        
        personalized = template_manager.personalize(
            template,
            {"add_tasks": new_tasks}
        )
        
        assert len(personalized["tasks"]) == original_task_count + 1
        task_titles = {t["title"] for t in personalized["tasks"]}
        assert "New Task" in task_titles
    
    def test_personalize_with_reorder_tasks(self, template_manager):
        """Test personalizing template with custom task ordering"""
        template = template_manager.get_template("health")
        
        # Get original task titles
        original_titles = [t["title"] for t in template["tasks"]]
        
        # Reverse the order
        reversed_titles = list(reversed(original_titles))
        
        personalized = template_manager.personalize(
            template,
            {"reorder_tasks": reversed_titles}
        )
        
        # Check that tasks are reordered
        personalized_titles = [t["title"] for t in personalized["tasks"]]
        assert personalized_titles == reversed_titles
    
    def test_personalize_combined_options(self, template_manager):
        """Test personalizing template with multiple options"""
        template = template_manager.get_template("health")
        
        personalized = template_manager.personalize(
            template,
            {
                "duration_multiplier": 2.0,
                "difficulty_adjustment": "hard",
                "skip_tasks": ["Assess Current Health Status"]
            }
        )
        
        assert personalized["estimated_duration_days"] == 180  # 90 * 2.0
        assert personalized["difficulty_level"] == "hard"
        task_titles = {t["title"] for t in personalized["tasks"]}
        assert "Assess Current Health Status" not in task_titles
    
    def test_personalize_preserves_milestones(self, template_manager):
        """Test that personalization preserves milestones"""
        template = template_manager.get_template("health")
        original_milestone_count = len(template.get("milestones", []))
        
        personalized = template_manager.personalize(
            template,
            {"duration_multiplier": 1.5}
        )
        
        assert len(personalized.get("milestones", [])) == original_milestone_count


class TestTemplateManagerTemplateStructure:
    """Tests for template structure and content"""
    
    def test_health_template_has_valid_structure(self, template_manager):
        """Test that health template has valid structure"""
        template = template_manager.get_template("health")
        
        # Check required fields
        assert "tasks" in template
        assert "milestones" in template
        assert isinstance(template["tasks"], list)
        assert isinstance(template["milestones"], list)
        
        # Check task structure
        for task in template["tasks"]:
            assert "title" in task
            assert "order" in task
            assert "estimated_duration_days" in task
    
    def test_all_templates_have_tasks(self, template_manager):
        """Test that all templates have at least one task"""
        for category in ["health", "career", "finance", "personal"]:
            template = template_manager.get_template(category)
            assert len(template["tasks"]) > 0
    
    def test_all_templates_have_milestones(self, template_manager):
        """Test that all templates have milestones"""
        for category in ["health", "career", "finance", "personal"]:
            template = template_manager.get_template(category)
            assert len(template.get("milestones", [])) > 0
