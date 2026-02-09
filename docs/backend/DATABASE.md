# Database Schema

PostgreSQL database schema for EvoPulse.ai backend.

## Core Tables

### users
User accounts and authentication.

```sql
CREATE TABLE users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email VARCHAR(255) UNIQUE NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  name VARCHAR(255) NOT NULL,
  timezone VARCHAR(50) DEFAULT 'UTC',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  deleted_at TIMESTAMP
);

CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_created_at ON users(created_at);
```

### goals
User goals and objectives.

```sql
CREATE TABLE goals (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(id),
  title VARCHAR(255) NOT NULL,
  description TEXT,
  category VARCHAR(50),
  status VARCHAR(50) DEFAULT 'active',
  priority VARCHAR(50) DEFAULT 'medium',
  deadline DATE,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  deleted_at TIMESTAMP
);

CREATE INDEX idx_goals_user_id ON goals(user_id);
CREATE INDEX idx_goals_status ON goals(status);
CREATE INDEX idx_goals_created_at ON goals(created_at);
```

### plans
AI-generated plans for goals.

```sql
CREATE TABLE plans (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(id),
  goal_id UUID NOT NULL REFERENCES goals(id),
  title VARCHAR(255),
  tasks JSONB,
  estimated_duration_days INTEGER,
  difficulty_level VARCHAR(50),
  status VARCHAR(50) DEFAULT 'active',
  version INTEGER DEFAULT 1,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  deleted_at TIMESTAMP
);

CREATE INDEX idx_plans_user_id ON plans(user_id);
CREATE INDEX idx_plans_goal_id ON plans(goal_id);
CREATE INDEX idx_plans_created_at ON plans(created_at);
```

### tasks
Individual tasks within plans.

```sql
CREATE TABLE tasks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  plan_id UUID NOT NULL REFERENCES plans(id),
  user_id UUID NOT NULL REFERENCES users(id),
  title VARCHAR(255) NOT NULL,
  description TEXT,
  status VARCHAR(50) DEFAULT 'pending',
  priority VARCHAR(50) DEFAULT 'medium',
  due_date DATE,
  estimated_duration_hours INTEGER,
  dependencies UUID[],
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  completed_at TIMESTAMP,
  deleted_at TIMESTAMP
);

CREATE INDEX idx_tasks_plan_id ON tasks(plan_id);
CREATE INDEX idx_tasks_user_id ON tasks(user_id);
CREATE INDEX idx_tasks_status ON tasks(status);
CREATE INDEX idx_tasks_due_date ON tasks(due_date);
```

### experiments
Opik experiment tracking.

```sql
CREATE TABLE experiments (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(id),
  name VARCHAR(255) NOT NULL,
  inputs JSONB,
  outputs JSONB,
  status VARCHAR(50) DEFAULT 'active',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_experiments_user_id ON experiments(user_id);
CREATE INDEX idx_experiments_created_at ON experiments(created_at);
```

### feedback
User feedback on experiments and recommendations.

```sql
CREATE TABLE feedback (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  experiment_id UUID REFERENCES experiments(id),
  user_id UUID NOT NULL REFERENCES users(id),
  rating INTEGER CHECK (rating >= 1 AND rating <= 5),
  comment TEXT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_feedback_experiment_id ON feedback(experiment_id);
CREATE INDEX idx_feedback_user_id ON feedback(user_id);
```

## Conventions

### Naming
- Table names: lowercase, plural (e.g., `users`, `goals`)
- Column names: lowercase, snake_case (e.g., `user_id`, `created_at`)
- Foreign keys: `{table_singular}_id` (e.g., `user_id`, `goal_id`)
- Indexes: `idx_{table}_{column}` (e.g., `idx_users_email`)

### Timestamps
- All tables have `created_at` and `updated_at`
- Timestamps are UTC
- Use `CURRENT_TIMESTAMP` for defaults
- Soft deletes use `deleted_at` field

### IDs
- All primary keys are UUID
- Use `gen_random_uuid()` for defaults
- Foreign keys reference UUID primary keys

### Data Types
- Strings: `VARCHAR(n)` for fixed length, `TEXT` for variable
- Numbers: `INTEGER` for whole numbers, `NUMERIC` for decimals
- Dates: `DATE` for dates, `TIMESTAMP` for timestamps
- JSON: `JSONB` for flexible data structures
- Arrays: `UUID[]` for arrays of UUIDs

## Relationships

```
users (1) ──── (N) goals
users (1) ──── (N) plans
users (1) ──── (N) tasks
goals (1) ──── (N) plans
plans (1) ──── (N) tasks
users (1) ──── (N) experiments
experiments (1) ──── (N) feedback
users (1) ──── (N) feedback
```

## Indexes

### Performance Indexes
- `idx_users_email` - Fast email lookups for login
- `idx_goals_user_id` - Fast goal queries by user
- `idx_goals_status` - Fast filtering by status
- `idx_plans_goal_id` - Fast plan queries by goal
- `idx_tasks_plan_id` - Fast task queries by plan
- `idx_tasks_status` - Fast filtering by status
- `idx_tasks_due_date` - Fast filtering by due date

### Soft Delete Indexes
- All tables with `deleted_at` should filter on this column
- Consider partial indexes: `WHERE deleted_at IS NULL`

## Migrations

Migrations are managed with Alembic. See `backend/migrations/` for migration files.

### Running Migrations

```bash
# Apply all pending migrations
alembic upgrade head

# Rollback one migration
alembic downgrade -1

# Create new migration
alembic revision --autogenerate -m "Add new column"
```

## Backup & Recovery

### Backup Strategy
- Daily automated backups
- Point-in-time recovery enabled
- Backups stored in separate region

### Recovery Procedure
1. Identify backup point
2. Restore to new database
3. Verify data integrity
4. Switch application to restored database

## Performance Considerations

### Connection Pooling
- Pool size: 20 connections
- Max overflow: 10 connections
- Recycle connections after 1 hour

### Query Optimization
- Use indexes for WHERE clauses
- Avoid N+1 queries with joins
- Use EXPLAIN ANALYZE for slow queries
- Paginate large result sets

### Monitoring
- Monitor slow queries (>100ms)
- Monitor connection pool usage
- Monitor disk space
- Monitor replication lag

## Security

### Access Control
- Database user with minimal permissions
- Separate read-only user for analytics
- No direct access to production database

### Data Protection
- Passwords hashed with bcrypt
- Sensitive data encrypted at rest
- HTTPS for all connections
- Audit logging for sensitive operations

### Compliance
- GDPR: Right to be forgotten (soft deletes)
- Data retention policies
- Audit trails for compliance
