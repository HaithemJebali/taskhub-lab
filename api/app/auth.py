"""Authentication: tokens from Keycloak for the API, server-side sessions for the web."""
import base64
import hashlib
import secrets
import urllib.parse

import httpx
import jwt
from fastapi import Depends, HTTPException, Request

from . import audit, config, db

_jwks = jwt.PyJWKClient(f"{config.OIDC_INTERNAL_URL}/protocol/openid-connect/certs",
                        lifespan=300)       # keys are re-read at least every 5 minutes
SESSION_COOKIE = "__Host-session"
LOGOUT_AUDIENCES = ["taskhub-web", "taskhub-cli", "taskhub-tests"]     # clients that send logouts


# ---------------------------------------------------------------- tokens (API, CLI)
def verify_token(token: str) -> dict:
    """Checks signature, issuer, audience and expiry of an access token from Keycloak."""
    try:
        key = _jwks.get_signing_key_from_jwt(token).key
        claims = jwt.decode(token, key, algorithms=["RS256"], issuer=config.OIDC_ISSUER,
                            audience=config.OIDC_AUDIENCE,
                            options={"require": ["exp", "iat", "sub"]})
    except jwt.PyJWTError:
        raise HTTPException(401, "invalid token")
    sid = claims.get("sid")              # service accounts have no user session
    if sid and db.query_one("SELECT 1 FROM revoked_sessions WHERE sid = %s", (sid,)):
        raise HTTPException(401, "session ended")
    return claims


def user_from_claims(claims: dict) -> dict:
    """Finds the local user for a Keycloak subject; links it by e-mail on first login."""
    user = db.query_one("SELECT * FROM users WHERE sub = %s", (claims["sub"],))
    if not user and claims.get("email_verified"):
        user = db.query_one("UPDATE users SET sub = %s WHERE email = %s AND sub IS NULL RETURNING *",
                            (claims["sub"], claims["email"]))
    if not user:
        raise HTTPException(403, "no TaskHub account")
    if "sid" not in claims:
        raise HTTPException(403, "user session required")
    roles = claims.get("realm_access", {}).get("roles", [])
    return {**user, "roles": roles, "sid": claims["sid"]}


def bearer_claims(request: Request) -> dict:
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        raise HTTPException(401, "not logged in")
    try:
        return verify_token(header[7:])
    except HTTPException as e:
        audit.event("authn_failed", outcome="failure", reason=e.detail)
        raise


def api_user(claims: dict = Depends(bearer_claims)) -> dict:
    return user_from_claims(claims)


def require_role(role: str):
    def check(claims: dict = Depends(bearer_claims)) -> dict:
        if role not in claims.get("realm_access", {}).get("roles", []):
            audit.event("access_denied", user={"azp": claims.get("azp")}, outcome="failure",
                        object="function", required_role=role)
            raise HTTPException(403, "forbidden")
        return claims
    return check


# ---------------------------------------------------------------- web sessions
def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def web_user(request: Request) -> dict:
    """The user of a web page: from the session cookie, or from a bearer token."""
    if request.headers.get("Authorization", "").startswith("Bearer "):
        return user_from_claims(bearer_claims(request))
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(401, "not logged in")
    row = db.query_one("""
        UPDATE web_sessions SET last_seen = now() WHERE token_hash = %s
          AND last_seen > now() - make_interval(mins => %s)
          AND created_at > now() - make_interval(hours => %s)
          AND sid NOT IN (SELECT sid FROM revoked_sessions)
        RETURNING user_id, sid, roles, csrf""",
        (_hash(token), config.SESSION_IDLE_MINUTES, config.SESSION_MAX_HOURS))
    if not row:
        audit.event("authn_failed", outcome="failure", reason="web session invalid or expired")
        raise HTTPException(401, "session expired")
    user = db.query_one("SELECT * FROM users WHERE id = %s", (row["user_id"],))
    return {**user, "roles": row["roles"].split(), "sid": row["sid"], "csrf": row["csrf"]}


def login_url() -> str:
    """Starts the authorization code flow with PKCE."""
    state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    db.execute("DELETE FROM login_requests WHERE created_at < now() - interval '10 minutes'")
    db.execute("INSERT INTO login_requests (state, verifier) VALUES (%s, %s)", (state, verifier))
    params = {"client_id": config.OIDC_CLIENT_ID, "response_type": "code", "scope": "openid email profile",
              "redirect_uri": f"{config.PUBLIC_URL}/auth/callback", "state": state,
              "code_challenge": challenge, "code_challenge_method": "S256"}
    return f"{config.OIDC_ISSUER}/protocol/openid-connect/auth?{urllib.parse.urlencode(params)}"


def finish_login(code: str, state: str) -> str:
    """Exchanges the code for tokens and creates a web session; returns the cookie value."""
    req = db.query_one("DELETE FROM login_requests WHERE state = %s RETURNING verifier", (state,))
    if not req:
        raise HTTPException(400, "unknown or expired login")
    r = httpx.post(f"{config.OIDC_INTERNAL_URL}/protocol/openid-connect/token", data={
        "grant_type": "authorization_code", "code": code, "code_verifier": req["verifier"],
        "redirect_uri": f"{config.PUBLIC_URL}/auth/callback"},
        auth=(config.OIDC_CLIENT_ID, config.OIDC_CLIENT_SECRET), timeout=10)
    if r.status_code != 200:
        raise HTTPException(400, "login failed")
    claims = verify_token(r.json()["access_token"])
    user = user_from_claims(claims)
    token = secrets.token_urlsafe(32)
    db.execute("""INSERT INTO web_sessions (token_hash, user_id, sid, roles, csrf)
                  VALUES (%s, %s, %s, %s, %s)""",
               (_hash(token), user["id"], claims["sid"], " ".join(user["roles"]),
                secrets.token_urlsafe(32)))
    audit.event("login", user=user, channel="web")
    return token


def check_csrf(user: dict, submitted: str | None):
    """Forms of a cookie session must send the session's CSRF token; bearer requests cannot be forged."""
    if "csrf" in user and not secrets.compare_digest(submitted or "", user["csrf"]):
        audit.event("csrf_rejected", user=user, outcome="failure")
        raise HTTPException(403, "invalid CSRF token")


def end_session(sid: str):
    """Ends a Keycloak session in TaskHub: its tokens and web sessions stop working."""
    db.execute("INSERT INTO revoked_sessions (sid) VALUES (%s) ON CONFLICT DO NOTHING", (sid,))
    db.execute("DELETE FROM web_sessions WHERE sid = %s", (sid,))


def backchannel_logout(logout_token: str):
    """Keycloak tells TaskHub that a session ended (logout, password change, admin action)."""
    try:
        key = _jwks.get_signing_key_from_jwt(logout_token).key
        claims = jwt.decode(logout_token, key, algorithms=["RS256"], issuer=config.OIDC_ISSUER,
                            audience=LOGOUT_AUDIENCES, options={"require": ["iat", "sid", "events"]})
    except jwt.PyJWTError:
        raise HTTPException(400, "invalid logout token")
    if "http://schemas.openid.net/event/backchannel-logout" not in claims["events"]:
        raise HTTPException(400, "invalid logout token")
    end_session(claims["sid"])
    audit.event("session_ended_by_idp", subject=claims.get("sub"))


ApiUser = Depends(api_user)
WebUser = Depends(web_user)
Admin = Depends(require_role("admin"))
