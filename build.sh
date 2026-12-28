#!/usr/bin/env bash
# Build : dépendances + fichiers statiques.
# Les migrations tournent au démarrage du service web.
set -o errexit

pip install --upgrade pip
pip install -r requirements.txt
python manage.py collectstatic --no-input

if [ "$DJANGO_SUPERUSER_USERNAME" ]; then
  python manage.py createsuperuser --noinput || true
fi