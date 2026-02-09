# Backend Performance Optimization

Guide for optimizing EvoPulse.ai backend performance.

## Performance Targets

- API response time: < 500ms (p95)
- Database queries: < 100ms (p95)
- Memory usage: < 512MB per instance
- CPU usage: < 80% under normal load
- Uptime: 99.9%

## Database Optimization

### Query Optimization

#### Use Indexes
```python
# Add indexes to frequently queried columns
class Goal(Base):
    __tablename__ = "goals"
    __table_args__ = (
        Index('idx_user_id', 'user_id'),
        Index('idx_status', 'status'),
        Index('idx_created_at', 'created_at'),
    )
```

#### Avoid N+1 Queries
```python
# Bad: N+1 query problem
goals = db.query(Goal).all()
for goal in goals:
    print(goal.user.name)  # Separate query for each goal

# Good: Use eager loading
goals = db.query(Goal).options(
    joinedload(Goal.user)
).all()
```

#### Use Pagination
```python
# Bad: Load all records
goals = db.query(Goal).all()

# Good: Use pagination
page = 1
page_size = 20
goals = db.query(Goal).limit(page_size).offset((page - 1) * page_size).all()
```

#### Optimize SELECT Statements
```python
# Bad: Select all columns
goals = db.query(Goal).all()

# Good: Select only needed columns
goals = db.query(Goal.id, Goal.title, Goal.status).all()
```

### Connection Pooling

#### Configure Connection Pool
```python
from sqlalchemy import create_engine
from sqlalchemy.pool import QueuePool

engine = create_engine(
    DATABASE_URL,
    poolclass=QueuePool,
    pool_size=20,
    max_overflow=40,
    pool_pre_ping=True,
    pool_recycle=3600,
)
```

#### Monitor Connection Pool
```python
# Check pool status
pool = engine.pool
print(f"Pool size: {pool.size()}")
print(f"Checked out: {pool.checkedout()}")
```

### Query Analysis

#### Use EXPLAIN
```sql
EXPLAIN ANALYZE
SELECT * FROM goals WHERE user_id = 'user-uuid';
```

#### Identify Slow Queries
```python
# Enable query logging
import logging
logging.basicConfig()
logging.getLogger('sqlalchemy.engine').setLevel(logging.INFO)
```

## Caching Strategy

### Redis Caching

#### Cache Frequently Accessed Data
```python
from redis import Redis

redis_client = Redis.from_url(REDIS_URL)

# Cache goal
def get_goal(goal_id: str):
    # Try cache first
    cached = redis_client.get(f"goal:{goal_id}")
    if cached:
        return json.loads(cached)
    
    # Query database
    goal = db.query(Goal).filter(Goal.id == goal_id).first()
    
    # Cache result
    redis_client.setex(f"goal:{goal_id}", 3600, json.dumps(goal))
    
    return goal
```

#### Cache Invalidation
```python
# Invalidate cache when data changes
def update_goal(goal_id: str, data: dict):
    goal = db.query(Goal).filter(Goal.id == goal_id).first()
    for key, value in data.items():
        setattr(goal, key, value)
    db.commit()
    
    # Invalidate cache
    redis_client.delete(f"goal:{goal_id}")
    
    return goal
```

#### Cache Warming
```python
# Pre-load frequently accessed data
def warm_cache():
    goals = db.query(Goal).filter(Goal.status == 'active').all()
    for goal in goals:
        redis_client.setex(
            f"goal:{goal.id}",
            3600,
            json.dumps(goal)
        )
```

## API Optimization

### Response Compression

#### Enable Gzip Compression
```python
from fastapi.middleware.gzip import GZIPMiddleware

app.add_middleware(GZIPMiddleware, minimum_size=1000)
```

### Pagination

#### Implement Efficient Pagination
```python
@app.get("/api/v1/goals")
async def list_goals(
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db)
):
    # Validate page size
    page_size = min(page_size, 100)
    
    # Query with pagination
    goals = db.query(Goal).limit(page_size).offset((page - 1) * page_size).all()
    total = db.query(Goal).count()
    
    return {
        "data": goals,
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": (total + page_size - 1) // page_size
        }
    }
```

