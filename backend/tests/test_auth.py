"""Tests for OIDC authentication with Keycloak role-based access control."""
import pytest
from httpx import AsyncClient, ASGITransport
from app.main import create_app


@pytest.fixture
async def client():
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_me_endpoint_anonymous(client: AsyncClient):
    """Test that /me returns anonymous when not authenticated."""
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 200
    data = response.json()
    assert data["authenticated"] is False
    assert data["sub"] == "anonymous"


@pytest.mark.asyncio
async def test_me_endpoint_with_user_id_no_token(client: AsyncClient):
    """Test that /me returns authenticated=True but roles=[] when user_id cookie set but no access_token."""
    response = await client.get("/api/v1/auth/me", cookies={"user_id": "test-user"})
    assert response.status_code == 200
    data = response.json()
    assert data["authenticated"] is True
    assert data["sub"] == "test-user"
    assert data["roles"] == []


@pytest.mark.asyncio
async def test_role_constants():
    """Test the role constants are defined correctly."""
    from app.api.v1.auth import ROLE_VIEWER, ROLE_OPERATOR, ROLE_ADMIN, ROLE_HIERARCHY
    
    # Admin should include Operator and Viewer
    assert ROLE_OPERATOR in ROLE_HIERARCHY[ROLE_ADMIN]
    assert ROLE_VIEWER in ROLE_HIERARCHY[ROLE_ADMIN]
    
    # Operator should include Viewer
    assert ROLE_VIEWER in ROLE_HIERARCHY[ROLE_OPERATOR]
    
    # Viewer has no descendants
    assert ROLE_HIERARCHY[ROLE_VIEWER] == set()


@pytest.mark.asyncio
async def test_require_role_dependency_creation():
    """Test that require_role creates a valid dependency function."""
    from app.api.v1.auth import require_role
    
    # Test that require_role creates a valid dependency
    dep = require_role("viewer")
    assert dep is not None
    assert callable(dep)
