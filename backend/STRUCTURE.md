# Backend Project Structure

This document describes the directory structure and organization of the EvoPulse.ai Backend.

## Directory Layout

```
backend/
├── app/                          # Main application package
│   ├── __init__.py              # Package initialization
│   ├── main.py                  # FastAPI application entry point
│   │
│   ├── api/                     # API routes and endpoints
│   │   ├── __init__.py
│   │   ├── auth.py              # Authentication endpoints (Task 8)
│   │   ├── users.py             # User management endpoints (Task 9)
│   │   ├── health.py            # Health check endpoints (Task 10)
│   │   ├── goals.py             # Goals endpoints (Future)
│   │   ├── plans.py             # Plans endpoints (Future)
│   │   ├── tasks.py             # Tasks endpoints (Future)
│   │   └── opik.py              # Opik integration endpoints
│   │
│   ├── core/                    # Core application modules
│   │   ├── __init__.py
│   │   ├── config.py            # Configuration management
│   │   ├── gemini_client.py     # Gemini API client
│   │   └── security.py          # Security utilities (Task 11)
│   │
│   ├── middleware/              # Application middleware
│   │   ├── __init__.py
│   │   ├── error_handler.py     # Error handling middleware (Task 7)
│   │   ├── request_logger.py    # Request logging middleware (Task 6)
│   │   ├── rate_limiter.py      # Rate limiting middleware (Task 5)
│   │   └── response_wrapper.py  # Response formatting middleware (Task 12)
│   │
│   ├── models/                  # SQLAlchemy database models
│   │   ├── __init__.py
│   │   ├── base.py              # Base model class
│   │   ├── user.py              # User model (Task 2)
│   │   ├── session.py           # Session model (Task 2)
│   │   └── audit_log.py         # Audit log model (Task 2)
│   │
│   ├── repositories/            # Data access layer
│   │   ├── __init__.py
│   │   ├── base.py              # Base repository class
│   │   ├── user_repository.py   # User data access (Task 4)
│   │   ├── session_repository.py # Session data access (Task 3)
│   │   └── audit_log_repository.py # Audit log data access
│   │
│   ├── schemas/                 # Pydantic request/response schemas
│   │   ├── __init__.py
│   │   ├── response.py          # API response schemas
│   │   ├── auth.py              # Auth request/response schemas (Task 8)
│   │   ├── user.py              # User request/response schemas (Task 9)
│   │   └── error.py             # Error schemas
│   │
│   ├── services/                # Business logic layer
│   │   ├── __init__.py
│   │   ├── auth_service.py      # Authentication service (Task 3)
│   │   ├── user_service.py      # User management service (Task 4)
│   │   ├── rate_limiter.py      # Rate limiting service (Task 5)
│   │   └── email_service.py     # Email service (Future)
│   │
│   └── utils/                   # Utility functions
│       ├── __init__.py
│       ├── database.py          # Database connection management
│       ├── logger.py            # Structured logging
│       ├── response.py          # Response formatting utilities
│       └── validators.py        # Input validation utilities
│
├── tests/                       # Test suite
│   ├── __init__.py
│   ├── conftest.py              # Pytest configuration and fixtures
│   ├── unit/                    # Unit tests
│   │   ├── __init__.py
│   │   ├── test_auth_service.py
│   │   ├── test_user_service.py
│   │   ├── test_rate_limiter.py
│   │   └── test_validators.py
│   ├── integration/             # Integration tests
│   │   ├── __init__.py
│   │   ├── test_auth_flow.py
│   │   ├── test_user_flow.py
│   │   └── test_health_check.py
│   └── property/                # Property-based tests
│       ├── __init__.py
│       ├── test_auth_properties.py
│       ├── test_user_properties.py
│       └── test_rate_limit_properties.py
│
├── migrations/                  # Database migrations (Alembic)
│   ├── versions/                # Migration files
│   ├── env.py                   # Alembic environment
│   └── script.py.mako           # Migration template
│
├── .env.example                 # Example environment variables
├── .env                         # Local environment variables (git-ignored)
├── .gitignore                   # Git ignore rules
├── .dockerignore                # Docker ignore rules
├── Dockerfile                   # Docker container definition
├── docker-compose.yml           # Docker Compose configuration
├── requirements.txt             # Python dependencies
├── pytest.ini                   # Pytest configuration
├── pyproject.toml               # Project metadata and tool config
├── README.md                    # Project README
└── STRUCTURE.md                 # This file
```

## Module Descriptions

### app/api/
Contains all API route handlers organized by feature. Each module defines FastAPI routers for specific endpoints.

**Status**: Partially implemented
- `opik.py` - Stub implementation
- `auth.py` - To be implemented (Task 8)
- `users.py` - To be implemented (Task 9)
- `health.py` - To be implemented (Task 10)

