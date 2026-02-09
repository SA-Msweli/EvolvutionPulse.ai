# EvoPulse.ai Backend

AI-powered goal planning and task management backend built with FastAPI, PostgreSQL, and Redis.

## Overview

The EvoPulse backend provides a comprehensive REST API for managing goals, plans, tasks, and user progress. It integrates with Google Gemini for AI-powered plan generation and Opik for experiment tracking and observability.

## Quick Start (Local Development)

### Prerequisites
- Python 3.11+
- Docker & Docker Compose
- Git

### Setup

1. **Clone and navigate to backend**
```bash
git clone <repo>
cd backend
```

2. **Copy environment template**
```bash
cp .env.example .env
```

3. **Start dependencies**
```bash
docker-compose up -d postgres redis
```

4. **Install dependencies**
```bash
pip install -r requirements.txt
```

5. **Run migrations**
```bash
python migrate.py
```

6. **Start server**
```bash
python -m uvicorn app.main:app --reload
```

7. **Verify**
```bash
curl http://localhost:8000/health
```

Visit http://localhost:8000/docs for interactive API documentation.

## Project Structure

```
backend/
├── app/
│   ├── main.py                 # FastAPI application entry point
│   ├── api/                    # API route handlers
│   │   ├── goals.py           # Goal endpoints
│   │   ├── plans.py           # Plan endpoints
│   │   ├── tasks.py           # Task endpoints
│   │   ├── auth.py            # Authentication endpoints
│   │   └── health.py          # Health check endpoints
│   ├── core/
│   │   ├── config.py          # Configuration management
│   │   ├── security.py        # JWT and authentication
│   │   ├── gemini_client.py   # Gemini AI integration
│   │   └── opik_client.py     # Opik observability
│   ├── models/                # SQLAlchemy ORM models
│   ├── schemas/               # Pydantic request/response schemas
│   ├── services/              # Business logic
│   ├── repositories/          # Database access layer
│   ├── middleware/            # Custom middleware
│   └── utils/                 # Utility functions
├── migrations/                # Alembic database migrations
├── tests/                     # Test suite
├── vercel.json               # Vercel deployment config
├── api/index.py              # Vercel serverless entry point
├── requirements.txt          # Python dependencies
├── requirements-vercel.txt   # Vercel-optimized dependencies
├── pyproject.toml            # Project metadata
├── pytest.ini                # Pytest configuration
├── alembic.ini               # Alembic configuration
└── README.md                 # This file
```

## API Endpoints

### Authentication
- `POST /api/v1/auth/register` - Register new user
- `POST /api/v1/auth/login` - Login user
- `POST /api/v1/auth/logout` - Logout user
- `POST /api/v1/auth/refresh` - Refresh access token
- `POST /api/v1/auth/verify-email` - Verify email

### Goals
- `GET /api/v1/goals` - List goals
- `POST /api/v1/goals` - Create goal
- `GET /api/v1/goals/{id}` - Get goal details
- `PUT /api/v1/goals/{id}` - Update goal
- `DELETE /api/v1/goals/{id}` - Delete goal

### Plans
- `POST /api/v1/goals/{goalId}/plans` - Generate plan
- `GET /api/v1/plans/{id}` - Get plan details
- `PUT /api/v1/plans/{id}` - Update plan
- `POST /api/v1/plans/{id}/regenerate` - Regenerate plan

### Tasks
- `GET /api/v1/tasks` - List tasks
- `POST /api/v1/plans/{planId}/tasks` - Create task
- `GET /api/v1/tasks/{id}` - Get task details
- `PUT /api/v1/tasks/{id}` - Update task
- `POST /api/v1/tasks/{id}/complete` - Mark task complete
- `DELETE /api/v1/tasks/{id}` - Delete task

### Progress & Analytics
- `GET /api/v1/goals/{id}/progress` - Get goal progress
- `GET /api/v1/users/me/progress` - Get overall progress
- `GET /api/v1/analytics/insights` - Get AI insights

### Health
- `GET /api/v1/health` - System health check
- `GET /api/v1/health/ready` - Readiness probe

## Configuration

### Environment Variables

**Required:**
- `DATABASE_URL` - PostgreSQL connection string
- `REDIS_URL` - Redis connection string
- `JWT_SECRET_KEY` - JWT signing key
- `GEMINI_API_KEY` - Google Gemini API key

**Important:**
- `API_BASE_URL` - API base URL for responses
- `CORS_ORIGINS` - Allowed CORS origins
- `ENVIRONMENT` - Environment (development/staging/production)
- `DEBUG` - Debug mode (false in production)

**Optional:**
- `OPIK_API_KEY` - Opik API key for observability
- `OPIK_API_URL` - Opik API URL
- `SMTP_*` - Email configuration
- `FIREBASE_*` - Firebase configuration

See `.env.example` for complete list.

## Development

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app

# Run specific test file
pytest tests/test_auth.py

# Run with verbose output
pytest -v
```

### Code Quality

```bash
# Format code
black app/

# Check linting
flake8 app/

# Type checking
mypy app/

# All checks
black app/ && flake8 app/ && mypy app/
```

### Database Migrations

```bash
# Create new migration
alembic revision --autogenerate -m "Add new column"

# Apply migrations
alembic upgrade head

# Rollback migration
alembic downgrade -1
```

## Deployment

### Local Docker

```bash
# Build image
docker-compose build backend

# Run container
docker-compose up backend

