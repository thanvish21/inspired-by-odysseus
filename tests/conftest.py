import os
import tempfile

# Isolate data dir + disable auth bootstrap surprises before importing app code.
_tmp = tempfile.mkdtemp(prefix="nostos-test-")
os.environ.setdefault("NOSTOS_DATA_DIR", _tmp)
os.environ.setdefault("NOSTOS_ADMIN_PASSWORD", "test-password-123")
os.environ.setdefault("AUTH_ENABLED", "true")
