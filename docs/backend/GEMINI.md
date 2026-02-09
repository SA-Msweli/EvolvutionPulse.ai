# Gemini Integration Guide

Complete guide for integrating Google Gemini AI into EvoPulse.ai backend.

## Overview

Gemini is used for AI-powered plan generation. Users provide goals, and Gemini generates detailed step-by-step plans with tasks.

## Setup

### 1. Get API Key

1. Go to [Google AI Studio](https://aistudio.google.com/app/apikey)
2. Click \"Create API Key\"
3. Copy the API key
4. Add to `.env`:
```
GEMINI_API_KEY=your-api-key-here
```

### 2. Install SDK

```bash
pip install google-generativeai
```

### 3. Configure Client

```python
# app/core/gemini_client.py
import google.generativeai as genai
from app.core.config import settings

genai.configure(api_key=settings.GEMINI_API_KEY)

class GeminiClient:
    def __init__(self):
        self.model = genai.GenerativeModel(settings.GEMINI_MODEL)
    
    async def generate_plan(self, goal: Goal) -> str:
        prompt = self._build_prompt(goal)
        response = self.model.generate_content(prompt)
        return response.text
    
    def _build_prompt(self, goal: Goal) -> str:
        return f\"\"\"
        Create a detailed plan for achieving this goal:
        Title: {goal.title}
        Description: {goal.description}
        Category: {goal.category}
        Priority: {goal.priority}
        Deadline: {goal.deadline}
        
        Provide a step-by-step plan with specific, actionable tasks.
        Format the response as JSON with the following structure:
        {{
            \"tasks\": [
                {{
                    \"title\": \"Task title\",
                    \"description\": \"Task description\",
                    \"duration_days\": 7,
                    \"priority\": \"high\"
                }}
            ],
            \"estimated_duration_days\": 90,
            \"difficulty_level\": \"medium\"
        }}
        \"\"\"
```

## Usage

### Generate Plan

```python
from app.services.plan_service import PlanService

plan_service = PlanService(db, gemini_client, opik_client)
plan = await plan_service.generate_plan(goal_id)
```

### Plan Service

```python
# app/services/plan_service.py
from app.core.gemini_client import GeminiClient
from app.core.opik_client import OpikClient

class PlanService:
    def __init__(self, db: Session, gemini: GeminiClient, opik: OpikClient):
        self.db = db
        self.gemini = gemini
        self.opik = opik
    
    async def generate_plan(self, goal_id: str) -> Plan:
        # Get goal
        goal = self.db.query(Goal).filter(Goal.id == goal_id).first()
        if not goal:
            raise GoalNotFound()
        
        # Track with Opik
        with self.opik.trace(name=\"generate_plan\", input={\"goal_id\": goal_id}):
            # Generate plan with Gemini
            plan_text = await self.gemini.generate_plan(goal)
            
            # Parse response
            plan_data = json.loads(plan_text)
            
            # Create plan in database
            plan = Plan(
                goal_id=goal_id,
                title=f\"Plan for {goal.title}\",
                tasks=plan_data['tasks'],
                estimated_duration_days=plan_data['estimated_duration_days'],
                difficulty_level=plan_data['difficulty_level']
            )
            self.db.add(plan)
            self.db.commit()
            
            return plan
```

## Prompting Best Practices

### Effective Prompts

#### Clear Instructions
```python
prompt = f\"\"\"
Generate a detailed plan for: {goal.title}

Requirements:
1. Break down into specific, actionable tasks
2. Each task should take 1-7 days
3. Include realistic timelines
4. Consider dependencies between tasks
5. Prioritize tasks by importance

Format as JSON with tasks array.
\"\"\"
```

#### Context Inclusion
```python
prompt = f\"\"\"
Goal: {goal.title}
Description: {goal.description}
Category: {goal.category}
Priority: {goal.priority}
Deadline: {goal.deadline}
User Level: {user.experience_level}

Generate a personalized plan...
\"\"\"
```

#### Output Format Specification
```python
prompt = f\"\"\"
...
Return ONLY valid JSON in this format:
{{
    \"tasks\": [
        {{
            \"title\": \"string\",
            \"description\": \"string\",
            \"duration_days\": number,
            \"priority\": \"high|medium|low\"
        }}
    ],
    \"estimated_duration_days\": number,
    \"difficulty_level\": \"easy|medium|hard\"
}}
\"\"\"
```

## Error Handling

### Handle API Errors

```python
import google.generativeai as genai

async def generate_plan(goal: Goal) -> str:
    try:
        response = self.model.generate_content(prompt)
        return response.text
    except genai.types.BlockedPromptException:
        logger.error(f\"Prompt blocked for goal {goal.id}\")
        raise ValueError(\"Unable to generate plan for this goal\")
    except genai.types.StopCandidateException:
        logger.error(f\"Generation stopped for goal {goal.id}\")
        raise ValueError(\"Plan generation incomplete\")
    except Exception as e:
        logger.error(f\"Gemini error: {str(e)}\")
        raise
```

### Retry Logic

```python
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10)
)
async def generate_plan_with_retry(goal: Goal) -> str:
    return await self.gemini.generate_plan(goal)
```

## Rate Limiting

### Handle Rate Limits

```python
import asyncio
from google.api_core import exceptions

async def generate_plan(goal: Goal) -> str:
    try:
        return await self.gemini.generate_plan(goal)
    except exceptions.TooManyRequests:
        logger.warning(\"Rate limited, retrying...\")
        await asyncio.sleep(60)
        return await self.gemini.generate_plan(goal)
```

### Implement Backoff

```python
async def generate_plan_with_backoff(goal: Goal, max_retries: int = 3) -> str:
    for attempt in range(max_retries):
        try:
            return await self.gemini.generate_plan(goal)
        except Exception as e:
            if attempt == max_retries - 1:
                raise
            wait_time = 2 ** attempt
            logger.warning(f\"Attempt {attempt + 1} failed, retrying in {wait_time}s\")
            await asyncio.sleep(wait_time)
```

## Opik Integration

### Track Plan Generation

```python
from opik import Opik

opik_client = Opik(api_key=settings.OPIK_API_KEY)

async def generate_plan(goal: Goal) -> Plan:
    with opik_client.trace(
        name=\"generate_plan\",
        input={
            \"goal_id\": goal.id,
            \"title\": goal.title,
            \"category\": goal.category
        }
    ) as trace:
        # Generate plan
        plan_text = await self.gemini.generate_plan(goal)
        
        # Record output
        trace.output = plan_text
        
        # Parse and create plan
        plan_data = json.loads(plan_text)
        plan = Plan(goal_id=goal.id, **plan_data)
        
        return plan
```

### Record Feedback

```python
async def submit_plan_feedback(plan_id: str, rating: int, comment: str):
    plan = self.db.query(Plan).filter(Plan.id == plan_id).first()
    
    # Record feedback in Opik
    opik_client.record_feedback(
        trace_id=plan.opik_trace_id,
        feedback_score=rating,
        feedback_comment=comment
    )
    
    # Store feedback in database
    feedback = PlanFeedback(
        plan_id=plan_id,
        rating=rating,
        comment=comment
    )
    self.db.add(feedback)
    self.db.commit()
```

## Testing

### Mock Gemini

```python
from unittest.mock import AsyncMock, patch

@pytest.mark.asyncio
async def test_generate_plan():
    mock_gemini = AsyncMock()
    mock_gemini.generate_plan.return_value = json.dumps({
        \"tasks\": [{\"title\": \"Task 1\", \"duration_days\": 7}],
        \"estimated_duration_days\": 30,
        \"difficulty_level\": \"medium\"
    })
    
    service = PlanService(db, mock_gemini, opik_client)
    plan = await service.generate_plan(goal_id)
    
    assert plan.estimated_duration_days == 30
    mock_gemini.generate_plan.assert_called_once()
```

### Test Error Handling

```python
@pytest.mark.asyncio
async def test_generate_plan_error():
    mock_gemini = AsyncMock()
    mock_gemini.generate_plan.side_effect = Exception(\"API Error\")
    
    service = PlanService(db, mock_gemini, opik_client)
    
    with pytest.raises(Exception):
        await service.generate_plan(goal_id)
```

## Configuration

### Environment Variables

```bash
# Model configuration
GEMINI_MODEL=gemini-3-pro
GEMINI_MAX_TOKENS=2048
GEMINI_TEMPERATURE=0.7

# Rate limiting
GEMINI_REQUESTS_PER_MINUTE=60
GEMINI_REQUESTS_PER_DAY=1000

# Retry configuration
GEMINI_MAX_RETRIES=3
GEMINI_RETRY_DELAY=2
```

### Settings

```python
# app/core/config.py
class Settings(BaseSettings):
    GEMINI_API_KEY: str
    GEMINI_MODEL: str = \"gemini-3-pro\"
    GEMINI_MAX_TOKENS: int = 2048
    GEMINI_TEMPERATURE: float = 0.7
    GEMINI_REQUESTS_PER_MINUTE: int = 60
    GEMINI_REQUESTS_PER_DAY: int = 1000
    GEMINI_MAX_RETRIES: int = 3
    GEMINI_RETRY_DELAY: int = 2
```

## Monitoring

### Log Requests

```python
import logging

logger = logging.getLogger(__name__)

async def generate_plan(goal: Goal) -> str:
    logger.info(f\"Generating plan for goal {goal.id}\")
    
    try:
        response = await self.model.generate_content(prompt)
        logger.info(f\"Plan generated successfully for goal {goal.id}\")
        return response.text
    except Exception as e:
        logger.error(f\"Failed to generate plan for goal {goal.id}: {str(e)}\")
        raise
```

### Track Metrics

```python
from prometheus_client import Counter, Histogram

plan_generation_counter = Counter(
    'plan_generation_total',
    'Total plan generations',
    ['status']
)

plan_generation_duration = Histogram(
    'plan_generation_duration_seconds',
    'Plan generation duration'
)

@plan_generation_duration.time()
async def generate_plan(goal: Goal) -> str:
    try:
        result = await self.gemini.generate_plan(goal)
        plan_generation_counter.labels(status='success').inc()
        return result
    except Exception as e:
        plan_generation_counter.labels(status='error').inc()
        raise
```

## Troubleshooting

### Common Issues

#### API Key Invalid
```
Error: Invalid API key
Solution: Verify API key in .env and Google AI Studio
```

#### Rate Limited
```
Error: 429 Too Many Requests
Solution: Implement exponential backoff and retry logic
```

#### Blocked Prompt
```
Error: Prompt blocked
Solution: Modify prompt to avoid sensitive content
```

#### Timeout
```
Error: Request timeout
Solution: Increase timeout or break into smaller requests
```

## Best Practices

1. **Cache Results**: Cache generated plans to avoid regenerating
2. **Validate Output**: Always validate JSON response from Gemini
3. **Handle Errors**: Implement comprehensive error handling
4. **Rate Limit**: Respect API rate limits
5. **Monitor Usage**: Track API usage and costs
6. **Test Thoroughly**: Test with various goal types
7. **Log Operations**: Log all Gemini operations for debugging
8. **Use Opik**: Track all operations with Opik for evaluation

## Resources

- [Google Generative AI Documentation](https://ai.google.dev/docs)
- [Gemini API Reference](https://ai.google.dev/api)
- [Python SDK](https://github.com/google/generative-ai-python)
- [Opik Documentation](https://opik.comet.com/docs)
