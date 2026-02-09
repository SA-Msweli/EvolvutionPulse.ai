# Troubleshooting Guide

Common issues and solutions for EvoPulse.ai development.

## Backend Issues

### Database Connection Errors

#### Error: "could not connect to server: Connection refused"
**Cause**: PostgreSQL container not running

**Solution**:
```bash
# Start Docker containers
docker-compose up -d

# Verify PostgreSQL is running
docker-compose ps

# Check logs
docker-compose logs postgres
```

#### Error: "FATAL: password authentication failed for user 'evopulse'"
**Cause**: Wrong credentials or database not initialized

**Solution**:
```bash
# Check .env file has correct credentials
cat .env

# Restart database
docker-compose down
docker-compose up -d postgres

# Wait for database to be ready
sleep 10

# Run migrations
alembic upgrade head
```

#### Error: "database 'evopulse' does not exist"
**Cause**: Database not created

**Solution**:
```bash
# Connect to PostgreSQL
docker-compose exec postgres psql -U postgres

# Create database
CREATE DATABASE evopulse;

# Exit
\q

# Run migrations
alembic upgrade head
```

### API Errors

#### Error: "ModuleNotFoundError: No module named 'app'"
**Cause**: Python path not set correctly

**Solution**:
```bash
# Install dependencies
pip install -r requirements.txt

# Run from backend directory
cd backend
python -m uvicorn app.main:app --reload
```

#### Error: "Uvicorn not found"
**Cause**: Dependencies not installed

**Solution**:
```bash
# Install dependencies
pip install -r requirements.txt

# Verify installation
pip list | grep uvicorn
```

#### Error: "CORS error: Origin not allowed"
**Cause**: Frontend origin not in CORS configuration

**Solution**:
```python
# In app/core/config.py
CORS_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:8081",
    "https://app.evopulse.ai"
]

# Or in app/main.py
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### Gemini Integration Issues

#### Error: "API key not found"
**Cause**: GEMINI_API_KEY not set in environment

**Solution**:
```bash
# Set environment variable
export GEMINI_API_KEY="your-api-key"

# Or add to .env
echo "GEMINI_API_KEY=your-api-key" >> .env

# Verify
echo $GEMINI_API_KEY
```

#### Error: "Invalid API key"
**Cause**: API key is incorrect or expired

**Solution**:
1. Go to [Google AI Studio](https://aistudio.google.com/app/apikey)
2. Create new API key
3. Update GEMINI_API_KEY in .env
4. Restart backend

#### Error: "Rate limit exceeded"
**Cause**: Too many requests to Gemini API

**Solution**:
```python
# Implement exponential backoff
import asyncio
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10)
)
async def call_gemini(prompt):
    return await gemini_client.generate(prompt)
```

### Opik Integration Issues

#### Error: "Opik server not responding"
**Cause**: Opik service not running or not configured

**Solution**:
```bash
# Check Opik configuration
cat .env | grep OPIK

# If using local Opik, start it
docker-compose up -d opik

# Verify connection
curl http://localhost:5173/api/health
```

#### Error: "Failed to record trace"
**Cause**: Opik client not initialized properly

**Solution**:
```python
# In app/core/opik_client.py
from opik import Opik

opik_client = Opik(
    api_key=settings.OPIK_API_KEY,
    workspace=settings.OPIK_WORKSPACE
)

# Verify initialization
try:
    opik_client.health_check()
except Exception as e:
    logger.error(f"Opik health check failed: {e}")
```

### Migration Issues

#### Error: "Alembic migration failed"
**Cause**: Database schema mismatch

**Solution**:
```bash
# Check migration status
alembic current

# View pending migrations
alembic heads

# Upgrade to latest
alembic upgrade head

# If stuck, downgrade and retry
alembic downgrade -1
alembic upgrade head
```

#### Error: "Target database is not up to date"
**Cause**: Migrations not applied

**Solution**:
```bash
# Apply all pending migrations
alembic upgrade head

# Verify
alembic current
```

## Mobile Issues

### Flutter Setup Issues

#### Error: "Flutter not found"
**Cause**: Flutter not installed or not in PATH

**Solution**:
```bash
# Install Flutter
# See https://flutter.dev/docs/get-started/install

