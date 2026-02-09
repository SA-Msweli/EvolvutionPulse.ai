# Docker Setup Guide

Complete guide for using Docker in EvoPulse.ai development.

## Overview

Docker provides a consistent development environment across all machines. The project uses Docker Compose to orchestrate multiple services.

## Installation

### macOS
```bash
# Install Docker Desktop
brew install --cask docker

# Or download from https://www.docker.com/products/docker-desktop
```

### Windows
```bash
# Install Docker Desktop
# Download from https://www.docker.com/products/docker-desktop

# Or use Chocolatey
choco install docker-desktop
```

### Linux
```bash
# Install Docker
sudo apt-get update
sudo apt-get install docker.io docker-compose

# Add user to docker group
sudo usermod -aG docker $USER
```

## Docker Compose Services

### Services Overview

```yaml
services:
  postgres:
    image: postgres:15
    ports:
      - "5432:5432"
    environment:
      POSTGRES_USER: evopulse
      POSTGRES_PASSWORD: evopulse
      POSTGRES_DB: evopulse

  redis:
    image: redis:7
    ports:
      - "6379:6379"

  backend:
    build: ./backend
    ports:
      - "8000:8000"
    depends_on:
      - postgres
      - redis
    environment:
      DATABASE_URL: postgresql://evopulse:evopulse@postgres:5432/evopulse
      REDIS_URL: redis://redis:6379
```

## Starting Services

### Start All Services
```bash
# Start in background
docker-compose up -d

# Start with logs
docker-compose up

# Start specific service
docker-compose up -d postgres
```

### Stop Services
```bash
# Stop all services
docker-compose down

# Stop specific service
docker-compose stop postgres

# Stop and remove volumes
docker-compose down -v
```

### View Service Status
```bash
# List running services
docker-compose ps

# View logs
docker-compose logs

# Follow logs
docker-compose logs -f

# View specific service logs
docker-compose logs postgres
```

## Working with Containers

### Execute Commands in Container
```bash
# Run command in running container
docker-compose exec postgres psql -U evopulse -d evopulse

# Run command in new container
docker-compose run postgres psql -U evopulse -d evopulse
```

### Access Container Shell
```bash
# Access PostgreSQL container
docker-compose exec postgres bash

# Access Redis container
docker-compose exec redis bash

# Access backend container
docker-compose exec backend bash
```

### View Container Logs
```bash
# View all logs
docker-compose logs

# Follow logs
docker-compose logs -f

# View last 100 lines
docker-compose logs --tail=100

# View specific service
docker-compose logs postgres
```

## Database Management

### Connect to PostgreSQL

#### Via Docker Compose
```bash
docker-compose exec postgres psql -U evopulse -d evopulse
```

#### Via psql (if installed locally)
```bash
psql -U evopulse -d evopulse -h localhost -p 5432
```

### Common PostgreSQL Commands
```sql
-- List databases
\l

-- Connect to database
\c evopulse

-- List tables
\dt

-- Describe table
\d goals

-- Run query
SELECT * FROM goals;

-- Exit
\q
```

### Database Backups

#### Backup Database
```bash
# Backup to file
docker-compose exec postgres pg_dump -U evopulse evopulse > backup.sql

# Backup with compression
docker-compose exec postgres pg_dump -U evopulse evopulse | gzip > backup.sql.gz
```

#### Restore Database
```bash
# Restore from file
docker-compose exec -T postgres psql -U evopulse evopulse < backup.sql

# Restore from compressed file
gunzip -c backup.sql.gz | docker-compose exec -T postgres psql -U evopulse evopulse
```

## Redis Management

### Connect to Redis

#### Via Docker Compose
```bash
docker-compose exec redis redis-cli
```

### Common Redis Commands
```bash
# Ping server
PING

# Get key
GET key

# Set key
SET key value

# Delete key
DEL key

# List all keys
KEYS *

# Flush all data
FLUSHALL

# Exit
EXIT
```

## Building Images

