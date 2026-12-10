"""Data access and persistence layer for FPMS."""

from fpms.data.database import DEFAULT_DB_PATH, get_connection, init_db, seed_data
from fpms.data.repositories import (
    MilestoneRepository,
    NotificationRepository,
    ProjectRepository,
    ProposalRepository,
    UserRepository,
)

__all__ = [
    "DEFAULT_DB_PATH",
    "MilestoneRepository",
    "NotificationRepository",
    "ProjectRepository",
    "ProposalRepository",
    "UserRepository",
    "get_connection",
    "init_db",
    "seed_data",
]
