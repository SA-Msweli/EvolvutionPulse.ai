# Dependencies Reference

Complete reference for all project dependencies and their versions.

## Backend Dependencies

### Core Framework
- **fastapi**: 0.104.1 - Modern web framework
- **uvicorn**: 0.24.0 - ASGI server
- **pydantic**: 2.5.0 - Data validation
- **python-dotenv**: 1.0.0 - Environment variables

### Database
- **sqlalchemy**: 2.0.23 - ORM
- **alembic**: 1.12.1 - Database migrations
- **psycopg2-binary**: 2.9.9 - PostgreSQL adapter
- **asyncpg**: 0.29.0 - Async PostgreSQL driver

### Caching & Queues
- **redis**: 5.0.1 - Redis client
- **aioredis**: 2.0.1 - Async Redis client

### Authentication & Security
- **python-jose**: 3.3.0 - JWT tokens
- **passlib**: 1.7.4 - Password hashing
- **bcrypt**: 4.1.1 - Bcrypt hashing
- **cryptography**: 41.0.7 - Cryptographic recipes

### AI Integration
- **google-generativeai**: 0.3.0 - Gemini API
- **opik**: 0.1.0 - Opik observability

### HTTP & API
- **httpx**: 0.25.2 - HTTP client
- **requests**: 2.31.0 - HTTP library
- **aiohttp**: 3.9.1 - Async HTTP client

### Utilities
- **python-multipart**: 0.0.6 - Multipart form data
- **email-validator**: 2.1.0 - Email validation
- **python-dateutil**: 2.8.2 - Date utilities
- **pytz**: 2023.3 - Timezone support

### Development
- **pytest**: 7.4.3 - Testing framework
- **pytest-asyncio**: 0.21.1 - Async test support
- **pytest-cov**: 4.1.0 - Coverage reporting
- **hypothesis**: 6.88.0 - Property-based testing
- **black**: 23.12.0 - Code formatter
- **pylint**: 3.0.3 - Code linter
- **mypy**: 1.7.1 - Type checker
- **isort**: 5.13.2 - Import sorter

### Production
- **gunicorn**: 21.2.0 - WSGI server
- **python-json-logger**: 2.0.7 - JSON logging

## Mobile Dependencies

### Core Framework
- **flutter**: 3.16.0 - UI framework
- **dart**: 3.2.0 - Programming language

### State Management
- **provider**: 6.0.0 - State management
- **riverpod**: 2.4.0 - Alternative state management

### HTTP & API
- **dio**: 5.3.0 - HTTP client
- **http**: 1.1.0 - HTTP library
- **retrofit**: 4.0.0 - HTTP client generator

### Local Storage
- **sqflite**: 2.3.0 - SQLite database
- **shared_preferences**: 2.2.0 - Key-value storage
- **hive**: 2.2.0 - NoSQL database
- **path_provider**: 2.1.0 - File paths

### Firebase
- **firebase_core**: 2.24.0 - Firebase core
- **firebase_messaging**: 14.6.0 - Push notifications
- **firebase_analytics**: 10.7.0 - Analytics

### Notifications
- **flutter_local_notifications**: 16.1.0 - Local notifications
- **awesome_notifications**: 0.8.0 - Advanced notifications

### Calendar Integration
- **table_calendar**: 3.0.0 - Calendar UI
- **event_kit**: 0.0.1 - iOS calendar
- **android_calendar_provider**: 0.0.1 - Android calendar
- **microsoft_graph_flutter**: 0.0.1 - Microsoft calendar

### UI & Widgets
- **flutter_svg**: 2.0.0 - SVG support
- **cached_network_image**: 3.3.0 - Image caching
- **shimmer**: 3.0.0 - Loading shimmer
- **lottie**: 2.4.0 - Animations
- **intl**: 0.19.0 - Internationalization

### Connectivity
- **connectivity_plus**: 5.0.0 - Network detection
- **internet_connection_checker**: 1.0.0 - Connection check

### Code Generation
- **build_runner**: 2.4.0 - Code generation
- **freezed**: 2.4.0 - Immutable models
- **json_serializable**: 6.7.0 - JSON serialization
- **retrofit_generator**: 8.0.0 - Retrofit generator

### Development
- **flutter_test**: 3.16.0 - Testing framework
- **mockito**: 5.4.0 - Mocking library
- **flutter_lints**: 3.0.0 - Linting rules

## Version Management

