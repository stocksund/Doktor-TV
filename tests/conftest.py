"""Workspace-local fixtures compatible with Windows managed ACLs."""
from pathlib import Path
from uuid import uuid4

import pytest


@pytest.fixture
def tmp_path():
    # pytest's mode-0700 temp directories cannot be reopened by this managed
    # Windows execution identity. Ordinary workspace directories inherit its ACL.
    path = Path(__file__).resolve().parents[1] / 'test-results' / f'test-{uuid4().hex}'
    path.mkdir(parents=True)
    return path
