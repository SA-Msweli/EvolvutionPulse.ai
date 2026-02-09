# Local Development Setup

Complete guide for setting up EvoPulse.ai for local development.

## Prerequisites

- **Docker & Docker Compose** - For PostgreSQL and Redis
- **Python 3.11+** - For backend
- **Flutter 3.0+** - For mobile app
- **Git** - For version control
- **Node.js 18+** - For deployment tools (optional)

## Quick Setup (5 minutes)

### 1. Clone Repository
```bash
git clone <repo>
cd evopulse
```

### 2. Start Services
```bash
docker-compose up -d postgres redis
```

### 3. Setup Backend
```bash
cd backend
cp .env.example .env
pip install -r requirements.txt
python migrate.py
python -m uvicorn app.main:app --reload
```

### 4. Setup Mobile (new terminal)
```bash
cd mobile
flutter pub get
flutter pub run build_runner build
flutter run
```

### 5. Verify
- Backend: http://localhost:8000/health
- API Docs: http://localhost:8000/docs
- Mobile: Running on emulator/device

## Detailed Setup

### Backend Setup

#### 1. Install Python Dependencies
```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

#### 2. Configure Environment
```bash
cp .env.example .env
```

Edit `.env` with your values:
```bash
# Database
DATABASE_URL=postgresql://evopulse:evopulse@localhost:5432/evopulse
REDIS_URL=redis://localhost:6379/0

# API
API_BASE_URL=http://localhost:8000
ENVIRONMENT=development
DEBUG=true

# Security
JWT_SECRET_KEY=your-secret-key-change-in-production
CORS_ORIGINS=http://localhost:3000,http://localhost:8081

# AI
GEMINI_API_KEY=your-gemini-api-key
```

#### 3. Start Database Services
```bash
docker-compose up -d postgres redis
```

Verify services:
```bash
docker-compose ps
```

#### 4. Run Migrations
```bash
python migrate.py
```

#### 5. Start Backend Server
```bash
python -m uvicorn app.main:app --reload
```

Server runs at: http://localhost:8000

#### 6. Access API Documentation
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### Mobile Setup

#### 1. Install Flutter
```bash
# Check if Flutter is installed
flutter --version

# If not installed, follow: https://flutter.dev/docs/get-started/install
```

#### 2. Install Dependencies
```bash
cd mobile
flutter pub get
```

#### 3. Generate Code
```bash
flutter pub run build_runner build --delete-conflicting-outputs
```

#### 4. Configure Firebase (Optional)
- Download `google-services.json` (Android)
- Download `GoogleService-Info.plist` (iOS)
- Place in appropriate directories

#### 5. Run App
```bash
# On Android emulator
flutter run -d android

# On iOS simulator
flutter run -d ios

# On connected device
flutter run
```

## Docker Compose Services

### PostgreSQL
- **Host**: localhost
- **Port**: 5432
- **User**: evopulse
- **Password**: evopulse
- **Database**: evopulse

### Redis
- **Host**: localhost
- **Port**: 6379
- **Database**: 0

### Useful Commands
```bash
# Start all services
docker-compose up -d

# Stop all services
docker-compose down

# View logs
docker-compose logs -f

# Access PostgreSQL
docker-compose exec postgres psql -U evopulse -d evopulse

# Access Redis
docker-compose exec redis redis-cli
```

## Environment Variables

### Backend (.env)

**Required:**
- `DATABASE_URL` - PostgreSQL connection string
- `REDIS_URL` - Redis connection string
- `JWT_SECRET_KEY` - JWT signing key
- `GEMINI_API_KEY` - Gemini API key

**Important:**
- `API_BASE_URL` - API base URL
- `CORS_ORIGINS` - Allowed CORS origins
- `ENVIRONMENT` - Environment type
- `DEBUG` - Debug mode

**Optional:**
- `OPIK_API_KEY` - Opik API key
- `SMTP_*` - Email configuration

See `backend/.env.example` for complete list.

### Mobile (.env)

**Required:**
- `API_BASE_URL` - Backend API URL
- `FIREBASE_PROJECT_ID` - Firebase project ID

**Optional:**
- `ENABLE_NOTIFICATIONS` - Enable push notifications
- `ENABLE_CALENDAR_SYNC` - Enable calendar sync
- `ENABLE_OFFLINE_MODE` - Enable offline mode

## Troubleshooting

### Database Connection Error
```bash
# Check if PostgreSQL is running
docker-compose ps postgres

# Check connection
python test_db_connection.py

# View logs
docker-compose logs postgres
```

### Redis Connection Error
```bash
# Check if Redis is running
docker-compose ps redis

# Test connection
redis-cli ping

# View logs
docker-compose logs redis
```

### Port Already in Use
```bash
# Find process using port
lsof -i :8000  # Backend
lsof -i :5432  # PostgreSQL
lsof -i :6379  # Redis

# Kill process
kill -9 <PID>
```

### Flutter Build Issues
```bash
# Clean build
flutter clean

# Get dependencies
flutter pub get

# Generate code
flutter pub run build_runner clean
flutter pub run build_runner build
```

### Python Virtual Environment Issues
```bash
# Deactivate current environment
deactivate

# Remove virtual environment
rm -rf venv

# Create new environment
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Development Workflow

### Backend Development
```bash
# Terminal 1: Start services
docker-compose up -d postgres redis

# Terminal 2: Start backend
cd backend
python -m uvicorn app.main:app --reload
```

### Mobile Development
```bash
# Terminal 3: Start mobile
cd mobile
flutter run
```

### Running Tests
```bash
# Backend tests
cd backend
pytest

# Mobile tests
cd mobile
flutter test
```

### Code Quality
```bash
# Backend
cd backend
black app/
flake8 app/
mypy app/

# Mobile
cd mobile
flutter analyze
dart format lib/
```

## IDE Setup

### VS Code

#### Extensions
- Python
- Dart
- Flutter
- PostgreSQL
- REST Client

#### Settings
```json
{
  "python.linting.enabled": true,
  "python.linting.pylintEnabled": true,
  "python.formatting.provider": "black",
  "dart.enableSdkFormatter": true,
  "[python]": {
    "editor.defaultFormatter": "ms-python.python",
    "editor.formatOnSave": true
  }
}
```

### PyCharm

#### Configuration
- Set Python interpreter to virtual environment
- Enable Django support
- Configure PostgreSQL data source

### Android Studio

#### Configuration
- Set Flutter SDK path
- Set Dart SDK path
- Configure Android emulator

## Next Steps

1. Read [Backend README](../backend/README.md)
2. Read [Mobile README](../mobile/README.md)
3. Explore [API Documentation](backend/API.md)
4. Check [Contributing Guide](CONTRIBUTING.md)

## Support

- **Issues**: Open GitHub issue
- **Questions**: Start GitHub discussion
- **Documentation**: See [docs/INDEX.md](INDEX.md)