### Backend (requirements.txt)
```
fastapi==0.104.1
uvicorn==0.24.0
pydantic==2.5.0
sqlalchemy==2.0.23
alembic==1.12.1
psycopg2-binary==2.9.9
asyncpg==0.29.0
redis==5.0.1
python-jose==3.3.0
passlib==1.7.4
bcrypt==4.1.1
google-generativeai==0.3.0
opik==0.1.0
pytest==7.4.3
pytest-asyncio==0.21.1
pytest-cov==4.1.0
hypothesis==6.88.0
black==23.12.0
pylint==3.0.3
mypy==1.7.1
```

### Mobile (pubspec.yaml)
```yaml
dependencies:
  flutter:
    sdk: flutter
  provider: ^6.0.0
  dio: ^5.3.0
  sqflite: ^2.3.0
  shared_preferences: ^2.2.0
  firebase_core: ^2.24.0
  firebase_messaging: ^14.6.0
  flutter_local_notifications: ^16.1.0
  table_calendar: ^3.0.0
  flutter_svg: ^2.0.0
  intl: ^0.19.0
  connectivity_plus: ^5.0.0

dev_dependencies:
  flutter_test:
    sdk: flutter
  build_runner: ^2.4.0
  freezed: ^2.4.0
  json_serializable: ^6.7.0
  flutter_lints: ^3.0.0
```

## Updating Dependencies

### Backend

#### Check for Updates
```bash
pip list --outdated
```

#### Update Specific Package
```bash
pip install --upgrade package-name
```

#### Update All Packages
```bash
pip install --upgrade -r requirements.txt
```

#### Update requirements.txt
```bash
pip freeze > requirements.txt
```

### Mobile

#### Check for Updates
```bash
flutter pub outdated
```

#### Update Specific Package
```bash
flutter pub upgrade package_name
```

#### Update All Packages
```bash
flutter pub upgrade
```

#### Update pubspec.lock
```bash
flutter pub get
```

## Dependency Security

### Backend

#### Check for Vulnerabilities
```bash
pip install safety
safety check
```

#### Update Vulnerable Packages
```bash
pip install --upgrade vulnerable-package
```

### Mobile

#### Check for Vulnerabilities
```bash
flutter pub outdated --mode=null-safety
```

## Dependency Conflicts

### Backend

#### Resolve Conflicts
```bash
# Show dependency tree
pip install pipdeptree
pipdeptree

# Resolve conflicts
pip install --upgrade package1 package2
```

### Mobile

#### Resolve Conflicts
```bash
# Show dependency tree
flutter pub deps

# Resolve conflicts
flutter pub upgrade
flutter pub get
```

## Production Dependencies

### Backend (requirements-vercel.txt)
Optimized for Vercel serverless:
```
fastapi==0.104.1
uvicorn==0.24.0
pydantic==2.5.0
sqlalchemy==2.0.23
psycopg2-binary==2.9.9
asyncpg==0.29.0
redis==5.0.1
python-jose==3.3.0
passlib==1.7.4
bcrypt==4.1.1
google-generativeai==0.3.0
opik==0.1.0
```

## Dependency Licenses

### Backend
- FastAPI: MIT
- SQLAlchemy: MIT
- Pydantic: MIT
- Google Generative AI: Apache 2.0
- Opik: Apache 2.0

### Mobile
- Flutter: BSD
- Provider: MIT
- Dio: MIT
- Sqflite: BSD
- Firebase: Apache 2.0

## Compatibility Matrix

### Python Versions
- Python 3.11+
- FastAPI 0.104.1+
- SQLAlchemy 2.0+

### Flutter Versions
- Flutter 3.16.0+
- Dart 3.2.0+
- iOS 12.0+
- Android 5.0+

### Database Versions
- PostgreSQL 13+
- Redis 6.0+

## Troubleshooting

### Backend

#### Dependency Conflict
```
Error: Conflicting dependencies
Solution: Use pip-tools to resolve
pip install pip-tools
pip-compile requirements.in
```

#### Import Error
```
Error: ModuleNotFoundError
Solution: Install dependencies
pip install -r requirements.txt
```

### Mobile

#### Dependency Conflict
```
Error: Conflicting dependencies
Solution: Update pubspec.yaml and run
flutter pub get
```

#### Build Error
```
Error: Build failed
Solution: Clean and rebuild
flutter clean
flutter pub get
flutter build apk
```

## Resources

- [PyPI](https://pypi.org/) - Python package index
- [Pub.dev](https://pub.dev/) - Dart/Flutter package index
- [Dependabot](https://dependabot.com/) - Dependency updates
- [Snyk](https://snyk.io/) - Vulnerability scanning
