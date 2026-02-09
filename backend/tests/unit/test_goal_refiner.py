"""Unit tests for GoalRefiner class

Tests the goal refinement, alignment checking, and breakdown suggestion functionality.
These tests use mocks for external services (Gemini API, database).
"""

import pytest
import json
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from app.services.goal_refiner import GoalRefiner
from app.models.goal import Goal


# Mock GeminiClient.generate_with_fallback at module level
@pytest.fixture(autouse=True)
def mock_gemini_generate():
    """Mock GeminiClient.generate_with_fallback for all tests"""
    with patch("app.services.goal_refiner.GeminiClient.generate_with_fallback") as mock:
        yield mock


@pytest.fixture
def mock_gemini_client():
    """Create a mock Gemini client"""
    client = AsyncMock()
    return client


@pytest.fixture
def mock_db_session():
    """Create a mock database session"""
    session = AsyncMock()
    return session


@pytest.fixture
def goal_refiner(mock_gemini_client, mock_db_session):
    """Create a GoalRefiner instance with mocked dependencies"""
    return GoalRefiner(mock_gemini_client, mock_db_session)


@pytest.fixture
def sample_goal():
    """Create a sample goal for testing"""
    goal = Goal()
    goal.id = uuid4()
    goal.user_id = uuid4()
    goal.title = "Learn Spanish"
    goal.description = "Become fluent in Spanish language"
    goal.category = "learning"
    goal.priority = "high"
    goal.deadline = datetime.now(timezone.utc) + timedelta(days=180)
    goal.status = "active"
    goal.created_at = datetime.now(timezone.utc)
    goal.updated_at = datetime.now(timezone.utc)
    return goal


@pytest.fixture
def sample_goals():
    """Create multiple sample goals for alignment testing"""
    goals = []
    
    goal1 = Goal()
    goal1.id = uuid4()
    goal1.user_id = uuid4()
    goal1.title = "Learn Spanish"
    goal1.category = "learning"
    goal1.priority = "high"
    goal1.deadline = datetime.now(timezone.utc) + timedelta(days=180)
    goal1.status = "active"
    goal1.created_at = datetime.now(timezone.utc)
    goal1.updated_at = datetime.now(timezone.utc)
    goals.append(goal1)
    
    goal2 = Goal()
    goal2.id = uuid4()
    goal2.user_id = goal1.user_id
    goal2.title = "Travel to Spain"
    goal2.category = "travel"
    goal2.priority = "medium"
    goal2.deadline = datetime.now(timezone.utc) + timedelta(days=200)
    goal2.status = "active"
    goal2.created_at = datetime.now(timezone.utc)
    goal2.updated_at = datetime.now(timezone.utc)
    goals.append(goal2)
    
    goal3 = Goal()
    goal3.id = uuid4()
    goal3.user_id = goal1.user_id
    goal3.title = "Work 80 hours per week"
    goal3.category = "work"
    goal3.priority = "high"
    goal3.deadline = datetime.now(timezone.utc) + timedelta(days=365)
    goal3.status = "active"
    goal3.created_at = datetime.now(timezone.utc)
    goal3.updated_at = datetime.now(timezone.utc)
    goals.append(goal3)
    
    return goals


