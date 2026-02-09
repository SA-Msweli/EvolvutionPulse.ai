# System Architecture

Complete overview of EvoPulse.ai system architecture, components, and data flow.

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Mobile App (Flutter)                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐       │
│  │  Dashboard   │  │    Goals     │  │    Tasks     │       │
│  └──────────────┘  └──────────────┘  └──────────────┘       │
│         │                 │                  │               │
│         └─────────────────┼──────────────────┘               │
│                           │                                  │
│         ┌─────────────────▼──────────────────┐               │
│         │   State Management (Provider)      │               │
│         │  ┌──────────────────────────────┐  │               │
│         │  │ AuthProvider, GoalProvider   │  │               │
│         │  │ PlanProvider, TaskProvider   │  │               │
│         │  └──────────────────────────────┘  │               │
│         └─────────────────┬──────────────────┘               │
│                           │                                  │
│         ┌─────────────────▼──────────────────┐               │
│         │   Local Storage (SQLite)           │               │
│         │  ┌──────────────────────────────┐  │               │
│         │  │ Goals, Plans, Tasks, Queue   │  │               │
│         │  └──────────────────────────────┘  │               │
│         └─────────────────┬──────────────────┘               │
│                           │                                  │
│         ┌─────────────────▼──────────────────┐               │
│         │   API Client (Dio)                 │               │
│         │  ┌──────────────────────────────┐  │               │
│         │  │ JWT Auth, Retry, Logging     │  │               │
│         │  └──────────────────────────────┘  │               │
│         └─────────────────┬──────────────────┘               │
└─────────────────────────────────────────────────────────────┘
                            │
                    ┌───────▼────────┐
                    │  HTTPS/REST    │
                    └───────┬────────┘
                            │
        ┌───────────────────┼───────────────────┐
        │                   │                   │
