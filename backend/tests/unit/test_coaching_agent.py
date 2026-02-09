"""Unit tests for CoachingAgent

These tests validate the core logic of the coaching agent without database dependencies.
"""

import pytest
from datetime import datetime, timezone, timedelta
from uuid import uuid4
from unittest.mock import AsyncMock, MagicMock, patch
import json

from app.services.coaching_agent import CoachingAgent
from app.models.coaching_message import CoachingMessage
from app.models.performance_analysis import PerformanceAnalysis
from app.models.task import Task


@pytest.fixture
def mock_db():
    """Create a mock database session"""
    return AsyncMock()


@pytest.fixture
def mock_gemini_client():
    """Create a mock Gemini client"""
    return AsyncMock()


@pytest.fixture
def coaching_agent(mock_db, mock_gemini_client):
    """Create a CoachingAgent with mock dependencies"""
    return CoachingAgent(mock_gemini_client, mock_db)


class TestClassifyContext:
    """Tests for _classify_context method"""

    def test_classify_context_deadline_risk(self, coaching_agent):
        """Test classification of deadline risk context"""
        context = "User is about to miss a deadline"
        result = coaching_agent._classify_context(context)
        assert result == "deadline_risk"

    def test_classify_context_procrastination(self, coaching_agent):
        """Test classification of procrastination context"""
        context = "User is procrastinating on important tasks"
        result = coaching_agent._classify_context(context)
        assert result == "procrastination"

    def test_classify_context_overwhelmed(self, coaching_agent):
        """Test classification of overwhelmed context"""
        context = "User feels overwhelmed with too much work"
        result = coaching_agent._classify_context(context)
        assert result == "overwhelmed"

    def test_classify_context_boredom(self, coaching_agent):
        """Test classification of boredom context"""
        context = "User is bored with easy tasks"
        result = coaching_agent._classify_context(context)
        assert result == "boredom"

    def test_classify_context_general(self, coaching_agent):
        """Test classification of general context"""
        context = "User needs general coaching"
        result = coaching_agent._classify_context(context)
        assert result == "general"


class TestClassifyMotivationSituation:
    """Tests for _classify_motivation_situation method"""

    def test_classify_task_completion(self, coaching_agent):
        """Test classification of task completion"""
        situation = "User completed a task"
        result = coaching_agent._classify_motivation_situation(situation)
        assert result == "task_completion"

    def test_classify_milestone(self, coaching_agent):
        """Test classification of milestone"""
        situation = "User reached a milestone"
        result = coaching_agent._classify_motivation_situation(situation)
        assert result == "milestone"

    def test_classify_struggling(self, coaching_agent):
        """Test classification of struggling situation"""
        situation = "User is struggling with difficult tasks"
        result = coaching_agent._classify_motivation_situation(situation)
        assert result == "struggling"

    def test_classify_streak_risk(self, coaching_agent):
        """Test classification of streak risk"""
        situation = "User's streak is at risk"
        result = coaching_agent._classify_motivation_situation(situation)
        assert result == "streak_risk"

    def test_classify_goal_completion(self, coaching_agent):
        """Test classification of goal completion"""
        situation = "User completed a goal"
        result = coaching_agent._classify_motivation_situation(situation)
        assert result == "goal_completion"


class TestAnalyzeCoachingSituation:
    """Tests for _analyze_coaching_situation method"""

    def test_analyze_deadline_risk_situation(self, coaching_agent):
        """Test analysis of deadline risk situation"""
        context = "User is about to miss a deadline"
        result = coaching_agent._analyze_coaching_situation(context)
        
        assert result["type"] == "deadline_risk"
        assert result["urgency"] == "high"
        assert result["context"] == context

    def test_analyze_overwhelmed_situation(self, coaching_agent):
        """Test analysis of overwhelmed situation"""
        context = "User feels overwhelmed"
        result = coaching_agent._analyze_coaching_situation(context)
        
        assert result["type"] == "overwhelmed"
        assert result["urgency"] == "medium"

    def test_analyze_boredom_situation(self, coaching_agent):
        """Test analysis of boredom situation"""
        context = "User is bored"
        result = coaching_agent._analyze_coaching_situation(context)
        
        assert result["type"] == "boredom"
        assert result["urgency"] == "low"


