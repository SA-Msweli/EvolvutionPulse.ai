# Development Guide

This guide provides instructions for setting up and developing the EvoPulse.ai Backend.

## Prerequisites

- Python 3.11 or higher
- PostgreSQL 14 or higher
- Redis 7.0 or higher (for caching and rate limiting)
- Git

## Setup

### 1. Clone the Repository

```bash
git clone https://github.com/evopulse-ai/backend.git
cd backend
```

### 2. Create Virtual Environment

```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
# On macOS/Linux:
source venv/bin/activate

# On Windows:
venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment

```bash
# Copy example environment file
cp .env.example .env

# Edit .env with your configuration
# At minimum, set:
# - DATABASE_URL (PostgreSQL connection string)
# - REDIS_URL (Redis connection string)
# - JWT_SECRET_KEY (strong random string for production)
# - GEMINI_API_KEY (if using Gemini features)
```

### 5. Set Up Database

```bash
# Create database
createdb evopulse

# Run migrations
alembic upgrade head
```

### 6. Start Development Server

```bash
# Run with auto-reload
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Or use the provided script
python -m uvicorn app.main:app --reload
```

The API will be available at `http://localhost:8000`

API documentation will be available at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## Testing

### Run All Tests

```bash
pytest
```

### Run Specific Test File

```bash
pytest tests/unit/test_auth_service.py
```

### Run Tests with Coverage

```bash
pytest --cov=app --cov-report=html
```

### Run Property-Based Tests

```bash
pytest tests/property/ -v
```

### Run Integration Tests

```bash
pytest tests/integration/ -v
```

### Run Tests with Markers

```bash
# Run only unit tests
pytest -m unit

# Run only integration tests
pytest -m integration

# Run only property-based tests
pytest -m property

# Run only auth tests
pytest -m auth
```

## Code Quality

### Format Code

```bash
# Format with Black
black app tests

# Sort imports with isort
isort app tests
```

### Lint Code

```bash
# Check with flake8
flake8 app tests

# Check with mypy (type checking)
mypy app
```

### Run All Quality Checks

```bash
# Format
black app tests
isort app tests

# Lint
flake8 app tests

# Type check
mypy app

# Test
pytest --cov=app
```

## Database Migrations

### Create New Migration

```bash
# Auto-generate migration based on model changes
alembic revision --autogenerate -m "Add new table"

# Or create empty migration
alembic revision -m "Custom migration"
```

### Apply Migrations

```bash
# Apply all pending migrations
alembic upgrade head

# Apply specific number of migrations
alembic upgrade +2

# Downgrade migrations
alembic downgrade -1
```

### View Migration History

```bash
alembic history
```

## Docker Development

### Build Docker Image

```bash
docker build -t evopulse-backend:latest .
```

### Run with Docker Compose

```bash
# Start all services (backend + PostgreSQL + Redis)
docker-compose up

# Run in background
docker-compose up -d

# Stop services
docker-compose down

# View logs
docker-compose logs -f backend
```

## Debugging

### Enable Debug Logging

Set `DEBUG=true` in `.env` to enable verbose logging.

### Use Python Debugger

```python
# Add breakpoint in code
breakpoint()

# Or use pdb
import pdb; pdb.set_trace()
```

### View Application Logs

```bash
# With Docker Compose
docker-compose logs -f backend

# With local development
# Logs are printed to stdout
```

## API Testing

### Using cURL

```bash
# Health check
curl http://localhost:8000/api/v1/health

# Register user
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "password": "SecurePass123!",
    "name": "John Doe"
  }'

# Login
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "password": "SecurePass123!"
  }'

# Get current user (requires token)
curl -H "Authorization: Bearer <token>" \
  http://localhost:8000/api/v1/users/me
```

### Using Postman

1. Import the API collection from `postman_collection.json`
2. Set up environment variables:
   - `base_url`: `http://localhost:8000`
   - `access_token`: (obtained from login response)
3. Run requests from the collection

### Using Python Requests

```python
import requests

BASE_URL = "http://localhost:8000/api/v1"

# Register
response = requests.post(
    f"{BASE_URL}/auth/register",
    json={
        "email": "user@example.com",
        "password": "SecurePass123!",
        "name": "John Doe"
    }
)
print(response.json())

# Login
response = requests.post(
    f"{BASE_URL}/auth/login",
    json={
        "email": "user@example.com",
        "password": "SecurePass123!"
    }
)
token = response.json()["data"]["access_token"]

# Get current user
response = requests.get(
    f"{BASE_URL}/users/me",
    headers={"Authorization": f"Bearer {token}"}
)
print(response.json())
```

