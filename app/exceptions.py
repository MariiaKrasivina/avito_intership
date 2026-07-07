from dataclasses import dataclass

from fastapi import status


@dataclass(slots=True)
class DomainError(Exception):
    code: str
    message: str
    status_code: int


class TeamExistsError(DomainError):
    def __init__(self, message: str = "team_name already exists") -> None:
        super().__init__("TEAM_EXISTS", message, status.HTTP_400_BAD_REQUEST)


class PRExistsError(DomainError):
    def __init__(self, message: str = "PR id already exists") -> None:
        super().__init__("PR_EXISTS", message, status.HTTP_409_CONFLICT)


class PRMergedError(DomainError):
    def __init__(self, message: str = "cannot reassign on merged PR") -> None:
        super().__init__("PR_MERGED", message, status.HTTP_409_CONFLICT)


class NotAssignedError(DomainError):
    def __init__(self, message: str = "reviewer is not assigned to this PR") -> None:
        super().__init__("NOT_ASSIGNED", message, status.HTTP_409_CONFLICT)


class NoCandidateError(DomainError):
    def __init__(self, message: str = "no active replacement candidate in team") -> None:
        super().__init__("NO_CANDIDATE", message, status.HTTP_409_CONFLICT)


class NotFoundError(DomainError):
    def __init__(self, message: str = "resource not found") -> None:
        super().__init__("NOT_FOUND", message, status.HTTP_404_NOT_FOUND)
