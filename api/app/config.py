"""TaskHub configuration."""
import os

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://taskhub:Tk-db-2024-prod@db:5432/taskhub")
UPLOAD_DIR = os.environ.get("UPLOAD_DIR", "/data/uploads")
DEBUG = os.environ.get("TASKHUB_DEBUG") == "1"     # never in production
CLIENT_VERSION = "1.2.0"
CLIENT_URL = "https://downloads.nordlicht.example/taskhub/taskhub_cli-1.2.0-py3-none-any.whl"

# OpenID Connect: Keycloak realm "taskhub"
OIDC_ISSUER = os.environ["OIDC_ISSUER"]                    # as it appears in tokens
OIDC_INTERNAL_URL = os.environ.get("OIDC_INTERNAL_URL", OIDC_ISSUER)   # how the API reaches it
OIDC_CLIENT_ID = os.environ.get("OIDC_CLIENT_ID", "taskhub-web")
OIDC_CLIENT_SECRET = os.environ["OIDC_CLIENT_SECRET"]
OIDC_AUDIENCE = "taskhub-api"
PUBLIC_URL = os.environ.get("PUBLIC_URL", "http://localhost:8000")

SESSION_IDLE_MINUTES = 30
SESSION_MAX_HOURS = 8
