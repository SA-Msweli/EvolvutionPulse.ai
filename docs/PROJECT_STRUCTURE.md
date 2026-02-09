# Project Structure

Complete directory layout and file organization for EvoPulse.ai.

## Root Directory

```
evopulse/
├── backend/                    # FastAPI backend
├── mobile/                     # Flutter mobile app
├── docs/                       # Documentation
├── .kiro/                      # Kiro specifications
├── docker-compose.yml          # Local development
├── README.md                   # Project overview
├── LICENSE                     # MIT License
└── .gitignore                  # Git ignore rules
```

## Backend Structure

```
backend/
├── app/
│   ├── main.py                 # FastAPI application
│   ├── api/                    # API route handlers
│   │   ├── __init__.py
│   │   ├── goals.py           # Goal endpoints
│   │   ├── plans.py           # Plan endpoints
│   │   ├── tasks.py           # Task endpoints
│   │   ├── auth.py            # Authentication
│   │   ├── progress.py        # Progress tracking
│   │   ├── health.py          # Health checks
│   │   └── experiments.py     # Opik experiments
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py          # Configuration
│   │   ├── security.py        # JWT & auth
│   │   ├── gemini_client.py   # Gemini integration
│   │   └── opik_client.py     # Opik integration
│   ├── models/                # SQLAlchemy ORM
│   │   ├── __init__.py
│   │   ├── user.py
│   │   ├── goal.py
│   │   ├── plan.py
│   │   ├── task.py
│   │   └── experiment.py
│   ├── schemas/               # Pydantic schemas
│   │   ├── __init__.py
│   │   ├── user.py
│   │   ├── goal.py
│   │   ├── plan.py
│   │   ├── task.py
│   │   └── common.py
│   ├── services/              # Business logic
│   │   ├── __init__.py
│   │   ├── goal_service.py
│   │   ├── plan_service.py
│   │   ├── task_service.py
│   │   ├── auth_service.py
│   │   └── gemini_service.py
│   ├── repositories/          # Database access
│   │   ├── __init__.py
│   │   ├── goal_repository.py
│   │   ├── plan_repository.py
│   │   ├── task_repository.py
│   │   └── user_repository.py
│   ├── middleware/            # Custom middleware
│   │   ├── __init__.py
│   │   ├── auth.py
│   │   ├── rate_limit.py
│   │   └── logging.py
│   ├── utils/                 # Utility functions
│   │   ├── __init__.py
│   │   ├── validators.py
│   │   ├── formatters.py
│   │   └── helpers.py
│   └── __init__.py
├── migrations/                # Alembic migrations
│   ├── versions/
│   ├── env.py
│   └── script.py.mako
├── tests/                     # Test suite
│   ├── unit/
│   │   ├── test_auth.py
│   │   ├── test_goals.py
│   │   ├── test_plans.py
│   │   └── test_tasks.py
│   ├── integration/
│   │   ├── test_api.py
│   │   └── test_flows.py
│   ├── property/
│   │   └── test_properties.py
│   ├── conftest.py
│   └── __init__.py
├── api/
│   └── index.py               # Vercel serverless entry
├── vercel.json                # Vercel config
├── requirements.txt           # Python dependencies
├── requirements-vercel.txt    # Vercel dependencies
├── pyproject.toml             # Project metadata
├── pytest.ini                 # Pytest config
├── alembic.ini                # Alembic config
├── Dockerfile                 # Docker image
├── .dockerignore              # Docker ignore
├── .env.example               # Environment template
├── .gitignore                 # Git ignore
├── README.md                  # Backend README
└── deploy-vercel.sh           # Deployment script
```

## Mobile Structure

```
mobile/
├── lib/
│   ├── main.dart              # App entry point
│   ├── firebase_options.dart  # Firebase config
│   ├── models/                # Data models
│   │   ├── goal.dart
│   │   ├── plan.dart
│   │   └── task.dart
│   ├── providers/             # State management
│   │   ├── auth_provider.dart
│   │   ├── goal_provider.dart
│   │   ├── plan_provider.dart
│   │   ├── task_provider.dart
│   │   └── theme_provider.dart
│   ├── services/              # API & storage
│   │   ├── api_client.dart
│   │   └── local_storage.dart
│   ├── screens/               # UI screens
│   │   ├── login_screen.dart
│   │   └── home_screen.dart
│   └── widgets/               # Reusable widgets
│       ├── goal_card.dart
│       ├── task_item.dart
│       └── progress_indicator.dart
├── android/
│   ├── app/
│   │   ├── src/
│   │   │   ├── main/
│   │   │   │   ├── kotlin/
│   │   │   │   │   └── MainActivity.kt
│   │   │   │   └── AndroidManifest.xml
│   │   └── build.gradle
│   ├── build.gradle
│   ├── gradle.properties
│   └── settings.gradle
├── ios/
│   ├── Runner/
│   │   ├── AppDelegate.swift
│   │   ├── Info.plist
│   │   └── GeneratedPluginRegistrant.swift
│   ├── Podfile
│   └── Runner.xcodeproj/
├── test/
│   ├── models/
│   │   ├── goal_test.dart
│   │   ├── plan_test.dart
│   │   └── task_test.dart
│   ├── providers/
│   │   ├── auth_provider_test.dart
│   │   └── goal_provider_test.dart
│   └── widget_test.dart
├── pubspec.yaml               # Flutter dependencies
├── pubspec.lock               # Locked versions
├── analysis_options.yaml      # Linting rules
├── build.yaml                 # Code generation
├── Makefile                   # Development commands
├── .env.example               # Environment template
├── .gitignore                 # Git ignore
├── README.md                  # Mobile README
└── scripts/
    ├── generate_code.sh       # Code generation
    └── generate_code.bat      # Windows script
```