### Async Operations

#### Use Async/Await
```python
@app.post("/api/v1/goals/{id}/plans")
async def generate_plan(id: str, db: Session = Depends(get_db)):
    # Run long-running operation asynchronously
    plan = await asyncio.to_thread(
        gemini_service.generate_plan,
        goal_id=id
    )
    return plan
```

## Monitoring & Profiling

### Performance Monitoring

#### Monitor API Response Times
```python
import time
from fastapi import Request

@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    return response
```

#### Monitor Database Performance
```python
from sqlalchemy import event

@event.listens_for(Engine, "before_cursor_execute")
def receive_before_cursor_execute(conn, cursor, statement, params, context, executemany):
    conn.info.setdefault('query_start_time', []).append(time.time())

@event.listens_for(Engine, "after_cursor_execute")
def receive_after_cursor_execute(conn, cursor, statement, params, context, executemany):
    total_time = time.time() - conn.info['query_start_time'].pop(-1)
    if total_time > 0.1:  # Log slow queries
        logger.warning(f"Slow query ({total_time:.2f}s): {statement}")
```

### Profiling

#### Profile with cProfile
```python
import cProfile
import pstats

profiler = cProfile.Profile()
profiler.enable()

# Run code to profile
result = some_function()

profiler.disable()
stats = pstats.Stats(profiler)
stats.sort_stats('cumulative')
stats.print_stats(10)
```

#### Memory Profiling
```python
from memory_profiler import profile

@profile
def memory_intensive_function():
    large_list = [i for i in range(1000000)]
    return sum(large_list)
```

## Load Testing

### Simulate Load

#### Use Apache Bench
```bash
# Simple load test
ab -n 1000 -c 10 http://localhost:8000/api/v1/health

# With POST data
ab -n 1000 -c 10 -p data.json -T application/json http://localhost:8000/api/v1/goals
```

#### Use Locust
```python
from locust import HttpUser, task, between

class GoalUser(HttpUser):
    wait_time = between(1, 3)
    
    @task
    def list_goals(self):
        self.client.get("/api/v1/goals")
    
    @task
    def create_goal(self):
        self.client.post("/api/v1/goals", json={
            "title": "Test Goal",
            "description": "Test",
            "category": "learning"
        })
```

## Optimization Checklist

### Database
- [ ] Indexes on frequently queried columns
- [ ] Connection pooling configured
- [ ] Slow queries identified and optimized
- [ ] N+1 queries eliminated
- [ ] Pagination implemented

### Caching
- [ ] Redis configured
- [ ] Frequently accessed data cached
- [ ] Cache invalidation strategy implemented
- [ ] Cache hit rates monitored

### API
- [ ] Response compression enabled
- [ ] Pagination implemented
- [ ] Async operations used
- [ ] Response times monitored

### Monitoring
- [ ] Performance metrics collected
- [ ] Slow queries logged
- [ ] Memory usage monitored
- [ ] CPU usage monitored

## Performance Benchmarks

### Current Performance
- Average API response time: 150ms
- Database query time: 50ms
- Memory usage: 256MB
- CPU usage: 20%

### Target Performance
- Average API response time: < 200ms
- Database query time: < 100ms
- Memory usage: < 512MB
- CPU usage: < 80%

## Optimization Opportunities

### Short Term
- Add missing indexes
- Implement caching for frequently accessed data
- Optimize slow queries
- Enable response compression

### Medium Term
- Implement query result caching
- Optimize database schema
- Implement async operations
- Add monitoring and alerting

### Long Term
- Implement read replicas
- Implement sharding
- Implement microservices
- Implement CDN for static assets

## Resources

- [SQLAlchemy Performance](https://docs.sqlalchemy.org/en/20/faq/performance.html)
- [FastAPI Performance](https://fastapi.tiangolo.com/deployment/concepts/#performance)
- [PostgreSQL Performance](https://www.postgresql.org/docs/current/performance.html)
- [Redis Performance](https://redis.io/topics/optimization)
