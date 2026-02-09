# Deployment Guide

Complete deployment instructions for EvoPulse.ai backend and mobile applications.

## Deployment Overview

### Backend Deployment
- **Platform**: Vercel (serverless)
- **Database**: PostgreSQL (managed)
- **Cache**: Redis (managed)
- **Monitoring**: Opik, error tracking

### Mobile Deployment
- **iOS**: App Store via Expo EAS
- **Android**: Play Store via Expo EAS
- **Updates**: Over-the-air updates via Expo

## Backend Deployment (Vercel)

### Prerequisites
- Vercel account
- GitHub repository connected
- Environment variables configured
- PostgreSQL database provisioned

### Environment Variables

Create `.env` file with:
```
# Database
DATABASE_URL=postgresql://user:password@host:5432/evopulse

# Redis
REDIS_URL=redis://user:password@host:6379

# JWT
JWT_SECRET_KEY=your-secret-key-here
JWT_ALGORITHM=HS256
JWT_EXPIRATION_HOURS=24

# Gemini
GEMINI_API_KEY=your-gemini-api-key

# Opik
OPIK_API_KEY=your-opik-api-key
OPIK_WORKSPACE=your-workspace

# CORS
CORS_ORIGINS=https://app.evopulse.ai,https://www.evopulse.ai

# Environment
ENVIRONMENT=production
DEBUG=false
```

### Deployment Steps

#### 1. Install Vercel CLI
```bash
npm install -g vercel
```

#### 2. Login to Vercel
```bash
vercel login
```

#### 3. Configure Project
```bash
cd backend
vercel link
```

#### 4. Set Environment Variables
```bash
# Via CLI
vercel env add DATABASE_URL
vercel env add REDIS_URL
vercel env add JWT_SECRET_KEY
# ... add all variables

# Or via Vercel dashboard
# Settings → Environment Variables
```

#### 5. Deploy
```bash
# Deploy to production
vercel --prod

# Or deploy to staging
vercel
```

#### 6. Verify Deployment
```bash
# Check deployment status
vercel status

# View logs
vercel logs

# Test health endpoint
curl https://your-project.vercel.app/api/v1/health
```

### Automatic Deployments

#### GitHub Integration
1. Connect GitHub repository to Vercel
2. Set production branch to `main`
3. Set preview branch to `develop`
4. Automatic deployments on push

#### Deployment Configuration
```json
{
  "buildCommand": "pip install -r requirements-vercel.txt",
  "outputDirectory": "api",
  "env": {
    "PYTHONUNBUFFERED": "1"
  }
}
```

### Monitoring Deployments

#### View Deployment History
```bash
vercel deployments
```

#### View Logs
```bash
vercel logs --follow
```

#### Rollback Deployment
```bash
vercel rollback
```

## Database Setup

### PostgreSQL Setup

#### Create Database
```bash
# Connect to PostgreSQL
psql -U postgres

# Create database
CREATE DATABASE evopulse;

# Create user
CREATE USER evopulse WITH PASSWORD 'password';

# Grant privileges
GRANT ALL PRIVILEGES ON DATABASE evopulse TO evopulse;

# Exit
\q
```

#### Run Migrations
```bash
# From backend directory
alembic upgrade head
```

#### Verify Setup
```bash
# Connect to database
psql -U evopulse -d evopulse -h localhost

# List tables
\dt

# Exit
\q
```

### Redis Setup

#### Local Redis
```bash
# Start Redis
redis-server

# Verify
redis-cli ping
```

#### Managed Redis (Production)
- Use Redis Cloud, AWS ElastiCache, or similar
- Configure connection string in environment variables
- Test connection before deploying

## Mobile Deployment (Expo EAS)

### Prerequisites
- Expo account
- EAS CLI installed
- Apple Developer account (for iOS)
- Google Play Developer account (for Android)
- Certificates and provisioning profiles

### Setup

#### 1. Install EAS CLI
```bash
npm install -g eas-cli
```

#### 2. Login to Expo
```bash
eas login
```

#### 3. Configure Project
```bash
cd mobile
eas build:configure
```

#### 4. Update app.json
```json
{
  "expo": {
    "name": "EvoPulse",
    "slug": "evopulse",
    "version": "1.0.0",
    "assetBundlePatterns": ["**/*"],
    "ios": {
      "supportsTabletMode": true,
      "bundleIdentifier": "com.evopulse.app"
    },
    "android": {
      "adaptiveIcon": {
        "foregroundImage": "./assets/adaptive-icon.png",
        "backgroundColor": "#ffffff"
      },
      "package": "com.evopulse.app"
    }
  }
}
```

### iOS Deployment

