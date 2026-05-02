from __future__ import annotations

from django.contrib.auth import get_user_model
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import ParseError, UnsupportedMediaType

from CoinDcx_App.services.crm_auth import get_or_create_tenant_user, resolve_crm_client


class HeaderUserIdAuthentication(BaseAuthentication):
    """Authenticate request for CRM integrations with tenant-aware header users."""

    header_keys = ("X-User-Id", "userid")
    default_userid = "default"

    def authenticate(self, request):
        crm_slug = (
            self._extract_value(request, ("X-CRM-Slug", "crm_slug"))
            or request.query_params.get("crm")
            or request.session.get("crm_slug")
        )
        crm_api_key = self._extract_value(request, ("X-CRM-Key", "crm_api_key"))
        crm_client = resolve_crm_client(crm_slug=crm_slug, crm_api_key=crm_api_key)
        user_id = self._extract_user_id(request) or request.session.get("crm_userid") or self.default_userid

        user, _ = get_or_create_tenant_user(user_id, crm_client)
        request.crm_client = crm_client
        request.crm_user_id = user_id

        return (user, None)

    def _extract_value(self, request, keys):
        for key in keys:
            value = request.headers.get(key)
            if value:
                return str(value).strip()
        return None

    def _extract_user_id(self, request):
        for key in self.header_keys:
            value = request.headers.get(key)
            if value:
                return str(value).strip()

        query_value = request.query_params.get("userid")
        if query_value:
            return str(query_value).strip()

        if request.method in {"POST", "PUT", "PATCH"}:
            try:
                payload = request.data
            except (ParseError, UnsupportedMediaType):
                payload = {}
            if isinstance(payload, dict):
                value = payload.get("userid")
                if value:
                    return str(value).strip()

        return None
