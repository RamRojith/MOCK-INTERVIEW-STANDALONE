from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path
from django.views.generic import RedirectView

from mock_interview.views import health as health_views
from mock_interview.views import landing as landing_views

urlpatterns = [
    path("admin/", admin.site.urls),
    # Operational probes. Both spellings are registered so a monitor hitting
    # either one gets the JSON body directly instead of an APPEND_SLASH 301.
    path("health", health_views.liveness, name="health"),
    path("health/", health_views.liveness),
    path("health/ready", health_views.readiness, name="health_ready"),
    path("health/ready/", health_views.readiness),
    # The standalone app is self-contained; mount it at the same path the ERP
    # used so all existing ``{% url 'mock_interview:...' %}`` tags keep working.
    path(
        "mock-interview/",
        include(("mock_interview.urls", "mock_interview"), namespace="mock_interview"),
    ),
    # Auth entry points. ``login_view`` is referenced by mock_interview code and
    # ``faculty_dashboard`` is referenced by views/hod.py (non-namespaced).
    path(
        "login/",
        auth_views.LoginView.as_view(template_name="login.html"),
        name="login_view",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path(
        "faculty/",
        RedirectView.as_view(
            pattern_name="mock_interview:faculty_dashboard", permanent=False
        ),
        name="faculty_dashboard",
    ),
    path("", landing_views.landing, name="home"),
]
