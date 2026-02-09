# Environment Variables Reference

Complete reference for all environment variables used in EvoPulse.ai.

## Backend Environment Variables

### Database Configuration

#### DATABASE_URL
- **Type**: String
- **Required**: Yes
- **Format**: `postgresql://user:password@host:port/database`
- **Example**: `postgresql://evopulse:evopulse@localhost:5432/evopulse`
- **Description**: PostgreSQL database connection string

#### REDIS_URL
- **Type**: String
- **Required**: Yes
- **Format**: `redis://[user:password@]host:port[/db]`
- **Example**: `redis://localhost:6379/0`
- **Description**: Redis connection string for caching and queues

### Authentication

#### JWT_SECRET_KEY
- **Type**: String
- **Required**: Yes
- **Length**: Minimum 32 characters
- **Example**: `your-super-secret-key-at-least-32-characters-long`
- **Description**: Secret key for JWT token signing

#### JWT_ALGORITHM
- **Type**: String
- **Required**: No
- **Default**: `HS256`
- **Options**: `HS256`, `HS512`, `RS256`
- **Description**: Algorithm for JWT token signing

#### JWT_EXPIRATION_HOURS
- **Type**: Integer
- **Required**: No
- **Default**: `24`
- **Range**: 1-720
- **Description**: JWT token expiration time in hours

#### REFRESH_TOKEN_EXPIRATION_DAYS
- **Type**: Integer
- **Required**: No
- **Default**: `30`
- **Range**: 1-365
- **Description**: Refresh token expiration time in days

### AI Integration

