# Backend Deployment Guide

Deploy EvoPulse backend to Vercel.

## Prerequisites

- Vercel account (https://vercel.com)
- PostgreSQL database (Vercel Postgres or external)
- Redis instance (Upstash or external)
- Gemini API key
- JWT secret key

## Quick Deployment (5 minutes)

### 1. Prepare Environment
```bash
cd backend
cp .env.example .env
```

Update `.env` with production values:
```bash
DATABASE_URL=postgresql://user:password@host:port/db
REDIS_URL=redis://default:password@host:port
JWT_SECRET_KEY=<generate: openssl rand -hex 32>
GEMINI_API_KEY=your-api-key
API_BASE_URL=https://your-domain.vercel.app
CORS_ORIGINS=https://your-domain.vercel.app
ENVIRONMENT=production
DEBUG=false
```

### 2. Deploy
```bash
npm i -g vercel
vercel login
vercel --prod
```

### 3. Verify
```bash
curl https://your-project.vercel.app/health
```

### 4. Run Migrations
```bash
vercel env pull
python migrate.py
```

## Detailed Deployment

### Step 1: Create External Services

#### PostgreSQL Database
**Option A: Vercel Postgres**
1. Go to Vercel Dashboard → Storage
2. Create new Postgres database
3. Copy connection string

**Option B: External Provider**
- Railway: https://railway.app
- Render: https://render.com
- Supabase: https://supabase.com

#### Redis Cache
**Option A: Upstash Redis**
1. Go to https://upstash.com
2. Create new Redis database
3. Copy connection string

**Option B: External Provider**
- Redis Cloud: https://redis.com/cloud
- Heroku Redis: https://www.heroku.com/redis

### Step 2: Configure Environment Variables

In Vercel Dashboard:
1. Go to Project Settings → Environment Variables
2. Add all variables from `.env`
3. Apply to Production environment

**Required Variables:**
```
DATABASE_URL=postgresql://...
REDIS_URL=redis://...
JWT_SECRET_KEY=...
GEMINI_API_KEY=...
API_BASE_URL=https://your-domain.vercel.app
CORS_ORIGINS=https://your-domain.vercel.app
ENVIRONMENT=production
DEBUG=false
```

### Step 3: Deploy

#### Using Vercel CLI
```bash
cd backend
vercel --prod
```

#### Using GitHub Integration
1. Push code to GitHub
2. Go to https://vercel.com/new
3. Select repository
4. Set root directory to `backend/`
5. Add environment variables
6. Click Deploy

### Step 4: Verify Deployment

```bash
# Check health endpoint
curl https://your-project.vercel.app/health

# View logs
vercel logs

# Check environment variables
vercel env list
```

### Step 5: Run Database Migrations

```bash
# Pull environment variables
vercel env pull

# Run migrations
python migrate.py

# Or using alembic directly
alembic upgrade head
```

## Troubleshooting

### Module Not Found Error
```bash
# Update requirements.txt
pip freeze > requirements.txt

# Redeploy
vercel --prod
```

### Database Connection Timeout
1. Check DATABASE_URL is correct
2. Add Vercel IP to database firewall
3. Verify database is accessible from internet

### Redis Connection Failed
1. Check REDIS_URL is correct
2. Verify Redis allows connections from Vercel
3. Consider using Upstash Redis (easier setup)

### 10-Second Timeout
- Optimize database queries
- Use connection pooling
- Consider Vercel Pro for longer timeouts

### Cold Start Delays
- Normal for serverless functions (5-10 seconds)
- Subsequent requests are <100ms
- Upgrade to Vercel Pro for faster cold starts

## Performance Optimization

### Database Connection Pooling
```python
from sqlalchemy.pool import QueuePool

engine = create_engine(
    DATABASE_URL,
    poolclass=QueuePool,
    pool_size=5,
    max_overflow=10,
    pool_pre_ping=True,
)
```

### Caching
```python
from functools import lru_cache

@lru_cache(maxsize=128)
def get_cached_data(key: str):
    return fetch_from_db(key)
```

### Compression
```python
from fastapi.middleware.gzip import GZIPMiddleware

app.add_middleware(GZIPMiddleware, minimum_size=1000)
```

## Monitoring

### Vercel Analytics
- Go to Vercel Dashboard → Analytics
- Monitor response times, error rates

### Error Tracking
- Integrate Sentry for error tracking
- Set up alerts for errors

### Performance Monitoring
- Monitor database query times
- Monitor Redis cache hit rates
- Monitor API response times

## Rollback

To rollback to previous deployment:
1. Go to Vercel Dashboard → Deployments
2. Find previous deployment
3. Click "Promote to Production"

## Continuous Deployment

### Automatic Deployments
- Every push to `main` triggers deployment
- Preview deployments for pull requests
- Automatic rollback on failed deployments

### Manual Deployments
```bash
vercel --prod
```

## Cost Estimation

**Vercel Pricing:**
- Free: 100 GB bandwidth/month
- Pro: $20/month, 1 TB bandwidth

**Additional Services:**
- PostgreSQL: $15-50/month
- Redis: $5-20/month
- Gemini API: Pay-as-you-go

## Security Checklist

- [ ] HTTPS enforced (automatic with Vercel)
- [ ] Environment variables are private
- [ ] Database credentials secured
- [ ] API keys not exposed
- [ ] CORS properly configured
- [ ] Rate limiting enabled
- [ ] Input validation enabled
- [ ] Dependencies up to date

## Next Steps

1. Set up monitoring and alerting
2. Configure custom domain
3. Set up CI/CD pipeline
4. Implement automated backups
5. Plan for scaling

## Support

- Vercel Docs: https://vercel.com/docs
- FastAPI Docs: https://fastapi.tiangolo.com
- GitHub Issues: Report bugs
