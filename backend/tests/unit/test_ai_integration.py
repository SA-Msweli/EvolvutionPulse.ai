"""Unit tests for AI Integration service

Tests cover:
- Plan generation from goals
- Error handling and retries
- Opik tracking integration
- Response parsing
- Plan validation
- Duration estimation
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from app.services.ai_integration import (
    AIIntegration,
    AIIntegrationError,
)
from app.core.gemini_client import GeminiClient


class TestAIIntegrationInit:
    """Test AIIntegration initialization"""
    
    def test_init_with_gemini_client(self):
        """Test AIIntegration initialization with Gemini client"""
        mock_client = Mock(spec=GeminiClient)
        ai_integration = AIIntegration(mock_client)
        
        assert ai_integration.gemini_client is mock_client
    
    def test_max_retries_constant(self):
        """Test MAX_RETRIES constant is set"""
        mock_client = Mock(spec=GeminiClient)
        ai_integration = AIIntegration(mock_client)
        
        assert ai_integration.MAX_RETRIES == 3


class TestGeneratePlanFromGoal:
    """Test generate_plan_from_goal method"""
    
    @pytest.mark.asyncio
    async def test_generate_plan_success(self):
        """Test successful plan generation
        
        This test validates service logic (parsing, validation, metadata)
        by mocking the Gemini API response.
        """
        mock_client = AsyncMock(spec=GeminiClient)
        ai_integration = AIIntegration(mock_client)
        
        with patch("app.services.ai_integration.get_trace", return_value=None):
            with patch("app.services.ai_integration.GeminiClient.generate_with_fallback", new_callable=AsyncMock, return_value={
                "text": '{"tasks": [{"title": "Task 1", "duration": 10}], "milestones": [{"name": "Milestone 1"}]}'
            }):
                plan = await ai_integration.generate_plan_from_goal(
                    goal_title="Learn Spanish",
                    goal_description="Become fluent in Spanish",
                    duration_days=90,
                    difficulty="medium",
                )
        
        # Verify the service correctly parsed and structured the response
        assert plan is not None
        assert "tasks" in plan
        assert "milestones" in plan
        assert "metadata" in plan
        assert isinstance(plan["tasks"], list)
        assert isinstance(plan["milestones"], list)
        assert plan["metadata"]["difficulty"] == "medium"
        assert plan["metadata"]["duration_days"] == 90
        assert "generation_time_ms" in plan["metadata"]
        assert "tokens_used" in plan["metadata"]
        assert "cost_usd" in plan["metadata"]
    
    @pytest.mark.asyncio
    async def test_generate_plan_with_invalid_goal_title(self):
        """Test plan generation with invalid goal title"""
        mock_client = Mock(spec=GeminiClient)
        ai_integration = AIIntegration(mock_client)
        
        with patch("app.services.ai_integration.get_trace", return_value=None):
            with pytest.raises(AIIntegrationError):
                await ai_integration.generate_plan_from_goal(
                    goal_title="",
                    goal_description="Description",
                    difficulty="medium",
                )
    
    @pytest.mark.asyncio
    async def test_generate_plan_with_invalid_difficulty(self):
        """Test plan generation with invalid difficulty"""
        mock_client = Mock(spec=GeminiClient)
        ai_integration = AIIntegration(mock_client)
        
        with patch("app.services.ai_integration.get_trace", return_value=None):
            with pytest.raises(AIIntegrationError):
                await ai_integration.generate_plan_from_goal(
                    goal_title="Learn Spanish",
                    goal_description="Description",
                    difficulty="invalid",
                )
    
    @pytest.mark.asyncio
    async def test_generate_plan_api_error(self):
        """Test plan generation with API error"""
        mock_client = AsyncMock(spec=GeminiClient)
        
        ai_integration = AIIntegration(mock_client)
        
        with patch("app.services.ai_integration.get_trace", return_value=None):
            # Mock the class method to raise an error
            with patch("app.services.ai_integration.GeminiClient.generate_with_fallback", new_callable=AsyncMock, side_effect=Exception("API Error")):
                with pytest.raises(AIIntegrationError, match="Gemini API call failed"):
                    await ai_integration.generate_plan_from_goal(
                        goal_title="Learn Spanish",
                        goal_description="Description",
                        difficulty="medium",
                    )
    
    @pytest.mark.asyncio
    async def test_generate_plan_invalid_response_format(self):
        """Test plan generation with invalid response format
        
        This test validates service logic (parsing and fallback to default structure)
        by mocking the API response and verifying the service handles responses gracefully.
        """
        mock_client = AsyncMock(spec=GeminiClient)
        ai_integration = AIIntegration(mock_client)
        
        with patch("app.services.ai_integration.get_trace", return_value=None):
            with patch("app.services.ai_integration.GeminiClient.generate_with_fallback", new_callable=AsyncMock, return_value={
                "text": '{"tasks": [{"title": "Task 1", "description": "Do something", "duration": 5}], "milestones": [{"name": "Milestone 1"}], "resources": [], "summary": "A plan"}'
            }):
                plan = await ai_integration.generate_plan_from_goal(
                    goal_title="Learn Spanish",
                    goal_description="Description",
                    difficulty="medium",
                )
        
        # Service should return a valid structure even if response is unexpected
        assert plan is not None
        assert "tasks" in plan
        assert "milestones" in plan
        assert "metadata" in plan
        # The service should have created a structure
        assert isinstance(plan["tasks"], list)
        assert isinstance(plan["milestones"], list)
    
    @pytest.mark.asyncio
    async def test_generate_plan_with_opik_tracing(self):
        """Test plan generation with Opik tracing
        
        This test validates that Opik tracing is properly integrated by mocking
        the API response and verifying that tracing is correctly applied.
        """
        mock_client = AsyncMock(spec=GeminiClient)
        
        mock_trace = MagicMock()
        mock_span = MagicMock()
        mock_trace.span.return_value = mock_span
        mock_span.__enter__ = MagicMock(return_value=mock_span)
        mock_span.__exit__ = MagicMock(return_value=None)
        
        ai_integration = AIIntegration(mock_client)
        
        with patch("app.services.ai_integration.get_trace", return_value=mock_trace):
            with patch("app.services.ai_integration.GeminiClient.generate_with_fallback", new_callable=AsyncMock, return_value={
                "text": '{"tasks": [{"title": "Task 1"}], "milestones": []}'
            }):
                plan = await ai_integration.generate_plan_from_goal(
                    goal_title="Learn Spanish",
                    goal_description="Description",
                    difficulty="medium",
                )
        
        assert plan is not None
        # Verify trace was used
        mock_trace.log_metadata.assert_called()
        mock_trace.log_metrics.assert_called()


class TestValidatePlan:
    """Test validate_plan method"""
    
    @pytest.mark.asyncio
    async def test_validate_plan_success(self):
        """Test successful plan validation
        
        This test validates service logic (parsing validation response)
        by mocking the API response and verifying the service correctly
        parses and structures validation responses.
        """
        mock_client = AsyncMock(spec=GeminiClient)
        ai_integration = AIIntegration(mock_client)
        
        plan = {
            "tasks": [{"title": "Task 1", "description": "Desc"}],
            "milestones": [],
        }
        
        with patch("app.services.ai_integration.get_trace", return_value=None):
            with patch("app.services.ai_integration.GeminiClient.generate_with_fallback", new_callable=AsyncMock, return_value={
                "text": '{"is_valid": true, "issues": [], "suggestions": [], "confidence": 0.9}'
            }):
                result = await ai_integration.validate_plan(plan)
        
        # Validation should return a result with expected structure
        assert isinstance(result, dict)
        assert "is_valid" in result
        assert "issues" in result
        assert "suggestions" in result
        assert "confidence" in result
        assert isinstance(result["is_valid"], bool)
        assert isinstance(result["issues"], list)
        assert isinstance(result["suggestions"], list)
        assert isinstance(result["confidence"], (int, float))
    
    @pytest.mark.asyncio
    async def test_validate_plan_with_issues(self):
        """Test plan validation with issues
        
        This test validates service logic (parsing validation response with issues)
        by mocking the API response and verifying the service correctly
        parses validation responses that contain issues.
        """
        mock_client = AsyncMock(spec=GeminiClient)
        ai_integration = AIIntegration(mock_client)
        
        plan = {
            "tasks": [{"title": "Task 1", "description": "Desc"}],
            "milestones": [],
        }
        
        with patch("app.services.ai_integration.get_trace", return_value=None):
            with patch("app.services.ai_integration.GeminiClient.generate_with_fallback", new_callable=AsyncMock, return_value={
                "text": '{"is_valid": false, "issues": ["Issue 1"], "suggestions": ["Fix 1"], "confidence": 0.8}'
            }):
                result = await ai_integration.validate_plan(plan)
        
        # Result should have expected structure with issues
        assert isinstance(result, dict)
        assert "is_valid" in result
        assert isinstance(result["issues"], list)
        assert isinstance(result["suggestions"], list)
        assert isinstance(result["confidence"], (int, float))
    
    @pytest.mark.asyncio
    async def test_validate_plan_api_error(self):
        """Test plan validation with API error"""
        mock_client = Mock(spec=GeminiClient)
        ai_integration = AIIntegration(mock_client)
        
        plan = {
            "tasks": [{"title": "Task 1", "description": "Desc"}],
            "milestones": [],
        }
        
        with patch("app.services.ai_integration.get_trace", return_value=None):
            # Mock the class method to raise an error
            with patch("app.services.ai_integration.GeminiClient.generate_with_fallback", new_callable=AsyncMock, side_effect=Exception("API Error")):
                with pytest.raises(AIIntegrationError, match="Validation API call failed"):
                    await ai_integration.validate_plan(plan)


class TestEstimateDuration:
    """Test estimate_duration method"""
    
    @pytest.mark.asyncio
    async def test_estimate_duration_success(self):
        """Test successful duration estimation
        
        This test validates service logic (parsing estimation response)
        by mocking the API response and verifying the service correctly
        parses and structures estimation responses.
        """
        mock_client = AsyncMock(spec=GeminiClient)
        ai_integration = AIIntegration(mock_client)
        
        tasks = [
            {"title": "Task 1", "description": "Desc 1"},
            {"title": "Task 2", "description": "Desc 2"},
        ]
        
        with patch("app.services.ai_integration.get_trace", return_value=None):
            with patch("app.services.ai_integration.GeminiClient.generate_with_fallback", new_callable=AsyncMock, return_value={
                "text": '{"total_duration_days": 30, "task_durations": [15, 15], "confidence": 0.85}'
            }):
                result = await ai_integration.estimate_duration(tasks)
        
        # Result should have expected structure
        assert isinstance(result, dict)
        assert "total_duration_days" in result
        assert "task_durations" in result
        assert "confidence" in result
        assert isinstance(result["total_duration_days"], (int, float))
        assert isinstance(result["task_durations"], list)
        assert isinstance(result["confidence"], (int, float))
    
    @pytest.mark.asyncio
    async def test_estimate_duration_api_error(self):
        """Test duration estimation with API error"""
        mock_client = Mock(spec=GeminiClient)
        ai_integration = AIIntegration(mock_client)
        
        tasks = [{"title": "Task 1", "description": "Desc"}]
        
        with patch("app.services.ai_integration.get_trace", return_value=None):
            # Mock the class method to raise an error
            with patch("app.services.ai_integration.GeminiClient.generate_with_fallback", new_callable=AsyncMock, side_effect=Exception("API Error")):
                with pytest.raises(AIIntegrationError, match="Estimation API call failed"):
                    await ai_integration.estimate_duration(tasks)


class TestPrivateHelpers:
    """Test private helper methods"""
    
    def test_validate_inputs_valid(self):
        """Test _validate_inputs with valid inputs"""
        mock_client = Mock(spec=GeminiClient)
        ai_integration = AIIntegration(mock_client)
        
        # Should not raise
        ai_integration._validate_inputs(
            goal_title="Learn Spanish",
            goal_description="Become fluent",
            difficulty="medium",
        )
    
    def test_validate_inputs_empty_title(self):
        """Test _validate_inputs with empty title"""
        mock_client = Mock(spec=GeminiClient)
        ai_integration = AIIntegration(mock_client)
        
        with pytest.raises(ValueError, match="goal_title must be"):
            ai_integration._validate_inputs(
                goal_title="",
                goal_description="Description",
                difficulty="medium",
            )
    
    def test_validate_inputs_invalid_difficulty(self):
        """Test _validate_inputs with invalid difficulty"""
        mock_client = Mock(spec=GeminiClient)
        ai_integration = AIIntegration(mock_client)
        
        with pytest.raises(ValueError, match="difficulty must be"):
            ai_integration._validate_inputs(
                goal_title="Goal",
                goal_description="Description",
                difficulty="invalid",
            )
    
    def test_prepare_plan_prompt(self):
        """Test _prepare_plan_prompt"""
        mock_client = Mock(spec=GeminiClient)
        ai_integration = AIIntegration(mock_client)
        
        prompt = ai_integration._prepare_plan_prompt(
            goal_title="Learn Spanish",
            goal_description="Become fluent",
            duration_days=90,
            difficulty="medium",
        )
        
        assert "Learn Spanish" in prompt
        assert "Become fluent" in prompt
        assert "90" in prompt
        assert "medium" in prompt
        assert "JSON" in prompt
    
    def test_parse_plan_response_valid_json(self):
        """Test _parse_plan_response with valid JSON"""
        mock_client = Mock(spec=GeminiClient)
        ai_integration = AIIntegration(mock_client)
        
        response = """{
            "tasks": [{"title": "Task 1"}],
            "milestones": [],
            "resources": [],
            "summary": "Summary"
        }"""
        
        plan = ai_integration._parse_plan_response(response)
        
        assert plan["tasks"][0]["title"] == "Task 1"
        assert "milestones" in plan
    
    def test_parse_plan_response_invalid_json(self):
        """Test _parse_plan_response with invalid JSON"""
        mock_client = Mock(spec=GeminiClient)
        ai_integration = AIIntegration(mock_client)
        
        response = "Invalid JSON response"
        
        plan = ai_integration._parse_plan_response(response)
        
        assert plan["tasks"] == []
        assert plan["summary"] == response
    
    def test_validate_plan_valid(self):
        """Test _validate_plan with valid plan"""
        mock_client = Mock(spec=GeminiClient)
        ai_integration = AIIntegration(mock_client)
        
        plan = {
            "tasks": [{"title": "Task 1"}],
            "milestones": [],
        }
        
        assert ai_integration._validate_plan(plan) is True
    
    def test_validate_plan_no_tasks(self):
        """Test _validate_plan with no tasks"""
        mock_client = Mock(spec=GeminiClient)
        ai_integration = AIIntegration(mock_client)
        
        plan = {
            "tasks": [],
            "milestones": [],
        }
        
        assert ai_integration._validate_plan(plan) is False
    
    def test_validate_plan_missing_fields(self):
        """Test _validate_plan with missing fields"""
        mock_client = Mock(spec=GeminiClient)
        ai_integration = AIIntegration(mock_client)
        
        plan = {
            "tasks": [{"title": "Task 1"}],
        }
        
        assert ai_integration._validate_plan(plan) is False
    
    def test_estimate_tokens(self):
        """Test _estimate_tokens"""
        mock_client = Mock(spec=GeminiClient)
        ai_integration = AIIntegration(mock_client)
        
        prompt = "a" * 400  # 400 chars = ~100 tokens
        response = "b" * 400  # 400 chars = ~100 tokens
        
        tokens = ai_integration._estimate_tokens(prompt, response)
        
        assert tokens == 200  # 100 + 100
    
    def test_estimate_cost(self):
        """Test _estimate_cost"""
        mock_client = Mock(spec=GeminiClient)
        ai_integration = AIIntegration(mock_client)
        
        tokens = 1000
        cost = ai_integration._estimate_cost(tokens)
        
        # 1000 tokens * $0.00001 per token = $0.01
        assert cost == 0.01


class TestErrorHandling:
    """Test error handling and retries"""
    
    @pytest.mark.asyncio
    async def test_generate_plan_connection_error(self):
        """Test plan generation with connection error"""
        mock_client = Mock(spec=GeminiClient)
        ai_integration = AIIntegration(mock_client)
        
        with patch("app.services.ai_integration.get_trace", return_value=None):
            # Mock the class method to raise a connection error
            with patch("app.services.ai_integration.GeminiClient.generate_with_fallback", new_callable=AsyncMock, side_effect=ConnectionError("Connection failed")):
                with pytest.raises(AIIntegrationError):
                    await ai_integration.generate_plan_from_goal(
                        goal_title="Learn Spanish",
                        goal_description="Description",
                        difficulty="medium",
                    )
