import unittest
from urllib.parse import parse_qs, urlsplit

from app import app


class LoginRedirectTests(unittest.TestCase):
    def setUp(self):
        self.previous_testing = app.config.get("TESTING", False)
        app.config["TESTING"] = True
        self.client = app.test_client()

    def tearDown(self):
        app.config["TESTING"] = self.previous_testing

    def test_login_returns_to_the_requested_protected_page_and_query(self):
        requested_url = "/course?section=grammar"
        response = self.client.get(requested_url)

        self.assertEqual(response.status_code, 302)
        login_location = urlsplit(response.headers["Location"])
        self.assertEqual(login_location.path, "/login")
        next_url = parse_qs(login_location.query)["next"][0]

        login_response = self.client.post("/login", data={
            "username": "felipe",
            "password": "felipe",
            "next": next_url,
        })

        self.assertEqual(login_response.status_code, 302)
        self.assertEqual(login_response.headers["Location"], requested_url)

    def test_login_returns_to_the_feliponetica_page(self):
        requested_url = "/feliponetica-ingles?mode=gallo"
        response = self.client.get(requested_url)

        self.assertEqual(response.status_code, 302)
        login_location = urlsplit(response.headers["Location"])
        self.assertEqual(login_location.path, "/login")
        next_url = parse_qs(login_location.query)["next"][0]

        login_response = self.client.post("/login", data={
            "username": "felipe",
            "password": "felipe",
            "next": next_url,
        })

        self.assertEqual(login_response.status_code, 302)
        self.assertEqual(login_response.headers["Location"], requested_url)
