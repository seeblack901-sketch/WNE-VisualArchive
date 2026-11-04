"""Test isolation for the WNE Visual Archive suite.

Several tests ingest text into the application database and assert on the
result (``ingested == 1``). Running them against the live database made the
suite non-idempotent: the first run passed, every later run saw the records
as already existing and failed.

This conftest points the application at a temporary data directory BEFORE
``app`` is imported. pytest imports conftest.py before it collects test
modules, so the redirect happens in time for ``import app`` inside a test
module to resolve the temporary database.

The live database is never touched by the test suite.
"""
import os
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIVE_DATA = Path(os.environ.get("WNE_ARCHIVE_DATA", str(ROOT / "data"))).resolve()

# Redirect at import time, not in a fixture: test modules are imported after
# conftest.py but before any fixture runs, and app.py resolves its database
# path when it is imported.
_TEST_DATA = None
if os.environ.get("WNE_TEST_NO_ISOLATE") != "1":
    _TEST_DATA = Path(tempfile.mkdtemp(prefix="va_test_data_"))
    # The archive map lives beside the database and is read at runtime.
    for _name in ("archive_map.json",):
        _source = LIVE_DATA / _name
        if _source.exists():
            shutil.copy2(_source, _TEST_DATA / _name)
    os.environ["WNE_ARCHIVE_DATA"] = str(_TEST_DATA)


def pytest_sessionfinish(session, exitstatus):
    """Remove the temporary data directory when the session ends."""
    if _TEST_DATA is not None:
        shutil.rmtree(_TEST_DATA, ignore_errors=True)
