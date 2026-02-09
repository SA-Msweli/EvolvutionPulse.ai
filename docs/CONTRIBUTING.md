# Contributing Guide

Guidelines for contributing to EvoPulse.ai development.

## Getting Started

### Prerequisites
- Python 3.11+
- Flutter 3.0+
- Docker and Docker Compose
- Git
- PostgreSQL (via Docker)

### Setup Development Environment

1. **Clone repository**
```bash
git clone https://github.com/evopulse/evopulse.git
cd evopulse
```

2. **Set up backend**
```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

3. **Set up mobile**
```bash
cd mobile
flutter pub get
```

4. **Start Docker services**
```bash
docker-compose up -d
```

5. **Run migrations**
```bash
cd backend
alembic upgrade head
```

6. **Start backend**
```bash
python -m uvicorn app.main:app --reload
```

7. **Start mobile**
```bash
cd mobile
flutter run
```

## Development Workflow

### 1. Create Feature Branch
```bash
git checkout -b feature/your-feature-name
```

### 2. Make Changes
- Follow code standards (see [STANDARDS.md](STANDARDS.md))
- Write tests for new functionality
- Update documentation

### 3. Run Tests
```bash
# Backend
cd backend
pytest

# Mobile
cd mobile
flutter test
```

### 4. Check Code Quality
```bash
# Backend
pylint app/
black app/
mypy app/

# Mobile
flutter analyze
dart format lib/
```

### 5. Commit Changes
```bash
git add .
git commit -m "feat: Add new feature"
```

### 6. Push to Remote
```bash
git push origin feature/your-feature-name
```

### 7. Create Pull Request
- Go to GitHub
- Create pull request with description
- Request code review
- Address feedback
- Merge when approved

## Code Review Process

### For Authors
1. Create clear, focused pull requests
2. Write descriptive commit messages
3. Include tests for new functionality
4. Update documentation
5. Respond to feedback promptly
6. Keep pull request up-to-date with main

### For Reviewers
1. Check code follows standards
2. Verify tests are comprehensive
3. Look for potential bugs
4. Suggest improvements
5. Approve when satisfied
6. Merge when all checks pass

## Testing Requirements

### Unit Tests
- Write tests for all new functions
- Cover happy path and error cases
- Use descriptive test names
- Keep tests fast (< 100ms)

### Integration Tests
- Test complete user flows
- Use real database (Docker)
- Verify response formats
- Test error scenarios

### Property-Based Tests
- Validate universal properties
- Use smart generators
- Run 100+ iterations
- Document what property is tested

### Coverage Requirements
- Backend: 80% minimum
- Mobile: 70% minimum
- Critical paths: 100%

## Documentation Requirements

### Code Documentation
- Add docstrings to all public functions/classes
- Include parameter descriptions
- Include return value description
- Include possible exceptions
- Add usage examples for complex functions

### File Documentation
- Update README.md if adding new features
- Update API documentation if adding endpoints
- Update database documentation if changing schema
- Add comments for complex logic

### Commit Messages
Use conventional commits:
```
feat: Add new feature
fix: Fix bug
docs: Update documentation
refactor: Refactor code
test: Add tests
chore: Update dependencies
```

## Git Workflow

### Branch Naming
- Feature: `feature/spec-name`
- Bug fix: `fix/issue-description`
- Hotfix: `hotfix/issue-description`
- Documentation: `docs/topic`

### Commit Message Format
```
<type>(<scope>): <subject>

<body>

<footer>
```

Example:
```
feat(goals): Add goal creation endpoint

- Implement POST /api/v1/goals endpoint
- Add validation for goal data
- Add Opik tracking for plan generation
- Add tests for endpoint

Closes #123
```

### Pull Request Template
```markdown
## Description
Brief description of changes

## Type of Change
- [ ] Bug fix
- [ ] New feature
- [ ] Breaking change
- [ ] Documentation update

## Related Issues
Closes #123

## Testing
- [ ] Unit tests added
- [ ] Integration tests added
- [ ] All tests passing

## Checklist
- [ ] Code follows style guide
- [ ] Documentation updated
- [ ] No deprecation warnings
- [ ] Tests passing
- [ ] Ready for review
```

## Common Tasks

### Adding a New API Endpoint

1. **Create schema** in `app/schemas/`
```python
class GoalCreate(BaseModel):
    title: str
    description: str
```

2. **Create model** in `app/models/`
```python
class Goal(Base):
    __tablename__ = "goals"
    id = Column(UUID, primary_key=True)
    title = Column(String)
```

3. **Create repository** in `app/repositories/`
```python
class GoalRepository:
    def create(self, goal_data: GoalCreate) -> Goal:
        pass
