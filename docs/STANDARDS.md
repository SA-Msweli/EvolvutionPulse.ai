# Code Standards and Conventions

Development standards and best practices for EvoPulse.ai codebase.

## Python Backend Standards

### Code Style

Follow PEP 8 with these guidelines:

#### Imports
```python
# Standard library imports first
import os
import sys
from datetime import datetime
from typing import Optional, List

# Third-party imports
from fastapi import FastAPI, HTTPException
from sqlalchemy import create_engine
from pydantic import BaseModel, Field

# Local imports
from app.core.config import settings
from app.models import User, Goal
from app.services import GoalService
```

#### Naming Conventions
- **Modules**: `lowercase_with_underscores.py`
- **Classes**: `PascalCase`
- **Functions**: `lowercase_with_underscores`
- **Constants**: `UPPERCASE_WITH_UNDERSCORES`
- **Private**: `_leading_underscore`

#### Type Hints
All functions must have type hints:
```python
def create_goal(
    user_id: str,
    title: str,
    description: str,
    category: str,
    priority: str = "medium"
) -> Goal:
    """Create a new goal for a user.
    
    Args:
        user_id: UUID of the user
        title: Goal title
        description: Goal description
        category: Goal category
        priority: Goal priority (default: medium)
    
    Returns:
        Created Goal object
    
    Raises:
        ValueError: If title is empty
        UserNotFound: If user doesn't exist
    """
    if not title:
        raise ValueError("Title cannot be empty")
    
    goal = Goal(
        user_id=user_id,
        title=title,
        description=description,
        category=category,
        priority=priority
    )
    return goal
```

#### Docstrings
All public functions and classes must have docstrings:
```python
class GoalService:
    """Service for managing goals.
    
    Handles goal creation, updates, deletion, and retrieval.
    Integrates with Gemini for plan generation.
    """
    
    def __init__(self, db: Session, gemini_client: GeminiClient):
        """Initialize GoalService.
        
        Args:
            db: Database session
            gemini_client: Gemini API client
        """
        self.db = db
        self.gemini_client = gemini_client
    
    def create_goal(self, user_id: str, title: str) -> Goal:
        """Create a new goal.
        
        Args:
            user_id: UUID of the user
            title: Goal title
        
        Returns:
            Created Goal object
        
        Raises:
            ValueError: If title is empty
        """
        pass
```

#### Line Length
- Maximum 100 characters per line
- Break long lines at logical points
- Use parentheses for line continuation

```python
# Good
response = await client.post(
    "/api/v1/goals",
    headers={"Authorization": f"Bearer {token}"},
    json={"title": "Learn Spanish"}
)

# Bad
response = await client.post("/api/v1/goals", headers={"Authorization": f"Bearer {token}"}, json={"title": "Learn Spanish"})
```

### Error Handling

#### Custom Exceptions
```python
class EvoPulseException(Exception):
    """Base exception for EvoPulse"""
    pass

class UserNotFound(EvoPulseException):
    """Raised when user is not found"""
    pass

class GoalNotFound(EvoPulseException):
    """Raised when goal is not found"""
    pass
```

#### Error Responses
```python
from fastapi import HTTPException, status

@app.post("/api/v1/goals")
async def create_goal(goal_data: GoalCreate):
    try:
        goal = await goal_service.create_goal(goal_data)
        return {"success": True, "data": goal}
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except UserNotFound:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
```

### Database Models

#### SQLAlchemy Models
```python
from sqlalchemy import Column, String, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from datetime import datetime
import uuid

class Goal(Base):
    """Goal model"""
    __tablename__ = "goals"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(String(1000), nullable=True)
    category = Column(String(50), nullable=False)
    priority = Column(String(20), default="medium")
    status = Column(String(20), default="active")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)
    
    def __repr__(self):
        return f"<Goal {self.id}: {self.title}>"
```

### Pydantic Schemas

