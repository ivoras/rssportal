from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from reader.models import MagicCode
from reader.utils import hash_code, verify_code

User = get_user_model()


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class AuthTests(TestCase):
    def test_register_sends_mail(self):
        r = self.client.post(
            reverse("reader:register"),
            {"email": "new@example.com", "display_name": "N"},
        )
        self.assertEqual(r.status_code, 302)
        self.assertEqual(len(mail.outbox), 1)
        self.assertTrue(MagicCode.objects.filter(purpose="register").exists())

    def test_login_unknown_redirects_register(self):
        r = self.client.post(reverse("reader:login"), {"email": "nope@example.com"})
        self.assertEqual(r.status_code, 302)
        self.assertIn("/register/", r.url)

    def test_verify_register_creates_user(self):
        MagicCode.objects.create(
            email="x@example.com",
            purpose="register",
            pending_display_name="X",
            code_hash=hash_code("123456"),
            expires_at=timezone.now() + timedelta(minutes=5),
        )
        r = self.client.post(
            reverse("reader:verify"),
            {"email": "x@example.com", "code": "123456"},
        )
        self.assertEqual(r.status_code, 302)
        self.assertTrue(User.objects.filter(email="x@example.com").exists())

    def test_hash_code_secret_dependent(self):
        h1 = hash_code("123456")
        with self.settings(SECRET_KEY="other-secret-key-for-test"):
            h2 = hash_code("123456")
        self.assertNotEqual(h1, h2)

    def test_verify_wrong_code_increments_attempts(self):
        mc = MagicCode.objects.create(
            email="y@example.com",
            purpose="login",
            code_hash=hash_code("111111"),
            expires_at=timezone.now() + timedelta(minutes=5),
        )
        User.objects.create_user("y@example.com", "y@example.com", "x")
        self.client.post(
            reverse("reader:verify"),
            {"email": "y@example.com", "code": "000000"},
        )
        mc.refresh_from_db()
        self.assertEqual(mc.attempts, 1)
