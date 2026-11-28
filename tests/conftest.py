import os
import tempfile
from pathlib import Path

os.environ.setdefault("TIME_MARK_DB", str(Path(tempfile.mkdtemp()) / "test.db"))
