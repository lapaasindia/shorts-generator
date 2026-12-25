"""Who may create an account. Run: python -m unittest tests.test_sign_up"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

DATA = tempfile.TemporaryDirectory()
os.environ["DATA_DIR"] = DATA.name
os.environ["WEB_AUTH_USERNAME"] = os.environ["WEB_AUTH_PASSWORD"] = ""
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import web_app  # noqa: E402


def form(email, **extra):
    return {"email": email, "display": "A Person", "password": "secret-1", "confirm": "secret-1", **extra}


class SignUp(unittest.TestCase):
    def setUp(self):
        self.assertEqual(web_app.USERS_FILE.parent.resolve(), Path(DATA.name).resolve())
        web_app.USERS_FILE.unlink(missing_ok=True)
        self.admin = web_app.app.test_client()

    def users(self):
        return json.loads(web_app.USERS_FILE.read_text())

    def create_admin(self):
        self.assertEqual(self.admin.get("/register").status_code, 200)
        self.assertEqual(self.admin.post("/register", data=form("admin@example.test")).status_code, 302)
        self.assertEqual(self.users()["admin"]["role"], "admin")

    def login(self, email):
        client = web_app.app.test_client()
        response = client.post("/login", data={"username": email, "password": "secret-1"})
        self.assertEqual(response.status_code, 302)
        return client

    def test_a_visitor_cannot_sign_up_once_there_is_an_admin(self):
        self.create_admin()
        visitor = web_app.app.test_client()
        self.assertEqual(visitor.get("/register").status_code, 403)
        self.assertEqual(visitor.post("/register", data=form("x@example.test")).status_code, 403)
        self.assertEqual(list(self.users()), ["admin"])
        self.assertEqual(visitor.get("/api/me").status_code, 302)
        self.assertNotIn(b"/register", visitor.get("/login").data)

    def test_the_admin_adds_a_person_and_stays_signed_in(self):
        self.create_admin()
        self.assertIn(b'href="/register"', self.admin.get("/status").data)
        added = self.admin.post("/register", data=form("member@example.test"))
        self.assertEqual(added.status_code, 200)
        self.assertIn(b"Account created for member@example.test", added.data)
        self.assertEqual(self.users()["member"]["role"], "member")
        self.assertEqual(self.admin.get("/api/me").json["username"], "admin")
        self.assertEqual(self.login("member@example.test").get("/api/me").json["role"], "member")
        self.assertEqual(self.login("admin@example.test").get("/").status_code, 200)

    def test_a_member_cannot_add_people(self):
        self.create_admin()
        self.admin.post("/register", data=form("member@example.test"))
        member = self.login("member@example.test")
        self.assertEqual(member.post("/register", data=form("x@example.test")).status_code, 403)
        self.assertNotIn(b'href="/register"', member.get("/status").data)
        self.assertEqual(len(self.users()), 2)

    def test_a_damaged_user_list_does_not_reopen_first_time_setup(self):
        for damaged in ("", '{"admin": {"pass'):
            web_app.USERS_FILE.write_text(damaged)
            visitor = web_app.app.test_client()
            self.assertEqual(visitor.post("/register", data=form("x@example.test")).status_code, 403)
            self.assertEqual(web_app.USERS_FILE.read_text(), damaged)

    def test_saving_leaves_no_draft_behind(self):
        self.create_admin()
        self.assertEqual([p.name for p in Path(DATA.name).glob("users.json*")], ["users.json"])


if __name__ == "__main__":
    unittest.main()
