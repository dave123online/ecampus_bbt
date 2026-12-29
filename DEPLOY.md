# Déploiement Railway — eCampus BBT

## Déploiement sur Alwaysdata
1. Créer un site Python et utiliser le fichier WSGI du dépôt (`wsgi.py`). Installer les
   dépendances du dépôt dans l'environnement Python du site avec `pip install -r requirements.txt`.
2. Créer une base PostgreSQL dans Alwaysdata et définir ces variables d'environnement sur le site :
   `DJANGO_USE_POSTGRES=1`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST` et `DB_PORT`,
   en reprenant exactement les informations affichées pour cette base.
   Avec `DJANGO_USE_POSTGRES=1`, ces paramètres sont prioritaires sur `DATABASE_URL`;
   ne configurez pas `DATABASE_URL` avec une valeur placeholder telle que `://`.
3. Définir aussi `DJANGO_DEBUG=0`, une `DJANGO_SECRET_KEY` forte,
   `DJANGO_ALLOWED_HOSTS` avec le domaine du site et `PLATFORM_BASE_URL` avec son URL HTTPS.
4. Depuis un terminal du site, depuis le dossier du projet et avec son environnement Python activé,
   exécuter `python manage.py migrate --no-input` puis `python manage.py collectstatic --no-input`.
   Configurer le site pour servir le fichier WSGI après ces commandes.
5. Si les médias sont téléversés depuis `/admin/`, définir `MEDIA_ROOT` vers un emplacement persistant
   et inscriptible du compte Alwaysdata. Vérifier également que cet emplacement est sauvegardé.

## 1. Créer le projet
1. Connecter le dépôt GitHub à un nouveau projet Railway et créer un service web depuis le dépôt.
2. Ajouter un service **PostgreSQL** au projet.
3. Dans les variables du service web, définir `DATABASE_URL` comme référence au service Postgres :
   `${{Postgres.DATABASE_URL}}` (adapter `Postgres` si le service a un autre nom).
   Django utilise automatiquement `DATABASE_URL` pour PostgreSQL.
4. Attacher un **Volume** au service web avec le point de montage `/data`, puis définir
   `MEDIA_ROOT=/data/media`. Les PDF/audio ajoutés depuis `/admin/` seront alors persistés.
5. Configurer les commandes du service web :
   - Build : `bash build.sh`
   - Start : `python manage.py migrate --no-input && exec gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 120`
   - Healthcheck : `/healthz/`
6. Définir les variables requises : `DJANGO_DEBUG=0`, une `DJANGO_SECRET_KEY` forte,
   `DJANGO_ALLOWED_HOSTS` pour tout domaine personnalisé et `PLATFORM_BASE_URL` si l'URL publique
   n'est pas le domaine Railway généré. Railway ajoute automatiquement son domaine public aux
   hôtes autorisés et l'utilise comme URL de base par défaut.
   `CSRF_TRUSTED_ORIGINS` est automatiquement complété depuis `PLATFORM_BASE_URL` en HTTPS.
7. Ajouter les variables de paiement et SMTP ci-dessous, puis déployer.
8. Après le premier déploiement, ouvrir un shell Railway et exécuter
   `python manage.py createsuperuser` (le rôle `admin` est posé automatiquement).

Si l'application a déjà des données en production, sauvegarder et restaurer l'ancienne base
PostgreSQL dans Railway avant de basculer le trafic. Copier aussi les fichiers du dossier
media existant vers le nouveau volume : ni la base ni le volume ne sont remplis automatiquement.

## 2. Données à créer dans `/admin/` (rien n'est préchargé)
- **PaymentPlan** : sans plan actif, le formulaire d'inscription est vide.
- **Notions** de chaque niveau (`order` = 1, 2, 3… sans trou).
- **Un Quiz par notion** (questions + choix, au moins un `is_correct`) : un élève ne
  termine une notion qu'en réussissant son quiz — sans quiz, la progression se bloque.
- **PDF / audios** sur chaque notion (stockés sur le volume Railway via `/data/media`).

## 3. Paiements
- Les dépôts MTN MoMo et Moov Money sont manuels. Les coordonnées et le contact WhatsApp
  sont configurables par `PAYMENT_MTN_NUMBER`, `PAYMENT_MOOV_NUMBER` et
  `PAYMENT_WHATSAPP_NUMBER`. L'administrateur confirme le dépôt depuis le dashboard après
  avoir vérifié la capture d'écran reçue sur WhatsApp.
- Pour la carte, configurer `FEDAPAY_SECRET_KEY` et `FEDAPAY_ENVIRONMENT` (`sandbox`
  ou `live`). Enregistrer le webhook `https://<domaine>/payments/webhook/fedapay/`.
  Les callbacks et webhooks sont vérifiés en relisant la transaction via l'API FedaPay.
- KkiaPay et Flutterwave restent dans le dépôt pour les anciennes transactions, mais ne
  sont plus proposés lors d'un nouveau paiement.
- Tester le flux carte en sandbox puis avec un petit montant réel avant ouverture.
- Pour l'envoi d'e-mails, configurer `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`,
  `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` et `DEFAULT_FROM_EMAIL` avec les paramètres SMTP.

## 4. Vérifications après déploiement
- `https://<domaine>/healthz/` → `ok`
- Inscription test → paiement → déverrouillage de la 1ʳᵉ notion → e-mail de confirmation reçu.
- Un PDF et un audio s'ouvrent (seek audio OK sur iPhone).
- Logs Railway : aucun `Payment … NOT confirmed` ni `replay refused` inattendu.

## 5. Housekeeping planifié
Créer un deuxième service depuis le même dépôt pour les tâches périodiques :
- Start command : `python manage.py payments_housekeeping`
- Cron schedule : `*/15 * * * *` (Railway utilise UTC)
- Donner à ce service accès à `DATABASE_URL`, `DJANGO_SECRET_KEY`, `FEDAPAY_SECRET_KEY`
  et aux clés historiques si d'anciens paiements KkiaPay/Flutterwave doivent encore être revérifiés.
Le service doit se terminer après chaque exécution ; la commande de gestion le fait.

## 6. Points d'attention
- Le volume est attaché au service web et monté au démarrage ; ne pas compter sur son contenu
  pendant le build. Garder une seule réplique web tant que les médias locaux sont utilisés.
- Les sauvegardes de la base PostgreSQL et du volume sont distinctes : vérifier les deux.
- Montée HSTS : `SECURE_HSTS_SECONDS` 3600 → 31536000 une fois le HTTPS validé.
- Rate limiting en cache local (par worker) : suffisant anti-brute-force ; cache partagé pour un plafond strict.
