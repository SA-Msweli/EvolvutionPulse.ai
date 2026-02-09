# Opik Observability Guide

Complete guide for using Opik to track and evaluate AI operations in EvoPulse.ai.

## Overview

Opik is an open-source observability platform for tracking AI experiments and evaluating model performance. All plan generation and AI operations are tracked with Opik.

## Setup

### 1. Install Opik

```bash
pip install opik
```

### 2. Get API Key

1. Go to [Opik Dashboard](https://opik.comet.com/)
2. Create account or login
3. Create API key
4. Add to `.env`:
```
OPIK_API_KEY=your-api-key-here
OPIK_WORKSPACE=default
```

### 3. Initialize Client

```python
# app/core/opik_client.py
from opik import Opik

opik_client = Opik(
    api_key=settings.OPIK_API_KEY,
    workspace=settings.OPIK_WORKSPACE
)
```

## Basic Usage

### Create Trace

```python
from opik import Opik

opik_client = Opik()

# Simple trace
with opik_client.trace(name=\"generate_plan\") as trace:
    # Your code here
    result = generate_plan()
    trace.output = result
```

### Trace with Input/Output

```python
with opik_client.trace(
    name=\"generate_plan\",
    input={
        \"goal_id\": goal.id,
        \"title\": goal.title,
        \"category\": goal.category
    }
) as trace:
    plan = generate_plan(goal)
    trace.output = {
        \"plan_id\": plan.id,
        \"tasks_count\": len(plan.tasks),
        \"estimated_duration\": plan.estimated_duration_days
    }
```

## Plan Generation Tracking

### Track Plan Generation

```python
# app/services/plan_service.py
from app.core.opik_client import opik_client

class PlanService:
    async def generate_plan(self, goal_id: str) -> Plan:
        goal = self.db.query(Goal).filter(Goal.id == goal_id).first()
        
        with opik_client.trace(
            name=\"generate_plan\",
            input={
                \"goal_id\": goal.id,
                \"title\": goal.title,
                \"description\": goal.description,
                \"category\": goal.category,
                \"priority\": goal.priority,
                \"deadline\": goal.deadline.isoformat() if goal.deadline else None
            }
        ) as trace:
            try:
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
                
                # Record output
                trace.output = {
                    \"plan_id\": plan.id,
                    \"tasks_count\": len(plan.tasks),
                    \"estimated_duration_days\": plan.estimated_duration_days,
                    \"difficulty_level\": plan.difficulty_level
                }
                
                return plan
            except Exception as e:
                trace.output = {\"error\": str(e)}
                raise
```

## Feedback Collection

### Record User Feedback

```python
# app/api/plans.py
from app.core.opik_client import opik_client

@app.post(\"/api/v1/plans/{id}/feedback\")
async def submit_plan_feedback(
    id: str,
    rating: int,
    comment: str,
    db: Session = Depends(get_db)
):
    plan = db.query(Plan).filter(Plan.id == id).first()
    if not plan:
        raise HTTPException(status_code=404, detail=\"Plan not found\")
    
    # Record feedback in Opik
    opik_client.record_feedback(
        trace_id=plan.opik_trace_id,
        feedback_score=rating,
        feedback_comment=comment
    )
    
    # Store feedback in database
    feedback = PlanFeedback(
        plan_id=id,
        rating=rating,
        comment=comment
    )
    db.add(feedback)
    db.commit()
    
    return {\"success\": True}
```

### Feedback Schema

```python
# app/schemas/feedback.py
from pydantic import BaseModel

class FeedbackCreate(BaseModel):
    rating: int  # 1-5
    comment: str

class FeedbackResponse(BaseModel):
    id: str
    plan_id: str
    rating: int
    comment: str
    created_at: datetime
```

## Nested Traces

### Create Nested Spans

```python
with opik_client.trace(name=\"generate_plan\", input={...}) as trace:
    # Outer trace
    
    with trace.span(name=\"validate_goal\") as span:
        # Validate goal
        span.output = {\"valid\": True}
    
    with trace.span(name=\"call_gemini\") as span:
        # Call Gemini API
        plan_text = await self.gemini.generate_plan(goal)
        span.output = {\"tokens\": len(plan_text.split())}
    
    with trace.span(name=\"parse_response\") as span:
        # Parse response
        plan_data = json.loads(plan_text)
        span.output = {\"tasks_count\": len(plan_data['tasks'])}
```

## Experiments

### Create Experiment

```python
from opik import Opik

opik_client = Opik()

# Create experiment
experiment = opik_client.create_experiment(
    name=\"plan_generation_v1\",
    description=\"Test plan generation with Gemini 3 Pro\"
)

# Run experiment
for goal in goals:
    with experiment.trace(name=\"generate_plan\", input={\"goal_id\": goal.id}):
        plan = generate_plan(goal)
```

### Compare Experiments

```python
# View experiment results
experiment = opik_client.get_experiment(\"plan_generation_v1\")
traces = experiment.get_traces()

for trace in traces:
    print(f\"Trace: {trace.name}\")
    print(f\"Input: {trace.input}\")
    print(f\"Output: {trace.output}\")
    print(f\"Feedback: {trace.feedback}\")
```

## Metrics & Analytics

### View Metrics

```python
# Get experiment metrics
experiment = opik_client.get_experiment(\"plan_generation_v1\")

# Average rating
avg_rating = experiment.get_average_feedback_score()
print(f\"Average rating: {avg_rating}\")

# Success rate
traces = experiment.get_traces()
successful = sum(1 for t in traces if t.output and \"error\" not in t.output)
success_rate = successful / len(traces)
print(f\"Success rate: {success_rate:.2%}\")
```

### Custom Metrics

```python
# Record custom metrics
with opik_client.trace(name=\"generate_plan\", input={...}) as trace:
    plan = generate_plan(goal)
    
    # Record metrics
    trace.metrics = {
        \"execution_time\": time.time() - start_time,
        \"tokens_used\": len(plan_text.split()),
        \"tasks_count\": len(plan.tasks),
        \"difficulty_score\": calculate_difficulty(plan)
    }
```

## Evaluation

### Define Evaluators

```python
from opik import Opik

def evaluate_plan_quality(trace):
    \"\"\"Evaluate plan quality based on tasks and structure\"\"\"
    output = trace.output
    
    # Check if plan has tasks
    if not output or \"tasks_count\" not in output:
        return 0
    
    # Score based on number of tasks
    tasks_count = output[\"tasks_count\"]
    if tasks_count < 3:
        return 0.3
    elif tasks_count < 10:
        return 0.7
    else:
        return 1.0

def evaluate_user_satisfaction(trace):
    \"\"\"Evaluate based on user feedback\"\"\"
    if not trace.feedback:
        return None
    
    # Normalize rating to 0-1
    return trace.feedback.score / 5.0

# Register evaluators
opik_client.register_evaluator(\"plan_quality\", evaluate_plan_quality)
opik_client.register_evaluator(\"user_satisfaction\", evaluate_user_satisfaction)
```

### Run Evaluation

```python
# Evaluate experiment
experiment = opik_client.get_experiment(\"plan_generation_v1\")
results = experiment.evaluate(
    evaluators=[\"plan_quality\", \"user_satisfaction\"]
)

# View results
for trace_id, scores in results.items():
    print(f\"Trace {trace_id}:\")
    print(f\"  Plan Quality: {scores['plan_quality']}\")
    print(f\"  User Satisfaction: {scores['user_satisfaction']}\")
```

## Monitoring & Alerts

### Monitor Traces

```python
# Get recent traces
traces = opik_client.get_traces(
    experiment_name=\"plan_generation_v1\",
    limit=100
)

# Filter by status
failed_traces = [t for t in traces if t.output and \"error\" in t.output]
print(f\"Failed traces: {len(failed_traces)}\")

# Filter by feedback
low_rated = [t for t in traces if t.feedback and t.feedback.score < 3]
print(f\"Low rated plans: {len(low_rated)}\")
```

### Set Alerts

```python
# Alert on low success rate
experiment = opik_client.get_experiment(\"plan_generation_v1\")
traces = experiment.get_traces()
failed = sum(1 for t in traces if t.output and \"error\" in t.output)
success_rate = (len(traces) - failed) / len(traces)

if success_rate < 0.95:
    logger.warning(f\"Low success rate: {success_rate:.2%}\")
    # Send alert
```

## Integration with FastAPI

### Middleware for Automatic Tracing

```python
from fastapi import Request
from app.core.opik_client import opik_client

@app.middleware(\"http\")
async def trace_requests(request: Request, call_next):
    # Skip health checks
    if request.url.path == \"/api/v1/health\":
        return await call_next(request)
    
    with opik_client.trace(
        name=f\"{request.method} {request.url.path}\",
        input={
            \"method\": request.method,
            \"path\": request.url.path,
            \"query_params\": dict(request.query_params)
        }
    ) as trace:
        response = await call_next(request)
        trace.output = {
            \"status_code\": response.status_code
        }
        return response
```

## Testing

### Mock Opik

```python
from unittest.mock import MagicMock, patch

@pytest.mark.asyncio
async def test_generate_plan_with_opik():
    mock_opik = MagicMock()
    mock_trace = MagicMock()
    mock_opik.trace.return_value.__enter__.return_value = mock_trace
    
    with patch('app.services.plan_service.opik_client', mock_opik):
        service = PlanService(db, gemini_client, mock_opik)
        plan = await service.generate_plan(goal_id)
        
        # Verify trace was created
        mock_opik.trace.assert_called_once()
        assert mock_trace.output is not None
```

## Best Practices

1. **Track All AI Operations**: Trace every Gemini API call
2. **Include Context**: Add goal details to trace input
3. **Record Output**: Always record plan details in trace output
4. **Collect Feedback**: Ask users to rate generated plans
5. **Monitor Metrics**: Track success rates and user satisfaction
6. **Evaluate Regularly**: Run evaluations to identify improvements
7. **Use Experiments**: Compare different approaches
8. **Set Alerts**: Monitor for degradation in quality

## Troubleshooting

### Connection Issues

```
Error: Failed to connect to Opik
Solution: Verify API key and workspace in .env
```

### Trace Not Appearing

```
Error: Traces not showing in dashboard
Solution: Ensure trace context manager is properly closed
```

### Feedback Not Recording

```
Error: Feedback not recorded
Solution: Verify trace_id is correct and feedback format is valid
```

## Resources

- [Opik Documentation](https://opik.comet.com/docs)
- [Opik GitHub](https://github.com/comet-ml/opik)
- [Opik API Reference](https://opik.comet.com/docs/api)
- [Evaluation Guide](https://opik.comet.com/docs/evaluation)