class TestGoalRefinerAnalysis:
    """Test goal analysis methods"""
    
    def test_analyze_goal_vague_goal(self, goal_refiner):
        """Test analyzing a vague goal"""
        goal = Goal()
        goal.title = "Get better"
        goal.description = None
        goal.deadline = None
        
        analysis = goal_refiner._analyze_goal(goal)
        
        assert analysis["vagueness_score"] > 50
        assert analysis["clarity_score"] < 50
        assert "ambition_level" in analysis
    
    def test_analyze_goal_specific_goal(self, goal_refiner):
        """Test analyzing a specific goal"""
        goal = Goal()
        goal.title = "Learn Spanish to B2 level"
        goal.description = "Complete a B2 Spanish course and pass the DELE exam"
        goal.deadline = datetime.now(timezone.utc) + timedelta(days=180)
        goal.priority = "high"
        
        analysis = goal_refiner._analyze_goal(goal)
        
        assert analysis["vagueness_score"] < 50
        assert analysis["clarity_score"] > 50
        assert analysis["has_description"] is True
        assert analysis["has_deadline"] is True
    
    def test_analyze_goal_for_breakdown_simple_goal(self, goal_refiner):
        """Test analyzing a simple goal for breakdown"""
        goal = Goal()
        goal.title = "Read a book"
        goal.description = None
        goal.priority = "low"
        goal.deadline = datetime.now(timezone.utc) + timedelta(days=30)
        
        analysis = goal_refiner._analyze_goal_for_breakdown(goal)
        
        assert analysis["complexity_score"] < 50
        assert analysis["suggested_phases"] == 1
    
    def test_analyze_goal_for_breakdown_complex_goal(self, goal_refiner):
        """Test analyzing a complex goal for breakdown"""
        goal = Goal()
        goal.title = "Build a successful software startup"
        goal.description = "Create a SaaS product, build a team, raise funding, and achieve product-market fit"
        goal.priority = "high"
        goal.deadline = datetime.now(timezone.utc) + timedelta(days=365)
        
        analysis = goal_refiner._analyze_goal_for_breakdown(goal)
        
        assert analysis["complexity_score"] > 50
        assert analysis["suggested_phases"] >= 2


class TestGoalRefinerPrompts:
    """Test prompt preparation methods"""
    
    def test_prepare_refinement_prompt(self, goal_refiner, sample_goal):
        """Test preparing a refinement prompt"""
        analysis = {
            "vagueness_score": 60,
            "clarity_score": 40,
            "ambition_level": "high",
        }
        
        prompt = goal_refiner._prepare_refinement_prompt(sample_goal, analysis)
        
        assert "Learn Spanish" in prompt
        assert "refinements" in prompt.lower()
        assert "measurable" in prompt.lower()
        assert "JSON" in prompt
    
    def test_prepare_alignment_prompt(self, goal_refiner, sample_goals):
        """Test preparing an alignment prompt"""
        prompt = goal_refiner._prepare_alignment_prompt(sample_goals)
        
        assert "Learn Spanish" in prompt
        assert "Travel to Spain" in prompt
        assert "conflicts" in prompt.lower()
        assert "synergies" in prompt.lower()
        assert "JSON" in prompt
    
    def test_prepare_breakdown_prompt(self, goal_refiner, sample_goal):
        """Test preparing a breakdown prompt"""
        analysis = {
            "complexity_score": 70,
            "suggested_phases": 3,
        }
        
        prompt = goal_refiner._prepare_breakdown_prompt(sample_goal, analysis)
        
        assert "Learn Spanish" in prompt
        assert "sub-goals" in prompt.lower()
        assert "milestones" in prompt.lower()
        assert "JSON" in prompt


