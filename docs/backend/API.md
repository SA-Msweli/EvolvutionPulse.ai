# Backend API Reference

Complete API documentation for EvoPulse.ai backend.

## Base URL

- **Development**: `http://localhost:8000/api/v1`
- **Production**: `https://api.evopulse.ai/api/v1`

## Authentication

All protected endpoints require JWT token in Authorization header:

```
Authorization: Bearer <access_token>
```

### Token Lifecycle

1. User logs in → receives `access_token` (24 hours) and `refresh_token`
2. Access token expires → use refresh token to get new access token
3. Refresh token expires → user must log in again

## Response Format

### Success Response (200, 201)
```json
{
  "success": true,
  "data": {
    "id": "uuid",
    "title": "My Goal",
    "created_at": "2024-01-26T00:00:00Z"
  },
  "error": null,
  "metadata": {
    "request_id": "req-uuid",
    "api_version": "v1",
    "timestamp": "2024-01-26T00:00:00Z"
  }
}
```

### Error Response (4xx, 5xx)
```json
{
  "success": false,
  "data": null,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Goal title is required",
    "details": {
      "field": "title",
      "reason": "required"
    }
  },
  "metadata": {
    "request_id": "req-uuid",
    "api_version": "v1",
    "timestamp": "2024-01-26T00:00:00Z"
  }
}
```

### List Response (200)
```json
{
  "success": true,
  "data": [
    { "id": "uuid1", "title": "Goal 1" },
    { "id": "uuid2", "title": "Goal 2" }
  ],
  "error": null,
  "metadata": {
    "request_id": "req-uuid",
    "api_version": "v1",
    "timestamp": "2024-01-26T00:00:00Z",
    "pagination": {
      "page": 1,
      "page_size": 20,
      "total": 42,
      "total_pages": 3
    }
  }
}
```

## HTTP Status Codes

| Code | Meaning |
|------|---------|
| 200 | OK - Successful GET, PUT |
| 201 | Created - Successful POST |
| 204 | No Content - Successful DELETE |
| 400 | Bad Request - Validation error |
| 401 | Unauthorized - Missing/invalid token |
| 403 | Forbidden - Insufficient permissions |
| 404 | Not Found - Resource not found |
| 409 | Conflict - Duplicate resource |
| 429 | Too Many Requests - Rate limited |
| 500 | Internal Server Error - Server error |

## Authentication Endpoints

### Register User
```
POST /auth/register
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "secure_password",
  "name": "John Doe"
}

Response (201):
{
  "success": true,
  "data": {
    "id": "user-uuid",
    "email": "user@example.com",
    "name": "John Doe",
    "created_at": "2024-01-26T00:00:00Z"
  }
}
```

### Login User
```
POST /auth/login
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "secure_password"
}

Response (200):
{
  "success": true,
  "data": {
    "access_token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
    "refresh_token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
    "user": {
      "id": "user-uuid",
      "email": "user@example.com",
      "name": "John Doe"
    }
  }
}
```

### Logout User
```
POST /auth/logout
Authorization: Bearer <access_token>

Response (200):
{
  "success": true,
  "data": null
}
```

### Refresh Token
```
POST /auth/refresh
Content-Type: application/json

{
  "refresh_token": "eyJ0eXAiOiJKV1QiLCJhbGc..."
}

Response (200):
{
  "success": true,
  "data": {
    "access_token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
    "refresh_token": "eyJ0eXAiOiJKV1QiLCJhbGc..."
  }
}
```

## Goals Endpoints

### List Goals
```
GET /goals?page=1&page_size=20&status=active&category=health
Authorization: Bearer <access_token>

Response (200):
{
  "success": true,
  "data": [
    {
      "id": "goal-uuid",
      "title": "Learn Spanish",
      "description": "Become fluent in Spanish",
      "category": "learning",
      "status": "active",
      "priority": "high",
      "deadline": "2024-12-31",
      "created_at": "2024-01-26T00:00:00Z"
    }
  ],
  "metadata": {
    "pagination": {
      "page": 1,
      "page_size": 20,
      "total": 5,
      "total_pages": 1
    }
  }
}
```