# View logs
docker-compose logs -f backend
```

### Vercel Deployment

1. **Prepare environment**
   - Create PostgreSQL database (Vercel Postgres or external)
   - Create Redis instance (Upstash or external)
   - Generate JWT secret: `openssl rand -hex 32`

2. **Configure environment variables**
   ```bash
   cp .env.example .env
   # Update with production values
   ```

3. **Deploy**
   ```bash
   npm i -g vercel
   vercel login
   vercel --prod
   ```

4. **Verify**
   ```bash
   curl https://your-project.vercel.app/health
   ```

5. **Run migrations**
   ```bash
   vercel env pull
   python migrate.py
   ```

### Deployment Checklist

- [ ] All environment variables configured
- [ ] Database migrations run
- [ ] Tests pass locally
- [ ] Code quality checks pass
- [ ] Health endpoint responds
- [ ] API endpoints tested
- [ ] Error handling verified
- [ ] Logging configured
- [ ] Monitoring enabled
- [ ] Security checks passed

## Architecture

### Layers

1. **API Layer** (`app/api/`) - HTTP request handlers
2. **Service Layer** (`app/services/`) - Business logic
3. **Repository Layer** (`app/repositories/`) - Database access
4. **Model Layer** (`app/models/`) - ORM models
5. **Core Layer** (`app/core/`) - Configuration and utilities

### Key Components

- **FastAPI** - Web framework
- **SQLAlchemy** - ORM
- **Pydantic** - Data validation
- **JWT** - Authentication
- **Redis** - Caching and rate limiting
- **Gemini SDK** - AI integration
- **Opik** - Observability

## Features

### Authentication
- JWT-based authentication
- Refresh token support
- Secure password hashing (bcrypt)
- Email verification

### Goal Management
- Create, read, update, delete goals
- Goal categorization
- Priority and deadline tracking
- Goal progress tracking

### AI-Powered Planning
- Automatic plan generation using Gemini
- Task breakdown and estimation
- Difficulty assessment
- Timeline generation

### Task Management
- Task creation and tracking
- Task completion marking
- Task prioritization
- Deadline management

### Progress Tracking
- Goal progress calculation
- Success rate tracking
- Streak tracking
- Achievement tracking

### Observability
- Opik integration for experiment tracking
- Request logging with request IDs
- Error tracking and reporting
- Performance monitoring

## Performance

### Optimization Strategies

- **Connection Pooling** - Reuse database connections
- **Caching** - Redis for frequently accessed data
- **Async Operations** - Non-blocking I/O
- **Query Optimization** - Efficient database queries
- **Compression** - GZIP response compression

### Targets

- API response time: <500ms (p95)
- Database queries: <100ms (p95)
- Health check: <50ms
- Cold start (Vercel): <10 seconds

## Security

### Implemented

- HTTPS enforcement
- CORS configuration
- Rate limiting (100 req/min per user)
- Input validation
- SQL injection prevention
- XSS prevention
- CSRF protection
- Secure password hashing
- JWT token expiration

### Best Practices

- Never commit `.env` files
- Use environment variables for secrets
- Validate all inputs
- Sanitize database queries
- Keep dependencies updated
- Regular security audits

## Monitoring & Logging

### Logging

- Structured JSON logging
- Request ID tracking
- Error stack traces
- Performance metrics
- User action tracking

### Monitoring

- Vercel Analytics
- Error tracking (Sentry)
- Performance monitoring
- Database monitoring
- Redis monitoring

## Troubleshooting

### Common Issues

**Database Connection Error**
```bash
# Check DATABASE_URL
echo $DATABASE_URL

# Test connection
python test_db_connection.py
```

**Redis Connection Error**
```bash
# Check REDIS_URL
echo $REDIS_URL

# Test connection
redis-cli ping
```

**Gemini API Error**
```bash
# Check API key
echo $GEMINI_API_KEY

# Test connection
python diagnose_gemini_api.py
```

**Migration Issues**
```bash
# Check migration status
alembic current

# Rollback and retry
alembic downgrade -1
alembic upgrade head
```

## Testing

### Test Structure

```
tests/
├── unit/              # Unit tests
├── integration/       # Integration tests
├── property/          # Property-based tests
└── conftest.py       # Pytest configuration
```

### Running Tests

```bash
# All tests
pytest

# Unit tests only
pytest tests/unit/

# Integration tests
pytest tests/integration/

# Property tests
pytest tests/property/

# With coverage
pytest --cov=app --cov-report=html
```

## Contributing

1. Create feature branch: `git checkout -b feature/feature-name`
2. Make changes and commit: `git commit -am 'Add feature'`
3. Push to branch: `git push origin feature/feature-name`
4. Submit pull request

### Code Standards

- Follow PEP 8
- Use type hints
- Write docstrings
- Add tests for new features
- Maintain >80% code coverage

## Dependencies

### Core
- fastapi - Web framework
- uvicorn - ASGI server
- sqlalchemy - ORM
- pydantic - Data validation
- python-jose - JWT handling

### Database
- psycopg2-binary - PostgreSQL driver
- asyncpg - Async PostgreSQL driver
- alembic - Database migrations

### External Services
- google-generativeai - Gemini API
- opik - Observability
- redis - Caching

### Development
- pytest - Testing
- black - Code formatting
- flake8 - Linting
- mypy - Type checking

See `requirements.txt` for complete list.

## Support

- **API Documentation**: http://localhost:8000/docs
- **FastAPI Docs**: https://fastapi.tiangolo.com
- **SQLAlchemy Docs**: https://docs.sqlalchemy.org
- **PostgreSQL Docs**: https://www.postgresql.org/docs
- **Redis Docs**: https://redis.io/docs

## License

MIT License - See LICENSE file for details

## Status

- **Version**: 0.1.0
- **Status**: Active Development
- **Last Updated**: 2024-01-26