class TestGoalRefinerParsing:
    """Test response parsing methods"""
    
    def test_parse_refinements_valid_json(self, goal_refiner):
        """Test parsing valid refinement JSON"""
        response = """{
            "refinements": [
                {
                    "type": "specificity",
                    "suggestion": "Add specific proficiency level",
                    "rationale": "Makes goal measurable",
                    "example": "Learn Spanish to B2 level"
                }
            ],
            "overall_assessment": "Goal is vague",
            "priority_actions": ["Add proficiency level"]
        }"""
        
        refinements = goal_refiner._parse_refinements(response)
        
        assert len(refinements) == 1
        assert refinements[0]["type"] == "specificity"
        assert "B2" in refinements[0]["example"]
    
    def test_parse_refinements_invalid_json(self, goal_refiner):
        """Test parsing invalid refinement JSON"""
        response = "This is not JSON"
        
        refinements = goal_refiner._parse_refinements(response)
        
        assert refinements == []
    
    def test_parse_alignment_analysis_valid_json(self, goal_refiner):
        """Test parsing valid alignment analysis JSON"""
        response = """{
            "conflicts": [
                {
                    "goal_1": "Learn Spanish",
                    "goal_2": "Work 80 hours per week",
                    "conflict_type": "time",
                    "severity": "high",
                    "description": "Both require significant time commitment"
                }
            ],
            "synergies": [
                {
                    "goal_1": "Learn Spanish",
                    "goal_2": "Travel to Spain",
                    "synergy_type": "complementary",
                    "benefit": "Spanish skills enhance travel experience"
                }
            ],
            "issues": [],
            "suggestions": []
        }"""
        
        analysis = goal_refiner._parse_alignment_analysis(response)
        
        assert len(analysis["conflicts"]) == 1
        assert len(analysis["synergies"]) == 1
        assert analysis["conflicts"][0]["severity"] == "high"
    
    def test_parse_alignment_analysis_invalid_json(self, goal_refiner):
        """Test parsing invalid alignment analysis JSON"""
        response = "This is not JSON"
        
        analysis = goal_refiner._parse_alignment_analysis(response)
        
        assert analysis["conflicts"] == []
        assert analysis["synergies"] == []
    
    def test_parse_breakdown_valid_json(self, goal_refiner):
        """Test parsing valid breakdown JSON"""
        response = """{
            "sub_goals": [
                {
                    "title": "Learn Spanish basics",
                    "description": "Learn A1 level Spanish",
                    "phase": 1,
                    "duration_days": 60,
                    "success_criteria": ["Pass A1 exam"],
                    "dependencies": []
                }
            ],
            "milestones": [
                {
                    "name": "Complete A1 course",
                    "description": "Finish beginner course",
                    "target_date": "Week 8",
                    "success_indicators": ["Pass exam"]
                }
            ],
            "timeline": {
                "total_duration_days": 180,
                "phases": []
            }
        }"""
        
        breakdown = goal_refiner._parse_breakdown(response)
        
        assert len(breakdown["sub_goals"]) == 1
        assert len(breakdown["milestones"]) == 1
        assert breakdown["sub_goals"][0]["title"] == "Learn Spanish basics"
    
    def test_parse_breakdown_invalid_json(self, goal_refiner):
        """Test parsing invalid breakdown JSON"""
        response = "This is not JSON"
        
        breakdown = goal_refiner._parse_breakdown(response)
        
        assert breakdown["sub_goals"] == []
        assert breakdown["milestones"] == []


class TestGoalRefinerClassification:
    """Test context classification methods"""
    
    def test_classify_context_deadline_risk(self, goal_refiner):
        """Test classifying deadline risk context"""
        context = "You are about to miss a deadline"
        
        classification = goal_refiner._classify_context(context)
        
        assert classification == "deadline_risk"
    
    def test_classify_context_procrastination(self, goal_refiner):
        """Test classifying procrastination context"""
        context = "You are procrastinating on your tasks"
        
        classification = goal_refiner._classify_context(context)
        
        assert classification == "procrastination"
    
    def test_classify_context_overwhelmed(self, goal_refiner):
        """Test classifying overwhelmed context"""
        context = "You feel overwhelmed by the number of tasks"
        
        classification = goal_refiner._classify_context(context)
        
        assert classification == "overwhelmed"
    
    def test_classify_context_boredom(self, goal_refiner):
        """Test classifying boredom context"""
        context = "The tasks are too easy and boring"
        
        classification = goal_refiner._classify_context(context)
        
        assert classification == "boredom"
    
    def test_classify_context_general(self, goal_refiner):
        """Test classifying general context"""
        context = "General feedback about your progress"
        
        classification = goal_refiner._classify_context(context)
        
        assert classification == "general"


