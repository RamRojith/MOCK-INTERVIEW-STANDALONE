from django.test import TestCase
from django.urls import reverse

from user_accounts.models import USER


class LoginPageTests(TestCase):
    """The sign-in page keeps the Django auth contract while looking intentional."""

    def setUp(self):
        self.url = reverse("login_view")

    def test_page_renders_an_accessible_sign_in_form(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="id_username"')
        self.assertContains(response, 'name="password"')
        self.assertContains(response, 'autocomplete="username"')
        self.assertContains(response, 'autocomplete="current-password"')
        self.assertContains(response, 'aria-labelledby="auth-title"')
        self.assertNotContains(response, 'role="alert"')

    def test_empty_submit_asks_for_both_fields(self):
        response = self.client.post(self.url, {"username": "", "password": ""})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Enter your Employee ID and password.")
        self.assertContains(response, 'aria-invalid="true"')

    def test_wrong_password_keeps_the_typed_id(self):
        USER.objects.create_user("1001", "demo@1234", is_student=True)
        response = self.client.post(
            self.url, {"username": "1001", "password": "nope"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Invalid Employee ID or password.")
        self.assertContains(response, 'value="1001"')
        self.assertContains(response, 'role="alert"')

    def test_next_is_preserved_for_the_post_login_redirect(self):
        response = self.client.get(self.url, {"next": "/mock-interview/"})
        self.assertContains(response, 'name="next" value="/mock-interview/"')
