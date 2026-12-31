## Summary

Describe what changed and why (one focused concern per PR).

## Type of change

- [ ] Bug fix
- [ ] Feature
- [ ] Documentation
- [ ] Refactor / maintenance
- [ ] CI / packaging

## Verification performed

- [ ] Backend tests pass locally: `python -m pytest -q`
- [ ] Migration check passes when touching ORM models: `alembic upgrade head && alembic check`
- [ ] Frontend checks pass when touching `apps/web`: `pnpm run typecheck`, `pnpm run lint`, `pnpm run build`
- [ ] No secrets, local database files, uploads, or personal absolute paths were committed

## Architecture & scope notes

Explain any impact on domain/application layers, database migrations, API contracts, or IFC semantics.

## Related issues

Closes #