#### Request/Response Schemas
```python
from pydantic import BaseModel, Field, validator
from typing import Optional
from datetime import datetime

class GoalCreate(BaseModel):
    """Schema for creating a goal"""
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=1000)
    category: str = Field(..., min_length=1)
    priority: str = Field("medium", regex="^(high|medium|low)$")
    deadline: Optional[datetime] = None
    
    @validator('title')
    def title_not_empty(cls, v):
        if not v.strip():
            raise ValueError('Title cannot be empty')
        return v.strip()

class GoalResponse(BaseModel):
    """Schema for goal response"""
    id: str
    title: str
    description: Optional[str]
    category: str
    priority: str
    status: str
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True
```

## Dart/Flutter Standards

### Code Style

Follow Dart style guide with these guidelines:

#### Naming Conventions
- **Files**: `lowercase_with_underscores.dart`
- **Classes**: `PascalCase`
- **Functions**: `camelCase`
- **Constants**: `camelCase`
- **Private**: `_leadingUnderscore`

#### Imports
```dart
// Dart imports
import 'dart:async';
import 'dart:convert';

// Package imports
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:dio/dio.dart';

// Relative imports
import '../models/goal.dart';
import '../services/api_client.dart';
import '../providers/goal_provider.dart';
```

#### Formatting
- Use `const` constructors where possible
- Use `final` for variables that don't change
- Use `late` for lazy initialization
- Maximum 80 characters per line

```dart
// Good
const SizedBox(height: 16),

// Bad
SizedBox(height: 16),
```

#### Documentation
```dart
/// Creates a new goal.
///
/// The [title] parameter is required and must not be empty.
/// The [category] parameter must be one of the predefined categories.
///
/// Returns a [Goal] object with the provided data.
///
/// Throws [ArgumentError] if [title] is empty.
Goal createGoal({
  required String title,
  required String description,
  required String category,
  String priority = 'medium',
}) {
  if (title.isEmpty) {
    throw ArgumentError('Title cannot be empty');
  }
  
  return Goal(
    id: uuid.v4(),
    title: title,
    description: description,
    category: category,
    priority: priority,
  );
}
```

### Widget Structure

#### Screen Widgets
```dart
class GoalsScreen extends StatefulWidget {
  const GoalsScreen({Key? key}) : super(key: key);

  @override
  State<GoalsScreen> createState() => _GoalsScreenState();
}

class _GoalsScreenState extends State<GoalsScreen> {
  @override
  void initState() {
    super.initState();
    // Initialize
  }

  @override
  void dispose() {
    // Clean up
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Goals')),
      body: Consumer<GoalProvider>(
        builder: (context, goalProvider, _) {
          return ListView.builder(
            itemCount: goalProvider.goals.length,
            itemBuilder: (context, index) {
              return GoalCard(goal: goalProvider.goals[index]);
            },
          );
        },
      ),
    );
  }
}
```

#### Reusable Widgets
```dart
class GoalCard extends StatelessWidget {
  final Goal goal;
  final VoidCallback? onTap;

  const GoalCard({
    Key? key,
    required this.goal,
    this.onTap,
  }) : super(key: key);

  @override
  Widget build(BuildContext context) {
    return Card(
      child: ListTile(
        title: Text(goal.title),
        subtitle: Text(goal.description),
        onTap: onTap,
      ),
    );
  }
}
```

### Provider Pattern

#### State Management
```dart
class GoalProvider extends ChangeNotifier {
  final ApiClient _apiClient;
  final LocalStorage _localStorage;
  
  List<Goal> _goals = [];
  bool _isLoading = false;
  String? _error;

  GoalProvider({
    required ApiClient apiClient,
    required LocalStorage localStorage,
  })  : _apiClient = apiClient,
        _localStorage = localStorage;

  List<Goal> get goals => _goals;
  bool get isLoading => _isLoading;
  String? get error => _error;

  Future<void> fetchGoals() async {
    _isLoading = true;
    _error = null;
    notifyListeners();

    try {
      _goals = await _apiClient.getGoals();
      await _localStorage.saveGoals(_goals);
    } catch (e) {
      _error = e.toString();
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  Future<void> createGoal(Goal goal) async {
    try {
      final createdGoal = await _apiClient.createGoal(goal);
      _goals.add(createdGoal);
      await _localStorage.saveGoals(_goals);
      notifyListeners();
    } catch (e) {
      _error = e.toString();
      notifyListeners();
      rethrow;
    }
  }
}
```

