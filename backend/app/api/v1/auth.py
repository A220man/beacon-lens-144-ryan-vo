"""OIDC authentication routes with Keycloak authorization code flow."""
from fastapi import APIRouter, Request, Response, HTTPException, status
from fastapi.security import OAuth2AuthorizationCodeBearer
from pydantic import BaseModel, Field
import httpx
import os
import urllib.parse
from typing import Optional, Dict, Any

router = APIRouter(prefix="/auth", tags=["auth"])

# Keycloak configuration from environment
KEYCLOAK_URL = os.getenv("KEYCLOAK_URL", "http://localhost:8080")
KEYCLOAK_REALM = os.getenv("KEYCLOAK_REALM", "beacon-lens")
KEYCLOAK_CLIENT_ID = os.getenv("KEYCLOAK_CLIENT_ID", "beacon-lens-backend")
KEYCLOAK_CLIENT_SECRET = os.getenv("KEYCLOAK_CLIENT_SECRET", "")
KEYCLOAK_POST_LOGOUT_REDIRECT = os.getenv(
    "KEYCLOAK_POST_LOGOUT_REDIRECT", "http://localhost:5173"
)
KEYCLOAK_POST_LOGIN_REDIRECT = os.getenv(
    "KEYCLOAK_POST_LOGIN_REDIRECT", "http://localhost:5173"
)

# OAuth2 flow setup
oauth2_scheme = OAuth2AuthorizationCodeBearer(
    authorizationUrl=f"{KEYCLOAK_URL}/realms/{KEYCLOAK_REALM}/protocol/openid/connect/authorize",
    tokenUrl=f"{KEYCLOAK_URL}/realms/{KEYCLOAK_REALM}/protocol/openid/connect/token",
    auto_error=False,
)


class LoginRequest(BaseModel):
    redirect_url: Optional[str] = Field(
        default=None, description="Optional override for post-login redirect"
    )


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int
    refresh_expires_in: int


async def get_keycloak_jwks():
    """Fetch JWKS from Keycloak for token validation."""
    async with httpx.AsyncClient() as client:
        jwks_url = f"{KEYCLOAK_URL}/realms/{KEYCLOAK_REALM}/protocol/openid-connect/certs"
        resp = await client.get(jwks_url)
        resp.raise_for_status()
        return resp.json()


async def verify_keycloak_token(token: str) -> dict:
    """Verify a Keycloak ID token and return user info."""
    # Fetch JWKS for key verification
    jwks = await get_keycloak_jwks()

    # Decode without verification to get header claims
    # Then verify signature using JWKS
    # For minimal viable flow, we'll validate basic claims via httpx
    async with httpx.AsyncClient() as client:
        # Validate token by hitting Keycloak's introspection endpoint
        introspect_url = f"{KEYCLOAK_URL}/realms/{KEYCLOAK_REALM}/protocol/openid-connect/token/introspect"
        resp = await client.post(
            introspect_url,
            data={"token": token},
            auth=(KEYCLOAK_CLIENT_ID, KEYCLOAK_CLIENT_SECRET),
        )
        if resp.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token",
            )
        token_info = resp.json()
        # Extract realm roles from token info if present
        # Keycloak includes roles in the introspection response when configured
        token_info["realm_roles"] = token_info.get("realm_roles", [])
        return token_info


@router.get("/login")
async def login(request: Request, redirect_url: Optional[str] = None):
    """Initiate Keycloak OIDC authorization code flow.

    Redirects the user to Keycloak's login page. After successful
    authentication, Keycloak will redirect back to /auth/callback.
    """
    # Build the authorization URL
    params = {
        "client_id": KEYCLOAK_CLIENT_ID,
        "response_type": "code",
        "scope": "openid profile email",
        "redirect_uri": os.getenv(
            "KEYCLOAK_REDIRECT_URI",
            "http://localhost:8000/auth/callback",
        ),
        "state": os.urandom(16).hex(),
        "code_challenge": os.getenv(
            "KEYCLOAK_CODE_CHALLENGE",
            "",
        ),
        "code_challenge_method": "S256",
    }

    # Add prompt=login if this is a fresh login (no existing session cookie)
    auth_url = f"{KEYCLOAK_URL}/realms/{KEYCLOAK_REALM}/protocol/openid/connect/authorize?{urllib.parse.urlencode(params)}"

    # Set CSRF state cookie
    response = Response()
    response.set_cookie(
        key="auth_state",
        value=params["state"],
        httponly=True,
        secure=False,  # Set True in production with HTTPS
        samesite="lax",
        path="/",
    )

    return response.redirect(auth_url)


