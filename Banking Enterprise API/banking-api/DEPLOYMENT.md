# Deployment Guide

## Docker Compose

```bash
docker compose up --build
```

## Production

- Use environment variables for secrets.
- Configure HTTPS through a reverse proxy.
- Point the app to PostgreSQL and Redis.
- Set `DEBUG=false`.