# Add to PATH
export PATH="$PATH:$HOME/flutter/bin"

# Verify
flutter --version
```

#### Error: "Android SDK not found"
**Cause**: Android SDK not installed

**Solution**:
```bash
# Install Android SDK
# See https://developer.android.com/studio

# Set ANDROID_HOME
export ANDROID_HOME=$HOME/Android/Sdk
export PATH=$PATH:$ANDROID_HOME/tools:$ANDROID_HOME/platform-tools

# Verify
flutter doctor
```

#### Error: "Xcode not found" (iOS)
**Cause**: Xcode not installed

**Solution**:
```bash
# Install Xcode from App Store
# Or install command line tools
xcode-select --install

# Verify
flutter doctor
```

### Dependency Issues

#### Error: "pub get failed"
**Cause**: Dependency resolution failed

**Solution**:
```bash
# Clean pub cache
flutter pub cache clean

# Get dependencies again
flutter pub get

# Or upgrade
flutter pub upgrade
```

#### Error: "Gradle build failed"
**Cause**: Android build configuration issue

**Solution**:
```bash
# Clean build
flutter clean

# Get dependencies
flutter pub get

# Build again
flutter build apk
```

### Code Generation Issues

#### Error: "build_runner not found"
**Cause**: build_runner not installed

**Solution**:
```bash
# Add to pubspec.yaml
dev_dependencies:
  build_runner: ^2.4.0
  freezed: ^2.4.0
  json_serializable: ^6.7.0

# Get dependencies
flutter pub get

# Run code generation
flutter pub run build_runner build
```

#### Error: "Code generation failed"
**Cause**: Syntax error in model files

**Solution**:
```bash
# Check for syntax errors
flutter analyze

# Fix errors in model files
# Then retry code generation
flutter pub run build_runner build --delete-conflicting-outputs
```

### Runtime Issues

#### Error: "MissingPluginException"
**Cause**: Plugin not properly integrated

**Solution**:
```bash
# Clean and rebuild
flutter clean
flutter pub get

# Rebuild app
flutter run

# Or for iOS
cd ios
rm -rf Pods
rm Podfile.lock
cd ..
flutter pub get
flutter run
```

#### Error: "Null safety error"
**Cause**: Null safety violation

**Solution**:
```dart
// Use null coalescing operator
final value = data ?? defaultValue;

// Use null-aware operators
final length = data?.length ?? 0;

// Use late keyword for lazy initialization
late final String value;

// Use required keyword for required parameters
Widget build({required BuildContext context}) {
  // ...
}
```

#### Error: "State not updating"
**Cause**: Provider not notifying listeners

**Solution**:
```dart
// Make sure to call notifyListeners()
class GoalProvider extends ChangeNotifier {
  void updateGoal(Goal goal) {
    _goal = goal;
    notifyListeners();  // Don't forget this!
  }
}

// Or use Consumer to rebuild
Consumer<GoalProvider>(
  builder: (context, goalProvider, _) {
    return Text(goalProvider.goal.title);
  },
)
```

### API Connection Issues

#### Error: "Connection refused"
**Cause**: Backend not running or wrong URL

**Solution**:
```dart
// Check API URL in environment
const String apiUrl = 'http://localhost:8000';

// Verify backend is running
// Start backend: python -m uvicorn app.main:app --reload

// Check network connectivity
final connectivity = await Connectivity().checkConnectivity();
if (connectivity == ConnectivityResult.none) {
  // No internet connection
}
```

#### Error: "SSL certificate error"
**Cause**: HTTPS certificate issue

**Solution**:
```dart
// For development, disable certificate verification (NOT for production)
final dio = Dio();
dio.httpClientAdapter = HttpClientAdapter()
  ..onHttpClientCreate = (client) {
    client.badCertificateCallback = (cert, host, port) => true;
    return client;
  };

// For production, use proper certificates
```

### Notification Issues

#### Error: "Firebase not initialized"
**Cause**: Firebase setup incomplete

**Solution**:
```bash
# Install Firebase CLI
npm install -g firebase-tools

# Configure Firebase
firebase login
firebase init

# Generate Firebase config
flutterfire configure