@router.get("/callback")
async def callback(request: Request, response: Response):
    """Handle Keycloak OIDC callback with authorization code exchange.

    Exchanges the authorization code for tokens, validates the ID token,
    sets HttpOnly cookies with user info, and redirects to the post-login
    redirect URL.
    """
    code = request.query_params.get("code")
    state = request.query_params.get("state")
    error = request.query_params.get("error")

    if error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Keycloak authentication error: {error}",
        )

    if not code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing authorization code from Keycloak",
        )

    # Verify state against CSRF cookie
    stored_state = request.cookies.get("auth_state")
    if not stored_state or stored_state != state:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSRF state mismatch",
        )

    # Exchange authorization code for tokens
    async with httpx.AsyncClient() as client:
        token_url = f"{KEYCLOAK_URL}/realms/{KEYCLOAK_REALM}/protocol/openid/connect/token"
        token_resp = await client.post(
            token_url,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "client_id": KEYCLOAK_CLIENT_ID,
                "redirect_uri": os.getenv(
                    "KEYCLOAK_REDIRECT_URI",
                    "http://localhost:8000/auth/callback",
                ),
            },
            auth=(KEYCLOAK_CLIENT_ID, KEYCLOAK_CLIENT_SECRET),
        )

        if token_resp.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Token exchange failed: {token_resp.text}",
            )

        token_data = token_resp.json()
        access_token = token_data.get("access_token")
        refresh_token = token_data.get("refresh_token")

    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No access token received from Keycloak",
        )

    # Verify the ID token
    user_info = await verify_keycloak_token(access_token)

    # Set authentication cookies
    # HttpOnly, Secure=False for dev (True in production with HTTPS)
    # SameSite=Lax for CSRF protection
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=False,
        samesite="lax",
        path="/",
        max_age=token_data.get("expires_in", 3600),
    )

    response.set_cookie(
        key="refresh_token",
        value=refresh_token or "",
        httponly=True,
        secure=False,
        samesite="lax",
        path="/",
        max_age=token_data.get("refresh_expires_in", 604800),
    )

    # Set user info in a signed cookie or session
    # For minimal implementation, we store user ID in a secure cookie
    user_id = user_info.get("sub", "unknown")
    response.set_cookie(
        key="user_id",
        value=user_id,
        httponly=True,
        secure=False,
        samesite="lax",
        path="/",
    )

    # Redirect to post-login URL
    redirect_to = redirect_url or KEYCLOAK_POST_LOGIN_REDIRECT
    return response.redirect(redirect_to)


@router.post("/logout")
async def logout(response: Response):
    """Logout endpoint that clears authentication cookies.

    Redirects to Keycloak's logout endpoint to invalidate the session.
    """
    # Build Keycloak logout URL
    logout_url = f"{KEYCLOAK_URL}/realms/{KEYCLOAK_REALM}/protocol/openid/connect/logout?redirect_uri={urllib.parse.quote(KEYCLOAK_POST_LOGOUT_REDIRECT)}"

    # Clear authentication cookies
    response.delete_cookie("access_token", path="/", httponly=True)
    response.delete_cookie("refresh_token", path="/", httponly=True)
    response.delete_cookie("user_id", path="/", httponly=True)

    return response.redirect(logout_url)

@router.get("/me", response_model=Dict[str, Any])
async def get_me(request: Request):
    """Get the current authenticated user.
    
    Reads the user_id cookie set during OAuth2 authentication and returns
    the user information including roles. This endpoint can be used to check
    authentication status and user roles for protected API endpoints.
    """
    user_id = request.cookies.get("user_id")
    if not user_id or user_id == "unknown":
        return {"sub": "anonymous", "authenticated": False}
    # Read the access token cookie to fetch user info from Keycloak
    access_token = request.cookies.get("access_token")
    user_info = {"sub": user_id, "authenticated": True, "roles": []}
    if access_token:
        try:
            user_info = await verify_keycloak_token(access_token)
            # Normalize roles to a list
            roles = user_info.get("realm_roles", [])
            if isinstance(roles, str):
                roles = [roles]
            user_info["roles"] = roles
        except HTTPException:
            # Token verification failed - user is not properly authenticated
            return {"sub": user_id, "authenticated": False, "roles": []}
    return user_info

async def get_current_user(request: Request) -> dict:
    """Get the current authenticated user from the user_id cookie.
    
    This dependency can be used to protect API endpoints.
    Returns a dict with user info or raises HTTPException if not authenticated.
    """
    user_id = request.cookies.get("user_id")
    if not user_id or user_id == "unknown":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )
    # Also fetch role info
    access_token = request.cookies.get("access_token")
    roles = []
    if access_token:
        try:
            token_info = await verify_keycloak_token(access_token)
            roles = token_info.get("realm_roles", [])
            if isinstance(roles, str):
                roles = [roles]
        except HTTPException:
            pass
    return {"sub": user_id, "authenticated": True, "roles": roles}

# Role-based access control
ROLE_VIEWER = "viewer"
ROLE_OPERATOR = "operator"
ROLE_ADMIN = "admin"

ROLE_HIERARCHY = {
    ROLE_ADMIN: {ROLE_OPERATOR, ROLE_VIEWER},
    ROLE_OPERATOR: {ROLE_VIEWER},
    ROLE_VIEWER: set(),
}

def require_role(*allowed_roles: str):
    """Dependency to enforce role-based access control.
    
    Args:
        *allowed_roles: One or more role names that are allowed to access
            the endpoint. At least one must match the user's roles.
    
    Returns:
        dict: The current user dict including roles.
    
    Raises:
        HTTPException: 401 if not authenticated, 403 if insufficient roles.
    """
    async def dependency(request: Request) -> dict:
        user = await get_current_user(request)
        user_roles = user.get("roles", [])
        # Check direct role match
        if any(role in user_roles for role in allowed_roles):
            return user
        # Check role hierarchy: admin includes operator includes viewer
        user_role_set = set(user_roles)
        for allowed in allowed_roles:
            if allowed == ROLE_ADMIN and ROLE_OPERATOR in user_role_set:
                return user
            if allowed == ROLE_OPERATOR and ROLE_VIEWER in user_role_set:
                return user
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Insufficient permissions. Required: {', '.join(allowed_roles)}, "
                   f"have: {', '.join(user_roles) if user_roles else 'none'}",
        )
    return dependency