#### 1. Create Apple Developer Account
- Go to [Apple Developer](https://developer.apple.com/)
- Create account and enroll in Apple Developer Program
- Create App ID and provisioning profiles

#### 2. Build for iOS
```bash
eas build --platform ios
```

#### 3. Submit to App Store
```bash
eas submit --platform ios
```

#### 4. Monitor Review
- Check App Store Connect for review status
- Respond to any review feedback
- App will be available after approval

### Android Deployment

#### 1. Create Google Play Account
- Go to [Google Play Console](https://play.google.com/console)
- Create developer account
- Create app and set up store listing

#### 2. Build for Android
```bash
eas build --platform android
```

#### 3. Submit to Play Store
```bash
eas submit --platform android
```

#### 4. Monitor Review
- Check Google Play Console for review status
- App will be available after approval (usually 2-4 hours)

### Over-the-Air Updates

#### Publish Update
```bash
# From mobile directory
eas update
```

#### Configure Update Strategy
```json
{
  "expo": {
    "updates": {
      "enabled": true,
      "checkAutomatically": "ON_LOAD",
      "fallbackToCacheTimeout": 0
    }
  }
}
```

#### Monitor Updates
- Check Expo dashboard for update status
- View analytics on update adoption
- Rollback if needed

## Staging Deployment

### Backend Staging

#### Deploy to Staging
```bash
# Deploy to staging environment
vercel --scope=your-team
```

#### Test Staging
```bash
# Run integration tests against staging
pytest tests/integration/ --base-url=https://staging.evopulse.ai
```

### Mobile Staging

#### Build for Testing
```bash
# Build for internal testing
eas build --platform ios --profile preview
eas build --platform android --profile preview
```

#### Distribute to Testers
```bash
# Submit to TestFlight (iOS)
eas submit --platform ios --profile preview

# Submit to Play Internal Testing (Android)
eas submit --platform android --profile preview
```

## Production Deployment Checklist

### Pre-Deployment
- [ ] All tests passing
- [ ] Code reviewed and approved
- [ ] No deprecation warnings
- [ ] Documentation updated
- [ ] Environment variables configured
- [ ] Database migrations tested
- [ ] Backup created
- [ ] Rollback plan documented

### Deployment
- [ ] Deploy to staging first
- [ ] Run smoke tests
- [ ] Monitor logs for errors
- [ ] Deploy to production
- [ ] Verify health endpoints
- [ ] Monitor error tracking
- [ ] Check performance metrics

### Post-Deployment
- [ ] Verify all features working
- [ ] Monitor error rates
- [ ] Check performance metrics
- [ ] Gather user feedback
- [ ] Document any issues
- [ ] Plan follow-up fixes if needed

## Monitoring & Observability

### Application Monitoring

#### Health Checks
```bash
# System health
curl https://api.evopulse.ai/api/v1/health

# Readiness probe
curl https://api.evopulse.ai/api/v1/health/ready
```

#### Error Tracking
- Monitor error rates in error tracking service
- Set up alerts for critical errors
- Review error logs regularly

#### Performance Monitoring
- Monitor API response times
- Track database query performance
- Monitor memory and CPU usage

### Opik Monitoring

#### View Experiments
```bash
# List experiments
curl https://api.evopulse.ai/api/v1/experiments

# Get experiment details
curl https://api.evopulse.ai/api/v1/experiments/{id}
```

#### View Metrics
```bash
# Get metrics
curl https://api.evopulse.ai/api/v1/metrics
```

### Logging

#### View Logs
```bash
# Vercel logs
vercel logs

# Or tail logs
vercel logs --follow
```

#### Log Format
```
[2024-01-26 10:30:45] req-uuid POST /api/v1/goals 201 45ms user-uuid
```

## Scaling & Performance

### Backend Scaling

#### Horizontal Scaling
- Vercel automatically scales serverless functions
- No manual scaling needed
- Monitor function execution time

#### Database Optimization
- Add indexes for frequently queried fields
- Use connection pooling
- Optimize slow queries

#### Caching Strategy
- Cache frequently accessed data in Redis
- Set appropriate TTLs
- Monitor cache hit rates

### Mobile Performance

#### App Size
- Target: < 100MB
- Monitor app size with each release
- Remove unused dependencies

#### Startup Time
- Target: < 2 seconds
- Profile with DevTools
- Optimize initialization

## Disaster Recovery

### Backup Strategy

#### Database Backups
- Automated daily backups
- Store backups in multiple regions
- Test restore procedures regularly

#### Code Backups
- GitHub repository is primary backup
- Tag releases for easy recovery
- Document deployment procedures

### Rollback Procedures

#### Backend Rollback
```bash
# Rollback to previous deployment
vercel rollback

# Or redeploy specific commit
git checkout <commit-hash>
vercel --prod
```

#### Mobile Rollback
```bash
# Rollback to previous version
eas update --rollout-percentage=0

# Or release new version with fix
eas update
```

### Incident Response

#### Incident Checklist
1. Identify the issue
2. Assess impact
3. Notify stakeholders
4. Implement fix or rollback
5. Monitor recovery
6. Post-incident review
7. Document lessons learned

## Security Deployment

### SSL/TLS Certificates
- Vercel automatically manages SSL certificates
- Certificates auto-renew
- No manual management needed

### Secrets Management
- Store secrets in environment variables
- Never commit secrets to repository
- Rotate secrets regularly
- Use secret management service

### Access Control
- Limit deployment access to authorized users
- Use GitHub branch protection rules
- Require code review before deployment
- Audit deployment logs

## Cost Optimization

### Backend Costs
- Monitor Vercel usage
- Optimize function execution time
- Use caching to reduce database queries
- Monitor data transfer costs

### Database Costs
- Monitor query performance
- Use appropriate indexes
- Archive old data
- Monitor storage usage

### Mobile Costs
- Monitor EAS build minutes
- Optimize app size
- Monitor data transfer
- Use CDN for assets

## Deployment Troubleshooting

### Common Issues

#### Deployment Fails
- Check build logs
- Verify environment variables
- Check dependencies
- Verify database connectivity

#### Health Check Fails
- Check database connection
- Check Redis connection
- Check API configuration
- Review error logs

#### Performance Issues
- Profile application
- Check database queries
- Monitor memory usage
- Check network latency

## Resources

- [Vercel Documentation](https://vercel.com/docs)
- [Expo Documentation](https://docs.expo.dev/)
- [PostgreSQL Documentation](https://www.postgresql.org/docs/)
- [Redis Documentation](https://redis.io/documentation)
- [GitHub Actions](https://github.com/features/actions)
