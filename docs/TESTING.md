# Testing Guide

Comprehensive testing strategy for EvoPulse.ai including unit tests, integration tests, and property-based tests.

## Testing Philosophy

- **No Mocks for Database**: All integration tests use real Docker PostgreSQL
- **Repeatable Tests**: Same inputs produce same results
- **Production-Like**: Tests run against Docker containers
- **Property-Based**: Validate universal correctness properties
- **Comprehensive**: Cover happy paths, edge cases, and error scenarios

## Test Organization

```
backend/tests/
├── unit/                      # Unit tests (can use mocks)
│   ├── test_auth.py
│   ├── test_goals.py
│   ├── test_plans.py
│   └── test_tasks.py
├── integration/               # Integration tests (real database)
│   ├── test_api.py
│   └── test_flows.py
├── property/                  # Property-based tests
│   └── test_properties.py
├── conftest.py               # Pytest fixtures
└── __init__.py

mobile/test/
├── models/                    # Model tests
│   ├── goal_test.dart
│   ├── plan_test.dart
│   └── task_test.dart
├── providers/                 # Provider tests
│   ├── auth_provider_test.dart
│   └── goal_provider_test.dart
└── widget_test.dart          # Widget tests
```

## Unit Tests

### Purpose
Test individual functions and classes in isolation with mocks for external dependencies.

### Guidelines
- Test one function/class per test file
- Use descriptive test names: `test_<function>_<scenario>`
- Cover happy path and error cases
- Mock external services (API, database, email)
- Keep tests fast (< 100ms each)

### Example (Python)
```python
import pytest
from app.services.goal_service import GoalService

class TestGoalService:
    def test_create_goal_success(self):
        """Test creating a goal with valid data"""
        service = GoalService()
        goal = service.create_goal(
            title="Learn Spanish",
            description="Become fluent",
            category="learning"
        )
        assert goal.title == "Learn Spanish"
        assert goal.status == "active"

    def test_create_goal_missing_title(self):
        """Test creating a goal without title raises error"""
        service = GoalService()
        with pytest.raises(ValueError):
            service.create_goal(
                title="",
                description="Become fluent",
                category="learning"
            )
```

### Example (Dart)
```dart
import 'package:flutter_test/flutter_test.dart';
import 'package:evopulse/models/goal.dart';

void main() {
  group('Goal Model', () {
    test('creates goal with valid data', () {
      final goal = Goal(
        id: '1',
        title: 'Learn Spanish',
        description: 'Become fluent',
        status: 'active',
      );
      expect(goal.title, 'Learn Spanish');
      expect(goal.status, 'active');
    });

    test('fromJson creates goal from JSON', () {
      final json = {
        'id': '1',
        'title': 'Learn Spanish',
        'description': 'Become fluent',
        'status': 'active',
      };
      final goal = Goal.fromJson(json);
      expect(goal.title, 'Learn Spanish');
    });
  });
}
```

## Integration Tests

### Purpose
Test end-to-end flows with real database and API calls.

### Requirements
- Docker containers must be running: `docker-compose up -d`
- PostgreSQL credentials: user=evopulse, password=evopulse, database=evopulse
- Tests will be skipped if Docker is unavailable
- Database state must be consistent between test runs

### Guidelines
- Use real database connections (no mocks)
- Set up known database state before each test
- Clean up test data after each test
- Test complete user flows
- Validate response formats match API specification

### Setup
```python
import pytest
import asyncpg
from app.main import app
from httpx import AsyncClient

@pytest.fixture
async def db():
    """Connect to test database"""
    conn = await asyncpg.connect(
        user='evopulse',
        password='evopulse',
        database='evopulse',
        host='localhost',
        port=5432
    )
    yield conn
    await conn.close()

@pytest.fixture
async def client():
    """Create test client"""
    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client
```

### Example
```python
@pytest.mark.asyncio
async def test_create_goal_flow(db, client):
    """Test complete goal creation flow"""
    # Create user
    user_response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "test@example.com",
            "password": "password123",
            "name": "Test User"
        }
    )
    assert user_response.status_code == 201
    user_data = user_response.json()
    token = user_data['data']['access_token']

    # Create goal
    goal_response = await client.post(
        "/api/v1/goals",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "title": "Learn Spanish",
            "description": "Become fluent",
            "category": "learning",
            "priority": "high"
        }
    )
    assert goal_response.status_code == 201
    goal_data = goal_response.json()
    assert goal_data['success'] is True
    assert goal_data['data']['title'] == "Learn Spanish"

    # Verify in database
    goal_id = goal_data['data']['id']
    result = await db.fetchrow(
        "SELECT * FROM goals WHERE id = $1",
        goal_id
    )
    assert result is not None
    assert result['title'] == "Learn Spanish"
```

## Property-Based Tests

### Purpose
Validate universal correctness properties across all possible inputs.

### Framework
- **Python**: Hypothesis
- **Dart**: Not commonly used (use unit tests instead)

