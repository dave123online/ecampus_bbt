import json
from decimal import Decimal
from unittest.mock import Mock, patch

from django.test import Client, TestCase, override_settings
from django.urls import reverse

from accounts.models import CustomUser
from courses.models import Notion
from payments.models import Enrollment, Payment, PaymentPlan
from payments.services import mark_payment_success


@override_settings(
    FEDAPAY_SECRET_KEY="secret-test-key",
    FEDAPAY_BASE_URL="https://sandbox-api.fedapay.com/v1",
    PLATFORM_BASE_URL="https://ecampus.example",
    PAYMENT_DEPOSIT_ACCOUNTS=[
        {"operator": "MTN MoMo", "number": "0153714757",
         "account_name": "KOBA Lawin Konan Edouard"},
        {"operator": "Moov Money", "number": "0195371832",
         "account_name": "KOBA Lawin Konan Edouard"},
    ],
    PAYMENT_WHATSAPP_NUMBER="+2290197619263",
)
class ManualPaymentFlowTests(TestCase):
    def setUp(self):
        self.plan = PaymentPlan.objects.create(
            name="Pack A1", price=Decimal("30000"), notion_count=9, max_installments=3)
        self.student = CustomUser.objects.create_user(
            username="student@example.com", email="student@example.com",
            password="pass12345", role="student", level="A1", is_active=False,
            phone_number="+22997000000",
        )
        self.enrollment = Enrollment.objects.create(student=self.student, plan=self.plan)
        self.client = Client()
        session = self.client.session
        session["pending_enrollment_id"] = self.enrollment.pk
        session.save()

    def test_manual_checkout_displays_transfer_instructions_and_whatsapp(self):
        response = self.client.post(
            reverse("payments:checkout", args=[self.enrollment.pk]),
            {"provider": "manual"},
        )
        payment = Payment.objects.get()
        self.assertEqual(payment.provider, "manual")
        self.assertEqual(payment.amount, Decimal("10200"))
        self.assertRedirects(
            response, reverse("payments:success", args=[self.enrollment.pk]),
            fetch_redirect_response=False,
        )

        response = self.client.get(response.url)
        self.assertContains(response, "0153714757")
        self.assertContains(response, "0195371832")
        self.assertContains(response, "KOBA Lawin Konan Edouard")
        self.assertContains(response, "https://wa.me/2290197619263?")
        self.assertContains(response, "capture d’écran")
        self.assertFalse(self.student.is_active)

    def test_admin_can_confirm_manual_payment_after_review(self):
        payment = Payment.objects.create(
            enrollment=self.enrollment, provider="manual",
            amount=Decimal("10200"), tranche_index=1,
        )
        Notion.objects.create(title="Première leçon", level="A1", order=1)
        admin = CustomUser.objects.create_user(
            username="admin", password="pass12345", role="admin", is_active=True,
        )
        self.client.force_login(admin)

        response = self.client.post(reverse(
            "dashboard_admin:manual_payment_decision",
            args=[payment.pk, "confirm"],
        ))

        self.assertRedirects(
            response, reverse("dashboard_admin:payments"), fetch_redirect_response=False,
        )
        payment.refresh_from_db()
        self.student.refresh_from_db()
        self.assertEqual(payment.status, "success")
        self.assertIsNotNone(payment.verified_at)
        self.assertTrue(self.student.is_active)

    def test_manual_payment_can_be_rejected_for_retry(self):
        payment = Payment.objects.create(
            enrollment=self.enrollment, provider="manual",
            amount=Decimal("10200"), tranche_index=1,
        )
        admin = CustomUser.objects.create_user(
            username="admin", password="pass12345", role="admin", is_active=True,
        )
        self.client.force_login(admin)

        self.client.post(reverse(
            "dashboard_admin:manual_payment_decision",
            args=[payment.pk, "reject"],
        ))

        payment.refresh_from_db()
        self.assertEqual(payment.status, "failed")
        self.assertEqual(self.enrollment.total_paid, Decimal("0"))

    def test_manual_instructions_are_shown_for_later_installments(self):
        first_payment = Payment.objects.create(
            enrollment=self.enrollment, provider="manual",
            amount=Decimal("10200"), tranche_index=1,
        )
        mark_payment_success(first_payment)
        Payment.objects.create(
            enrollment=self.enrollment, provider="manual",
            amount=Decimal("9900"), tranche_index=2,
        )

        response = self.client.get(
            reverse("payments:success", args=[self.enrollment.pk]),
        )

        self.assertContains(response, "Dépôt Mobile Money à effectuer")
        self.assertContains(response, "0195371832")

    def test_pending_card_payment_is_not_shown_as_already_paid_installment(self):
        first_payment = Payment.objects.create(
            enrollment=self.enrollment, provider="fedapay",
            amount=Decimal("10200"), tranche_index=1,
        )
        mark_payment_success(first_payment)
        pending_payment = Payment.objects.create(
            enrollment=self.enrollment, provider="fedapay",
            amount=Decimal("9900"), tranche_index=2, provider_ref="8463",
        )

        response = self.client.get(
            reverse("payments:success", args=[self.enrollment.pk]),
        )

        self.assertContains(response, "Paiement en cours de confirmation")
        self.assertNotContains(response, "Tranche enregistrée")
        self.assertContains(
            response, reverse("payments:check_status", args=[pending_payment.pk]),
        )

    def test_legacy_providers_are_not_accepted_by_new_checkout(self):
        response = self.client.post(
            reverse("payments:checkout", args=[self.enrollment.pk]),
            {"provider": "kkiapay"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Payment.objects.exists())

    @patch("payments.providers.requests.post")
    def test_fedapay_checkout_creates_hosted_payment_link(self, post):
        transaction_response = Mock()
        transaction_response.json.return_value = {"id": 8462}
        token_response = Mock()
        token_response.json.return_value = {"url": "https://checkout.fedapay.com/pay/xyz"}
        post.side_effect = [transaction_response, token_response]

        response = self.client.post(
            reverse("payments:checkout", args=[self.enrollment.pk]),
            {"provider": "fedapay"},
        )

        payment = Payment.objects.get()
        self.assertRedirects(
            response, "https://checkout.fedapay.com/pay/xyz", fetch_redirect_response=False,
        )
        self.assertEqual(payment.provider, "fedapay")
        self.assertEqual(payment.provider_ref, "8462")
        payload = post.call_args_list[0].kwargs["json"]
        self.assertEqual(payload["amount"], 10200)
        self.assertEqual(payload["currency"], {"iso": "XOF"})
        self.assertEqual(
            payload["custom_metadata"]["verification_token"],
            payment.verification_token,
        )

    @patch("payments.providers.requests.get")
    def test_callback_confirms_only_api_verified_fedapay_transaction(self, get):
        payment = Payment.objects.create(
            enrollment=self.enrollment, provider="fedapay",
            amount=Decimal("10200"), tranche_index=1, provider_ref="8462",
        )
        api_response = Mock()
        api_response.json.return_value = {
            "id": 8462,
            "status": "approved",
            "amount": 10200,
            "currency": {"iso": "XOF"},
            "custom_metadata": {
                "payment_id": payment.pk,
                "verification_token": payment.verification_token,
            },
        }
        get.return_value = api_response

        response = self.client.get(
            reverse("payments:fedapay_callback", args=[payment.pk]), {"id": "8462"},
        )

        self.assertRedirects(
            response, reverse("payments:success", args=[self.enrollment.pk]),
            fetch_redirect_response=False,
        )
        payment.refresh_from_db()
        self.assertEqual(payment.status, "success")

    @patch("payments.providers.requests.get")
    def test_fedapay_amount_mismatch_does_not_confirm_payment(self, get):
        payment = Payment.objects.create(
            enrollment=self.enrollment, provider="fedapay",
            amount=Decimal("10200"), tranche_index=1, provider_ref="8462",
        )
        api_response = Mock()
        api_response.json.return_value = {
            "id": 8462, "status": "approved", "amount": 1,
            "currency": {"iso": "XOF"},
        }
        get.return_value = api_response

        response = self.client.get(
            reverse("payments:fedapay_callback", args=[payment.pk]), {"id": "8462"},
        )

        self.assertEqual(response.status_code, 302)
        payment.refresh_from_db()
        self.assertEqual(payment.status, "initiated")

    @patch("payments.providers.requests.get")
    def test_webhook_rechecks_transaction_with_fedapay(self, get):
        payment = Payment.objects.create(
            enrollment=self.enrollment, provider="fedapay",
            amount=Decimal("10200"), tranche_index=1, provider_ref="8462",
        )
        api_response = Mock()
        api_response.json.return_value = {
            "id": 8462, "status": "approved", "amount": 10200,
            "currency": {"iso": "XOF"},
        }
        get.return_value = api_response

        response = self.client.post(
            reverse("payments:fedapay_webhook"),
            data=json.dumps({"name": "transaction.approved", "entity": {"id": 8462}}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        payment.refresh_from_db()
        self.assertEqual(payment.status, "success")
