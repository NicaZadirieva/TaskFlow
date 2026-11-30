# app/shared/models.py
"""
Единая точка импорта всех ORM-моделей.
Импортируйте этот модуль один раз при старте приложения —
тогда SQLAlchemy сможет резолвить строковые ссылки в relationship().
"""

from app.executor.models import Executor
from app.github_label.models import GithubLabel
from app.invitation.models import TaskInvitation
from app.knowledge.models import (
    Knowledge,
    KnowledgeAnswer,
    KnowledgeEvent,
    KnowledgeQuestion,
    KnowledgeView,
    TaskKnowledgeNeed,
)
from app.project.models import Project
from app.task.models import Task
from app.tenant.models import Tenant
from app.user.models import User

__all__ = [
    "Executor",
    "GithubLabel",
    "Knowledge",
    "KnowledgeAnswer",
    "KnowledgeEvent",
    "KnowledgeQuestion",
    "KnowledgeView",
    "Project",
    "Task",
    "TaskInvitation",
    "TaskKnowledgeNeed",
    "Tenant",
    "User",
]
