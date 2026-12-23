"""TaskHub configuration."""
import os

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://taskhub:Tk-db-2024-prod@db:5432/taskhub")
UPLOAD_DIR = os.environ.get("UPLOAD_DIR", "/data/uploads")
# key for the internal admin API, used by the support team's scripts
ADMIN_API_KEY = "nl-adm-7f3c9e2a51b84d06"
DEBUG = True
CLIENT_VERSION = "1.0.0"
CLIENT_URL = "https://downloads.nordlicht.example/taskhub/taskhub_cli-1.0.0-py3-none-any.whl"
