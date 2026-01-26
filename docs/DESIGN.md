# EvoPulse.ai - Software Systems Design Specification

## Project Vision

EvoPulse.ai is a mobile-first application that helps users reach their goals through AI-enhanced planning, task management, and adaptive coaching. The system integrates with multiple calendar platforms (iOS, Microsoft, Android) and uses Opik for systematic experiment tracking and AI performance measurement.

## Core Principles

1. **Mobile-First**: Primary interface is Flutter mobile app (iOS/Android)
2. **AI-Driven**: All plan generation and coaching uses Gemini 3 via Google AI Studio
3. **Cross-Platform Sync**: Seamless synchronization across iOS, Microsoft, and Android calendars
4. **Community-Focused**: Users can share trained AI models with the community

## Technology Stack

### Backend
- **Framework**: FastAPI (Python)
- **Database**: PostgreSQL
- **Cache/Queue**: Redis
- **LLM**: Gemini 3 (via Google AI Studio)
- **Containerization**: Docker
- **Deployment**: Docker containers (Render, Railway, or similar)

### Mobile
- **Framework**: Flutter
- **State Management**: Provider
- **Local Storage**: SQLite
- **Notifications**: Firebase Cloud Messaging (FCM), Apple Push Notification (APNs)
- **Deployment**: Expo EAS builds (TestFlight/Play Internal)

### Development
- **LLM Scaffolding**: Google AI Studio (Gemini 3)
- **API Design**: RESTful with standardized response format
- **Testing**: pytest (backend), Flutter widget tests (mobile)
- **Observability**: Opik (separate implementation, not scaffolded)

## System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Flutter Mobile App                        │
│              (iOS/Android via Expo EAS)                      │
└────────────────────────┬────────────────────────────────────┘
                         │ HTTPS
┌────────────────────────▼────────────────────────────────────┐
│                    FastAPI Backend                           │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  Auth │ Goals │ Plans │ Tasks │ Progress │ Calendar │  │
│  │  Notifications │ Opik Integration                    │  │
│  └──────────────────────────────────────────────────────┘  │
└────────────────────────┬────────────────────────────────────┘
                         │
┌────────────────────────┴────────────────────────────────────┐
│                                                              │
├─────────────────┬──────────────────┬──────────────────┐    │
│                 │                  │                  │    │
▼                 ▼                  ▼                  ▼    │
PostgreSQL      Redis            Gemini 3         Firebase   │
Database        Cache/Queue      (LLM)            (Push)     │
```

## Core Features (11 Specs)

### 1. Core Backend Infrastructure
- User authentication (JWT tokens)
- PostgreSQL database with optimized schema
- Rate limiting (100 req/min per user)
- Health checks and monitoring
- Docker containerization
- Security: bcrypt passwords, HTTPS, input sanitization

### 2. Opik Integration & Observability
- Opik server setup and configuration
- Trace logging for AI operations
- Experiment tracking and comparison
- Metrics collection (duration, success/failure, model version)
- Feedback collection system
- Health check for Opik connectivity
- Graceful degradation if Opik unavailable
- **Note**: Opik setup is separate from Gemini scaffolding

### 3. Goal Management System
- Create, retrieve, update, delete goals
- Goal validation and metadata
- Search and filtering
- Goal archival
- Soft deletes for data preservation

### 4. Plan Generation Engine
- AI-powered plan generation from goals (via Gemini 3)
- Plan customization and versioning
- Template support
- Plan validation
- Export to PDF/JSON/CSV
- Opik tracking integration (implemented separately)

### 5. Task Management System
- Task CRUD operations
- Task dependencies and recurrence
- Task reminders
- Subtask support
- Task sharing with permissions

### 6. Progress Tracking & Analytics
- Progress calculation and success rate tracking
- Streak tracking
- Milestone detection
- Time-based and category analytics
- Comparative analytics
- Export functionality

### 7. Calendar Integration
- iOS calendar sync (EventKit)
- Microsoft Outlook sync (OAuth 2.0)
- Android calendar sync (Calendar Provider)
- Bi-directional sync
- Offline queue management
- Conflict resolution (last-write-wins)

### 8. Notification System
- Push notifications (FCM/APNs)
- Email and SMS support
- Notification scheduling with quiet hours
- Snooze functionality
- Notification history and preferences
- Rich notifications with action buttons

### 9. AI Coach Agent
- Adaptive difficulty adjustment based on performance
- Personalized recommendations
- Learning from user feedback
- Motivational support
- Goal refinement suggestions
- Habit formation support
- Opik tracking integration (implemented separately)

### 10. Community Sharing System
- Share trained AI models
- Model discovery and search
- Ratings and reviews
- Model versioning and forking
- Licensing support
- Attribution tracking
- Model analytics

### 11. Mobile App (Flutter)
- Dashboard screen (goals, progress, recommendations)
- Goals management screen
- Plans viewing and customization
- Tasks management screen
- Profile and settings
- Offline support with local SQLite
- Calendar integration
- Dark mode support
- Accessibility (WCAG 2.1 AA)

## API Design

### Response Format
All API responses follow standardized format:
```json
{
  "success": true,
  "data": {},
  "error": null,
  "metadata": {
    "request_id": "uuid",
    "api_version": "v1",
    "timestamp": "2024-01-26T00:00:00Z"
  }
}
```

### Authentication
- JWT tokens with 24-hour expiration
- Refresh tokens for extended sessions
- All endpoints require `Authorization: Bearer <token>` header

### Core Endpoints
- **Auth**: `/api/v1/auth/{register,login,logout,refresh,verify-email}`
- **Goals**: `/api/v1/goals` (CRUD, search, archive)
- **Plans**: `/api/v1/goals/{goalId}/plans` (generate, update, regenerate, export)
- **Tasks**: `/api/v1/tasks` (CRUD, complete, reminders)
- **Progress**: `/api/v1/analytics/{time-based,category,insights}`
- **Calendar**: `/api/v1/calendar/sync/{type}` (enable, disable, status, manual)
- **Opik**: `/api/v1/experiments`, `/api/v1/feedback`, `/api/v1/opik/health`

## Gemini 3 Integration via Google AI Studio

### Setup
1. Create project in Google AI Studio
2. Generate API key for Gemini 3
3. Store API key in environment variable: `GEMINI_API_KEY`
4. Use official Gemini 3 Python SDK

### Implementation Pattern
```python
from google.generativeai import GenerativeModel

