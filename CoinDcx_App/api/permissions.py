from __future__ import annotations

import os

from rest_framework.permissions import BasePermission


class HasAdminAPIKey(BasePermission):
    message = "Invalid or missing X-Admin-Key header."

    def has_permission(self, request, view):
        expected = os.getenv("ADMIN_API_KEY", "coindcx-admin-demo")
        provided = request.headers.get("X-Admin-Key", "").strip()
        return bool(provided) and provided == expected
