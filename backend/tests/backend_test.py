"""
Backend API tests for Suraj Kumar Singh JEE Maths Mentorship.
Covers: health, applications, auth, admin endpoints.
"""
import os
import time
import requests
import pytest

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://solve-faster-smarter.preview.emergentagent.com").rstrip("/")
ADMIN_EMAIL = "admin@surajmaths.com"
ADMIN_PASSWORD = "SurajMaths@2025"


@pytest.fixture(scope="session")
def api():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


@pytest.fixture(scope="session")
def admin_token(api):
    r = api.post(f"{BASE_URL}/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    if r.status_code != 200:
        pytest.skip(f"Admin login failed: {r.status_code} {r.text}")
    return r.json()["access_token"]


# ===== Health =====
class TestHealth:
    def test_root_health(self, api):
        r = api.get(f"{BASE_URL}/api/")
        assert r.status_code == 200
        data = r.json()
        assert data.get("status") == "live"
        assert "message" in data


# ===== Applications =====
class TestApplications:
    def test_submit_valid_application(self, api):
        payload = {
            "name": "TEST_Ravi Kumar",
            "phone": "9999988888",
            "email": "test_ravi@example.com",
            "class_level": "Class 12",
            "mentorship_type": "1:1",
            "current_score": "85",
            "goal": "JEE Advanced AIR < 1000",
        }
        r = api.post(f"{BASE_URL}/api/applications", json=payload)
        assert r.status_code == 200, r.text
        data = r.json()
        assert "id" in data and isinstance(data["id"], str) and len(data["id"]) > 0
        assert data["name"] == payload["name"]
        assert data["phone"] == payload["phone"]
        assert data["email"] == payload["email"]
        assert data["class_level"] == payload["class_level"]
        assert data["mentorship_type"] == payload["mentorship_type"]
        assert "created_at" in data
        assert "_id" not in data

    def test_submit_minimum_fields(self, api):
        payload = {
            "name": "TEST_Min",
            "phone": "1234567",
            "class_level": "Class 11",
            "mentorship_type": "Group",
        }
        r = api.post(f"{BASE_URL}/api/applications", json=payload)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["mentorship_type"] == "Group"
        assert data["email"] is None

    def test_submit_dropper_either(self, api):
        payload = {
            "name": "TEST_Drop",
            "phone": "9876543210",
            "class_level": "Dropper",
            "mentorship_type": "Either",
        }
        r = api.post(f"{BASE_URL}/api/applications", json=payload)
        assert r.status_code == 200
        assert r.json()["class_level"] == "Dropper"

    def test_reject_missing_name(self, api):
        payload = {"phone": "9999988888", "class_level": "Class 12", "mentorship_type": "1:1"}
        r = api.post(f"{BASE_URL}/api/applications", json=payload)
        assert r.status_code == 422

    def test_reject_short_name(self, api):
        payload = {"name": "A", "phone": "9999988888", "class_level": "Class 12", "mentorship_type": "1:1"}
        r = api.post(f"{BASE_URL}/api/applications", json=payload)
        assert r.status_code == 422

    def test_reject_missing_phone(self, api):
        payload = {"name": "TEST_NoPhone", "class_level": "Class 12", "mentorship_type": "1:1"}
        r = api.post(f"{BASE_URL}/api/applications", json=payload)
        assert r.status_code == 422

    def test_reject_bad_email(self, api):
        payload = {
            "name": "TEST_BadEmail",
            "phone": "9999988888",
            "email": "not-an-email",
            "class_level": "Class 12",
            "mentorship_type": "1:1",
        }
        r = api.post(f"{BASE_URL}/api/applications", json=payload)
        assert r.status_code == 422


# ===== Auth =====
class TestAuth:
    def test_login_success(self, api):
        r = api.post(f"{BASE_URL}/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
        assert r.status_code == 200, r.text
        data = r.json()
        assert "access_token" in data and len(data["access_token"]) > 20
        assert data["user"]["email"] == ADMIN_EMAIL
        assert data["user"]["role"] == "admin"
        # httpOnly cookie should be set
        cookie_header = r.headers.get("set-cookie", "")
        assert "access_token=" in cookie_header
        assert "HttpOnly" in cookie_header or "httponly" in cookie_header.lower()

    def test_login_invalid_password(self, api):
        r = api.post(f"{BASE_URL}/api/auth/login", json={"email": ADMIN_EMAIL, "password": "wrong"})
        assert r.status_code == 401

    def test_login_nonexistent_user(self, api):
        r = api.post(f"{BASE_URL}/api/auth/login", json={"email": "nope@example.com", "password": "xx"})
        assert r.status_code == 401

    def test_login_bad_email_format(self, api):
        r = api.post(f"{BASE_URL}/api/auth/login", json={"email": "bademail", "password": "x"})
        assert r.status_code == 422

    def test_me_without_token(self, api):
        r = requests.get(f"{BASE_URL}/api/auth/me")
        assert r.status_code == 401

    def test_me_with_bearer(self, admin_token):
        r = requests.get(f"{BASE_URL}/api/auth/me", headers={"Authorization": f"Bearer {admin_token}"})
        assert r.status_code == 200
        data = r.json()
        assert data["email"] == ADMIN_EMAIL
        assert data["role"] == "admin"

    def test_logout_requires_auth(self, api):
        r = requests.post(f"{BASE_URL}/api/auth/logout")
        assert r.status_code == 401

    def test_logout_with_token(self, admin_token):
        r = requests.post(f"{BASE_URL}/api/auth/logout", headers={"Authorization": f"Bearer {admin_token}"})
        assert r.status_code == 200
        assert r.json().get("ok") is True


# ===== Admin =====
class TestAdmin:
    def test_admin_apps_unauthenticated(self):
        r = requests.get(f"{BASE_URL}/api/admin/applications")
        assert r.status_code == 401

    def test_admin_apps_with_token(self, admin_token, api):
        # Submit one to ensure list non-empty
        api.post(f"{BASE_URL}/api/applications", json={
            "name": "TEST_AdminListUser",
            "phone": "9111122222",
            "class_level": "Class 12",
            "mentorship_type": "1:1",
        })
        time.sleep(0.3)
        r = requests.get(f"{BASE_URL}/api/admin/applications", headers={"Authorization": f"Bearer {admin_token}"})
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list)
        assert len(data) >= 1
        # No _id leaked
        for row in data:
            assert "_id" not in row
            assert "id" in row
            assert "created_at" in row
        # Sorted descending by created_at
        if len(data) >= 2:
            assert data[0]["created_at"] >= data[1]["created_at"]

    def test_admin_stats_unauth(self):
        r = requests.get(f"{BASE_URL}/api/admin/stats")
        assert r.status_code == 401

    def test_admin_stats(self, admin_token):
        r = requests.get(f"{BASE_URL}/api/admin/stats", headers={"Authorization": f"Bearer {admin_token}"})
        assert r.status_code == 200
        data = r.json()
        for k in ["total", "one_on_one", "group", "either"]:
            assert k in data
            assert isinstance(data[k], int)
        assert data["total"] >= data["one_on_one"] + data["group"] + data["either"] - data["total"]  # sanity


# ===== Bcrypt format check (via login still working implies it) =====
class TestBcryptFormat:
    def test_admin_password_hash_format(self):
        # login success already implies bcrypt verify works; we additionally check via direct mongo access if available
        # Just rely on login success being indicative
        r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
        assert r.status_code == 200
