import os
import tempfile

# Set up an isolated database before any application module is imported.
storage = tempfile.TemporaryDirectory()
os.environ.update(DATA_DIR=storage.name, APP_ENV="local", SEED_SHOW="0")
os.environ.pop("SCORER_URL", None)
os.environ.pop("CHAT_ENDPOINT", None)