## API Design Standards

### Endpoint Naming
```
POST   /api/v1/goals              - Create resource
GET    /api/v1/goals              - List resources
GET    /api/v1/goals/{id}         - Get single resource
PUT    /api/v1/goals/{id}         - Update resource
DELETE /api/v1/goals/{id}         - Delete resource
POST   /api/v1/goals/{id}/action  - Custom action
```

### Response Format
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

### Error Codes
- `VALIDATION_ERROR` - Input validation failed
- `RESOURCE_NOT_FOUND` - Resource doesn't exist
- `UNAUTHORIZED` - Missing/invalid authentication
- `FORBIDDEN` - Insufficient permissions
- `CONFLICT` - Duplicate resource
- `INTERNAL_ERROR` - Server error

## Git Workflow

### Branch Naming
- Feature: `feature/spec-name`
- Bug fix: `fix/issue-description`
- Hotfix: `hotfix/issue-description`

### Commit Messages
```
feat: Add goal creation endpoint
fix: Handle null description in goal model
docs: Update API documentation
refactor: Simplify goal service logic
test: Add tests for goal creation
chore: Update dependencies
```

### Pull Request Process
1. Create feature branch from `main`
2. Make changes with clear commits
3. Push to remote
4. Create pull request with description
5. Request code review
6. Address feedback
7. Merge when approved

## Code Review Checklist

- [ ] Code follows style guide
- [ ] Type hints present (Python) or types correct (Dart)
- [ ] Docstrings/comments present
- [ ] Tests written and passing
- [ ] No deprecation warnings
- [ ] Error handling implemented
- [ ] No hardcoded values
- [ ] Performance considered
- [ ] Security reviewed
- [ ] Documentation updated

## Performance Guidelines

### Backend
- API response time: < 500ms (p95)
- Database queries: < 100ms (p95)
- No N+1 queries
- Pagination for large datasets
- Caching for frequently accessed data

### Mobile
- App startup: < 2 seconds
- Screen transitions: < 300ms
- List scrolling: 60 FPS
- No jank or stuttering
- Memory usage: < 100MB

## Security Guidelines

### Authentication
- Use JWT tokens with expiration
- Secure token storage
- Validate tokens on every request
- Implement refresh token rotation

### Authorization
- Check user ownership of resources
- Implement role-based access control
- Validate permissions on every endpoint
- Log authorization failures

### Data Protection
- Hash passwords with bcrypt
- Encrypt sensitive data at rest
- Use HTTPS for all communication
- Sanitize user input
- Never log sensitive data

### Rate Limiting
- Implement per-user rate limits
- Use exponential backoff for retries
- Monitor for abuse patterns
- Block suspicious activity

## Deprecation Warnings

### Critical Rule
**ANY deprecation warnings found during compilation or testing must be treated as errors.**

Deprecation warnings indicate use of outdated APIs that will be removed in future versions.

### Examples to Fix
- Pydantic v2: `class Config:` pattern (use `ConfigDict` instead)
- SQLAlchemy: Deprecated ORM patterns
- FastAPI: Deprecated parameter patterns
- Flutter: Deprecated widget properties

### Process
1. Identify deprecation warning
2. Research replacement API
3. Update code to use new API
4. Test thoroughly
5. Verify warning is gone
6. Commit with explanation

## Documentation Standards

### Code Comments
- Explain WHY, not WHAT
- Use clear, concise language
- Keep comments up-to-date
- Remove commented-out code

### Docstrings
- Document all public functions/classes
- Include parameter descriptions
- Include return value description
- Include possible exceptions
- Include usage examples for complex functions

### README Files
- Project overview
- Setup instructions
- Usage examples
- Contributing guidelines
- License information

## Testing Standards

### Coverage Requirements
- Backend: 80% minimum
- Mobile: 70% minimum
- Critical paths: 100%

### Test Organization
- Unit tests for individual functions
- Integration tests for complete flows
- Property tests for universal properties
- Separate test files from source code

### Test Quality
- Descriptive test names
- One assertion per test (when possible)
- No test interdependence
- Fast execution (< 100ms for unit tests)
- Proper setup and teardown