### Create Goal
```
POST /goals
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "title": "Learn Spanish",
  "description": "Become fluent in Spanish",
  "category": "learning",
  "priority": "high",
  "deadline": "2024-12-31"
}

Response (201):
{
  "success": true,
  "data": {
    "id": "goal-uuid",
    "title": "Learn Spanish",
    "status": "active",
    "created_at": "2024-01-26T00:00:00Z"
  }
}
```

### Get Goal
```
GET /goals/{id}
Authorization: Bearer <access_token>

Response (200):
{
  "success": true,
  "data": {
    "id": "goal-uuid",
    "title": "Learn Spanish",
    "description": "Become fluent in Spanish",
    "category": "learning",
    "status": "active",
    "priority": "high",
    "deadline": "2024-12-31",
    "created_at": "2024-01-26T00:00:00Z",
    "updated_at": "2024-01-26T00:00:00Z"
  }
}
```

### Update Goal
```
PUT /goals/{id}
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "title": "Learn Spanish Fluently",
  "priority": "medium"
}

Response (200):
{
  "success": true,
  "data": {
    "id": "goal-uuid",
    "title": "Learn Spanish Fluently",
    "priority": "medium",
    "updated_at": "2024-01-26T12:00:00Z"
  }
}
```

### Delete Goal
```
DELETE /goals/{id}
Authorization: Bearer <access_token>

Response (204):
(empty body)
```

## Plans Endpoints

### Generate Plan
```
POST /goals/{goalId}/plans
Authorization: Bearer <access_token>

Response (201):
{
  "success": true,
  "data": {
    "id": "plan-uuid",
    "goal_id": "goal-uuid",
    "tasks": [
      {
        "title": "Learn basic vocabulary",
        "duration_days": 14,
        "priority": "high"
      }
    ],
    "estimated_duration_days": 90,
    "difficulty_level": "medium",
    "created_at": "2024-01-26T00:00:00Z"
  }
}
```

### Get Plan
```
GET /plans/{id}
Authorization: Bearer <access_token>

Response (200):
{
  "success": true,
  "data": {
    "id": "plan-uuid",
    "goal_id": "goal-uuid",
    "tasks": [...],
    "estimated_duration_days": 90,
    "difficulty_level": "medium"
  }
}
```

### Update Plan
```
PUT /plans/{id}
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "estimated_duration_days": 120
}

Response (200):
{
  "success": true,
  "data": {
    "id": "plan-uuid",
    "estimated_duration_days": 120,
    "updated_at": "2024-01-26T12:00:00Z"
  }
}
```

## Tasks Endpoints

### List Tasks
```
GET /tasks?page=1&page_size=20&status=pending
Authorization: Bearer <access_token>

Response (200):
{
  "success": true,
  "data": [
    {
      "id": "task-uuid",
      "plan_id": "plan-uuid",
      "title": "Learn basic vocabulary",
      "status": "pending",
      "priority": "high",
      "due_date": "2024-02-09",
      "estimated_duration_hours": 10
    }
  ]
}
```

### Create Task
```
POST /plans/{planId}/tasks
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "title": "Learn basic vocabulary",
  "description": "Learn 100 common Spanish words",
  "priority": "high",
  "due_date": "2024-02-09",
  "estimated_duration_hours": 10
}

Response (201):
{
  "success": true,
  "data": {
    "id": "task-uuid",
    "plan_id": "plan-uuid",
    "title": "Learn basic vocabulary",
    "status": "pending",
    "created_at": "2024-01-26T00:00:00Z"
  }
}
```

### Get Task
```
GET /tasks/{id}
Authorization: Bearer <access_token>

Response (200):
{
  "success": true,
  "data": {
    "id": "task-uuid",
    "plan_id": "plan-uuid",
    "title": "Learn basic vocabulary",
    "status": "pending",
    "priority": "high",
    "due_date": "2024-02-09",
    "estimated_duration_hours": 10
  }
}
```

