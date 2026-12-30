# Database

- **ORM models** live with the infrastructure adapters in `src/reka_core/infrastructure/persistence/orm.py` so domain entities (`src/reka_core/domain`) stay persistence-agnostic (Clean Architecture).
- **Alembic migrations** live in `database/migrations` and import `Base.metadata` from that module.

## Commands

```bash
# Apply migrations (uses REKA_DATABASE_URL or alembic.ini sqlalchemy.url)
alembic upgrade head

# Autogenerate a new migration after editing ORM models
alembic revision --autogenerate -m "describe change"
```
