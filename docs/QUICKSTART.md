# Quick Start Guide

Get EvoPulse.ai running in 5 minutes.

## Prerequisites

- Docker & Docker Compose
- Python 3.11+
- Flutter 3.0+

## 5-Minute Setup

### Terminal 1: Start Services
```bash
docker-compose up -d postgres redis
```

### Terminal 2: Start Backend
```bash
cd backend
cp .env.example .env
pip install -r requirements.txt
python migrate.py
python -m uvicorn app.main:app --reload
```

### Terminal 3: Start Mobile
```bash
cd mobile
flutter pub get
flutter pub run build_runner build
flutter run
```

## Verify

- **Backend Health**: http://localhost:8000/health
- **API Docs**: http://localhost:8000/docs
- **Mobile**: Running on emulator/device

## Next Steps

1. Read [Backend README](backend/README.md)
2. Read [Mobile README](mobile/README.md)
3. Explore [API Documentation](docs/backend/API.md)
4. Check [Full Setup Guide](SETUP.md)

## Common Commands

### Backend
```bash
# Run tests
pytest

# Code quality
black app/ && flake8 app/

# Database migrations
python migrate.py
```

### Mobile
```bash
# Run tests
flutter test

# Code quality
flutter analyze && dart format lib/

# Generate code
flutter pub run build_runner build
```

## Troubleshooting

### Port Already in Use
```bash
# Kill process using port
lsof -i :8000  # Backend
kill -9 <PID>
```

### Database Connection Error
```bash
# Check if PostgreSQL is running
docker-compose ps postgres

# View logs
docker-compose logs postgres
```

### Flutter Build Issues
```bash
flutter clean
flutter pub get
flutter pub run build_runner build --delete-conflicting-outputs
```

## Support

- **Issues**: Open GitHub issue
- **Questions**: Start GitHub discussion
- **Documentation**: See [docs/INDEX.md](INDEX.md)
