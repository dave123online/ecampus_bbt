from django.urls import path

from . import views

app_name = "payments"

urlpatterns = [
    path("checkout/<int:enrollment_id>/", views.checkout, name="checkout"),
    path("success/<int:enrollment_id>/", views.success, name="success"),
    path("callback/fedapay/<int:payment_id>/", views.fedapay_callback,
         name="fedapay_callback"),
    path("webhook/fedapay/", views.fedapay_webhook, name="fedapay_webhook"),
    path("callback/flutterwave/<int:payment_id>/", views.flutterwave_callback,
         name="flutterwave_callback"),
    path("webhook/flutterwave/", views.flutterwave_webhook, name="flutterwave_webhook"),
    path("pay/kkiapay/<int:payment_id>/", views.kkiapay_pay, name="kkiapay_pay"),
    path("callback/kkiapay/<int:payment_id>/", views.kkiapay_callback, name="kkiapay_callback"),
    path("webhook/kkiapay/<int:payment_id>/", views.kkiapay_webhook, name="kkiapay_webhook"),
    path("webhook/kkiapay/", views.kkiapay_webhook, name="kkiapay_webhook_generic"),
    path("check/<int:payment_id>/", views.check_payment_status, name="check_status"),
]
