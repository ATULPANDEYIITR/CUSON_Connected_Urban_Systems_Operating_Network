"""Integration tests for PostgreSQL-backed CUSON authentication and cases.

The test runner must provide CUSON_DATABASE_URL and CUSON_JWT_SECRET.
GitHub Actions runs this suite against a disposable PostgreSQL service.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import delete, select

os.environ.setdefault(
    "CUSON_DATABASE_URL",
    "postgresql+psycopg://cuson:cuson@localhost:5432/cuson_test",
)
os.environ.setdefault("CUSON_JWT_SECRET", "cuson-api-integration-test-secret-32-characters")
os.environ["CUSON_LOGIN_MAX_ATTEMPTS"] = "3"
os.environ["CUSON_LOGIN_WINDOW_SECONDS"] = "60"

from cuson.api.db import SessionLocal, engine
from cuson.api.main import app
from cuson.api.models import (
    AuditEvent,
    CaseAnalysis,
    CaseNote,
    InvestigationCase,
    LoginThrottle,
    User,
)
from cuson.api.security import hash_password


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCENARIO = json.loads(
    (ROOT / "scenarios" / "default.json").read_text(encoding="utf-8")
)
GRID_SCENARIO = json.loads(
    (ROOT / "scenarios" / "grid-disruption.json").read_text(encoding="utf-8")
)

ADMIN_PASSWORD = "Integration-Admin-Pass-2026!"
INVESTIGATOR_PASSWORD = "Integration-Investigator-2026!"
ANALYST_PASSWORD = "Integration-Analyst-2026!"
VIEWER_PASSWORD = "Integration-Viewer-2026!"


class CUSONAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.encoded_passwords = {
            "admin": hash_password(ADMIN_PASSWORD),
            "investigator": hash_password(INVESTIGATOR_PASSWORD),
            "investigator2": hash_password(INVESTIGATOR_PASSWORD),
            "analyst": hash_password(ANALYST_PASSWORD),
            "viewer": hash_password(VIEWER_PASSWORD),
        }

    @classmethod
    def tearDownClass(cls):
        cls.client.close()
        engine.dispose()

    def setUp(self):
        with SessionLocal() as session:
            session.execute(delete(AuditEvent))
            session.execute(delete(CaseAnalysis))
            session.execute(delete(CaseNote))
            session.execute(delete(InvestigationCase))
            session.execute(delete(LoginThrottle))
            session.execute(delete(User))
            session.commit()
            session.add_all([
                User(
                    id="00000000-0000-4000-8000-000000000001",
                    username="admin",
                    display_name="Test Administrator",
                    password_hash=self.encoded_passwords["admin"],
                    role="admin",
                    is_active=True,
                ),
                User(
                    id="00000000-0000-4000-8000-000000000002",
                    username="investigator",
                    display_name="Test Investigator",
                    password_hash=self.encoded_passwords["investigator"],
                    role="investigator",
                    is_active=True,
                ),
                User(
                    id="00000000-0000-4000-8000-000000000003",
                    username="investigator2",
                    display_name="Second Investigator",
                    password_hash=self.encoded_passwords["investigator2"],
                    role="investigator",
                    is_active=True,
                ),
                User(
                    id="00000000-0000-4000-8000-000000000004",
                    username="analyst",
                    display_name="Test Analyst",
                    password_hash=self.encoded_passwords["analyst"],
                    role="analyst",
                    is_active=True,
                ),
                User(
                    id="00000000-0000-4000-8000-000000000005",
                    username="viewer",
                    display_name="Test Viewer",
                    password_hash=self.encoded_passwords["viewer"],
                    role="viewer",
                    is_active=True,
                ),
            ])
            session.commit()
        self.admin = self.login("admin", ADMIN_PASSWORD)
        self.investigator = self.login("investigator", INVESTIGATOR_PASSWORD)
        self.investigator2 = self.login("investigator2", INVESTIGATOR_PASSWORD)
        self.analyst = self.login("analyst", ANALYST_PASSWORD)
        self.viewer = self.login("viewer", VIEWER_PASSWORD)

    def login(self, username: str, password: str) -> dict[str, str]:
        response = self.client.post(
            "/api/v1/auth/token",
            data={"username": username, "password": password},
        )
        self.assertEqual(response.status_code, 200, response.text)
        token = response.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    def create_case(self, headers: dict[str, str] | None = None) -> dict:
        response = self.client.post(
            "/api/v1/cases",
            headers=headers or self.admin,
            json={
                "title": "Regional power resilience review",
                "description": "Investigate downstream effects from a simulated grid event.",
                "category": "service_disruption",
                "priority": "high",
            },
        )
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def test_liveness_and_readiness(self):
        self.assertEqual(self.client.get("/health/live").status_code, 200)
        ready = self.client.get("/health/ready")
        self.assertEqual(ready.status_code, 200, ready.text)
        self.assertEqual(ready.json()["database"], "available")

    def test_named_user_login_and_identity(self):
        response = self.client.get("/api/v1/auth/me", headers=self.investigator)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["username"], "investigator")
        self.assertEqual(response.json()["role"], "investigator")


    def test_login_rejects_oversized_credentials_before_password_verification(self):
        too_long_username = self.client.post(
            "/api/v1/auth/token",
            data={"username": "x" * 65, "password": "unused-password"},
        )
        too_long_password = self.client.post(
            "/api/v1/auth/token",
            data={"username": "admin", "password": "x" * 129},
        )
        self.assertEqual(too_long_username.status_code, 401)
        self.assertEqual(too_long_password.status_code, 401)
        self.assertEqual(too_long_username.json()["detail"], "Incorrect username or password")
        self.assertEqual(too_long_password.json()["detail"], "Incorrect username or password")

    def test_invalid_login_and_persistent_throttle(self):
        for _ in range(3):
            response = self.client.post(
                "/api/v1/auth/token",
                data={"username": "admin", "password": "incorrect-password"},
            )
            self.assertEqual(response.status_code, 401)
        blocked = self.client.post(
            "/api/v1/auth/token",
            data={"username": "admin", "password": ADMIN_PASSWORD},
        )
        self.assertEqual(blocked.status_code, 429)
        self.assertIn("Retry-After", blocked.headers)

    def test_disabled_user_cannot_sign_in_or_reuse_token(self):
        with SessionLocal() as session:
            user = session.query(User).filter_by(username="viewer").one()
            user.is_active = False
            user.token_version += 1
            session.commit()
        response = self.client.get("/api/v1/auth/me", headers=self.viewer)
        self.assertEqual(response.status_code, 401)
        login = self.client.post(
            "/api/v1/auth/token",
            data={"username": "viewer", "password": VIEWER_PASSWORD},
        )
        self.assertEqual(login.status_code, 401)

    def test_admin_can_provision_named_user_and_duplicate_is_rejected(self):
        body = {
            "username": "field.operator",
            "display_name": "Field Operator",
            "password": "Field-Operator-Password-2026!",
            "role": "investigator",
        }
        created = self.client.post("/api/v1/users", headers=self.admin, json=body)
        self.assertEqual(created.status_code, 201, created.text)
        self.assertEqual(created.json()["username"], "field.operator")
        self.assertNotIn("password_hash", created.json())
        duplicate = self.client.post("/api/v1/users", headers=self.admin, json=body)
        self.assertEqual(duplicate.status_code, 409)

    def test_viewer_cannot_provision_users_or_cases(self):
        user_result = self.client.post(
            "/api/v1/users",
            headers=self.viewer,
            json={
                "username": "unauthorized",
                "display_name": "Unauthorized User",
                "password": "Unauthorized-Password-2026!",
            },
        )
        self.assertEqual(user_result.status_code, 403)
        case_result = self.client.post(
            "/api/v1/cases",
            headers=self.viewer,
            json={"title": "Blocked case", "description": "Must not be created."},
        )
        self.assertEqual(case_result.status_code, 403)

    def test_last_active_admin_cannot_be_disabled_or_demoted(self):
        disabled = self.client.patch(
            "/api/v1/users/00000000-0000-4000-8000-000000000001",
            headers=self.admin,
            json={"is_active": False},
        )
        self.assertEqual(disabled.status_code, 409)
        demoted = self.client.patch(
            "/api/v1/users/00000000-0000-4000-8000-000000000001",
            headers=self.admin,
            json={"role": "viewer"},
        )
        self.assertEqual(demoted.status_code, 409)

    def test_role_change_invalidates_existing_access_token(self):
        updated = self.client.patch(
            "/api/v1/users/00000000-0000-4000-8000-000000000002",
            headers=self.admin,
            json={"role": "viewer"},
        )
        self.assertEqual(updated.status_code, 200, updated.text)
        stale = self.client.get("/api/v1/auth/me", headers=self.investigator)
        self.assertEqual(stale.status_code, 401)

    def test_logout_revokes_current_access_token(self):
        response = self.client.post("/api/v1/auth/logout", headers=self.viewer)
        self.assertEqual(response.status_code, 204)
        stale = self.client.get("/api/v1/auth/me", headers=self.viewer)
        self.assertEqual(stale.status_code, 401)

    def test_password_change_invalidates_old_access_token(self):
        changed = self.client.post(
            "/api/v1/auth/change-password",
            headers=self.investigator,
            json={
                "current_password": INVESTIGATOR_PASSWORD,
                "new_password": "New-Investigator-Password-2026!",
            },
        )
        self.assertEqual(changed.status_code, 204)
        stale = self.client.get("/api/v1/auth/me", headers=self.investigator)
        self.assertEqual(stale.status_code, 401)
        fresh = self.login("investigator", "New-Investigator-Password-2026!")
        self.assertEqual(self.client.get("/api/v1/auth/me", headers=fresh).status_code, 200)

    def test_investigator_creates_scoped_case_and_updates_with_version(self):
        case = self.create_case(self.investigator)
        self.assertEqual(case["created_by_id"], "00000000-0000-4000-8000-000000000002")
        self.assertEqual(case["assigned_to_id"], case["created_by_id"])
        self.assertTrue(case["case_number"].startswith("CUS-"))
        updated = self.client.patch(
            f"/api/v1/cases/{case['id']}",
            headers=self.investigator,
            json={"expected_version": 1, "status": "in_progress", "priority": "critical"},
        )
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["version"], 2)
        stale = self.client.patch(
            f"/api/v1/cases/{case['id']}",
            headers=self.investigator,
            json={"expected_version": 1, "priority": "low"},
        )
        self.assertEqual(stale.status_code, 409)

    def test_investigator_cannot_read_another_investigators_unassigned_case(self):
        case = self.create_case(self.investigator)
        self.assertEqual(
            self.client.get(f"/api/v1/cases/{case['id']}", headers=self.investigator2).status_code,
            404,
        )

    def test_admin_assigns_case_with_optimistic_version(self):
        case = self.create_case()
        assigned = self.client.patch(
            f"/api/v1/cases/{case['id']}/assignment",
            headers=self.admin,
            json={
                "expected_version": 1,
                "assigned_to_id": "00000000-0000-4000-8000-000000000003",
            },
        )
        self.assertEqual(assigned.status_code, 200, assigned.text)
        self.assertEqual(assigned.json()["version"], 2)
        visible = self.client.get(
            f"/api/v1/cases/{case['id']}",
            headers=self.investigator2,
        )
        self.assertEqual(visible.status_code, 200)

    def test_invalid_case_status_transition_is_rejected(self):
        case = self.create_case(self.investigator)
        response = self.client.patch(
            f"/api/v1/cases/{case['id']}",
            headers=self.investigator,
            json={"expected_version": 1, "status": "archived"},
        )
        self.assertEqual(response.status_code, 409)

    def test_notes_are_append_only_and_audited(self):
        case = self.create_case(self.investigator)
        created = self.client.post(
            f"/api/v1/cases/{case['id']}/notes",
            headers=self.investigator,
            json={"body": "Initial field observation recorded."},
        )
        self.assertEqual(created.status_code, 201, created.text)
        note = created.json()
        listed = self.client.get(
            f"/api/v1/cases/{case['id']}/notes",
            headers=self.viewer,
        )
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json()[0]["id"], note["id"])
        edit = self.client.put(
            f"/api/v1/cases/{case['id']}/notes/{note['id']}",
            headers=self.investigator,
            json={"body": "Rewritten note"},
        )
        self.assertEqual(edit.status_code, 404)
        audit = self.client.get(
            f"/api/v1/cases/{case['id']}/audit",
            headers=self.investigator,
        )
        self.assertEqual(audit.status_code, 200)
        actions = {item["action"] for item in audit.json()["items"]}
        self.assertIn("cases.created", actions)
        self.assertIn("cases.note_added", actions)

    def test_analyst_can_attach_analysis_but_cannot_edit_case(self):
        case = self.create_case()
        result = self.client.post(
            f"/api/v1/cases/{case['id']}/analyses",
            headers=self.analyst,
            json={
                "analysis_type": "simulation",
                "baseline_scenario": DEFAULT_SCENARIO,
            },
        )
        self.assertEqual(result.status_code, 201, result.text)
        self.assertEqual(result.json()["report"]["service_count"], 7)
        update_result = self.client.patch(
            f"/api/v1/cases/{case['id']}",
            headers=self.analyst,
            json={"expected_version": 1, "priority": "critical"},
        )
        self.assertEqual(update_result.status_code, 403)

    def test_all_analysis_modes_are_stored_with_input_snapshots(self):
        case = self.create_case()
        requests = [
            {"analysis_type": "simulation", "baseline_scenario": DEFAULT_SCENARIO},
            {"analysis_type": "outage", "baseline_scenario": DEFAULT_SCENARIO},
            {"analysis_type": "recovery", "baseline_scenario": GRID_SCENARIO, "crews": 2},
            {
                "analysis_type": "comparison",
                "baseline_scenario": DEFAULT_SCENARIO,
                "candidate_scenario": GRID_SCENARIO,
            },
        ]
        for body in requests:
            with self.subTest(analysis_type=body["analysis_type"]):
                response = self.client.post(
                    f"/api/v1/cases/{case['id']}/analyses",
                    headers=self.analyst,
                    json=body,
                )
                self.assertEqual(response.status_code, 201, response.text)
                self.assertEqual(response.json()["analysis_type"], body["analysis_type"])
                self.assertTrue(response.json()["report"])
                self.assertEqual(
                    response.json()["baseline_scenario"]["name"],
                    body["baseline_scenario"]["name"],
                )

    def test_invalid_scenario_and_incomplete_comparison_are_rejected(self):
        case = self.create_case()
        invalid = {
            "analysis_type": "simulation",
            "baseline_scenario": {"name": "bad", "services": []},
        }
        response = self.client.post(
            f"/api/v1/cases/{case['id']}/analyses",
            headers=self.analyst,
            json=invalid,
        )
        self.assertEqual(response.status_code, 422)
        comparison = self.client.post(
            f"/api/v1/cases/{case['id']}/analyses",
            headers=self.analyst,
            json={
                "analysis_type": "comparison",
                "baseline_scenario": DEFAULT_SCENARIO,
            },
        )
        self.assertEqual(comparison.status_code, 422)

    def test_viewer_cannot_add_notes_or_analyses(self):
        case = self.create_case()
        note = self.client.post(
            f"/api/v1/cases/{case['id']}/notes",
            headers=self.viewer,
            json={"body": "No access"},
        )
        self.assertEqual(note.status_code, 403)
        analysis = self.client.post(
            f"/api/v1/cases/{case['id']}/analyses",
            headers=self.viewer,
            json={
                "analysis_type": "simulation",
                "baseline_scenario": DEFAULT_SCENARIO,
            },
        )
        self.assertEqual(analysis.status_code, 403)


    def test_oversized_api_request_is_rejected_before_route_processing(self):
        response = self.client.post(
            "/api/v1/auth/token",
            content=b"x" * (3 * 1024 * 1024 + 1),
            headers={"Content-Type": "application/octet-stream"},
        )
        self.assertEqual(response.status_code, 413)

    def test_investigator_cannot_update_case_outside_ownership_scope(self):
        case = self.create_case(self.investigator)
        response = self.client.patch(
            f"/api/v1/cases/{case['id']}",
            headers=self.investigator2,
            json={"expected_version": 1, "priority": "critical"},
        )
        self.assertEqual(response.status_code, 404)

    def test_administrator_bootstrap_refuses_populated_database(self):
        import os
        from cuson.api.bootstrap_admin import main as bootstrap_admin

        previous = {
            name: os.environ.get(name)
            for name in (
                "CUSON_BOOTSTRAP_ADMIN_USERNAME",
                "CUSON_BOOTSTRAP_ADMIN_DISPLAY_NAME",
                "CUSON_BOOTSTRAP_ADMIN_PASSWORD",
            )
        }
        os.environ["CUSON_BOOTSTRAP_ADMIN_USERNAME"] = "second.admin"
        os.environ["CUSON_BOOTSTRAP_ADMIN_DISPLAY_NAME"] = "Second Administrator"
        os.environ["CUSON_BOOTSTRAP_ADMIN_PASSWORD"] = "Second-Administrator-2026!"
        try:
            self.assertEqual(bootstrap_admin(), 3)
        finally:
            for name, value in previous.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
        with SessionLocal() as session:
            self.assertIsNone(
                session.scalar(select(User).where(User.username == "second.admin"))
            )

    def test_admin_can_review_global_audit_events(self):
        case = self.create_case()
        response = self.client.get("/api/v1/audit", headers=self.admin)
        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(response.json()["total"], 1)
        forbidden = self.client.get("/api/v1/audit", headers=self.analyst)
        self.assertEqual(forbidden.status_code, 403)


if __name__ == "__main__":
    unittest.main()
