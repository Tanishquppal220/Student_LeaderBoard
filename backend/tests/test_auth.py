import uuid

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_student_registration_and_login_flow(client: AsyncClient):
    """Test full student onboarding flow: register -> login -> inspect /me."""
    unique_suffix = uuid.uuid4().hex[:6]
    email = f"student.{unique_suffix}@univ.edu"
    password = "StrongPassword123!"
    roll_number = f"ROLL-{unique_suffix}"

    reg_payload = {
        "email": email,
        "password": password,
        "name": "Priya Sharma",
        "roll_number": roll_number,
        "branch": "Information Technology",
        "year": 3,
        "cgpa": 8.85,
        "github_username": "priya-dev",
    }

    # 1. Register student
    reg_res = await client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_res.status_code == 201
    user_data = reg_res.json()
    assert user_data["email"] == email
    assert user_data["role"] == "student"
    assert user_data["is_active"] is True
    assert user_data["student_profile"]["name"] == "Priya Sharma"
    assert user_data["student_profile"]["roll_number"] == roll_number
    assert user_data["student_profile"]["is_verified"] is False  # Verification policy
    assert user_data["student_profile"]["composite_score"] == 0.0

    # 2. Login with correct credentials
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login_res.status_code == 200
    token_data = login_res.json()
    assert "access_token" in token_data
    assert "refresh_token" in token_data
    assert token_data["token_type"] == "bearer"

    access_token = token_data["access_token"]
    refresh_token = token_data["refresh_token"]

    # 3. Access /api/v1/auth/me using Bearer access_token
    me_res = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["email"] == email
    assert me_res.json()["student_profile"]["roll_number"] == roll_number

    # 4. Refresh token to get fresh access token
    refresh_res = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert refresh_res.status_code == 200
    new_tokens = refresh_res.json()
    assert "access_token" in new_tokens
    assert new_tokens["access_token"] != access_token


@pytest.mark.asyncio
async def test_registration_conflict_on_duplicate_email_and_roll(client: AsyncClient):
    """Ensure duplicate emails and roll numbers are rejected with 409 Conflict."""
    suffix = uuid.uuid4().hex[:6]
    base_payload = {
        "email": f"dup.{suffix}@univ.edu",
        "password": "Password123!",
        "name": "Anil Verma",
        "roll_number": f"DUP-{suffix}",
        "branch": "CSE",
        "year": 2,
    }

    # Initial register
    res1 = await client.post("/api/v1/auth/register", json=base_payload)
    assert res1.status_code == 201

    # Attempt duplicate email (different roll)
    dup_email_payload = dict(base_payload)
    dup_email_payload["roll_number"] = f"OTHER-{suffix}"
    res2 = await client.post("/api/v1/auth/register", json=dup_email_payload)
    assert res2.status_code == 409
    assert "email" in res2.json()["detail"].lower()

    # Attempt duplicate roll (different email)
    dup_roll_payload = dict(base_payload)
    dup_roll_payload["email"] = f"other.{suffix}@univ.edu"
    res3 = await client.post("/api/v1/auth/register", json=dup_roll_payload)
    assert res3.status_code == 409
    assert "roll number" in res3.json()["detail"].lower()


@pytest.mark.asyncio
async def test_login_failure_with_wrong_password(client: AsyncClient):
    """Verify login failure with incorrect password returns 401."""
    suffix = uuid.uuid4().hex[:6]
    email = f"user.{suffix}@univ.edu"

    await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "CorrectPassword1!",
            "name": "Test User",
            "roll_number": f"ROLL-{suffix}",
            "branch": "ECE",
            "year": 1,
        },
    )

    # Wrong password
    bad_login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "WrongPassword999"},
    )
    assert bad_login.status_code == 401
    assert "invalid email or password" in bad_login.json()["detail"].lower()
