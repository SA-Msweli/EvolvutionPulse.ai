# EvoPulse.ai

AI-powered goal planning and task management system that helps users reach their goals through intelligent plan generation, adaptive coaching, and cross-platform synchronization.

## Overview

EvoPulse.ai is a mobile-first application that combines goal management, AI-driven planning, and adaptive coaching to help users achieve their objectives. The system integrates with multiple calendar platforms (iOS, Microsoft, Android) and uses Opik for systematic experiment tracking and AI performance measurement.

### Key Features

- **AI-Powered Planning**: Generate detailed, personalized plans from goals using Gemini 3
- **Adaptive Coaching**: AI coach adjusts difficulty and recommendations based on user performance
- **Cross-Platform Sync**: Seamless synchronization across iOS, Android, and Microsoft calendars
- **Progress Tracking**: Real-time progress monitoring with success rate analytics
- **Community Sharing**: Share trained AI models with the community
- **Observability**: Comprehensive experiment tracking with Opik for continuous improvement

## Technology Stack

### Backend
- **Framework**: FastAPI (Python 3.11+)
- **Database**: PostgreSQL 15 (Docker)
- **Cache/Queue**: Redis 7 (Docker)
- **LLM**: Gemini 3 (Google AI Studio)
- **Observability**: Opik (open-source)
- **Containerization**: Docker & Docker Compose

### Mobile
- **Framework**: Flutter (iOS/Android)
- **State Management**: Provider
- **Local Storage**: SQLite
- **Notifications**: Firebase Cloud Messaging (FCM), Apple Push Notification (APNs)

### Frontend (Prototype)
- **Framework**: React 19 with TypeScript
- **Build Tool**: Vite
- **Styling**: Tailwind CSS

## Project Structure

```
EvoPulse.ai/
├── backend/                          # FastAPI backend service
│   ├── app/
│   │   ├── api/                     # API routes
│   │   ├── core/                    # Core modules (config, security, Gemini client)
│   │   ├── middleware/              # Middleware (error handling, logging, rate limiting)
│   │   ├── models/                  # Database models (User, Session, AuditLog)
│   │   ├── repositories/            # Data access layer
│   │   ├── schemas/                 # Pydantic schemas
│   │   ├── services/                # Business logic
│   │   └── utils/                   # Utilities
│   ├── tests/                       # Test suite
│   ├── migrations/                  # Alembic database migrations
│   ├── requirements.txt             # Python dependencies
│   ├── Dockerfile                   # Backend container
│   └── README.md                    # Backend documentation
│
├── evopluse.ai/                      # Frontend & mobile prototypes
│   ├── index.tsx                    # React prototype
│   ├── flutter_main.dart            # Flutter mobile app
│   ├── server_main.py               # Prototype server
│   └── package.json                 # Frontend dependencies
│
├── docs/                            # Documentation
│   ├── DESIGN.md                    # System design
│   └── diagrams/                    # Architecture diagrams
│
├── docker-compose.yml               # Docker Compose configuration
└── README.md                        # This file
```

## Getting Started

### Prerequisites

- Docker & Docker Compose
- Python 3.11+ (for local backend development)
- Node.js 18+ (for frontend development)
- Flutter SDK (for mobile development)
- Google AI Studio API key (for Gemini 3)

### Quick Start with Docker

```bash
# Clone the repository
git clone https://github.com/evopulse-ai/evopulse.ai.git
cd evopulse.ai

# Set up environment variables
cp .env.example .env
# Edit .env and add your GEMINI_API_KEY

# Start all services (PostgreSQL, Redis, Backend)
docker-compose up

# Backend will be available at http://localhost:8000
# API documentation at http://localhost:8000/docs
```

### Local Backend Development

```bash
# Create virtual environment
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set up environment
cp .env.example .env

# Run database migrations
alembic upgrade head

# Start development server
uvicorn app.main:app --reload
```

### Frontend Development

```bash
cd evopluse.ai

# Install dependencies
npm install

# Start development server
npm run dev

# Build for production
npm run build
```

## API Documentation

### Authentication

All API endpoints (except `/health`) require JWT authentication:

```bash
Authorization: Bearer <access_token>
```

### Core Endpoints

#### Authentication
- `POST /api/v1/auth/register` - Register new user
- `POST /api/v1/auth/login` - Authenticate user
- `POST /api/v1/auth/logout` - Invalidate session
- `POST /api/v1/auth/refresh` - Refresh access token
- `POST /api/v1/auth/verify-email` - Verify email address

#### Users
- `GET /api/v1/users/me` - Get current user profile
- `PUT /api/v1/users/me` - Update current user
- `DELETE /api/v1/users/me` - Delete account

#### Health
- `GET /api/v1/health` - System health check
- `GET /api/v1/health/ready` - Readiness probe

See [Backend API Design Guide](docs/backend-api-design.md) for complete API documentation.

## Database Schema

### Core Tables

**users**
- id (UUID, primary key)
- email (unique)
- password_hash (bcrypt)
- name
- email_verified
- created_at, updated_at, deleted_at (soft delete)

**sessions**
- id (UUID, primary key)
- user_id (foreign key)
- token_hash
- ip_address, user_agent
- expires_at, last_activity_at
- created_at, updated_at, deleted_at