class TestPrepareCoachingPrompt:
    """Tests for _prepare_coaching_prompt method"""

    def test_prepare_coaching_prompt_includes_context(self, coaching_agent):
        """Test that coaching prompt includes context"""
        context = "User is procrastinating"
        situation = {
            "type": "procrastination",
            "urgency": "high",
            "context": context,
        }
        
        prompt = coaching_agent._prepare_coaching_prompt(
            context=context,
            situation=situation,
            goal_id=None,
        )
        
        assert "procrastination" in prompt.lower()
        assert "high" in prompt.lower()
        assert "JSON" in prompt

    def test_prepare_coaching_prompt_is_valid(self, coaching_agent):
        """Test that coaching prompt is valid"""
        context = "User needs coaching"
        situation = {
            "type": "general",
            "urgency": "medium",
            "context": context,
        }
        
        prompt = coaching_agent._prepare_coaching_prompt(
            context=context,
            situation=situation,
            goal_id=None,
        )
        
        assert isinstance(prompt, str)
        assert len(prompt) > 0
        assert "advice" in prompt.lower()


class TestParseCoachingResponse:
    """Tests for _parse_coaching_response method"""

    def test_parse_valid_json_response(self, coaching_agent):
        """Test parsing valid JSON response"""
        response = json.dumps({
            "type": "deadline_coaching",
            "advice": "Start working on the task immediately",
            "action": "Open the task and begin",
            "tone": "urgent",
        })
        
        result = coaching_agent._parse_coaching_response(response)
        
        assert result["type"] == "deadline_coaching"
        assert result["advice"] == "Start working on the task immediately"
        assert result["action"] == "Open the task and begin"

    def test_parse_json_embedded_in_text(self, coaching_agent):
        """Test parsing JSON embedded in text"""
        response = """Here's my coaching advice:
        
        {
            "type": "motivation",
            "advice": "You can do this!",
            "action": "Take the first step",
            "tone": "encouraging"
        }
        
        Good luck!"""
        
        result = coaching_agent._parse_coaching_response(response)
        
        assert result["type"] == "motivation"
        assert result["advice"] == "You can do this!"

    def test_parse_invalid_json_fallback(self, coaching_agent):
        """Test fallback when JSON parsing fails"""
        response = "This is just plain text without JSON"
        
        result = coaching_agent._parse_coaching_response(response)
        
        assert result["type"] == "general"
        assert result["advice"] == response
        assert "action" in result


class TestParseAnalysisResponse:
    """Tests for _parse_analysis_response method"""

    def test_parse_valid_analysis_json(self, coaching_agent):
        """Test parsing valid analysis JSON"""
        response = json.dumps({
            "overall_score": 7.5,
            "productivity_pattern": "Most productive in mornings",
            "success_pattern": "Completes tasks with clear deadlines",
            "failure_pattern": "Struggles with open-ended tasks",
            "recommendations": ["Set clear deadlines", "Break tasks into smaller steps"],
            "strengths": ["Focused", "Reliable"],
            "weaknesses": ["Procrastination", "Perfectionism"],
        })
        
        result = coaching_agent._parse_analysis_response(response)
        
        assert result["overall_score"] == 7.5
        assert "Most productive" in result["productivity_pattern"]
        assert len(result["recommendations"]) == 2

    def test_parse_invalid_analysis_fallback(self, coaching_agent):
        """Test fallback when analysis JSON parsing fails"""
        response = "This is not valid JSON"
        
        result = coaching_agent._parse_analysis_response(response)
        
        assert result["overall_score"] == 5.0
        assert "recommendations" in result
        assert isinstance(result["recommendations"], list)


class TestProvideCoaching:
    """Tests for provideCoaching method"""

    @pytest.mark.asyncio
    async def test_provide_coaching_success(self, coaching_agent, mock_db):
        """Test successful coaching provision"""
        user_id = uuid4()
        goal_id = uuid4()
        context = "User is about to miss a deadline"
        
        # Mock Gemini response
        gemini_response = {
            "text": json.dumps({
                "type": "deadline_coaching",
                "advice": "Start immediately",
                "action": "Open the task",
                "tone": "urgent",
            }),
            "model_used": "gemini-3-pro-preview",
        }
        
        with patch("app.services.coaching_agent.GeminiClient.generate_with_fallback", new_callable=AsyncMock, return_value=gemini_response):
            # Mock database operations
            coaching_message = MagicMock(spec=CoachingMessage)
            coaching_message.id = uuid4()
            coaching_message.type = "deadline_coaching"
            coaching_message.tone = "urgent"
            coaching_message.created_at = datetime.now(timezone.utc)
            
            mock_db.add = MagicMock()
            mock_db.flush = AsyncMock()
            
            with patch.object(
                coaching_agent,
                "_store_coaching_message",
                new_callable=AsyncMock,
                return_value=coaching_message,
            ):
                result = await coaching_agent.provideCoaching(
                    user_id=str(user_id),
                    context=context,
                    goal_id=str(goal_id),
                )
        
        assert result["id"] == str(coaching_message.id)
        assert result["type"] == "deadline_coaching"
        assert "message" in result

    @pytest.mark.asyncio
    async def test_provide_coaching_without_goal(self, coaching_agent):
        """Test coaching provision without goal ID"""
        user_id = uuid4()
        context = "User needs general coaching"
        
        gemini_response = {
            "text": json.dumps({
                "type": "general",
                "advice": "Keep going",
                "action": "Review your goals",
                "tone": "supportive",
            }),
            "model_used": "gemini-3-pro-preview",
        }
        
        with patch("app.services.coaching_agent.GeminiClient.generate_with_fallback", new_callable=AsyncMock, return_value=gemini_response):
            coaching_message = MagicMock(spec=CoachingMessage)
            coaching_message.id = uuid4()
            coaching_message.type = "general"
            coaching_message.tone = "supportive"
            coaching_message.created_at = datetime.now(timezone.utc)
            
            with patch.object(
                coaching_agent,
                "_store_coaching_message",
                new_callable=AsyncMock,
                return_value=coaching_message,
            ):
                result = await coaching_agent.provideCoaching(
                    user_id=str(user_id),
                    context=context,
                )
        
        assert result["type"] == "general"