## Documentation Structure

```
docs/
├── INDEX.md                   # Documentation index
├── SETUP.md                   # Local setup guide
├── QUICKSTART.md              # 5-minute quick start
├── ARCHITECTURE.md            # System architecture
├── DEPLOYMENT.md              # Deployment overview
├── DOCKER.md                  # Docker setup
├── STANDARDS.md               # Code standards
├── TESTING.md                 # Testing guide
├── GIT_WORKFLOW.md            # Git workflow
├── TROUBLESHOOTING.md         # Troubleshooting
├── PROJECT_STRUCTURE.md       # This file
├── ROADMAP.md                 # Feature roadmap
├── CONTRIBUTING.md            # Contributing guide
├── ENV_VARIABLES.md           # Environment config
├── DEPENDENCIES.md            # Package versions
├── GLOSSARY.md                # Terminology
├── backend/
│   ├── API.md                 # API reference
│   ├── DATABASE.md            # Database schema
│   ├── DEPLOYMENT.md          # Vercel deployment
│   ├── PERFORMANCE.md         # Performance tuning
│   ├── GEMINI.md              # Gemini integration
│   └── OPIK.md                # Opik observability
├── mobile/
│   ├── CODE_GENERATION.md     # Build runner
│   ├── STATE_MANAGEMENT.md    # Provider patterns
│   ├── OFFLINE.md             # Offline support
│   └── DEPLOYMENT.md          # Expo EAS
└── diagrams/
    └── (architecture diagrams)
```

## Kiro Specifications

```
.kiro/
├── specs/
│   ├── 11-mobile-app/
│   │   ├── requirements.md    # Feature requirements
│   │   ├── design.md          # Design document
│   │   └── tasks.md           # Implementation tasks
│   └── (other specs)
└── steering/
    ├── opik-integration-guide.md
    ├── gemini-3-usage.md
    ├── evopulse-standards.md
    ├── backend-api-design.md
    └── mobile-app-guide.md
```

## Key Files

### Configuration Files
- `docker-compose.yml` - Local development services
- `vercel.json` - Vercel deployment config
- `pubspec.yaml` - Flutter dependencies
- `requirements.txt` - Python dependencies
- `pyproject.toml` - Python project metadata
- `pytest.ini` - Pytest configuration
- `alembic.ini` - Database migration config

### Environment Files
- `.env.example` - Environment template
- `.gitignore` - Git ignore rules
- `.dockerignore` - Docker ignore rules

### Documentation Files
- `README.md` - Project overview
- `docs/INDEX.md` - Documentation index
- `backend/README.md` - Backend overview
- `mobile/README.md` - Mobile overview

### Deployment Files
- `vercel.json` - Vercel config
- `api/index.py` - Vercel serverless entry
- `Dockerfile` - Docker image
- `deploy-vercel.sh` - Deployment script

## File Naming Conventions

### Python Files
- Modules: `lowercase_with_underscores.py`
- Classes: `PascalCase`
- Functions: `lowercase_with_underscores`
- Constants: `UPPERCASE_WITH_UNDERSCORES`

### Dart Files
- Files: `lowercase_with_underscores.dart`
- Classes: `PascalCase`
- Functions: `camelCase`
- Constants: `camelCase`

### Documentation Files
- Markdown: `UPPERCASE_WITH_UNDERSCORES.md`
- Diagrams: `lowercase-with-dashes.png`

## Directory Naming Conventions

- Plural for collections: `models/`, `services/`, `tests/`
- Singular for features: `auth/`, `goal/`, `plan/`
- Lowercase with underscores: `my_feature/`

## Size Guidelines

### Backend
- Models: <200 lines
- Services: <300 lines
- Repositories: <200 lines
- API routes: <200 lines

### Mobile
- Screens: <300 lines
- Providers: <200 lines
- Services: <200 lines
- Models: <150 lines

## Import Organization

### Python
```python
# Standard library
import os
import sys

# Third-party
from fastapi import FastAPI
from sqlalchemy import create_engine

# Local
from app.core.config import settings
from app.models import User
```

### Dart
```dart
// Dart imports
import 'dart:async';

// Package imports
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

// Relative imports
import '../models/goal.dart';
import '../services/api_client.dart';
```

## Next Steps

1. Review [Backend README](../backend/README.md)
2. Review [Mobile README](../mobile/README.md)
3. Check [Setup Guide](SETUP.md)
4. Read [Contributing Guide](CONTRIBUTING.md)
