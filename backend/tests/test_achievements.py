import uuid

import pytest
from httpx import AsyncClient


async def _register_and_get_auth(client: AsyncClient, prefix: str = "achieve"):
    """Helper to register a student and return their auth headers."""
    suffix = uuid.uuid4().hex[:6]
    email = f"{prefix}.{suffix}@univ.edu"
    password = "Password123!"

    await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "name": f"Student {prefix}",
            "registration_number": f"2026{int(uuid.uuid4().int % 1000000):06d}",
            "program": "BTech",
            "branch": "CSE",
            "batch": 2026,
        },
    )
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    token = login_res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_add_and_retrieve_all_8_achievements(client: AsyncClient):
    """Test creating one of each achievement type and inspecting them on GET /students/me."""
    headers = await _register_and_get_auth(client, "student_all")

    # 1. Add Certification
    cert_res = await client.post(
        "/api/v1/students/me/certifications",
        headers=headers,
        json={
            "title": "AWS Solutions Architect",
            "issuer": "Amazon",
            "score": 880.0,
        },
    )
    assert cert_res.status_code == 201
    cert_id = cert_res.json()["id"]

    # 2. Add MOOC Course
    mooc_res = await client.post(
        "/api/v1/students/me/moocs",
        headers=headers,
        json={
            "platform": "Coursera",
            "course_name": "Machine Learning",
            "duration_hours": 64,
        },
    )
    assert mooc_res.status_code == 201

    # 3. Add Hackathon
    hack_res = await client.post(
        "/api/v1/students/me/hackathons",
        headers=headers,
        json={
            "name": "HackMIT",
            "organizer": "MIT",
            "year": 2026,
            "position": "1st",
            "prize_amount": 10000.0,
        },
    )
    assert hack_res.status_code == 201

    # 4. Add Project
    proj_res = await client.post(
        "/api/v1/students/me/projects",
        headers=headers,
        json={
            "title": "AI Image Generator",
            "description": "Diffusion model web app",
            "tech_stack": ["PyTorch", "FastAPI", "React"],
            "github_url": "https://github.com/student/diffusion-app",
        },
    )
    assert proj_res.status_code == 201

    # 5. Add Publication
    pub_res = await client.post(
        "/api/v1/students/me/publications",
        headers=headers,
        json={
            "title": "Optimizing Attention in LLMs",
            "journal_or_conference": "ICML",
            "year": 2026,
            "impact_factor": 4.5,
        },
    )
    assert pub_res.status_code == 201

    # 6. Add Internship
    intern_res = await client.post(
        "/api/v1/students/me/internships",
        headers=headers,
        json={
            "company": "Microsoft",
            "role": "Software Engineer Intern",
            "duration_months": 3,
            "stipend_monthly": 125000.0,
        },
    )
    assert intern_res.status_code == 201

    # 7. Add Workshop
    wk_res = await client.post(
        "/api/v1/students/me/workshops",
        headers=headers,
        json={
            "name": "Cloud Native Kubernetes Bootcamp",
            "role": "speaker",
        },
    )
    assert wk_res.status_code == 201

    # 8. Add Leadership Role
    ldr_res = await client.post(
        "/api/v1/students/me/leadership",
        headers=headers,
        json={
            "club_or_org": "Developer Student Club",
            "role": "Lead",
            "description": "Organized tech workshops",
        },
    )
    assert ldr_res.status_code == 201

    # Inspect GET /api/v1/students/me
    full_profile_res = await client.get("/api/v1/students/me", headers=headers)
    assert full_profile_res.status_code == 200
    profile_data = full_profile_res.json()

    assert len(profile_data["certifications"]) == 1
    assert profile_data["certifications"][0]["title"] == "AWS Solutions Architect"

    assert len(profile_data["mooc_courses"]) == 1
    assert profile_data["mooc_courses"][0]["course_name"] == "Machine Learning"

    assert len(profile_data["hackathons"]) == 1
    assert profile_data["hackathons"][0]["position"] == "1st"

    assert len(profile_data["projects"]) == 1
    assert "PyTorch" in profile_data["projects"][0]["tech_stack"]

    assert len(profile_data["publications"]) == 1
    assert profile_data["publications"][0]["journal_or_conference"] == "ICML"

    assert len(profile_data["internships"]) == 1
    assert profile_data["internships"][0]["company"] == "Microsoft"

    assert len(profile_data["workshops"]) == 1
    assert profile_data["workshops"][0]["role"] == "speaker"

    assert len(profile_data["leadership_roles"]) == 1
    assert profile_data["leadership_roles"][0]["role"] == "Lead"

    # Delete certification and confirm removal
    del_res = await client.delete(
        f"/api/v1/students/me/certifications/{cert_id}",
        headers=headers,
    )
    assert del_res.status_code == 204

    after_del_res = await client.get("/api/v1/students/me", headers=headers)
    assert len(after_del_res.json()["certifications"]) == 0


@pytest.mark.asyncio
async def test_tenant_isolation_on_achievement_deletion(client: AsyncClient):
    """Assert that Student A cannot delete Student B's achievement records."""
    headers_a = await _register_and_get_auth(client, "student_a")
    headers_b = await _register_and_get_auth(client, "student_b")

    # Student A adds a certification
    cert_res = await client.post(
        "/api/v1/students/me/certifications",
        headers=headers_a,
        json={"title": "Google Cloud Associate", "issuer": "Google"},
    )
    cert_id = cert_res.json()["id"]

    # Student B attempts to delete Student A's certification
    malicious_del = await client.delete(
        f"/api/v1/students/me/certifications/{cert_id}",
        headers=headers_b,
    )
    assert malicious_del.status_code == 404
    assert "not found or access denied" in malicious_del.json()["detail"].lower()

    # Verify Student A's certification is still intact
    check_a = await client.get("/api/v1/students/me", headers=headers_a)
    assert len(check_a.json()["certifications"]) == 1


@pytest.mark.asyncio
async def test_duplicate_github_project_rejected_with_409(client: AsyncClient):
    """Ensure the same student cannot submit duplicate entries for the same GitHub repo."""
    headers = await _register_and_get_auth(client, "dup_proj_student")

    first = await client.post(
        "/api/v1/students/me/projects",
        headers=headers,
        json={
            "title": "Campus Portal",
            "github_url": "https://github.com/tanishq/Campus-Portal",
        },
    )
    assert first.status_code == 201

    # Try adding canonical variant with .git suffix, trailing slash, and different case
    duplicate = await client.post(
        "/api/v1/students/me/projects",
        headers=headers,
        json={
            "title": "Campus Portal Copy",
            "github_url": "https://github.com/Tanishq/campus-portal.git/",
        },
    )
    assert duplicate.status_code == 409
    assert "already been added" in duplicate.json()["detail"].lower()