┌───────▼────────┐  ┌───────▼────────┐  ┌──────▼──────┐
│  FastAPI       │  │  PostgreSQL    │  │   Redis     │
│  Backend       │  │  Database      │  │   Cache     │
│                │  │                │  │             │
│ ┌────────────┐ │  │ ┌────────────┐ │  │ ┌─────────┐ │
│ │ Auth API   │ │  │ │ Users      │ │  │ │ Sessions│ │
│ │ Goals API  │ │  │ │ Goals      │ │  │ │ Queues  │ │
│ │ Plans API  │ │  │ │ Plans      │ │  │ │ Cache   │ │
│ │ Tasks API  │ │  │ │ Tasks      │ │  │ └─────────┘ │
│ └────────────┘ │  │ └────────────┘ │  └─────────────┘
│                │  │                │
│ ┌────────────┐ │  │ ┌────────────┐ │
│ │ Gemini     │ │  │ │ Migrations │ │
│ │ Integration│ │  │ │ (Alembic)  │ │
│ └────────────┘ │  │ └────────────┘ │
│                │  │                │
│ ┌────────────┐ │  │                │
│ │ Opik       │ │  │                │
│ │ Tracking   │ │  │                │
│ └────────────┘ │  │                │
└────────────────┘  └────────────────┘
```

## Component Details

### Mobile App (Flutter)

**Responsibility**: User interface and local data management

**Key Components**:
- **Screens**: Dashboard, Goals, Plans, Tasks, Profile
- **State Management**: Provider pattern for reactive UI
- **Local Storage**: SQLite for offline support
- **API Client**: Dio with JWT authentication
- **Services**: API client, local storage, notifications

**Data Flow**:
1. User interacts with UI
2. Provider updates state
3. State persists to SQLite
4. API client syncs with backend
5. Offline queue manages failed requests

### Backend (FastAPI)

**Responsibility**: Business logic, data persistence, AI integration

**Key Components**:
- **API Routes**: RESTful endpoints for all resources
- **Services**: Business logic layer
- **Repositories**: Database access layer
- **Models**: SQLAlchemy ORM models
- **Middleware**: Authentication, rate limiting, logging

**Data Flow**:
1. Request arrives at API endpoint
2. Authentication middleware validates JWT
3. Request handler calls service
4. Service calls repository
5. Repository queries database
6. Response formatted and returned

### Database (PostgreSQL)

**Responsibility**: Persistent data storage

**Key Tables**:
- `users` - User accounts
- `goals` - User goals
- `plans` - AI-generated plans
- `tasks` - Plan tasks
- `experiments` - Opik experiment tracking

**Features**:
- Soft deletes with `deleted_at` field
- Timestamps: `created_at`, `updated_at`
- UUID primary keys
- JSONB for flexible data

### Cache (Redis)

**Responsibility**: Session management and queue processing

**Key Uses**:
- Session storage for JWT tokens
- Offline sync queue
- Rate limiting counters
- Temporary data caching

## Data Models

### User
```
id: UUID
email: String (unique)
password_hash: String
name: String
created_at: DateTime
updated_at: DateTime
deleted_at: DateTime (nullable)
```

### Goal
```
id: UUID
user_id: UUID (FK)
title: String
description: String
category: String
priority: String (high, medium, low)
status: String (active, completed, archived)
deadline: DateTime (nullable)
created_at: DateTime
updated_at: DateTime
deleted_at: DateTime (nullable)
```

### Plan
```
id: UUID
goal_id: UUID (FK)
title: String
description: String
tasks: JSON (array of task objects)
estimated_duration_days: Integer
difficulty_level: String
status: String (draft, active, completed)
created_at: DateTime
updated_at: DateTime
deleted_at: DateTime (nullable)
```

### Task
```
id: UUID
plan_id: UUID (FK)
title: String
description: String
status: String (pending, in_progress, completed)
priority: String (high, medium, low)
due_date: DateTime (nullable)
created_at: DateTime
updated_at: DateTime
deleted_at: DateTime (nullable)
```

## API Communication

### Request Format
```
POST /api/v1/goals
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "title": "Learn Spanish",
  "description": "Become fluent",
  "category": "learning",
  "priority": "high",
  "deadline": "2024-12-31"
}
```

### Response Format
```json
{
  "success": true,
  "data": {
    "id": "uuid",
    "title": "Learn Spanish",
    "status": "active",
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

## Authentication Flow

```
1. User enters credentials
   ↓
2. POST /api/v1/auth/login
   ↓
3. Backend validates credentials
   ↓
4. Backend generates JWT tokens
   ↓
5. Response: access_token (24h), refresh_token
   ↓
6. Mobile stores tokens securely
   ↓
7. All subsequent requests include: Authorization: Bearer <access_token>
   ↓
8. When access_token expires, use refresh_token to get new one
```

## Offline Sync Flow

```
1. User creates/edits/deletes goal offline
   ↓
2. Operation queued in SQLite
   ↓
3. UI shows "offline" indicator
   ↓
4. Network becomes available
   ↓
5. Sync service detects connectivity
   ↓
6. Process queued operations in order
   ↓
7. For each operation:
   - Send to backend
   - If success: remove from queue
   - If conflict: resolve (server wins)
   - If error: retry with backoff
   ↓
8. Update local cache with server response
   ↓
9. UI updates automatically via Provider
```

## AI Integration (Gemini)

### Plan Generation Flow
```
1. User creates goal
   ↓
2. POST /api/v1/goals/{id}/plans
   ↓
3. Backend calls Gemini API with goal details
   ↓
4. Gemini generates plan with tasks
   ↓
5. Backend tracks operation with Opik
   ↓
6. Plan stored in database
   ↓
7. Response sent to mobile app
   ↓
8. Mobile displays plan to user
```

### Opik Tracking
```
1. Before AI operation: Create Opik trace
   ↓
2. Call Gemini API
   ↓
3. Record input/output in trace
   ↓
4. Record execution time
   ↓
5. Record success/failure
   ↓
6. User provides feedback
   ↓
7. Record feedback in Opik
   ↓
8. Use data for model evaluation
```

## Deployment Architecture

### Development
```
Local Machine
├── Docker Compose
│   ├── PostgreSQL
│   ├── Redis
│   └── Backend (FastAPI)
├── Flutter Emulator/Device
└── IDE
```

### Production
```
Vercel (Backend)
├── FastAPI serverless function
├── Environment variables
└── Automatic deployments

Cloud Database
├── PostgreSQL (managed)
└── Redis (managed)

Mobile App
├── App Store (iOS)
├── Play Store (Android)
└── Automatic updates
```

## Security Architecture

### Authentication
- JWT tokens with 24-hour expiration
- Refresh tokens for extended sessions
- Secure token storage (httpOnly cookies on web, secure storage on mobile)

### Authorization
- Role-based access control (RBAC)
- User can only access their own data
- API validates ownership on every request

### Data Protection
- HTTPS for all communication
- Passwords hashed with bcrypt (salt rounds ≥ 10)
- Sensitive data never logged
- Input sanitization on all endpoints

### Rate Limiting
- 100 requests per minute per user
- Prevents abuse and DoS attacks
- Tracked in Redis

## Performance Optimization

### Backend
- Database query optimization with indexes
- Response caching in Redis
- Pagination for large datasets
- Lazy loading of related data

### Mobile
- Lazy loading of screens
- ListView.builder for large lists
- Image caching
- Minimal database queries on startup

### Network
- Request batching
- Compression of responses
- Retry logic with exponential backoff
- Connection pooling

## Monitoring & Observability

### Logging
- All API requests logged with request ID
- Error tracking with full stack traces
- Performance metrics collection
- Structured logging for easy parsing

### Opik Tracking
- All AI operations tracked
- Execution time recorded
- Success/failure status
- User feedback collected

### Health Checks
- `/api/v1/health` - System health
- `/api/v1/health/ready` - Readiness probe
- Database connectivity check
- Redis connectivity check

## Scalability Considerations

### Horizontal Scaling
- Stateless backend (can run multiple instances)
- Shared database (PostgreSQL)
- Shared cache (Redis)
- Load balancer distributes requests

### Vertical Scaling
- Database indexes for query performance
- Connection pooling
- Query optimization
- Caching strategy

### Future Enhancements
- Message queue for async operations
- Microservices architecture
- GraphQL API
- Real-time updates with WebSockets