### Update Task
```
PUT /tasks/{id}
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "status": "in_progress"
}

Response (200):
{
  "success": true,
  "data": {
    "id": "task-uuid",
    "status": "in_progress",
    "updated_at": "2024-01-26T12:00:00Z"
  }
}
```

### Complete Task
```
POST /tasks/{id}/complete
Authorization: Bearer <access_token>

Response (200):
{
  "success": true,
  "data": {
    "id": "task-uuid",
    "status": "completed",
    "completed_at": "2024-01-26T12:00:00Z"
  }
}
```

### Delete Task
```
DELETE /tasks/{id}
Authorization: Bearer <access_token>

Response (204):
(empty body)
```

## Progress Endpoints

### Get Goal Progress
```
GET /goals/{id}/progress
Authorization: Bearer <access_token>

Response (200):
{
  "success": true,
  "data": {
    "goal_id": "goal-uuid",
    "total_tasks": 10,
    "completed_tasks": 3,
    "progress_percentage": 30,
    "status": "in_progress"
  }
}
```

### Get Overall Progress
```
GET /users/me/progress
Authorization: Bearer <access_token>

Response (200):
{
  "success": true,
  "data": {
    "total_goals": 5,
    "active_goals": 3,
    "completed_goals": 2,
    "success_rate": 0.75,
    "current_streak": 7
  }
}
```

### Get AI Insights
```
GET /analytics/insights
Authorization: Bearer <access_token>

Response (200):
{
  "success": true,
  "data": {
    "insights": [
      "You're making great progress on your Spanish learning goal!",
      "Consider increasing your daily study time to 2 hours"
    ],
    "recommendations": [...]
  }
}
```

## Health Endpoints

### System Health
```
GET /health

Response (200):
{
  "status": "healthy",
  "version": "0.1.0",
  "timestamp": "2024-01-26T00:00:00Z"
}
```

### Readiness Probe
```
GET /health/ready

Response (200):
{
  "ready": true,
  "database": "connected",
  "redis": "connected"
}
```

## Error Codes

### Authentication Errors
- `AUTH_INVALID_CREDENTIALS` - Wrong email/password
- `AUTH_TOKEN_EXPIRED` - Token expired
- `AUTH_TOKEN_INVALID` - Invalid token
- `AUTH_UNAUTHORIZED` - Missing token

### Validation Errors
- `VALIDATION_ERROR` - Input validation failed
- `VALIDATION_REQUIRED_FIELD` - Required field missing
- `VALIDATION_INVALID_FORMAT` - Invalid format

### Resource Errors
- `RESOURCE_NOT_FOUND` - Resource doesn't exist
- `RESOURCE_ALREADY_EXISTS` - Duplicate resource
- `RESOURCE_CONFLICT` - Conflict with existing resource

### Rate Limiting
- `RATE_LIMIT_EXCEEDED` - Too many requests

### Server Errors
- `INTERNAL_ERROR` - Unexpected server error
- `SERVICE_UNAVAILABLE` - Service temporarily unavailable

## Rate Limiting

- **Limit**: 100 requests per minute per user
- **Headers**:
  - `X-RateLimit-Limit: 100`
  - `X-RateLimit-Remaining: 95`
  - `X-RateLimit-Reset: 1234567890`
- **When exceeded**: `429 Too Many Requests`

## Pagination

For list endpoints:
- Query params: `?page=1&page_size=20`
- Default page_size: 20
- Max page_size: 100

## Filtering & Sorting

### Filtering
```
GET /goals?status=active&category=health
GET /tasks?due_date_from=2024-01-01&due_date_to=2024-01-31
```

### Sorting
```
GET /goals?sort=created_at:desc
GET /tasks?sort=priority:desc,due_date:asc
```

## Interactive Documentation

When running locally, visit:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **OpenAPI Schema**: http://localhost:8000/openapi.json