### Build Backend Image
```bash
# Build image
docker-compose build backend

# Build with no cache
docker-compose build --no-cache backend

# Build all images
docker-compose build
```

### View Images
```bash
# List images
docker images

# View image details
docker inspect image-name
```

## Troubleshooting

### Port Already in Use
```bash
# Find process using port
lsof -i :5432

# Kill process
kill -9 <PID>

# Or use different port in docker-compose.yml
ports:
  - "5433:5432"
```

### Container Won't Start
```bash
# View logs
docker-compose logs postgres

# Check configuration
docker-compose config

# Rebuild image
docker-compose build --no-cache postgres
```

### Database Connection Failed
```bash
# Verify service is running
docker-compose ps

# Check network
docker network ls

# Inspect network
docker network inspect evopulse_default
```

### Out of Disk Space
```bash
# Remove unused images
docker image prune

# Remove unused containers
docker container prune

# Remove unused volumes
docker volume prune

# Remove everything
docker system prune -a
```

## Performance Optimization

### Resource Limits

#### Set Memory Limit
```yaml
services:
  postgres:
    image: postgres:15
    deploy:
      resources:
        limits:
          memory: 2G
        reservations:
          memory: 1G
```

#### Set CPU Limit
```yaml
services:
  postgres:
    image: postgres:15
    deploy:
      resources:
        limits:
          cpus: '2'
        reservations:
          cpus: '1'
```

### Volume Performance

#### Use Named Volumes
```yaml
volumes:
  postgres_data:
    driver: local

services:
  postgres:
    volumes:
      - postgres_data:/var/lib/postgresql/data
```

#### Bind Mounts
```yaml
services:
  backend:
    volumes:
      - ./backend:/app
```

## Development Workflow

### Typical Development Session

```bash
# 1. Start services
docker-compose up -d

# 2. Run migrations
docker-compose exec backend alembic upgrade head

# 3. Run tests
docker-compose exec backend pytest

# 4. Start development server
docker-compose exec backend python -m uvicorn app.main:app --reload

# 5. View logs
docker-compose logs -f backend

# 6. Stop services when done
docker-compose down
```

### Running Tests

```bash
# Run all tests
docker-compose exec backend pytest

# Run specific test file
docker-compose exec backend pytest tests/unit/test_goals.py

# Run with coverage
docker-compose exec backend pytest --cov=app

# Run integration tests
docker-compose exec backend pytest tests/integration/
```

### Database Migrations

```bash
# Create new migration
docker-compose exec backend alembic revision --autogenerate -m "Add column"

# Apply migrations
docker-compose exec backend alembic upgrade head

# Downgrade migration
docker-compose exec backend alembic downgrade -1

# View migration history
docker-compose exec backend alembic history
```

## Production Considerations

### Security
- Don't use default passwords in production
- Use environment variables for secrets
- Enable authentication for all services
- Use private networks

### Monitoring
- Set up logging aggregation
- Monitor resource usage
- Set up alerts
- Track performance metrics

### Backup Strategy
- Automated daily backups
- Store backups in multiple locations
- Test restore procedures
- Document recovery procedures

## Docker Compose Reference

### Common Commands
```bash
# Start services
docker-compose up -d

# Stop services
docker-compose down

# View status
docker-compose ps

# View logs
docker-compose logs -f

# Execute command
docker-compose exec service command

# Build images
docker-compose build

# Pull images
docker-compose pull

# Restart services
docker-compose restart

# Remove volumes
docker-compose down -v
```

### Environment Variables
```bash
# Set environment variable
export COMPOSE_PROJECT_NAME=evopulse

# Or in .env file
COMPOSE_PROJECT_NAME=evopulse
POSTGRES_PASSWORD=secure_password
```

## Resources

- [Docker Documentation](https://docs.docker.com/)
- [Docker Compose Documentation](https://docs.docker.com/compose/)
- [PostgreSQL Docker Image](https://hub.docker.com/_/postgres)
- [Redis Docker Image](https://hub.docker.com/_/redis)
- [Docker Best Practices](https://docs.docker.com/develop/dev-best-practices/)
