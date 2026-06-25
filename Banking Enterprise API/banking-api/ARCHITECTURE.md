# Architecture

The Enterprise Banking API is organized as a layered FastAPI application:

- API layer: route handlers in app/routes
- Domain layer: business logic in route handlers and services
- Data layer: SQLAlchemy models and database session management
- Infrastructure layer: Docker, environment variables, and CI/CD workflows

## Request flow

```text
Client -> FastAPI route -> Dependency injection -> SQLAlchemy -> Database
```
