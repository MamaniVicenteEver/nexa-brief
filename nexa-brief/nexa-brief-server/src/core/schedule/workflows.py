"""Compatibility imports for the original workflow module."""

from src.schedule.application.workflows import (
    WorkflowPatch,
    WorkflowRequest,
    WorkflowTarget,
    create_workflow,
    list_workflows,
    process_workflows,
    update_workflow,
)
from src.schedule.worker import workflow_loop

__all__ = [
    "WorkflowPatch",
    "WorkflowRequest",
    "WorkflowTarget",
    "create_workflow",
    "list_workflows",
    "process_workflows",
    "update_workflow",
    "workflow_loop",
]
