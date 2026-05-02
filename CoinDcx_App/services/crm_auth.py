from __future__ import annotations

from dataclasses import dataclass

from django.contrib.auth import get_user_model
from rest_framework.exceptions import AuthenticationFailed

from CoinDcx_App.models import CRMClient


User = get_user_model()


@dataclass
class CRMAuthContext:
    crm_client: CRMClient
    user: object
    user_id: str


def resolve_crm_client(crm_slug: str | None = None, crm_api_key: str | None = None) -> CRMClient:
    query = None
    if crm_api_key:
        query = CRMClient.objects.filter(api_key=crm_api_key.strip(), is_active=True)
    elif crm_slug:
        query = CRMClient.objects.filter(slug=crm_slug.strip(), is_active=True)

    if query is not None:
        crm_client = query.first()
        if not crm_client:
            raise AuthenticationFailed("Invalid CRM client credentials.")
        return crm_client

    crm_client, _ = CRMClient.objects.get_or_create(
        slug="public",
        defaults={
            "name": "Public CRM",
            "api_key": "public-demo-key",
            "is_active": True,
        },
    )
    return crm_client


def get_or_create_tenant_user(user_id: str, crm_client: CRMClient):
    normalized_user_id = user_id.strip() or "default"
    username = f"{crm_client.slug}__{normalized_user_id}"
    user, created = User.objects.get_or_create(
        username=username,
        defaults={
            "email": f"{username}@fake.coindcx.local",
            "first_name": normalized_user_id,
        },
    )
    if created or not user.password:
        user.set_unusable_password()
        user.save(update_fields=["password"])
    return user, created