class TestProvideMotivation:
    """Tests for provideMotivation method"""

    @pytest.mark.asyncio
    async def test_provide_motivation_task_completion(self, coaching_agent):
        """Test motivation for task completion"""
        user_id = uuid4()
        situation = "User completed a task"
        
        gemini_response = {
            "text": "Great job! You're making progress!",
            "model_used": "gemini-3-pro-preview",
        }
        
        with patch("app.services.coaching_agent.GeminiClient.generate_with_fallback", new_callable=AsyncMock, return_value=gemini_response):
            coaching_message = MagicMock(spec=CoachingMessage)
            coaching_message.id = uuid4()
            coaching_message.type = "motivation"
            coaching_message.tone = "encouraging"
            coaching_message.created_at = datetime.now(timezone.utc)
            
            with patch.object(
                coaching_agent,
                "_store_coaching_message",
                new_callable=AsyncMock,
                return_value=coaching_message,
            ):
                result = await coaching_agent.provideMotivation(
                    user_id=str(user_id),
                    situation=situation,
                )
        
        assert result["type"] == "motivation"
        assert result["motivation_type"] == "task_completion"
        assert result["tone"] == "encouraging"


class TestAnalyzePerformance:
    """Tests for analyzePerformance method"""

    @pytest.mark.asyncio
    @pytest.mark.asyncio
    async def test_analyze_performance_success(self, coaching_agent):
        """Test successful performance analysis"""
        user_id = uuid4()
        
        gemini_response = {
            "text": json.dumps({
                "overall_score": 7.5,
                "productivity_pattern": "Most productive in mornings",
                "success_pattern": "Completes tasks with clear deadlines",
                "failure_pattern": "Struggles with open-ended tasks",
                "recommendations": ["Set clear deadlines"],
                "strengths": ["Focused"],
                "weaknesses": ["Procrastination"],
            }),
            "model_used": "gemini-3-pro-preview",
        }
        
        with patch("app.services.coaching_agent.GeminiClient.generate_with_fallback", new_callable=AsyncMock, return_value=gemini_response):
            with patch.object(
                coaching_agent,
                "_gather_performance_data",
                new_callable=AsyncMock,
                return_value={
                    "tasks_completed": 8,
                    "tasks_total": 10,
                    "on_time_percentage": 80.0,
                    "completion_rate": 80.0,
                    "avg_task_duration_hours": 2.5,
                    "productivity_score": 8.0,
                },
            ):
                perf_analysis = MagicMock(spec=PerformanceAnalysis)
                perf_analysis.id = uuid4()
                perf_analysis.overall_score = 7.5
                perf_analysis.productivity_pattern = "Most productive in mornings"
                perf_analysis.success_pattern = "Completes tasks with clear deadlines"
                perf_analysis.failure_pattern = "Struggles with open-ended tasks"
                perf_analysis.recommendations = ["Set clear deadlines"]
                perf_analysis.strengths = ["Focused"]
                perf_analysis.weaknesses = ["Procrastination"]
                perf_analysis.analysis_period_start = datetime.now(timezone.utc) - timedelta(days=30)
                perf_analysis.analysis_period_end = datetime.now(timezone.utc)
                perf_analysis.created_at = datetime.now(timezone.utc)
                
                with patch.object(
                    coaching_agent,
                    "_store_performance_analysis",
                    new_callable=AsyncMock,
                    return_value=perf_analysis,
                ):
                    result = await coaching_agent.analyzePerformance(
                        user_id=str(user_id),
                        days=30,
                    )
        
        assert result["overall_score"] == 7.5
        assert "productivity_pattern" in result
        assert "recommendations" in result
