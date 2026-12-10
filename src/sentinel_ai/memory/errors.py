class MemoryErrorBase(Exception):
    """Base investigation persistence error."""


class InvestigationNotFound(MemoryErrorBase):
    pass


class InvestigationAlreadyExists(MemoryErrorBase):
    pass


class RevisionConflict(MemoryErrorBase):
    pass


class CorruptCheckpoint(MemoryErrorBase):
    pass


class PersistenceError(MemoryErrorBase):
    pass


class InvalidTransition(MemoryErrorBase):
    pass