class TestGoalRefinerIntegration:
    """Integration tests for GoalRefiner methods"""
    
    @pytest.mark.asyncio
    async def test_suggest_refinements_success(
        self,
        goal_refiner,
        sample_goal,
        mock_gemini_client,
        mock_gemini_generate,
    ):
        """Test successful refinement suggestion"""
        # Mock Gemini response
        gemini_response = {
            "text": """{
                "refinements": [
                    {
                        "type": "specificity",
                        "suggestion": "Add proficiency level",
                        "rationale": "Makes goal measurable",
                        "example": "Learn Spanish to B2 level"
                    }
                ],
                "overall_assessment": "Goal is clear but could be more specific",
                "priority_actions": ["Add proficiency level", "Set specific deadline"]
            }""",
            "model_used": "gemini-3-pro-preview",
        }
        mock_gemini_generate.return_value = gemini_response
        
        # Mock trace functions
        with patch("app.services.goal_refiner.get_trace") as mock_get_trace, \
             patch("app.services.goal_refiner.safe_log_metadata"), \
             patch("app.services.goal_refiner.safe_log_metrics"), \
             patch("app.services.goal_refiner.create_span"):
            
            mock_trace = MagicMock()
            mock_get_trace.return_value = mock_trace
            
            result = await goal_refiner.suggestRefinements(
                goal=sample_goal,
                user_id=str(sample_goal.user_id),
            )
        
        assert result["goal_id"] == str(sample_goal.id)
        assert len(result["refinements"]) == 1
        assert result["refinements"][0]["type"] == "specificity"
        assert "analysis" in result
    
    @pytest.mark.asyncio
    async def test_check_alignment_success(
        self,
        goal_refiner,
        sample_goals,
        mock_gemini_client,
        mock_gemini_generate,
    ):
        """Test successful alignment check"""
        # Mock Gemini response
        gemini_response = {
            "text": """{
                "conflicts": [
                    {
                        "goal_1": "Learn Spanish",
                        "goal_2": "Work 80 hours per week",
                        "conflict_type": "time",
                        "severity": "high",
                        "description": "Both require significant time"
                    }
                ],
                "synergies": [
                    {
                        "goal_1": "Learn Spanish",
                        "goal_2": "Travel to Spain",
                        "synergy_type": "complementary",
                        "benefit": "Spanish skills enhance travel"
                    }
                ],
                "issues": [],
                "suggestions": []
            }""",
            "model_used": "gemini-3-pro-preview",
        }
        mock_gemini_generate.return_value = gemini_response
        
        # Mock trace functions
        with patch("app.services.goal_refiner.get_trace") as mock_get_trace, \
             patch("app.services.goal_refiner.safe_log_metadata"), \
             patch("app.services.goal_refiner.safe_log_metrics"), \
             patch("app.services.goal_refiner.create_span"):
            
            mock_trace = MagicMock()
            mock_get_trace.return_value = mock_trace
            
            result = await goal_refiner.checkAlignment(
                goals=sample_goals,
                user_id=str(sample_goals[0].user_id),
            )
        
        assert result["goal_count"] == 3
        assert len(result["conflicts"]) == 1
        assert len(result["synergies"]) == 1
        assert result["conflicts"][0]["severity"] == "high"
    
    @pytest.mark.asyncio
    async def test_suggest_breakdown_success(
        self,
        goal_refiner,
        sample_goal,
        mock_gemini_client,
        mock_gemini_generate,
    ):
        """Test successful goal breakdown suggestion"""
        # Mock Gemini response
        gemini_response = {
            "text": """{
                "sub_goals": [
                    {
                        "title": "Learn Spanish basics",
                        "description": "Learn A1 level Spanish",
                        "phase": 1,
                        "duration_days": 60,
                        "success_criteria": ["Pass A1 exam"],
                        "dependencies": []
                    },
                    {
                        "title": "Intermediate Spanish",
                        "description": "Learn A2-B1 level Spanish",
                        "phase": 2,
                        "duration_days": 60,
                        "success_criteria": ["Pass B1 exam"],
                        "dependencies": ["Learn Spanish basics"]
                    }
                ],
                "milestones": [
                    {
                        "name": "Complete A1 course",
                        "description": "Finish beginner course",
                        "target_date": "Week 8",
                        "success_indicators": ["Pass exam"]
                    }
                ],
                "timeline": {
                    "total_duration_days": 180,
                    "phases": []
                }
            }""",
            "model_used": "gemini-3-pro-preview",
        }
        mock_gemini_generate.return_value = gemini_response
        
        # Mock trace functions
        with patch("app.services.goal_refiner.get_trace") as mock_get_trace, \
             patch("app.services.goal_refiner.safe_log_metadata"), \
             patch("app.services.goal_refiner.safe_log_metrics"), \
             patch("app.services.goal_refiner.create_span"):
            
            mock_trace = MagicMock()
            mock_get_trace.return_value = mock_trace
            
            result = await goal_refiner.suggestBreakdown(
                goal=sample_goal,
                user_id=str(sample_goal.user_id),
            )
        
        assert result["goal_id"] == str(sample_goal.id)
        assert len(result["sub_goals"]) == 2
        assert len(result["milestones"]) == 1
        assert result["sub_goals"][0]["title"] == "Learn Spanish basics"