### app/core/
Core application modules including configuration, security, and external service clients.

**Status**: Partially implemented
- `config.py` - Configuration management ✓
- `gemini_client.py` - Gemini API client (stub)
- `security.py` - To be implemented (Task 11)

### app/middleware/
FastAPI middleware for cross-cutting concerns like error handling, logging, rate limiting, and response formatting.

**Status**: Not implemented
- `error_handler.py` - To be implemented (Task 7)
- `request_logger.py` - To be implemented (Task 6)
- `rate_limiter.py` - To be implemented (Task 5)
- `response_wrapper.py` - To be implemented (Task 12)

### app/models/
SQLAlchemy ORM models representing database tables.

**Status**: Not implemented
- `base.py` - Base model class (Task 2)
- `user.py` - User model (Task 2)
- `session.py` - Session model (Task 2)
- `audit_log.py` - Audit log model (Task 2)

### app/repositories/
Data access layer providing database operations for models.

**Status**: Not implemented
- `base.py` - Base repository class (Task 2)
- `user_repository.py` - User data access (Task 4)
- `session_repository.py` - Session data access (Task 3)
- `audit_log_repository.py` - Audit log data access

### app/schemas/
Pydantic models for request/response validation and serialization.

**Status**: Partially implemented
- `response.py` - API response schemas ✓
- `auth.py` - To be implemented (Task 8)
- `user.py` - To be implemented (Task 9)
- `error.py` - To be implemented (Task 7)

### app/services/
Business logic layer implementing core functionality.

**Status**: Not implemented
- `auth_service.py` - Authentication service (Task 3)
- `user_service.py` - User management service (Task 4)
- `rate_limiter.py` - Rate limiting service (Task 5)
- `email_service.py` - Email service (Future)

### app/utils/
Utility functions and helpers used across the application.

**Status**: Partially implemented
- `database.py` - Database connection management ✓
- `logger.py` - Structured logging ✓
- `response.py` - Response formatting utilities ✓
- `validators.py` - Input validation utilities ✓

### tests/
Comprehensive test suite including unit, integration, and property-based tests.

**Status**: Not implemented
- Unit tests for services and utilities
- Integration tests for API flows
- Property-based tests for correctness properties

### migrations/
Alembic database migration scripts for schema versioning.

**Status**: Not implemented (Task 15)

## Implementation Order

Tasks should be completed in this order:

1. ✓ Task 1: Set up project structure and dependencies (current)
2. Task 2: Set up database connection and migrations
3. Task 3: Implement authentication service
4. Task 4: Implement user service
5. Task 5: Implement rate limiter
6. Task 6: Implement logging and observability
7. Task 7: Implement error handling middleware
8. Task 8: Implement authentication routes
9. Task 9: Implement user routes
10. Task 10: Implement health check endpoints
11. Task 11: Implement security features
12. Task 12: Implement API response formatting
13. Task 13: Set up Docker containerization
14. Task 14: Set up environment configuration
15. Task 15: Implement database migrations
16. Task 16: Implement startup health checks
17. Task 17: Checkpoint - Ensure all tests pass
18. Task 18: Integration testing
19. Task 19: Final checkpoint

## Key Design Patterns

### Layered Architecture
- **API Layer**: FastAPI route handlers
- **Service Layer**: Business logic and validation
- **Repository Layer**: Data access abstraction
- **Database Layer**: SQLAlchemy ORM

### Dependency Injection
Services and repositories are injected into route handlers for testability and loose coupling.

### Error Handling
Consistent error responses with error codes, messages, and details for programmatic handling.

### Logging
Structured JSON logging with request IDs for tracing and debugging.

### Testing
- Unit tests for individual components
- Integration tests for API flows
- Property-based tests for correctness properties

## Configuration

Configuration is managed through environment variables loaded via `app/core/config.py`.

See `.env.example` for all available configuration options.

## Database

PostgreSQL is used for persistent data storage with SQLAlchemy ORM for database abstraction.

Database migrations are managed with Alembic.

## Security

- Passwords hashed with bcrypt (salt rounds ≥ 10)
- JWT tokens for authentication
- CORS configured for authorized domains
- Rate limiting to prevent abuse
- Input sanitization to prevent injection attacks
- HTTPS enforced in production

## Development

### Setup
```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment file
cp .env.example .env

# Run migrations
alembic upgrade head

# Start development server
uvicorn app.main:app --reload
```

### Testing
```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app

# Run specific test file
pytest tests/unit/test_auth_service.py

# Run property-based tests
pytest tests/property/ -v
```

### Code Quality
```bash
# Format code
black app tests

# Sort imports
isort app tests

# Lint
flake8 app tests

# Type checking
mypy app
```

## Deployment

See `Dockerfile` and `docker-compose.yml` for containerization and deployment configuration.