gemini = GenerativeModel('gemini-3-pro')

# For plan generation
response = gemini.generate_content(
    f"Generate a plan for goal: {goal_text}",
    stream=True
)

# Basic plan generation
def generate_plan(goal_id: str, user_id: str) -> Plan:
    prompt = f"Generate a detailed plan for: {goal_text}"
    plan = gemini.generate_content(prompt)
    return parse_plan(plan.text)
```

### Gemini 3 Usage
- Plan generation from goals
- Coaching recommendations
- Goal refinement suggestions
- Difficulty assessment
- Streaming responses for real-time feedback

## Database Schema

### Core Tables
- **users**: id, email, password_hash, name, timezone, created_at, updated_at
- **goals**: id, user_id, title, description, category, status, deadline, created_at, updated_at
- **plans**: id, user_id, goal_id, title, tasks (JSONB), status, version, created_at, updated_at
- **tasks**: id, plan_id, user_id, title, status, due_date, dependencies (UUID[]), created_at, updated_at
- **experiments**: id, name, inputs (JSONB), outputs (JSONB), status, created_at (for Opik)
- **feedback**: id, experiment_id, user_id, rating, comment, created_at

### Conventions
- All tables have `id` (UUID), `created_at`, `updated_at`
- Soft deletes via `deleted_at` field
- Indexes on frequently queried fields
- JSONB for flexible data structures
- All timestamps in UTC

## Security & Compliance

- Passwords hashed with bcrypt (salt rounds ≥ 10)
- HTTPS for all API communication
- Input sanitization on all endpoints
- Rate limiting: 100 requests/minute per user
- CORS configured for authorized domains
- No sensitive data in logs
- Secure token storage (httpOnly cookies)
- PII minimization
- Health/medical content disclaimers

## Testing Strategy

### Unit Tests
- Test individual functions with specific inputs
- Cover happy path and error cases
- Minimum 80% code coverage

### Property-Based Tests
- Validate correctness properties across all inputs
- Use hypothesis (Python) or fast-check (JavaScript)
- Minimum 100 iterations per property

### Integration Tests
- Test end-to-end user flows
- Verify database persistence
- Test API endpoints with real requests
- Test offline sync scenarios

## Deployment

### Local Development
```bash
docker-compose up  # Postgres + Redis + backend
flutter run        # Mobile app
```

### Production
- Backend: Docker container on Render/Railway
- Mobile: Expo EAS builds to TestFlight/Play Internal
- Database: Managed PostgreSQL
- Cache: Managed Redis

## Observability & Monitoring

### Logging
- All API requests logged with request ID
- Error tracking with full stack traces
- Performance metrics collection
- Health check endpoints for all services

### Opik Integration (Separate Implementation)
- Opik setup is handled in Spec #2
- Opik is not scaffolded by Gemini
- Opik tracking added after core features are working
- See `.kiro/steering/opik-integration-guide.md` for Opik details

## Implementation Phases

### Phase 1: Foundation (Week 1)
- Spec #1: Core Backend Infrastructure
- Spec #2: Opik Integration

### Phase 2: Core Features (Week 2)
- Spec #3: Goal Management
- Spec #4: Plan Generation (with Gemini 3)
- Spec #5: Task Management

### Phase 3: Tracking & Sync (Week 3)
- Spec #6: Progress Tracking
- Spec #7: Calendar Integration
- Spec #8: Notifications

### Phase 4: AI & Community (Week 4)
- Spec #9: AI Coach Agent (with Opik)
- Spec #10: Community Sharing

### Phase 5: Mobile & Polish (Week 5)
- Spec #11: Mobile App
- Testing, optimization, submission prep

## Key Decisions

1. **Gemini 3 via Google AI Studio**: Fast iteration, no infrastructure overhead
2. **FastAPI Backend**: Async support for streaming, mature ecosystem
3. **Flutter Mobile**: Cross-platform, single codebase for iOS/Android
4. **Opik Separate**: Observability implemented after core features, not scaffolded by Gemini
5. **Minimal Scope**: 11 focused specs, no web dashboard or unnecessary features

## Success Criteria

- ✅ Mobile app functional on iOS and Android
- ✅ Plan generation working with Gemini 3
- ✅ Calendar sync working across platforms
- ✅ Community sharing functional
- ✅ All tests passing (unit, property-based, integration)
- ✅ Opik observability implemented and working
- ✅ Submission artifacts ready (code, video, Opik report)

## Next Steps

1. Start with Spec #1: Core Backend Infrastructure
2. Complete Spec #2: Opik Integration (CRITICAL)
3. Follow dependency graph for remaining specs
4. Use Google AI Studio for Gemini 3 scaffolding
5. Track all AI operations with Opik from the start
