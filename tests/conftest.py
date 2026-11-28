import os
import tempfile
from pathlib import Path

import pytest

os.environ.setdefault("TIME_MARK_DB", str(Path(tempfile.mkdtemp()) / "test.db"))


@pytest.fixture(autouse=True)
def clean_review_project():
    from time_mark.app.review import reset_project

    reset_project()
    yield