#### GEMINI_API_KEY
- **Type**: String
- **Required**: Yes
- **Source**: [Google AI Studio](https://aistudio.google.com/app/apikey)
- **Description**: API key for Gemini AI integration

#### GEMINI_MODEL
- **Type**: String
- **Required**: No
- **Default**: `gemini-3-pro`
- **Options**: `gemini-3-pro`, `gemini-3-pro-vision`
- **Description**: Gemini model to use for plan generation

#### GEMINI_MAX_TOKENS
- **Type**: Integer
- **Required**: No
- **Default**: `2048`
- **Range**: 1-4096
- **Description**: Maximum tokens for Gemini responses

#### GEMINI_TEMPERATURE
- **Type**: Float
- **Required**: No
- **Default**: `0.7`
- **Range**: 0.0-1.0
- **Description**: Temperature for Gemini responses (creativity level)

### Observability

#### OPIK_API_KEY
- **Type**: String
- **Required**: Yes
- **Source**: [Opik Dashboard](https://opik.comet.com/)
- **Description**: API key for Opik experiment tracking

#### OPIK_WORKSPACE
- **Type**: String
- **Required**: Yes
- **Example**: `default`
- **Description**: Opik workspace name

#### OPIK_ENDPOINT
- **Type**: String
- **Required**: No
- **Default**: `https://api.opik.comet.com`
- **Description**: Opik API endpoint

### CORS Configuration

#### CORS_ORIGINS
- **Type**: String (comma-separated)
- **Required**: No
- **Default**: `http://localhost:3000,http://localhost:8081`
- **Example**: `https://app.evopulse.ai,https://www.evopulse.ai`
- **Description**: Allowed CORS origins

#### CORS_ALLOW_CREDENTIALS
- **Type**: Boolean
- **Required**: No
- **Default**: `true`
- **Description**: Allow credentials in CORS requests

#### CORS_ALLOW_METHODS
- **Type**: String (comma-separated)
- **Required**: No
- **Default**: `GET,POST,PUT,DELETE,OPTIONS`
- **Description**: Allowed HTTP methods

#### CORS_ALLOW_HEADERS
- **Type**: String (comma-separated)
- **Required**: No
- **Default**: `Content-Type,Authorization`
- **Description**: Allowed request headers

### Rate Limiting

#### RATE_LIMIT_REQUESTS
- **Type**: Integer
- **Required**: No
- **Default**: `100`
- **Description**: Requests per minute per user

#### RATE_LIMIT_WINDOW
- **Type**: Integer
- **Required**: No
- **Default**: `60`
- **Description**: Rate limit window in seconds

### Logging

#### LOG_LEVEL
- **Type**: String
- **Required**: No
- **Default**: `INFO`
- **Options**: `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`
- **Description**: Logging level

#### LOG_FORMAT
- **Type**: String
- **Required**: No
- **Default**: `json`
- **Options**: `json`, `text`
- **Description**: Log format

### Environment

#### ENVIRONMENT
- **Type**: String
- **Required**: No
- **Default**: `development`
- **Options**: `development`, `staging`, `production`
- **Description**: Application environment

#### DEBUG
- **Type**: Boolean
- **Required**: No
- **Default**: `false`
- **Description**: Enable debug mode (never in production)

#### API_VERSION
- **Type**: String
- **Required**: No
- **Default**: `v1`
- **Description**: API version

#### API_TITLE
- **Type**: String
- **Required**: No
- **Default**: `EvoPulse API`
- **Description**: API title for documentation

### Email Configuration (Optional)

#### SMTP_HOST
- **Type**: String
- **Required**: No
- **Example**: `smtp.gmail.com`
- **Description**: SMTP server host

#### SMTP_PORT
- **Type**: Integer
- **Required**: No
- **Default**: `587`
- **Description**: SMTP server port

#### SMTP_USER
- **Type**: String
- **Required**: No
- **Description**: SMTP username

#### SMTP_PASSWORD
- **Type**: String
- **Required**: No
- **Description**: SMTP password

#### SMTP_FROM_EMAIL
- **Type**: String
- **Required**: No
- **Example**: `noreply@evopulse.ai`
- **Description**: From email address

## Mobile Environment Variables

### API Configuration

#### API_BASE_URL
- **Type**: String
- **Required**: Yes
- **Development**: `http://localhost:8000`
- **Production**: `https://api.evopulse.ai`
- **Description**: Backend API base URL

#### API_VERSION
- **Type**: String
- **Required**: No
- **Default**: `v1`
- **Description**: API version

#### API_TIMEOUT
- **Type**: Integer
- **Required**: No
- **Default**: `30`
- **Description**: API request timeout in seconds

### Firebase Configuration

#### FIREBASE_PROJECT_ID
- **Type**: String
- **Required**: Yes
- **Description**: Firebase project ID

#### FIREBASE_APP_ID
- **Type**: String
- **Required**: Yes
- **Description**: Firebase app ID

#### FIREBASE_API_KEY
- **Type**: String
- **Required**: Yes
- **Description**: Firebase API key

#### FIREBASE_MESSAGING_SENDER_ID
- **Type**: String
- **Required**: Yes
- **Description**: Firebase messaging sender ID

### Microsoft Calendar Integration

#### MICROSOFT_CLIENT_ID
- **Type**: String
- **Required**: No
- **Description**: Microsoft OAuth client ID

#### MICROSOFT_TENANT_ID
- **Type**: String
- **Required**: No
- **Default**: `common`
- **Description**: Microsoft tenant ID

#### MICROSOFT_REDIRECT_URI
- **Type**: String
- **Required**: No
- **Description**: Microsoft OAuth redirect URI

### App Configuration

#### APP_NAME
- **Type**: String
- **Required**: No
- **Default**: `EvoPulse`
- **Description**: Application name

#### APP_VERSION
- **Type**: String
- **Required**: No
- **Example**: `1.0.0`
- **Description**: Application version

#### APP_BUILD_NUMBER
- **Type**: Integer
- **Required**: No
- **Description**: Application build number

### Feature Flags

#### ENABLE_OFFLINE_SYNC
- **Type**: Boolean
- **Required**: No
- **Default**: `true`
- **Description**: Enable offline sync feature

#### ENABLE_CALENDAR_SYNC
- **Type**: Boolean
- **Required**: No
- **Default**: `true`
- **Description**: Enable calendar sync feature

#### ENABLE_NOTIFICATIONS
- **Type**: Boolean
- **Required**: No
- **Default**: `true`
- **Description**: Enable push notifications

#### ENABLE_DARK_MODE
- **Type**: Boolean
- **Required**: No
- **Default**: `true`
- **Description**: Enable dark mode support

### Analytics (Optional)

#### ANALYTICS_ENABLED
- **Type**: Boolean
- **Required**: No
- **Default**: `false`
- **Description**: Enable analytics tracking

#### ANALYTICS_API_KEY
- **Type**: String
- **Required**: No
- **Description**: Analytics API key

## Setting Environment Variables

### Development (.env file)

Create `.env` file in project root:

```bash
# Backend
DATABASE_URL=postgresql://evopulse:evopulse@localhost:5432/evopulse
REDIS_URL=redis://localhost:6379/0
JWT_SECRET_KEY=your-super-secret-key-at-least-32-characters-long
GEMINI_API_KEY=your-gemini-api-key
OPIK_API_KEY=your-opik-api-key
OPIK_WORKSPACE=default

# Mobile
API_BASE_URL=http://localhost:8000
FIREBASE_PROJECT_ID=your-project-id
FIREBASE_APP_ID=your-app-id
FIREBASE_API_KEY=your-api-key
```

### Production (Vercel)

Set via Vercel dashboard or CLI:

```bash
# Via CLI
vercel env add DATABASE_URL
vercel env add REDIS_URL
vercel env add JWT_SECRET_KEY
# ... add all variables

# Or via dashboard
# Settings → Environment Variables
```

### Docker Compose

Set in `docker-compose.yml`:

```yaml
services:
  backend:
    environment:
      DATABASE_URL: postgresql://evopulse:evopulse@postgres:5432/evopulse
      REDIS_URL: redis://redis:6379/0
      JWT_SECRET_KEY: your-secret-key
```

## Validation

### Required Variables Check
```bash
# Backend
python -c "from app.core.config import settings; print('Config valid')"

# Mobile
flutter pub get
```

### Common Issues

#### Missing DATABASE_URL
```
Error: DATABASE_URL not set
Solution: Set DATABASE_URL in .env or environment
```

#### Invalid JWT_SECRET_KEY
```
Error: JWT_SECRET_KEY must be at least 32 characters
Solution: Generate longer secret key
```

#### Invalid CORS_ORIGINS
```
Error: CORS_ORIGINS format invalid
Solution: Use comma-separated list: https://app.evopulse.ai,https://www.evopulse.ai
```

## Security Best Practices

1. **Never commit .env files**: Add to .gitignore
2. **Use strong secrets**: Minimum 32 characters for JWT_SECRET_KEY
3. **Rotate secrets regularly**: Change API keys periodically
4. **Use environment-specific values**: Different values for dev/staging/prod
5. **Limit access**: Only authorized users should access secrets
6. **Audit access**: Log who accesses secrets
7. **Use secret management**: Consider using AWS Secrets Manager or similar

## Example Configurations

### Development
```bash
ENVIRONMENT=development
DEBUG=true
LOG_LEVEL=DEBUG
DATABASE_URL=postgresql://evopulse:evopulse@localhost:5432/evopulse
REDIS_URL=redis://localhost:6379/0
CORS_ORIGINS=http://localhost:3000,http://localhost:8081
```

### Staging
```bash
ENVIRONMENT=staging
DEBUG=false
LOG_LEVEL=INFO
DATABASE_URL=postgresql://user:pass@staging-db:5432/evopulse
REDIS_URL=redis://staging-redis:6379/0
CORS_ORIGINS=https://staging.evopulse.ai
```

### Production
```bash
ENVIRONMENT=production
DEBUG=false
LOG_LEVEL=WARNING
DATABASE_URL=postgresql://user:pass@prod-db:5432/evopulse
REDIS_URL=redis://prod-redis:6379/0
CORS_ORIGINS=https://app.evopulse.ai,https://www.evopulse.ai
```

## Resources

- [Vercel Environment Variables](https://vercel.com/docs/concepts/projects/environment-variables)
- [Docker Environment Variables](https://docs.docker.com/compose/environment-variables/)
- [12 Factor App](https://12factor.net/config)
