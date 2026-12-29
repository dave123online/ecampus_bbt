import { defineRailway, github, preserve, project, service } from "railway/iac";
// This repository manages only its own resources in the environment. Other
// repositories export their own partial name.
// See https://docs.railway.com/infrastructure-as-code#multi-repo-projects
export const partial = "ecampus_bbt";
export default defineRailway(() => {
  const ecampus_bbt = service("ecampus_bbt", {
    source: github("dave123online/ecampus_bbt", { branch: "main", checkSuites: true }),
    build: { buildCommand: "bash build.sh", buildEnvironment: "V3", builder: "RAILPACK" },
    start: "python manage.py migrate --no-input && exec gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 120",
    healthcheck: "/healthz/",
    healthcheckTimeout: 300,
    replicas: { "europe-west4-drams3a": 1 },
    networking: { privateNetworkEndpoint: "ecampusbbt" },
    env: { DATABASE_URL: preserve(), DB_HOST: preserve(), DB_NAME: preserve(), DB_PORT: preserve(), DB_USER: preserve(), DEFAULT_FROM_EMAIL: preserve(), DJANGO_ALLOWED_HOSTS: preserve(), DJANGO_DEBUG: preserve(), DJANGO_SECRET_KEY: preserve(), DJANGO_USE_POSTGRES: preserve(), EMAIL_BACKEND: preserve(), EMAIL_HOST: preserve(), EMAIL_PORT: preserve(), EMAIL_USE_TLS: preserve(), FEDAPAY_ENVIRONMENT: preserve(), LOG_TO_FILE: preserve(), MEDIA_ROOT: preserve(), PAYMENT_MOOV_NUMBER: preserve(), PAYMENT_MTN_NUMBER: preserve(), PAYMENT_WHATSAPP_NUMBER: preserve(), PLATFORM_BASE_URL: preserve(), SECURE_HSTS_SECONDS: preserve(), SECURE_SSL_REDIRECT: preserve(), USE_X_ACCEL_REDIRECT: preserve(), USE_X_SENDFILE: preserve() },
  });

  return project("protective-healing", {
    variables: { managed: true },
    resources: [ecampus_bbt],
  });
});
