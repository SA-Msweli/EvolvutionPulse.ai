# Glossary

Terminology and definitions used throughout EvoPulse.ai documentation and codebase.

## General Terms

### API
Application Programming Interface - A set of rules and protocols for building software applications.

### ASGI
Asynchronous Server Gateway Interface - A standard for Python async web servers and applications.

### Authentication
The process of verifying the identity of a user or system.

### Authorization
The process of determining what an authenticated user is allowed to do.

### Backend
Server-side application that handles business logic and data persistence.

### Frontend
Client-side application that provides user interface (mobile app in our case).

### JWT
JSON Web Token - A standard for creating access tokens for authentication.

### Middleware
Software that sits between the client and server to process requests/responses.

### ORM
Object-Relational Mapping - A programming technique for converting between incompatible type systems.

### REST
Representational State Transfer - An architectural style for designing networked applications.

### Schema
A blueprint or structure that defines the format of data.

### Soft Delete
Marking a record as deleted without removing it from the database (using deleted_at field).

## Backend Terms

### Alembic
Database migration tool for SQLAlchemy ORM.

### FastAPI
Modern Python web framework for building APIs.

### PostgreSQL
Open-source relational database system.

### Redis
In-memory data structure store used for caching and queues.

### Repository Pattern
Design pattern that abstracts data access logic.

### Service Layer
Business logic layer that sits between API routes and data access.

### SQLAlchemy
Python SQL toolkit and Object-Relational Mapper.

### Uvicorn
ASGI web server for running FastAPI applications.

## Mobile Terms

### Build Runner
Dart code generation tool for generating serialization code.

### Dart
Programming language used for Flutter development.

### Flutter
UI framework for building cross-platform mobile applications.

### Freezed
Dart package for generating immutable model classes.

### JSON Serializable
Dart package for automatic JSON serialization/deserialization.

### Provider
State management solution for Flutter applications.

### Pubspec
Package specification file for Flutter/Dart projects (like package.json).

### Widget
Basic building block of Flutter UI.

## AI & Observability Terms

### Gemini
Google's AI model used for plan generation.

### LLM
Large Language Model - AI model trained on large amounts of text data.

### Opik
Open-source observability platform for tracking AI experiments.

### Trace
Record of an operation's execution path and metrics in Opik.

### Span
Individual operation within a trace in Opik.

### Experiment
Tracked execution of AI operations in Opik for evaluation.

### Feedback
User ratings or evaluations of AI-generated content.

## Database Terms

### ACID
Atomicity, Consistency, Isolation, Durability - Properties of reliable database transactions.

### Foreign Key
Database constraint that links records in different tables.

### Index
Data structure that improves query performance.

### Migration
Version-controlled database schema change.

### Primary Key
Unique identifier for each record in a table.

### Query
Request for data from a database.

### Schema
Structure and organization of database tables and relationships.

### Transaction
Group of database operations that must all succeed or all fail together.

### UUID
Universally Unique Identifier - 128-bit identifier guaranteed to be unique.

## API Terms

### Endpoint
Specific URL path that handles a particular API request.

### HTTP Status Code
Numeric code indicating the result of an HTTP request (200, 404, 500, etc.).

### Pagination
Dividing large result sets into smaller pages.

### Query Parameter
Parameter passed in the URL query string (?key=value).

### Rate Limiting
Restricting the number of requests a user can make in a time period.

### Request
Message sent from client to server.

### Response
Message sent from server to client.

### Status Code
Numeric code indicating HTTP request result.

## Development Terms

### Branch
Parallel version of code in Git for developing features.

### Commit
Snapshot of code changes saved to Git history.

### Continuous Integration
Automatically testing code changes when pushed to repository.

### Deployment
Process of releasing code to production environment.

### Environment
Specific configuration of application (development, staging, production).

### Git
Version control system for tracking code changes.

### Linting
Automated code quality checking.

### Merge
Combining changes from one branch into another.

### Pull Request
Proposal to merge code changes for review.

### Rebase
Reapplying commits on top of another branch.

### Repository
Central location where code is stored and version controlled.

### Testing
Verifying that code works as expected.

## Testing Terms

### Coverage
Percentage of code executed by tests.

### Integration Test
Test that verifies multiple components work together.

### Mock
Fake object used in tests to simulate real objects.

### Property-Based Test
Test that validates universal properties across many inputs.

### Test Suite
Collection of related tests.

### Unit Test
Test that verifies a single function or class.

### Widget Test
Flutter test that verifies UI widget behavior.

## Security Terms

### Bcrypt
Password hashing algorithm.

### CORS
Cross-Origin Resource Sharing - Mechanism for allowing cross-origin requests.

### Encryption
Converting data into unreadable format using a key.

### Hash
One-way function that converts data into fixed-size string.

### HTTPS
HTTP with encryption using SSL/TLS.

### Salt
Random data added to password before hashing.

### SSL/TLS
Protocols for secure communication over internet.

### Token
Credential used for authentication.

## Deployment Terms

### CI/CD
Continuous Integration/Continuous Deployment - Automated testing and deployment.

### Container
Lightweight, standalone executable package containing application and dependencies.

### Docker
Platform for containerizing applications.

### Docker Compose
Tool for defining and running multi-container Docker applications.

### EAS
Expo Application Services - Build and deployment service for Expo apps.

### Environment Variable
Configuration value passed to application at runtime.

### Serverless
Computing model where cloud provider manages infrastructure.

### Vercel
Platform for deploying web applications.

## Performance Terms

### Caching
Storing frequently accessed data for faster retrieval.

### Latency
Time delay between request and response.

### Optimization
Improving application performance and efficiency.

### Throughput
Number of requests processed per unit time.

## Monitoring Terms

### Alert
Notification triggered when metric exceeds threshold.

### Dashboard
Visual display of application metrics and status.

### Log
Record of application events and errors.

### Metric
Measurable value indicating application performance.

### Monitoring
Continuous observation of application health and performance.

## Project-Specific Terms

### Goal
User's objective or target they want to achieve.

### Plan
AI-generated step-by-step plan to achieve a goal.

### Task
Individual action item within a plan.

### Streak
Consecutive days of completing tasks.

### Progress
Measurement of advancement toward a goal.

### Recommendation
AI-generated suggestion for user.

### Feedback
User's evaluation of AI-generated content.

## Acronyms

- **API** - Application Programming Interface
- **ASGI** - Asynchronous Server Gateway Interface
- **CORS** - Cross-Origin Resource Sharing
- **CRUD** - Create, Read, Update, Delete
- **CI/CD** - Continuous Integration/Continuous Deployment
- **DTO** - Data Transfer Object
- **EAS** - Expo Application Services
- **FCM** - Firebase Cloud Messaging
- **HTTPS** - HTTP Secure
- **JWT** - JSON Web Token
- **LLM** - Large Language Model
- **ORM** - Object-Relational Mapping
- **REST** - Representational State Transfer
- **SQL** - Structured Query Language
- **SSL/TLS** - Secure Sockets Layer/Transport Layer Security
- **UUID** - Universally Unique Identifier
- **WSGI** - Web Server Gateway Interface

## Related Documentation

- [Architecture](ARCHITECTURE.md) - System design and components
- [Standards](STANDARDS.md) - Code style and conventions
- [API Reference](backend/API.md) - API endpoints and formats
- [Database Schema](backend/DATABASE.md) - Database structure
