from django.test import TestCase
from django.urls import reverse


class PublicLandingTests(TestCase):
    def test_home_renders_the_landing_page(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Practice interviews that know")
        self.assertContains(response, "marketing.css")
        self.assertContains(response, "Curriculum-grounded practice")

    def test_home_links_anonymous_visitors_to_login(self):
        response = self.client.get(reverse("home"))

        self.assertContains(response, reverse("login_view"))

    def test_login_page_renders_the_auth_shell(self):
        response = self.client.get(reverse("login_view"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Employee ID")
        self.assertContains(response, "marketing.css")

    def test_login_rejects_bad_credentials_with_a_friendly_message(self):
        response = self.client.post(
            reverse("login_view"),
            {"username": "nobody", "password": "wrong", "next": ""},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Invalid Employee ID or password.")