# Verify in main.dart
await Firebase.initializeApp(
  options: DefaultFirebaseOptions.currentPlatform,
);
```

#### Error: "Notification not received"
**Cause**: FCM token not registered or permissions not granted

**Solution**:
```dart
// Request notification permissions
final messaging = FirebaseMessaging.instance;
await messaging.requestPermission();

// Get FCM token
final token = await messaging.getToken();
print('FCM Token: $token');

// Send token to backend
await apiClient.registerFcmToken(token);
```

## Testing Issues

### Backend Test Issues

#### Error: "Database connection failed in tests"
**Cause**: Docker not running or database not accessible

**Solution**:
```bash
# Start Docker
docker-compose up -d

# Verify database is running
docker-compose ps

# Run tests
pytest tests/integration/
```

#### Error: "Test timeout"
**Cause**: Test taking too long or hanging

**Solution**:
```python
# Add timeout to test
@pytest.mark.timeout(10)
def test_something():
    # Test code
    pass

# Or increase timeout
pytest --timeout=30
```

#### Error: "Deprecation warning treated as error"
**Cause**: Using deprecated API

**Solution**:
1. Identify the deprecated API
2. Find the replacement in documentation
3. Update code to use new API
4. Verify warning is gone

Example:
```python
# Old (deprecated)
class Config:
    orm_mode = True

# New
from pydantic import ConfigDict
model_config = ConfigDict(from_attributes=True)
```

### Mobile Test Issues

#### Error: "Widget test failed"
**Cause**: Widget not found or state not updated

**Solution**:
```dart
// Use pump to rebuild widget
await tester.pump();

// Use pumpWidget to render widget
await tester.pumpWidget(MyApp());

// Find widget
expect(find.byType(FloatingActionButton), findsOneWidget);

// Tap widget
await tester.tap(find.byType(FloatingActionButton));
await tester.pump();
```

## Performance Issues

### Backend Performance

#### Slow API responses
**Cause**: Inefficient database queries

**Solution**:
```python
# Use eager loading
goals = db.query(Goal).options(
    joinedload(Goal.tasks)
).all()

# Add database indexes
class Goal(Base):
    __table_args__ = (
        Index('idx_user_id', 'user_id'),
        Index('idx_status', 'status'),
    )

# Use pagination
goals = db.query(Goal).limit(20).offset(0).all()
```

#### High memory usage
**Cause**: Loading too much data into memory

**Solution**:
```python
# Use pagination
# Use streaming for large datasets
# Clear caches periodically
# Profile with memory_profiler
```

### Mobile Performance

#### Slow app startup
**Cause**: Too much initialization on startup

**Solution**:
```dart
// Lazy load screens
// Defer non-critical initialization
// Use FutureBuilder for async data
// Profile with DevTools
```

#### Jank during scrolling
**Cause**: Expensive operations in build()

**Solution**:
```dart
// Use ListView.builder instead of ListView
// Move expensive operations out of build()
// Use const constructors
// Profile with DevTools
```

## Deployment Issues

### Vercel Deployment

#### Error: "Build failed"
**Cause**: Dependencies not installed or build script failed

**Solution**:
```bash
# Check build logs
vercel logs

# Verify requirements.txt
cat requirements.txt

# Test build locally
pip install -r requirements.txt
python -m pytest
```

#### Error: "Function timeout"
**Cause**: Function taking too long to execute

**Solution**:
```python
# Optimize database queries
# Use caching
# Implement pagination
# Reduce payload size
```

## Getting Help

### Resources
- [Flutter Documentation](https://flutter.dev/docs)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [PostgreSQL Documentation](https://www.postgresql.org/docs/)
- [Gemini API Documentation](https://ai.google.dev/docs)
- [Opik Documentation](https://opik.comet.com/docs)

### Debugging Tips
1. Check logs: `docker-compose logs`
2. Use debugger: `pdb` (Python), `DevTools` (Flutter)
3. Add print statements
4. Check environment variables
5. Verify file permissions
6. Check network connectivity
7. Review recent changes

### Reporting Issues
1. Describe the problem clearly
2. Include error messages
3. Include steps to reproduce
4. Include environment details
5. Include relevant logs
6. Create minimal reproducible example
