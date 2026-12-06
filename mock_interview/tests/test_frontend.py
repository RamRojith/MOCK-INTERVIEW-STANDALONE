from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse

from mock_interview.models import InterviewSession
from user_accounts.models import Role


User = get_user_model()


def make_user(employee_id, *, is_student=False, role=None):
    return User.objects.create_user(
        Employee_id=employee_id,
        password="test-pass-123",
        username="Test User",
        is_student=is_student,
        role=role,
    )


class PublicShellTests(TestCase):
    def test_landing_uses_the_public_shell(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "app-sidebar")
        self.assertContains(response, "main-header")

    def test_login_uses_the_public_shell(self):
        response = self.client.get(reverse("login_view"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "app-sidebar")
        self.assertContains(response, "main-header")


class AuthenticatedShellTests(TestCase):
    def test_student_dashboard_shows_practice_navigation(self):
        self.client.force_login(make_user("22CS001", is_student=True))

        response = self.client.get(reverse("mock_interview:dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "app-sidebar")
        self.assertContains(response, "Practice")
        self.assertContains(response, "Resume check")
        self.assertContains(response, "Mock Interview Dashboard")

    def test_faculty_workspace_shows_workspace_navigation(self):
        faculty_role = Role.objects.create(role="faculty")
        self.client.force_login(make_user("7001", role=faculty_role))

        response = self.client.get(reverse("mock_interview:faculty_dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "app-sidebar")
        self.assertContains(response, "Workspace")
        self.assertContains(response, "Your teaching workspace")


class StudentDashboardStatsTests(TestCase):
    def test_summary_counts_every_session_not_only_the_recent_list(self):
        self.client.force_login(make_user("22CS003", is_student=True))
        for index in range(11):
            InterviewSession.objects.create(
                student_employee_id="22CS003",
                role=f"Role {index}",
                interview_round="Technical",
                difficulty="Medium",
                status="completed" if index < 7 else "in_progress",
                overall_score=80 if index < 7 else None,
            )

        response = self.client.get(reverse("mock_interview:dashboard"))

        stats = response.context["practice_stats"]
        self.assertEqual(stats["total"], 11)
        self.assertEqual(stats["completed"], 7)
        self.assertEqual(stats["in_progress"], 4)
        self.assertEqual(stats["average_score"], 80)
        self.assertEqual(len(response.context["sessions"]), 10)


class AtsCheckerAccessibilityTests(TestCase):
    def test_dropzone_is_keyboard_and_screen_reader_ready(self):
        self.client.force_login(make_user("22CS002", is_student=True))

        response = self.client.get(reverse("mock_interview:ats_checker"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'role="button"')
        self.assertContains(response, 'aria-label="Upload resume.')
        self.assertContains(response, 'type="file"')
        self.assertContains(response, 'id="resume"')
        self.assertContains(response, 'class="visually-hidden" type="file"')


class DesignSystemAssetTests(TestCase):
    def test_shared_stylesheet_resolves(self):
        self.assertIsNotNone(finders.find("css/style.css"))

    def test_marketing_stylesheet_resolves(self):
        self.assertIsNotNone(finders.find("css/marketing.css"))

    def test_interview_room_stylesheet_resolves(self):
        self.assertIsNotNone(finders.find("css/interview-room.css"))
