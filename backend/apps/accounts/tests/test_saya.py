import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User

PASSWORD = "rahasia-kuat-1"


@pytest.mark.django_db
def test_patch_saya_menormalkan_email_dan_tolak_duplikat():
    user = User.objects.create_user(email="satu@mankota.test", password=PASSWORD)
    User.objects.create_user(email="dua@mankota.test", password=PASSWORD)
    client = APIClient()
    client.force_login(user)

    r = client.patch(
        "/api/v1/auth/saya/", {"email": " Baru@Mankota.test "}, format="json"
    )
    assert r.status_code == 200 and r.json()["email"] == "baru@mankota.test"

    r = client.patch("/api/v1/auth/saya/", {"email": "DUA@mankota.test"}, format="json")
    assert r.status_code == 400