## Common Issues

### Database Connection Error

**Problem**: `psycopg2.OperationalError: could not connect to server`

**Solution**:
1. Verify PostgreSQL is running: `psql --version`
2. Check DATABASE_URL in `.env`
3. Ensure database exists: `createdb evopulse`
4. Check PostgreSQL is listening on the correct port

### Redis Connection Error

**Problem**: `redis.exceptions.ConnectionError: Error 111 connecting to localhost:6379`

**Solution**:
1. Verify Redis is running: `redis-cli ping`
2. Check REDIS_URL in `.env`
3. Ensure Redis is listening on the correct port

### Migration Error

**Problem**: `alembic.util.exc.CommandError: Can't locate revision identified by`

**Solution**:
1. Check migration files in `migrations/versions/`
2. Verify database is in sync: `alembic current`
3. Reset database if needed: `alembic downgrade base` then `alembic upgrade head`

### Import Error

**Problem**: `ModuleNotFoundError: No module named 'app'`

**Solution**:
1. Ensure you're in the `backend` directory
2. Verify virtual environment is activated
3. Reinstall dependencies: `pip install -r requirements.txt`

## Performance Optimization

### Database Query Optimization

- Use indexes on frequently queried columns
- Use eager loading for relationships
- Avoid N+1 queries with proper joins
- Use pagination for large result sets

### Caching

- Use Redis for session caching
- Cache frequently accessed data
- Implement cache invalidation strategies
- Monitor cache hit rates

### Rate Limiting

- Configure rate limits in `.env`
- Monitor rate limit violations
- Adjust limits based on usage patterns

## Security Best Practices

### Password Security

- Passwords are hashed with bcrypt (salt rounds ≥ 10)
- Never log passwords
- Use strong password requirements
- Implement password reset functionality

### Token Security

- JWT tokens expire after 24 hours
- Refresh tokens expire after 7 days
- Tokens are signed with HS256 or RS256
- Use HTTPS in production

### Input Validation

- Validate all user inputs
- Sanitize inputs to prevent injection attacks
- Use Pydantic for schema validation
- Implement rate limiting to prevent brute force

### CORS Configuration

- Configure allowed origins in `.env`
- Use specific origins instead of wildcard
- Include credentials only when necessary
- Test CORS configuration thoroughly

## Deployment

### Production Checklist

- [ ] Set `ENVIRONMENT=production` in `.env`
- [ ] Set strong `JWT_SECRET_KEY`
- [ ] Configure `CORS_ORIGINS` for production domain
- [ ] Set up PostgreSQL with backups
- [ ] Set up Redis with persistence
- [ ] Configure logging and monitoring
- [ ] Set up SSL/TLS certificates
- [ ] Configure rate limiting appropriately
- [ ] Run database migrations
- [ ] Test all endpoints
- [ ] Set up health checks
- [ ] Configure auto-scaling if needed

### Docker Deployment

```bash
# Build production image
docker build -t evopulse-backend:1.0.0 .

# Push to registry
docker push evopulse-backend:1.0.0

# Deploy with Docker Compose
docker-compose -f docker-compose.prod.yml up -d
```

## Contributing

### Code Style

- Follow PEP 8 style guide
- Use type hints on all functions
- Write docstrings for classes and public methods
- Keep functions small and focused
- Use meaningful variable names

### Testing Requirements

- Write unit tests for all new functions
- Write integration tests for API endpoints
- Write property-based tests for core logic
- Maintain minimum 80% code coverage
- All tests must pass before submitting PR

### Commit Messages

- Use descriptive commit messages
- Start with verb: "Add", "Fix", "Update", "Remove"
- Reference issue numbers: "Fix #123"
- Keep messages concise but informative

### Pull Request Process

1. Create feature branch: `git checkout -b feature/my-feature`
2. Make changes and commit: `git commit -m "Add my feature"`
3. Push to remote: `git push origin feature/my-feature`
4. Create pull request with description
5. Ensure all tests pass
6. Request code review
7. Address review comments
8. Merge when approved

## Resources

- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [SQLAlchemy Documentation](https://docs.sqlalchemy.org/)
- [Alembic Documentation](https://alembic.sqlalchemy.org/)
- [Pytest Documentation](https://docs.pytest.org/)
- [Pydantic Documentation](https://docs.pydantic.dev/)
- [JWT Documentation](https://jwt.io/)
- [Bcrypt Documentation](https://github.com/pyca/bcrypt)

## Support

For issues or questions:
1. Check existing issues on GitHub
2. Review documentation
3. Ask in team chat
4. Create new issue with detailed description
