from httpx import AsyncClient


async def test_register_login_and_me_flow(client: AsyncClient) -> None:
    reg_res = await client.post(
        "/api/auth/register",
        json={
            "email": "Student@KIET.edu",
            "full_name": "Test Student",
            "password": "StrongPassword123",
            "role": "student",
        },
    )
    assert reg_res.status_code == 201
    reg_body = reg_res.json()
    assert reg_body["user"]["email"] == "student@kiet.edu"
    assert reg_body["user"]["role"] == "student"
    assert "password_hash" not in reg_body["user"]
    assert reg_body["access_token"]

    # Duplicate email fails with 409
    dup_res = await client.post(
        "/api/auth/register",
        json={
            "email": "student@kiet.edu",
            "full_name": "Duplicate",
            "password": "StrongPassword123",
            "role": "student",
        },
    )
    assert dup_res.status_code == 409
    assert dup_res.json()["error"]["code"] == "EMAIL_ALREADY_EXISTS"

    # Login works and /me returns user
    login_res = await client.post(
        "/api/auth/login",
        json={"email": "student@kiet.edu", "password": "StrongPassword123"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]

    me_res = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "student@kiet.edu"


async def test_auth_error_cases(client: AsyncClient) -> None:
    short_pw = await client.post(
        "/api/auth/register",
        json={
            "email": "short@kiet.edu",
            "full_name": "Short PW",
            "password": "123",
            "role": "student",
        },
    )
    assert short_pw.status_code == 422

    unauth_me = await client.get("/api/auth/me")
    assert unauth_me.status_code == 401
    assert unauth_me.json()["error"]["code"] == "UNAUTHORIZED"

    bad_login = await client.post(
        "/api/auth/login",
        json={"email": "missing@kiet.edu", "password": "StrongPassword123"},
    )
    assert bad_login.status_code == 401
