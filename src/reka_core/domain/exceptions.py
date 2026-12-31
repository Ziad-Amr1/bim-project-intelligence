class DomainError(Exception):
    """Base class for domain errors."""


class EntityNotFoundError(DomainError):
    def __init__(self, entity_name: str, entity_id: object) -> None:
        super().__init__(f"{entity_name} not found: {entity_id}")
        self.entity_name = entity_name
        self.entity_id = entity_id


class DomainValidationError(DomainError):
    pass


class InvalidStateTransitionError(DomainError):
    pass


class DomainConflictError(DomainError):
    pass