**audit_logs**
- id (UUID, primary key)
- user_id (foreign key, nullable)
- action, resource_type, resource_id
- ip_address, status
- created_at, updated_at, deleted_at

See [Database Migrations](backend/migrations/versions/) for complete schema.

## Development Workflow

### Running Tests

```bash
cd backend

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
isort app tests

# Lint
flake8 app tests

# Type checking
mypy app
```

### Database Migrations

```bash
# Create new migration
alembic revision --autogenerate -m "Description"

# Apply migrations
alembic upgrade head

# Rollback
alembic downgrade -1
```

## Architecture

### Layered Architecture

The backend follows a clean layered architecture:

1. **API Layer**: FastAPI route handlers with request validation
2. **Service Layer**: Business logic and domain operations
3. **Repository Layer**: Data access abstraction
4. **Database Layer**: SQLAlchemy ORM with PostgreSQL

### Key Components

- **AuthService**: User authentication and JWT token management
- **UserService**: User account management
- **RateLimiter**: Request rate limiting (100 req/min per user)
- **GeminiClient**: Gemini 3 API integration
- **DatabaseManager**: Async connection pooling and session management

See [Backend Design Document](docs/DESIGN.md) for detailed architecture.

## Specifications

The project is organized into 11 feature specifications:

1. **Core Backend Infrastructure** - Authentication, database, API scaffolding
2. **Opik Integration** - Experiment tracking and observability
3. **Goal Management** - Create, read, update, delete goals
4. **Plan Generation** - AI-powered plan generation from goals
5. **Task Management** - Task CRUD and status tracking
6. **Progress Tracking** - Progress metrics and analytics
7. **Calendar Integration** - iOS, Microsoft, Android calendar sync
8. **Notification System** - Push notifications and reminders
9. **AI Coach Agent** - Adaptive coaching recommendations
10. **Community Sharing** - Share trained AI models
11. **Mobile App** - Flutter iOS/Android application

## Development Standards

### Code Style

- Follow PEP 8 for Python
- Use type hints on all functions
- Write docstrings for classes and public methods
- Use meaningful variable names

### Testing

- Write unit tests for all new functions
- Write integration tests for API endpoints
- Write property-based tests for core logic
- Maintain minimum 80% code coverage

### Security

- Passwords hashed with bcrypt (salt rounds ≥ 10)
- JWT tokens with 24-hour expiration
- HTTPS enforced in production
- Input sanitization on all endpoints
- Rate limiting to prevent abuse

## Deployment

### Docker Deployment

```bash
# Build production image
docker build -t evopulse-backend:1.0.0 ./backend

# Run with Docker Compose
docker-compose up -d

# View logs
docker-compose logs -f backend
```

### Environment Configuration

Create `.env` file with:

```env
# Database
DATABASE_URL=postgresql://postgres:postgres@postgres:5432/evopulse

# Redis
REDIS_URL=redis://redis:6379/0

# JWT
JWT_SECRET_KEY=your-secret-key-here

# Gemini
GEMINI_API_KEY=your-api-key-here

# CORS
CORS_ORIGINS=["http://localhost:3000", "https://app.evopulse.ai"]

# Environment
ENVIRONMENT=development
DEBUG=true
```

## Monitoring & Observability

### Health Checks

```bash
# System health
curl http://localhost:8000/api/v1/health

# Readiness probe
curl http://localhost:8000/api/v1/health/ready
```

### Logging

All requests are logged with:
- Request ID (UUID)
- Method and path
- Status code
- Response time
- User ID (if authenticated)

Logs are available in structured JSON format for easy parsing.

### Opik Integration

Opik tracks:
- Plan generation traces
- AI coach recommendations
- User feedback and ratings
- Experiment comparisons
- Performance metrics

## Contributing

### Getting Started

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Make changes and commit: `git commit -m "Add my feature"`
4. Push to remote: `git push origin feature/my-feature`
5. Create a pull request

### Pull Request Process

1. Ensure all tests pass: `pytest`
2. Ensure code quality: `black`, `flake8`, `mypy`
3. Update documentation if needed
4. Request code review
5. Address review comments
6. Merge when approved

## Troubleshooting

### Database Connection Error

```
psycopg2.OperationalError: could not connect to server
```

**Solution**: Ensure PostgreSQL is running and DATABASE_URL is correct.

### Redis Connection Error

```
redis.exceptions.ConnectionError: Error 111 connecting to localhost:6379
```

**Solution**: Ensure Redis is running and REDIS_URL is correct.

### Import Error

```
ModuleNotFoundError: No module named 'app'
```

**Solution**: Ensure you're in the `backend` directory and virtual environment is activated.

## Resources

- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [SQLAlchemy Documentation](https://docs.sqlalchemy.org/)
- [Alembic Documentation](https://alembic.sqlalchemy.org/)
- [Pytest Documentation](https://docs.pytest.org/)
- [Opik Documentation](https://www.comet.com/docs/opik/)
- [Gemini API Documentation](https://ai.google.dev/)
- [Flutter Documentation](https://flutter.dev/)

## License

MIT License - see LICENSE file for details.

## Support

For issues, questions, or suggestions:

1. Check existing issues on GitHub
2. Review documentation in `/docs`
3. Create a new issue with detailed description
4. Contact the team in the project chat