### Guidelines
- Test universal properties that should hold for all inputs
- Use smart generators that constrain to valid input space
- Run 100+ iterations per property
- Document what property is being tested
- Focus on core logic

### Example (Python with Hypothesis)
```python
from hypothesis import given, strategies as st
from app.services.goal_service import GoalService

class TestGoalProperties:
    @given(
        title=st.text(min_size=1, max_size=100),
        category=st.sampled_from(['learning', 'health', 'career', 'personal'])
    )
    def test_created_goal_has_active_status(self, title, category):
        """Property: All newly created goals have 'active' status"""
        service = GoalService()
        goal = service.create_goal(
            title=title,
            description="Test goal",
            category=category
        )
        assert goal.status == "active"

    @given(
        title=st.text(min_size=1, max_size=100),
        priority=st.sampled_from(['high', 'medium', 'low'])
    )
    def test_goal_priority_is_valid(self, title, priority):
        """Property: Goal priority is always one of valid values"""
        service = GoalService()
        goal = service.create_goal(
            title=title,
            description="Test goal",
            category="learning",
            priority=priority
        )
        assert goal.priority in ['high', 'medium', 'low']
```

## Running Tests

### Backend

#### Run all tests
```bash
pytest
```

#### Run specific test file
```bash
pytest tests/unit/test_goals.py
```

#### Run specific test
```bash
pytest tests/unit/test_goals.py::TestGoalService::test_create_goal_success
```

#### Run with coverage
```bash
pytest --cov=app --cov-report=html
```

#### Run integration tests only
```bash
pytest tests/integration/
```

#### Run property tests only
```bash
pytest tests/property/
```

### Mobile

#### Run all tests
```bash
flutter test
```

#### Run specific test file
```bash
flutter test test/models/goal_test.dart
```

#### Run with coverage
```bash
flutter test --coverage
```

## Test Coverage

### Minimum Coverage Requirements
- Backend: 80% code coverage
- Mobile: 70% code coverage
- Critical paths: 100% coverage

### Coverage Report
```bash
# Backend
pytest --cov=app --cov-report=html
open htmlcov/index.html

# Mobile
flutter test --coverage
open coverage/index.html
```

## Continuous Integration

### GitHub Actions
Tests run automatically on:
- Push to main branch
- Pull requests
- Scheduled daily runs

### Test Requirements
- All tests must pass
- Code coverage must meet minimum
- No deprecation warnings
- No linting errors

## Debugging Tests

### Backend

#### Print debug output
```python
def test_something():
    result = some_function()
    print(f"Result: {result}")  # Will show in pytest output
    assert result == expected
```

#### Run with verbose output
```bash
pytest -v -s
```

#### Run with pdb debugger
```bash
pytest --pdb
```

### Mobile

#### Print debug output
```dart
test('something', () {
  final result = someFunction();
  print('Result: $result');  // Will show in test output
  expect(result, expected);
});
```

#### Run with verbose output
```bash
flutter test -v
```

## Test Data Management

### Fixtures (Backend)
```python
@pytest.fixture
def sample_user(db):
    """Create a sample user for testing"""
    user = User(
        email="test@example.com",
        password_hash=hash_password("password123"),
        name="Test User"
    )
    db.add(user)
    db.commit()
    yield user
    db.delete(user)
    db.commit()

@pytest.fixture
def sample_goal(db, sample_user):
    """Create a sample goal for testing"""
    goal = Goal(
        user_id=sample_user.id,
        title="Learn Spanish",
        description="Become fluent",
        category="learning"
    )
    db.add(goal)
    db.commit()
    yield goal
    db.delete(goal)
    db.commit()
```

### Test Builders (Dart)
```dart
class GoalBuilder {
  String id = '1';
  String title = 'Test Goal';
  String description = 'Test Description';
  String status = 'active';

  GoalBuilder withTitle(String title) {
    this.title = title;
    return this;
  }

  Goal build() {
    return Goal(
      id: id,
      title: title,
      description: description,
      status: status,
    );
  }
}

// Usage
final goal = GoalBuilder()
    .withTitle('Learn Spanish')
    .build();
```

## Common Issues

### Database Connection Errors
- Ensure Docker is running: `docker-compose up -d`
- Check PostgreSQL is accessible: `psql -U evopulse -d evopulse -h localhost`
- Verify credentials in test configuration

### Flaky Tests
- Avoid time-dependent assertions
- Use fixtures to ensure consistent state
- Don't rely on external services
- Use deterministic test data

### Slow Tests
- Profile with `pytest --durations=10`
- Move slow tests to integration suite
- Use mocks for external services
- Optimize database queries

## Best Practices

1. **Test Names**: Use descriptive names that explain what is being tested
2. **Arrange-Act-Assert**: Structure tests with clear setup, action, assertion
3. **One Assertion**: Each test should verify one behavior
4. **No Test Interdependence**: Tests should run in any order
5. **Clean Up**: Always clean up test data after tests
6. **Documentation**: Document complex test logic
7. **Maintainability**: Keep tests simple and easy to understand
8. **Performance**: Keep unit tests fast (< 100ms)