```

4. **Create service** in `app/services/`
```python
class GoalService:
    def create_goal(self, goal_data: GoalCreate) -> Goal:
        pass
```

5. **Create route** in `app/api/`
```python
@router.post("/goals")
async def create_goal(goal_data: GoalCreate):
    pass
```

6. **Add tests** in `tests/`
```python
def test_create_goal():
    pass
```

7. **Update documentation** in `docs/backend/API.md`

### Adding a New Mobile Screen

1. **Create model** in `lib/models/`
```dart
class Goal {
  final String id;
  final String title;
}
```

2. **Create provider** in `lib/providers/`
```dart
class GoalProvider extends ChangeNotifier {
  List<Goal> _goals = [];
}
```

3. **Create screen** in `lib/screens/`
```dart
class GoalsScreen extends StatefulWidget {
  @override
  State<GoalsScreen> createState() => _GoalsScreenState();
}
```

4. **Create widgets** in `lib/widgets/`
```dart
class GoalCard extends StatelessWidget {
  final Goal goal;
}
```

5. **Add tests** in `test/`
```dart
void main() {
  testWidgets('GoalsScreen displays goals', (tester) async {
    await tester.pumpWidget(MyApp());
  });
}
```

6. **Update navigation** in `lib/main.dart`

### Adding a Database Migration

1. **Create migration**
```bash
cd backend
alembic revision --autogenerate -m "Add goal table"
```

2. **Review migration** in `migrations/versions/`

3. **Apply migration**
```bash
alembic upgrade head
```

4. **Test migration**
```bash
pytest tests/integration/
```

## Performance Guidelines

### Backend
- API response time: < 500ms (p95)
- Database queries: < 100ms (p95)
- No N+1 queries
- Pagination for large datasets

### Mobile
- App startup: < 2 seconds
- Screen transitions: < 300ms
- List scrolling: 60 FPS
- Memory usage: < 100MB

## Security Guidelines

### Authentication
- Use JWT tokens with expiration
- Implement refresh token rotation
- Validate tokens on every request
- Secure token storage

### Authorization
- Check user ownership of resources
- Implement role-based access control
- Validate permissions on every endpoint
- Log authorization failures

### Data Protection
- Hash passwords with bcrypt
- Encrypt sensitive data
- Use HTTPS for all communication
- Sanitize user input
- Never log sensitive data

## Deprecation Warnings

### Critical Rule
**ANY deprecation warnings found during compilation or testing must be treated as errors.**

### Process
1. Identify deprecation warning
2. Research replacement API
3. Update code to use new API
4. Test thoroughly
5. Verify warning is gone
6. Commit with explanation

## Troubleshooting

### Common Issues
- See [TROUBLESHOOTING.md](TROUBLESHOOTING.md)

### Getting Help
- Check documentation
- Search existing issues
- Ask in discussions
- Create new issue with details

## Code of Conduct

### Be Respectful
- Treat all contributors with respect
- Welcome diverse perspectives
- Provide constructive feedback
- Assume good intentions

### Be Collaborative
- Help other contributors
- Share knowledge
- Review pull requests promptly
- Celebrate successes

### Be Professional
- Use professional language
- Avoid personal attacks
- Focus on code, not person
- Resolve conflicts constructively

## Release Process

### Version Numbering
- Major: Breaking changes (1.0.0)
- Minor: New features (1.1.0)
- Patch: Bug fixes (1.1.1)

### Release Steps
1. Update version in `pubspec.yaml` and `pyproject.toml`
2. Update CHANGELOG.md
3. Create release branch
4. Run full test suite
5. Create release tag
6. Deploy to production
7. Announce release

## Resources

### Documentation
- [Backend README](../backend/README.md)
- [Mobile README](../mobile/README.md)
- [Code Standards](STANDARDS.md)
- [Testing Guide](TESTING.md)
- [Architecture](ARCHITECTURE.md)

### External Resources
- [Flutter Documentation](https://flutter.dev/docs)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [PostgreSQL Documentation](https://www.postgresql.org/docs/)
- [Git Documentation](https://git-scm.com/doc)

### Tools
- [GitHub](https://github.com)
- [Docker](https://www.docker.com/)
- [VS Code](https://code.visualstudio.com/)
- [Android Studio](https://developer.android.com/studio)
- [Xcode](https://developer.apple.com/xcode/)

## Questions?

- Check [TROUBLESHOOTING.md](TROUBLESHOOTING.md)
- Review [STANDARDS.md](STANDARDS.md)
- Read [ARCHITECTURE.md](ARCHITECTURE.md)
- Create an issue on GitHub
- Ask in discussions
