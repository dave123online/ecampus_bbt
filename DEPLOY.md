Je te propose de transformer ton document en un véritable **guide opératoire de déploiement et de mise en production d'eCampus BBT sur Railway**.

Je vais conserver ton architecture et tes choix techniques, mais développer chaque étape : prérequis, configuration du dépôt, création des services, variables d'environnement, commandes, stockage, migrations, paiements, sécurité, tests, sauvegardes, maintenance et procédures de dépannage.

Je vais également distinguer les opérations à effectuer dans le tableau de bord Railway de celles à effectuer dans le code Django ou dans son terminal.

# **GUIDE COMPLET DE DÉPLOIEMENT**

## **eCampus BBT — Django + Railway**

**Architecture cible**

Production

**Railway — Projet eCampus BBT**

Environnement de production

**Web Django**

Gunicorn · 2 workers

Domaine public · HTTPS

**PostgreSQL**

Données applicatives

Service managé

**Volume /data**

PDF · Audio · Médias

Stockage persistant

**Housekeeping**

Cron toutes les 15 min

Tâches de paiement

Les services Web et Housekeeping utilisent la même base PostgreSQL. Le volume média est monté sur le service Web.

### **0. Objectif et périmètre du déploiement**

L'objectif est de mettre en production eCampus BBT sans dépendre d'un service externe de stockage de médias.

L'application doit pouvoir :

- Accueillir les élèves et gérer leurs comptes.
- Gérer les abonnements et les plans de paiement.
- Enregistrer et suivre les transactions.
- Débloquer les contenus pédagogiques après confirmation du paiement.
- Organiser les cours par niveau et par notion.
- Proposer des questionnaires de validation.
- Héberger les documents PDF et les fichiers audio.
- Envoyer les e-mails transactionnels.
- Permettre à l'administrateur de gérer les contenus et les paiements.
- Vérifier périodiquement les transactions en attente ou nécessitant une réconciliation.

**Principe fondamental :** les données applicatives et les fichiers médias doivent survivre aux redémarrages, aux nouveaux déploiements et aux changements de version de l'application.

### **0.1. Répartition des responsabilités**

| Élément        | Responsabilité                  |
| -------------- | ------------------------------- |
| Django         | Logique métier et interface     |
| Gunicorn       | Serveur d'application Python    |
| Railway        | Infrastructure et orchestration |
| PostgreSQL     | Persistance des données         |
| Volume Railway | Persistance des médias          |
| FedaPay        | Paiement par carte              |
| MTN / Moov     | Paiements mobiles manuels       |
| SMTP           | Envoi des e-mails               |
| Railway Cron   | Exécution périodique des tâches |

### **0.2. Prérequis**

Avant de commencer, disposer de :

- Un compte Railway.
- Un compte GitHub avec accès au dépôt eCampus BBT.
- Un dépôt contenant le projet Django complet.
- Un fichier `requirements.txt` ou équivalent.
- Un fichier `manage.py`.
- Un module de configuration Django exposant `config.wsgi:application`.
- Les identifiants FedaPay, si les paiements par carte sont activés.
- Les informations SMTP du fournisseur d'e-mails.
- Les numéros MTN et Moov destinés aux dépôts.
- Un nom de domaine, facultatif dans un premier temps.

Il faut également vérifier que le dépôt contient bien les fichiers et modules suivants :

```plaintext
ecampus-bbt/
│
├── manage.py
├── build.sh
├── requirements.txt
│
├── config/
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   └── ...
│
├── apps/
│   ├── ...
│
├── templates/
├── static/
├── media/                 # Éventuels médias historiques
│
└── ...
```

Cette arborescence est indicative : les chemins réels du dépôt doivent être conservés.

### **1. Création du projet Railway**

#### **1.1. Créer un nouveau projet**

1. Se connecter à [Railway](https://railway.com/?utm_source=chatgpt.com).
2. Accéder au Dashboard.
3. Cliquer sur **New Project**.
4. Choisir le déploiement depuis un dépôt GitHub.
5. Autoriser Railway à accéder au dépôt si nécessaire.
6. Sélectionner le dépôt GitHub contenant eCampus BBT.
7. Créer le service applicatif.

Le service doit être nommé :

`eCampus-BBT-Web`

Ce nom est libre, mais il est préférable d'utiliser un nom explicite qui permettra de distinguer les différents services.

#### **1.2. Vérifier la configuration du service**

Dans le service créé, ouvrir l'onglet **Settings**.

Vérifier notamment :

- Le dépôt GitHub connecté.
- La branche utilisée pour le déploiement.
- Le répertoire racine du projet.
- Le système de build détecté.
- La commande de démarrage.
- La politique de redémarrage.

Si le projet se trouve directement à la racine du dépôt, il n'est normalement pas nécessaire de définir un Root Directory particulier.

Si le projet Django se trouve dans un sous-dossier, il faudra adapter le Root Directory et les chemins des commandes.

#### **1.3. Créer le service PostgreSQL**

Depuis le canvas du projet :

1. Cliquer sur **New**.
2. Sélectionner **Database**.
3. Choisir **PostgreSQL**.
4. Attendre que Railway provisionne le service.
5. Renommer le service en `Postgres`.

Railway crée une base de données avec ses propres variables d'environnement.

Il faut notamment retrouver :

| Variable       | Fonction                  |
| -------------- | ------------------------- |
| `DATABASE_URL` | URL complète de connexion |
| `PGHOST`       | Adresse du serveur        |
| `PGPORT`       | Port PostgreSQL           |
| `PGUSER`       | Utilisateur               |
| `PGPASSWORD`   | Mot de passe              |
| `PGDATABASE`   | Nom de la base            |

La base doit rester accessible uniquement via le réseau privé Railway. Il n'est pas nécessaire de lui attribuer une adresse publique pour que Django puisse s'y connecter.

Documentation : [PostgreSQL sur Railway](https://docs.railway.com/databases/postgresql?utm_source=chatgpt.com).

#### **1.4. Connecter Django à PostgreSQL**

Ouvrir le service `eCampus-BBT-Web`, puis son onglet **Variables**.

Ajouter :

| Nom            | Valeur                       |
| -------------- | ---------------------------- |
| `DATABASE_URL` | `${{Postgres.DATABASE_URL}}` |

Attention : `Postgres` doit correspondre exactement au nom du service de base de données.

Cette référence permet de récupérer automatiquement la bonne URL de connexion, sans copier manuellement les identifiants.

**Point important concernant Django :**

Django ne détecte pas nativement `DATABASE_URL` dans tous les projets. Il faut que le projet ait déjà un mécanisme de lecture de cette variable, par exemple `dj-database-url`, ou une configuration équivalente.

Exemple avec `dj-database-url` :

```python
import os
import dj_database_url

DATABASES = {
    "default": dj_database_url.config(
        default=os.getenv("DATABASE_URL"),
        conn_max_age=600,
        conn_health_checks=True,
    )
}
```

Il faudra vérifier que `dj-database-url` figure dans les dépendances installées.

Ne pas remplacer aveuglément la configuration existante : il faut conserver les éventuelles options PostgreSQL déjà définies dans le projet.

#### **1.5. Vérifier la connexion à la base**

Une fois les variables configurées, Django doit pouvoir établir une connexion à PostgreSQL.

Commande de vérification :

```bash
python manage.py check --database default
```

Pour vérifier les migrations :

```bash
python manage.py showmigrations
```

À ce stade, il n'est pas encore nécessaire de créer le compte administrateur.

### **2. Configuration du stockage persistant**

Cette étape est particulièrement importante puisqu'elle permet de remplacer Cloudinary pour le stockage des fichiers.

#### **2.1. Pourquoi un volume persistant ?**

Par défaut, les fichiers enregistrés dans le système de fichiers du conteneur ne doivent pas être considérés comme permanents.

Lorsqu'un nouveau déploiement remplace le conteneur précédent, les fichiers qui n'ont pas été enregistrés dans un volume persistant peuvent disparaître.

Le volume Railway permet de conserver les données indépendamment du cycle de vie du conteneur.

Il sera utilisé pour :

- Les PDF pédagogiques.
- Les fichiers audio.
- Les images téléversées depuis l'administration.
- Les éventuelles pièces jointes.
- Les autres fichiers utilisateurs nécessitant une conservation durable.

Documentation : [Railway Volumes](https://docs.railway.com/volumes?utm_source=chatgpt.com).

#### **2.2. Créer le volume**

1. Ouvrir le projet Railway.
2. Sélectionner le service `eCampus-BBT-Web`.
3. Accéder à la gestion du stockage ou créer un volume depuis le canvas.
4. Choisir **New Volume**.
5. Associer le volume au service Web.
6. Définir le point de montage suivant :

```plaintext
/data
```

7\. Valider la création.

Le chemin `/data` devient le répertoire racine du volume dans le conteneur.

Sur le plan Hobby, Railway prévoit jusqu'à 5 Go de stockage par volume. Le stockage effectivement utilisé est facturé à 0,15 $/Go/mois.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://docs.railway.com\&sz=32)

Railway Docs+1



#### **2.3. Définir le chemin de stockage Django**

Dans les variables du service Web, ajouter :

```env
MEDIA_ROOT=/data/media
```

Django utilisera ce chemin pour enregistrer les fichiers téléversés.

Configuration indicative :

```python
import os

MEDIA_ROOT = os.getenv(
    "MEDIA_ROOT",
    os.path.join(BASE_DIR, "media")
)

MEDIA_URL = "/media/"
```

Le chemin de secours permet de conserver un fonctionnement local pendant le développement.

En production, `MEDIA_ROOT` pointera vers le volume Railway.

#### **2.4. Comprendre le fonctionnement du stockage**

Avec cette configuration, lorsqu'un administrateur ajoute un fichier depuis Django Admin :

1. Le formulaire reçoit le fichier.
2. Django traite le fichier.
3. Le backend de stockage Django détermine son emplacement.
4. Le fichier est écrit dans `/data/media`.
5. Le volume conserve le fichier après un redémarrage.
6. Les autres versions du service retrouvent le même contenu lorsqu'elles utilisent ce volume.

Exemple de résultat :

```plaintext
/data/
│
└── media/
    │
    ├── notions/
    │   ├── niveau_1/
    │   │   ├── notion_1.pdf
    │   │   └── notion_2.pdf
    │   │
    │   ├── niveau_2/
    │   │   └── notion_1.pdf
    │   │
    │   └── niveau_3/
    │
    ├── audio/
    │   ├── niveau_1/
    │   └── niveau_2/
    │
    └── images/
        └── ...
```

L'organisation exacte dépendra des chemins définis dans les champs `FileField` et `ImageField` du projet.

#### **2.5. Attention à la diffusion des médias**

La persistance des fichiers et leur accessibilité HTTP sont deux problèmes différents.

Le volume garantit que les fichiers existent toujours, mais ne configure pas automatiquement leur distribution sur le site.

Il faut donc vérifier comment les médias sont actuellement servis.

En particulier :

- `MEDIA_ROOT` indique où les fichiers sont enregistrés.
- `MEDIA_URL` indique leur préfixe URL.
- `STATIC_ROOT` concerne les fichiers statiques de l'application.
- Gunicorn ne doit pas être considéré comme un serveur optimisé de fichiers statiques ou médias.

Pour eCampus BBT, il faudra s'assurer que les PDF et audios sont accessibles via un mécanisme adapté.

Trois possibilités :

1. Une vue Django dédiée qui sert les fichiers avec `FileResponse`, notamment si les contenus doivent être protégés selon les droits de l'élève.
2. Un serveur spécialisé ou un reverse proxy adapté.
3. Un stockage objet externe ultérieurement si le volume de trafic média devient important.

Ne pas utiliser WhiteNoise comme solution de stockage ou de diffusion des médias utilisateurs : il est destiné aux fichiers statiques.

**Cas particulier des audios :** vérifier que la réponse HTTP prend en charge les requêtes `Range` si le lecteur doit permettre de naviguer dans un fichier audio sans le télécharger entièrement. C'est particulièrement important pour les tests sur iPhone.

#### **2.6. Limitation des volumes Railway**

Railway monte le volume au démarrage du conteneur et non pendant le build.

Par conséquent :

- Ne pas tenter de copier les fichiers médias dans `/data` pendant `build.sh`.
- Ne pas placer les médias de production dans un répertoire temporaire.
- Ne pas utiliser le répertoire de travail du conteneur comme stockage durable.
- Ne pas lancer plusieurs réplicas Web indépendants avec ce modèle de stockage local.

Pour eCampus BBT, on conservera donc une seule réplique Web.

Autre conséquence : les déploiements utilisant un volume peuvent occasionner une courte interruption de service, même avec un healthcheck configuré.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://docs.railway.com\&sz=32)

Railway Docs+1



### **3. Préparation du projet Django**

Avant de lancer le premier déploiement, il faut vérifier que le dépôt est correctement préparé pour la production.

#### **3.1. Vérifier les dépendances**

Le fichier `requirements.txt` doit contenir les dépendances nécessaires au fonctionnement de l'application.

Exemple indicatif :

```plaintext
Django
gunicorn
psycopg[binary]
dj-database-url
whitenoise
```

Cette liste n'est pas à copier aveuglément : il faut conserver les versions et les dépendances réellement utilisées par eCampus BBT.

Points à vérifier :

- Django est présent.
- Gunicorn est présent.
- Le driver PostgreSQL est présent.
- Le parseur de `DATABASE_URL` est présent si utilisé.
- Les dépendances de paiement sont présentes.
- Les dépendances de traitement des fichiers sont présentes.
- Les éventuelles bibliothèques audio, PDF et images sont disponibles.

Il est préférable de figer les versions des dépendances en production.

#### **3.2. Préparer le script de build**

Le dépôt doit contenir un fichier `build.sh` à la racine du projet.

Ce script sera chargé de préparer l'environnement avant le démarrage de l'application.

Exemple de structure :

```bash
#!/usr/bin/env bash

set -e

echo "Installing dependencies..."
pip install -r requirements.txt

echo "Collecting static files..."
python manage.py collectstatic --no-input

echo "Running Django system checks..."
python manage.py check --deploy

echo "Build completed."
```

Explication :

| Instruction      | Fonction                                 |
| ---------------- | ---------------------------------------- |
| `set -e`         | Arrête le script si une commande échoue  |
| `pip install`    | Installe les dépendances                 |
| `collectstatic`  | Rassemble les fichiers statiques         |
| `check --deploy` | Vérifie plusieurs paramètres de sécurité |
| `echo`           | Facilite la lecture des logs             |

Il faut s'assurer que les paramètres nécessaires à `collectstatic` sont disponibles pendant le build.

Si le projet possède déjà un script de build, il faut d'abord l'examiner et l'adapter plutôt que le remplacer.

**Important :** aucune migration de production ne doit dépendre du montage du volume pendant cette étape.

#### **3.3. Configurer les fichiers statiques**

Les fichiers statiques comprennent notamment :

- CSS.
- JavaScript.
- Logos.
- Icônes.
- Polices.
- Images intégrées directement au thème de l'application.

Dans `settings.py` :

```python
STATIC_URL = "/static/"

STATIC_ROOT = BASE_DIR / "staticfiles"
```

Si WhiteNoise est déjà utilisé, vérifier son intégration dans `MIDDLEWARE` et dans les paramètres de stockage statique.

Exemple :

```python
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}
```

Cette configuration suppose que les médias sont stockés sur le volume par défaut via `FileSystemStorage`. Si le projet utilise déjà un backend de stockage personnalisé, il faut adapter la configuration sans écraser ses fonctionnalités.

#### **3.4. Vérifier la configuration de sécurité**

En production :

```python
DEBUG = False
```

La variable d'environnement `DJANGO_DEBUG=0` doit être interprétée correctement par le code.

Attention à ne pas utiliser :

```python
DEBUG = bool(os.getenv("DJANGO_DEBUG"))
```

En Python, la chaîne `"0"` est considérée comme vraie.

Préférer :

```python
DEBUG = os.getenv("DJANGO_DEBUG", "0").lower() in (
    "1",
    "true",
    "yes",
    "on",
)
```

Il faut également vérifier :

- `SECRET_KEY` suffisamment robuste.
- `ALLOWED_HOSTS`.
- `CSRF_TRUSTED_ORIGINS`.
- Les cookies sécurisés en HTTPS.
- La configuration HTTPS derrière le proxy Railway.
- La protection des fichiers privés.

### **4. Configuration des commandes Railway**

Ouvrir :

`eCampus-BBT-Web → Settings → Deploy`

Configurer les commandes suivantes.

#### **4.1. Build Command**

```bash
bash build.sh
```

Railway exécutera le script à chaque build.

Si le script échoue, le déploiement ne doit pas être considéré comme prêt.

#### **4.2. Start Command**

```bash
python manage.py migrate --no-input && exec gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 120
```

Cette commande effectue deux opérations successives.

**Première opération : migrations**

```bash
python manage.py migrate --no-input
```

Elle applique les migrations Django nécessaires à la structure de la base de données.

L'option `--no-input` évite qu'une confirmation interactive bloque le démarrage.

**Deuxième opération : démarrage Gunicorn**

```bash
exec gunicorn config.wsgi:application \
    --bind 0.0.0.0:$PORT \
    --workers 2 \
    --timeout 120
```

Détail :

| Paramètre                 | Signification                             |
| ------------------------- | ----------------------------------------- |
| `config.wsgi:application` | Point d'entrée WSGI                       |
| `0.0.0.0`                 | Écoute sur toutes les interfaces          |
| `$PORT`                   | Port fourni par Railway                   |
| `--workers 2`             | Deux processus workers                    |
| `--timeout 120`           | Délai maximal de traitement d'une requête |
| `exec`                    | Remplace le shell par Gunicorn            |

Le nombre de workers pourra être ajusté en fonction de la mémoire disponible et du nombre de connexions simultanées.

Pour une petite instance, deux workers constituent un point de départ, pas une garantie de capacité.

**Attention aux migrations :** cette méthode convient au premier déploiement et à une application avec une seule instance. Pour des évolutions complexes de schéma, il faudra prévoir des migrations compatibles avec l'ancienne version du code et éviter les opérations destructrices pendant que l'application traite encore des requêtes.

#### **4.3. Healthcheck**

Dans les paramètres du service, définir :

```plaintext
/healthz/
```

Railway interrogera cette URL après le lancement du service.

L'application doit répondre avec un code HTTP 2xx.

Il faut donc vérifier que le projet contient une route correspondante.

Exemple :

```python
from django.http import HttpResponse
from django.urls import path

def healthz(request):
    return HttpResponse("ok", content_type="text/plain")

urlpatterns = [
    path("healthz/", healthz, name="healthz"),
]
```

Ce code est un exemple : si la route existe déjà, ne pas la dupliquer.

Pour une vérification plus complète, on peut également contrôler l'accès à la base de données.

Il est toutefois préférable de distinguer :

- Un contrôle de disponibilité de l'application.
- Un contrôle de disponibilité de PostgreSQL.
- Un contrôle de bon fonctionnement des services de paiement.

Le healthcheck ne doit pas dépendre de FedaPay ou du SMTP : une panne de ces fournisseurs ne doit pas empêcher le site de servir ses pages.

Autre détail important : Railway utilise `healthcheck.railway.app` comme hostname pour ses vérifications HTTP. Si Django applique une restriction stricte sur les hôtes, il faudra autoriser ce hostname dans `ALLOWED_HOSTS`.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://docs.railway.com\&sz=32)

Railway Docs+1



### **5. Configuration des variables d'environnement**

Les variables doivent être configurées dans l'onglet **Variables** du service correspondant.

Ne jamais stocker les secrets dans le dépôt GitHub.

#### **5.1. Variables Django**

| Variable               | Valeur / Fonction                                           |
| ---------------------- | ----------------------------------------------------------- |
| `DJANGO_DEBUG`         | `0`                                                         |
| `DJANGO_SECRET_KEY`    | Clé secrète longue et aléatoire                             |
| `DJANGO_ALLOWED_HOSTS` | Domaines autorisés                                          |
| `PLATFORM_BASE_URL`    | URL publique principale                                     |
| `CSRF_TRUSTED_ORIGINS` | Origines HTTPS autorisées, selon la configuration du projet |
| `MEDIA_ROOT`           | `/data/media`                                               |
| `DATABASE_URL`         | Référence PostgreSQL                                        |

Exemple :

```env
DJANGO_DEBUG=0
DJANGO_SECRET_KEY=<SECRET_LONG_ET_ALEATOIRE>
DJANGO_ALLOWED_HOSTS=ecampus-bbt.up.railway.app
PLATFORM_BASE_URL=https://ecampus-bbt.up.railway.app
MEDIA_ROOT=/data/media
```

Les valeurs de domaine sont des exemples à remplacer par les véritables domaines.

#### **5.2. Gestion de&#x20;**`ALLOWED_HOSTS`

Django utilise `ALLOWED_HOSTS` pour limiter les noms de domaine acceptés dans les requêtes HTTP.

Si eCampus BBT possède un domaine Railway et un domaine personnalisé, les deux doivent être autorisés.

Exemple :

```env
DJANGO_ALLOWED_HOSTS=ecampus-bbt.up.railway.app,www.ecampus-bbt.com,ecampus-bbt.com
```

Le code Django doit transformer cette chaîne en liste.

```python
ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv(
        "DJANGO_ALLOWED_HOSTS",
        ""
    ).split(",")
    if host.strip()
]
```

Ne pas supposer que Railway ajoute automatiquement les domaines publics à la configuration Django : Railway fournit les domaines, mais c'est à l'application de les accepter.

Ajouter également `healthcheck.railway.app` si nécessaire.

#### **5.3. Gestion de&#x20;**`CSRF_TRUSTED_ORIGINS`

Django vérifie l'origine des requêtes sensibles, notamment celles utilisant les formulaires POST.

Exemple :

```python
CSRF_TRUSTED_ORIGINS = [
    "https://ecampus-bbt.up.railway.app",
    "https://www.ecampus-bbt.com",
    "https://ecampus-bbt.com",
]
```

Si le projet utilise `PLATFORM_BASE_URL` pour construire automatiquement cette liste, vérifier que cette logique est réellement présente dans `settings.py`.

Railway ne complète pas lui-même les paramètres CSRF de Django.

Il faut également configurer correctement le proxy HTTPS et les cookies sécurisés.

Exemple, à adapter à la configuration du proxy :

```python
SECURE_PROXY_SSL_HEADER = (
    "HTTP_X_FORWARDED_PROTO",
    "https",
)

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
```

Ne pas activer cette configuration sans vérifier que l'application est effectivement derrière le proxy de confiance attendu.

#### **5.4. Générer une clé secrète**

Une clé Django ne doit pas être prévisible.

On peut en générer une avec :

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Copier le résultat dans Railway :

```env
DJANGO_SECRET_KEY=<CLE_GENEREE>
```

Ne jamais :

- Publier la clé sur GitHub.
- La placer dans un fichier versionné.
- La partager dans des captures d'écran.
- Réutiliser une clé connue publiquement.

Une rotation de clé doit être planifiée, car elle peut invalider certaines sessions existantes.

#### **5.5. Vérifier les variables personnalisées**

Les noms `DJANGO_SECRET_KEY`, `DJANGO_DEBUG` et `PLATFORM_BASE_URL` sont des conventions propres au projet.

Django utilise normalement `SECRET_KEY`, `DEBUG` et `ALLOWED_HOSTS` dans ses paramètres Python.

Il faut donc vérifier que le code fait bien le lien entre les variables Railway et les paramètres Django.

### **6. Configuration du domaine et du HTTPS**

#### **6.1. Générer le domaine Railway**

Une fois le service Web déployé :

1. Ouvrir `eCampus-BBT-Web`.
2. Accéder à **Settings**.
3. Trouver la section **Networking**.
4. Ouvrir **Public Networking**.
5. Cliquer sur **Generate Domain**.
6. Laisser Railway générer un domaine public.

Le domaine sera de la forme :

```plaintext
ecampus-bbt-production.up.railway.app
```

Le nom exact dépendra de la génération Railway.

Ce domaine permet d'accéder au site sans avoir besoin d'acheter immédiatement un nom de domaine.

Documentation : [Configuration des domaines Railway](https://docs.railway.com/networking/domains/working-with-domains?utm_source=chatgpt.com).

#### **6.2. Utiliser un domaine personnalisé**

Si eCampus BBT dispose d'un domaine personnalisé, il est possible de l'associer au service Web.

Par exemple :

```plaintext
ecampus-bbt.com
www.ecampus-bbt.com
```

Procédure :

1. Accéder à `Settings → Networking`.
2. Cliquer sur `Custom Domain`.
3. Saisir le domaine.
4. Railway fournit les informations DNS nécessaires.
5. Ouvrir l'espace de gestion DNS du fournisseur du domaine.
6. Ajouter les enregistrements fournis par Railway.
7. Ajouter le CNAME demandé.
8. Ajouter également le TXT de vérification demandé.
9. Attendre la validation.

Ne pas inventer les valeurs DNS : utiliser exclusivement celles affichées dans Railway.

La validation DNS peut prendre un certain temps.

Railway se charge ensuite de provisionner et de renouveler le certificat SSL.

#### **6.3. Mettre à jour les variables Django**

Après activation du domaine personnalisé, mettre à jour :

```env
PLATFORM_BASE_URL=https://ecampus-bbt.com
```

Et :

```env
DJANGO_ALLOWED_HOSTS=ecampus-bbt.com,www.ecampus-bbt.com,ecampus-bbt-production.up.railway.app
```

Vérifier également les origines CSRF.

Il faut tester les deux domaines si les deux sont destinés à être accessibles.

#### **6.4. Vérifier HTTPS**

Contrôler que :

- Le site est accessible en HTTPS.
- Le certificat SSL est valide.
- Les requêtes HTTP sont redirigées vers HTTPS si nécessaire.
- Les cookies de session sont sécurisés.
- Les formulaires de connexion et d'inscription fonctionnent.
- Les redirections après authentification conservent le bon domaine.
- Les liens générés dans les e-mails utilisent HTTPS.

Il est préférable de ne pas activer immédiatement une politique HSTS longue durée.

On pourra commencer par :

```env
SECURE_HSTS_SECONDS=3600
```

Après validation complète du HTTPS, des sous-domaines et des éventuelles redirections, augmenter progressivement jusqu'à :

```env
SECURE_HSTS_SECONDS=31536000
```

Une durée d'un an doit être activée avec prudence, surtout si `includeSubDomains` ou `preload` sont envisagés.

### **7. Configuration des paiements**

eCampus BBT utilise plusieurs moyens de paiement. Leur fonctionnement doit être vérifié individuellement.

L'objectif est de garantir qu'aucun élève ne puisse obtenir un accès payant sans confirmation fiable de la transaction.

#### **7.1. Paiements MTN Mobile Money**

Le paiement MTN est effectué manuellement.

L'administrateur doit pouvoir communiquer les coordonnées de dépôt aux élèves.

Ajouter dans les variables Railway :

```env
PAYMENT_MTN_NUMBER=<NUMERO_MTN>
```

Le numéro doit correspondre au compte recevant effectivement les dépôts.

Fonctionnement attendu :

1. L'élève sélectionne MTN Mobile Money.
2. Le site affiche le numéro de dépôt.
3. L'élève effectue le transfert.
4. Il transmet une capture d'écran ou une preuve de paiement par WhatsApp.
5. L'administrateur consulte la transaction depuis le dashboard.
6. Il vérifie le paiement auprès de la source appropriée.
7. Il confirme manuellement la transaction.
8. Le système débloque l'accès correspondant au plan souscrit.
9. L'élève reçoit une confirmation.

La capture d'écran constitue un élément de preuve fourni par l'élève, mais ne doit jamais être considérée comme une confirmation bancaire suffisante à elle seule.

L'administrateur doit vérifier :

- Le numéro émetteur.
- Le numéro bénéficiaire.
- Le montant.
- La référence de transaction, lorsqu'elle existe.
- La date et l'heure.
- La réception effective des fonds.

#### **7.2. Paiements Moov Money**

Même fonctionnement que MTN.

Variable :

```env
PAYMENT_MOOV_NUMBER=<NUMERO_MOOV>
```

Il faut vérifier que le numéro configuré est correctement affiché dans les instructions de paiement.

Tester également le parcours complet depuis un compte élève.

#### **7.3. Contact WhatsApp**

Variable :

```env
PAYMENT_WHATSAPP_NUMBER=<NUMERO_WHATSAPP>
```

Ce numéro doit être celui utilisé pour la réception des preuves de paiement et les échanges avec l'administrateur.

Vérifier que le lien WhatsApp généré par l'application :

- Utilise le bon numéro.
- Ne contient pas de caractères incompatibles.
- Préremplit éventuellement un message pertinent.
- N'expose pas de données sensibles inutiles.

Exemple de lien :

```plaintext
https://wa.me/229XXXXXXXX
```

Le préfixe international et le numéro doivent être correctement renseignés, sans espaces ni signe `+`.

#### **7.4. Configuration FedaPay**

FedaPay est utilisé pour les paiements par carte.

Variables :

```env
FEDAPAY_SECRET_KEY=<CLE_SECRETE>
FEDAPAY_ENVIRONMENT=sandbox
```

Pour les tests, utiliser l'environnement `sandbox`.

Ne pas activer les paiements réels avant d'avoir validé le parcours complet.

Lorsque les tests sont concluants, passer à :

```env
FEDAPAY_ENVIRONMENT=live
```

Et renseigner la clé secrète de production correspondante.

Ne jamais mélanger une clé sandbox avec un environnement live.

#### **7.5. Configuration du webhook FedaPay**

Dans le dashboard FedaPay, enregistrer l'adresse du webhook :

```plaintext
https://ecampus-bbt.com/payments/webhook/fedapay/
```

Remplacer le domaine par celui réellement utilisé.

Le webhook permet à FedaPay de notifier eCampus BBT lorsqu'un événement relatif à une transaction survient.

Le flux doit être le suivant :

1. L'élève initie un paiement.
2. Django crée une transaction dans sa base de données.
3. Django transmet la demande à FedaPay.
4. L'élève effectue son paiement.
5. FedaPay transmet un événement au webhook.
6. Django reçoit la notification.
7. Django récupère la transaction auprès de l'API FedaPay.
8. Le serveur vérifie son statut réel.
9. Si le paiement est confirmé, la transaction est mise à jour.
10. Le plan correspondant est activé.
11. L'accès pédagogique est débloqué.

**Point de sécurité essentiel :**

Ne jamais considérer le contenu d'un webhook comme une preuve suffisante de paiement.

La vérification doit être réalisée côté serveur, en interrogeant directement FedaPay.

Le projet prévoit déjà cette logique de relecture de la transaction auprès de l'API FedaPay. Il faut impérativement la conserver.

Vérifier également :

- Que le montant correspond à celui attendu.
- Que la devise est correcte.
- Que l'identifiant de transaction correspond à celui créé initialement.
- Que la transaction appartient bien à l'élève concerné.
- Que la transaction n'a pas déjà été traitée.
- Que la confirmation ne peut pas être répétée pour débloquer plusieurs fois le même avantage.

#### **7.6. Idempotence des paiements**

Une transaction peut générer plusieurs notifications.

Par exemple :

- Une notification initiale.
- Une nouvelle notification après un délai.
- Une notification reçue après une interruption réseau.
- Un callback suivi d'un webhook.

Le traitement doit donc être idempotent.

Cela signifie qu'une même transaction ne doit produire qu'un seul effet métier, même si la notification est reçue plusieurs fois.

Il faut vérifier que :

- Une transaction confirmée ne peut pas être confirmée une seconde fois avec des effets supplémentaires.
- Un paiement ne peut pas débloquer plusieurs abonnements involontairement.
- Une transaction déjà traitée conserve son état cohérent.
- Les notifications répétées sont correctement journalisées.

Les contrôles d'unicité doivent être effectués au niveau de la base de données lorsque cela est pertinent, et pas uniquement dans le code Python.

#### **7.7. KkiaPay et Flutterwave**

Ces deux prestataires sont conservés dans le dépôt pour assurer la compatibilité avec les anciennes transactions.

Ils ne doivent plus apparaître parmi les moyens de paiement proposés lors d'une nouvelle souscription.

Il faut donc distinguer :

- La possibilité de retrouver une ancienne transaction.
- La possibilité de vérifier son statut.
- La possibilité de créer un nouveau paiement.

Les deux premiers comportements doivent rester fonctionnels si des transactions historiques sont encore en cours de traitement.

Le troisième doit être désactivé pour les nouveaux paiements.

Il ne faut pas supprimer leurs anciennes variables ou dépendances sans avoir vérifié qu'elles ne sont plus nécessaires à la réconciliation.

#### **7.8. Configuration des e-mails SMTP**

Les e-mails sont notamment utilisés pour :

- La confirmation d'inscription.
- La confirmation de paiement.
- Les notifications importantes.
- Les communications liées aux comptes.
- Les éventuelles procédures de réinitialisation du mot de passe.

Variables :

```env
EMAIL_BACKEND=<BACKEND_SMTP>
EMAIL_HOST=<SERVEUR_SMTP>
EMAIL_PORT=<PORT_SMTP>
EMAIL_HOST_USER=<UTILISATEUR_SMTP>
EMAIL_HOST_PASSWORD=<MOT_DE_PASSE_SMTP>
DEFAULT_FROM_EMAIL=<ADRESSE_EXPEDITEUR>
```

Exemple de configuration :

```env
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.example.com
EMAIL_PORT=587
EMAIL_HOST_USER=noreply@ecampus-bbt.com
EMAIL_HOST_PASSWORD=<MOT_DE_PASSE>
DEFAULT_FROM_EMAIL=eCampus BBT <noreply@ecampus-bbt.com>
```

Cet exemple utilise un serveur SMTP fictif.

Le fournisseur doit fournir les paramètres exacts.

Pour un SMTP avec STARTTLS :

```python
EMAIL_USE_TLS = True
EMAIL_USE_SSL = False
```

Pour un SMTP avec SSL implicite, la configuration est différente :

```python
EMAIL_USE_TLS = False
EMAIL_USE_SSL = True
```

Ne pas activer simultanément TLS et SSL.

Vérifier également :

- La validité des identifiants.
- La disponibilité du serveur SMTP.
- Le port autorisé.
- La vérification TLS.
- L'adresse d'expédition.
- La délivrabilité des messages.
- Les éventuels enregistrements SPF, DKIM et DMARC du domaine.

Il faut enfin vérifier que l'application ne se contente pas de retourner un succès lorsque l'envoi d'un e-mail échoue.

Un paiement peut être confirmé même si le SMTP est temporairement indisponible : la confirmation de paiement ne doit pas dépendre de la réussite de l'envoi d'un e-mail.

L'e-mail pourra être renvoyé ultérieurement.

### **8. Initialisation du contenu pédagogique**

Après le déploiement technique, la base de données est opérationnelle, mais elle ne contient pas nécessairement les données pédagogiques nécessaires à l'utilisation du site.

Cette initialisation doit être effectuée depuis Django Admin.

#### **8.1. Créer le compte administrateur**

Ouvrir un shell Railway sur le service Web.

Exécuter :

```bash
python manage.py createsuperuser
```

Django demande généralement :

- Le nom d'utilisateur.
- L'adresse e-mail.
- Le mot de passe.
- La confirmation du mot de passe.

Choisir un mot de passe robuste et ne pas utiliser les identifiants d'un compte de test.

Une fois le compte créé, accéder à :

```plaintext
https://ecampus-bbt.com/admin/
```

Le rôle `admin` mentionné dans les spécifications doit être vérifié dans le code de création ou les signaux associés. `createsuperuser` ne crée pas automatiquement un rôle métier personnalisé appelé `admin`, sauf si le projet l'implémente explicitement.

#### **8.2. Créer les plans de paiement**

Dans Django Admin, accéder à la section `PaymentPlan`.

Créer les différents plans proposés par eCampus BBT.

Vérifier les champs disponibles dans le modèle :

- Nom du plan.
- Description.
- Prix.
- Durée.
- Nombre de niveaux accessibles.
- Statut actif/inactif.
- Éventuelles caractéristiques supplémentaires.

Il faut particulièrement vérifier les tarifs et les droits d'accès associés à chaque plan.

**Important :** un plan inactif ou l'absence totale de plan actif peut empêcher le formulaire d'inscription de proposer des options.

Ne pas ouvrir les inscriptions avant d'avoir créé et activé les plans nécessaires.

#### **8.3. Créer les notions pédagogiques**

Créer les notions correspondant à chaque niveau.

La numérotation doit être continue :

```plaintext
Niveau 1
  Notion 1 — order = 1
  Notion 2 — order = 2
  Notion 3 — order = 3

Niveau 2
  Notion 1 — order = 1
  Notion 2 — order = 2
  Notion 3 — order = 3

Niveau 3
  Notion 1 — order = 1
  Notion 2 — order = 2
  Notion 3 — order = 3
```

L'ordre doit être vérifié indépendamment pour chaque niveau.

Il ne faut pas avoir de séquence du type :

```plaintext
1, 2, 4, 5
```

Si le mécanisme de progression repose sur `order`, l'absence d'une position intermédiaire peut entraîner un comportement inattendu.

Vérifier aussi les relations entre les notions et leurs niveaux.

#### **8.4. Créer un quiz pour chaque notion**

C'est une étape critique.

Chaque notion doit disposer de son propre quiz.

Le quiz doit contenir :

- Un titre.
- Une description éventuelle.
- Les questions.
- Les choix de réponses.
- La bonne réponse.
- Les éventuelles explications.
- Les paramètres de validation.

Au moins un choix doit être marqué `is_correct=True` pour chaque question.

Exemple conceptuel :

```plaintext
Notion 1
│
└── Quiz
    │
    ├── Question 1
    │   ├── Choix A
    │   ├── Choix B (correct)
    │   └── Choix C
    │
    └── Question 2
        ├── Choix A (correct)
        ├── Choix B
        └── Choix C
```

Le système de progression impose la réussite du quiz pour terminer une notion.

Il en résulte deux conséquences :

1. Une notion sans quiz peut bloquer la progression.
2. Un quiz sans bonne réponse valide peut rendre la réussite impossible.

Avant d'ouvrir le site aux élèves, vérifier systématiquement que chaque notion dispose d'un quiz exploitable.

#### **8.5. Ajouter les PDF**

Depuis Django Admin, ouvrir chaque notion et ajouter le document pédagogique correspondant.

Vérifier :

- Le fichier sélectionné.
- Son nom.
- Son extension.
- Sa taille.
- Son association à la bonne notion.
- Son emplacement dans le volume.

Les fichiers doivent être enregistrés sous :

```plaintext
/data/media/
```

Après l'ajout, vérifier que le fichier existe réellement sur le volume.

#### **8.6. Ajouter les audios**

Même procédure pour les fichiers audio.

Contrôler :

- Le format du fichier.
- La taille.
- L'association à la bonne notion.
- La bonne URL.
- La lecture depuis le navigateur.
- La lecture sur iPhone.
- La possibilité de mettre en pause.
- La possibilité de reprendre.
- La possibilité de naviguer dans la piste.

Pour les audios, le test de navigation est particulièrement important.

Un lecteur qui permet de lancer un fichier mais pas de déplacer le curseur de lecture peut signaler un problème de prise en charge des requêtes HTTP Range.

#### **8.7. Contrôle final du contenu**

Avant ouverture :

| Élément     | Vérification                              |
| ----------- | ----------------------------------------- |
| PaymentPlan | Au moins un plan actif                    |
| Niveau 1    | Notions correctement ordonnées            |
| Niveau 2    | Notions correctement ordonnées            |
| Niveau 3    | Notions correctement ordonnées            |
| Quiz        | Un quiz par notion                        |
| Questions   | Questions correctement renseignées        |
| Réponses    | Au moins une bonne réponse par question   |
| PDF         | Fichier associé à chaque notion concernée |
| Audio       | Fichier associé à chaque notion concernée |

Il est recommandé de tenir un inventaire des contenus pédagogiques pour éviter les oublis.

### **9. Migration des données existantes**

Cette section concerne le cas où eCampus BBT possède déjà une base de données ou des médias sur un autre hébergement.

**Ne pas basculer directement le domaine vers Railway si l'application est déjà utilisée en production.**

Il faut préparer la migration pour éviter de perdre des données ou des paiements.

#### **9.1. Identifier les données à migrer**

Il existe deux catégories principales :

**A. Données PostgreSQL**

- Comptes utilisateurs.
- Plans de paiement.
- Transactions.
- Historique des paiements.
- Progression des élèves.
- Notions.
- Quiz.
- Questions.
- Réponses.
- Abonnements.
- Permissions.
- Autres données métier.

**B. Fichiers médias**

- PDF.
- Audios.
- Images.
- Documents.
- Pièces jointes.
- Autres fichiers enregistrés par Django.

Les deux catégories doivent être migrées séparément.

Une sauvegarde PostgreSQL ne contient pas automatiquement les fichiers du volume média.

#### **9.2. Sauvegarder l'ancienne base**

Si l'ancienne base est PostgreSQL, créer une sauvegarde.

Exemple :

```bash
pg_dump \
    --format=custom \
    --no-owner \
    --no-acl \
    --file=ecampus_backup.dump \
    "$SOURCE_DATABASE_URL"
```

Conserver cette sauvegarde dans un emplacement sécurisé.

Vérifier que le fichier existe et qu'il n'est pas vide.

Il est également conseillé de tester la restauration sur une base temporaire avant de considérer la sauvegarde comme valide.

#### **9.3. Restaurer dans Railway**

Récupérer les paramètres de connexion de la base PostgreSQL Railway.

La restauration peut être réalisée avec :

```bash
pg_restore \
    --no-owner \
    --no-acl \
    --dbname="$TARGET_DATABASE_URL" \
    ecampus_backup.dump
```

Il faut s'assurer que la base cible est dans un état compatible avec la restauration.

Ne pas lancer simultanément des migrations Django et une restauration qui remplace le schéma.

La stratégie de migration doit être choisie en fonction de l'état de l'ancienne base.

#### **9.4. Migrer les fichiers médias**

Récupérer l'ancien dossier `media/`.

Vérifier son intégrité et sa structure.

Puis transférer son contenu dans le volume Railway, sous :

```plaintext
/data/media/
```

Le transfert peut être réalisé via le Railway CLI ou un autre mécanisme sécurisé.

Railway fournit notamment des commandes de gestion des fichiers de volumes :

```bash
railway volume browse /
```

Et des commandes de transfert :

```bash
railway volume files upload ./archive.tar /archive.tar
```

La commande exacte dépend de la version du CLI et du chemin de destination souhaité.

Attention : il faut ensuite extraire l'archive dans le répertoire média approprié, et vérifier les permissions ainsi que la structure des dossiers.

Documentation : [Gestion des fichiers de volumes](https://docs.railway.com/volumes?utm_source=chatgpt.com).

#### **9.5. Vérifier la cohérence après migration**

Après restauration :

- Vérifier le nombre d'utilisateurs.
- Vérifier les transactions.
- Vérifier les abonnements actifs.
- Vérifier les relations entre les modèles.
- Vérifier la progression des élèves.
- Vérifier les fichiers associés aux objets Django.
- Vérifier que les fichiers physiques existent.
- Vérifier les URL des médias.

Un enregistrement en base de données peut parfaitement exister alors que le fichier correspondant est absent du volume.

Il faut donc vérifier les deux.

#### **9.6. Basculement de production**

Une fois la migration validée :

1. Mettre l'ancienne application en maintenance ou suspendre les écritures.
2. Effectuer une dernière sauvegarde PostgreSQL.
3. Effectuer une dernière synchronisation des médias.
4. Restaurer les dernières données sur Railway.
5. Effectuer les contrôles fonctionnels.
6. Vérifier les paiements.
7. Basculer le domaine vers Railway.
8. Surveiller les logs et les premières transactions.
9. Conserver l'ancien hébergement en état de retour arrière pendant une période définie.

Ne pas laisser les deux versions accepter simultanément des inscriptions ou des paiements sur des bases distinctes : cela créerait des divergences difficiles à réconcilier.

### **10. Création du service de housekeeping**

Le projet prévoit une commande Django :

```bash
python manage.py payments_housekeeping
```

Cette commande doit être exécutée périodiquement pour traiter les opérations de maintenance liées aux paiements.

Plutôt que de faire tourner un processus permanent, on utilisera les tâches Cron natives de Railway.

#### **10.1. Créer un deuxième service**

Depuis le canvas du projet :

1. Ajouter un nouveau service.
2. Sélectionner le même dépôt GitHub que le service Web.
3. Configurer le même répertoire racine.
4. Nommer le service `eCampus-BBT-Housekeeping`.
5. Vérifier que les dépendances Python sont installées.
6. Ne pas lui attribuer de domaine public.

Ce service ne doit pas recevoir de trafic HTTP.

Il doit uniquement exécuter une commande Django puis se terminer.

#### **10.2. Configurer la commande de démarrage**

Dans les paramètres du service :

```bash
python manage.py payments_housekeeping
```

Ne pas ajouter Gunicorn.

Ne pas lancer un serveur Web.

La commande doit terminer son exécution et rendre le contrôle à Railway.

#### **10.3. Configurer les variables d'environnement**

Le service Housekeeping doit disposer des variables nécessaires à son fonctionnement.

Configuration minimale :

```env
DATABASE_URL=${{Postgres.DATABASE_URL}}
DJANGO_SECRET_KEY=${{eCampus-BBT-Web.DJANGO_SECRET_KEY}}
FEDAPAY_SECRET_KEY=${{eCampus-BBT-Web.FEDAPAY_SECRET_KEY}}
FEDAPAY_ENVIRONMENT=${{eCampus-BBT-Web.FEDAPAY_ENVIRONMENT}}
```

Si les transactions historiques nécessitent encore des vérifications auprès de KkiaPay ou Flutterwave, ajouter leurs clés correspondantes.

Il faut également reproduire les variables Django indispensables au chargement de `settings.py`, notamment celles utilisées pour la configuration de l'environnement, des hôtes ou des paramètres personnalisés.

Attention : une variable n'est pas automatiquement disponible dans un autre service simplement parce qu'elle existe dans le service Web. Il faut la partager ou créer une référence explicite.

Les noms utilisés dans les références doivent correspondre aux noms réels des services.

#### **10.4. Configurer le calendrier Cron**

Dans les paramètres du service :

1. Accéder à la section Deploy.
2. Trouver `Cron Schedule`.
3. Saisir :

```plaintext
*/15 * * * *
```

Cela signifie que la commande doit être exécutée toutes les 15 minutes.

Le fuseau horaire utilisé est UTC.

Le Bénin étant en UTC+1, les exécutions correspondent aux minutes suivantes en heure locale :

| UTC   | Heure au Bénin     |
| ----- | ------------------ |
| 00:00 | 01:00              |
| 00:15 | 01:15              |
| 00:30 | 01:30              |
| 00:45 | 01:45              |
| 12:00 | 13:00              |
| 23:45 | 00:45 le lendemain |

Railway impose un intervalle minimal de cinq minutes entre deux exécutions planifiées. Le calendrier de quinze minutes est donc compatible.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://docs.railway.com\&sz=32)

Railway Docs



#### **10.5. Vérifier le fonctionnement du service**

Après le premier déploiement :

1. Lancer manuellement la commande si nécessaire.
2. Consulter les logs.
3. Vérifier qu'elle se termine sans erreur.
4. Attendre la prochaine exécution programmée.
5. Vérifier que Railway marque l'exécution comme terminée.
6. Contrôler les transactions traitées.

Il faut particulièrement surveiller les erreurs de connexion à PostgreSQL et les erreurs de communication avec FedaPay.

#### **10.6. Précautions concernant les tâches périodiques**

La commande doit être conçue pour :

- Identifier les transactions à traiter.
- Ne traiter que les transactions concernées.
- Vérifier leur statut auprès du fournisseur.
- Ne pas confirmer arbitrairement les paiements.
- Éviter les traitements en double.
- Enregistrer les erreurs.
- Fermer correctement les connexions.
- Terminer son exécution.

Une tâche Cron peut être exécutée de nouveau après un incident ou une relance. La commande doit donc être idempotente.

Si le traitement est interrompu au milieu d'une série de transactions, sa prochaine exécution doit pouvoir reprendre sans corrompre les données.

#### **10.7. Attention à la durée d'exécution**

Railway ne garantit pas une exécution à la seconde près. Une tâche programmée peut démarrer avec un léger décalage.

Il faut donc éviter de construire une logique métier qui dépend d'une exécution exactement à 10:15:00.

La commande doit se baser sur l'état réel des transactions et leurs dates d'expiration, plutôt que sur le nombre d'exécutions Cron.

Documentation : [Railway Cron Jobs](https://docs.railway.com/cron-jobs?utm_source=chatgpt.com).

### **11. Sauvegardes et stratégie de récupération**

La mise en production ne doit pas être considérée comme terminée tant que les mécanismes de sauvegarde et de restauration n'ont pas été vérifiés.

Il existe deux catégories de données à protéger.

#### **11.1. Sauvegarder PostgreSQL**

La base contient les informations critiques de l'application :

- Comptes élèves.
- Transactions.
- Abonnements.
- Progression.
- Plans.
- Notions.
- Quiz.
- Résultats.
- Relations entre les objets.

Une perte de cette base peut rendre le service inutilisable.

Il faut mettre en place des sauvegardes régulières.

Possibilités :

- Sauvegardes proposées par Railway selon le plan et la configuration.
- Export PostgreSQL périodique.
- Sauvegardes indépendantes dans un espace sécurisé.

Attention : ne pas supposer que les sauvegardes automatiques sont activées sur le plan Hobby.

Les calendriers de sauvegarde automatiques des bases Railway sont notamment activés par défaut pour les nouvelles bases créées sur Pro et Enterprise, et doivent être configurés séparément dans d'autres cas.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://docs.railway.com\&sz=32)

Railway Docs



#### **11.2. Sauvegarder le volume média**

Le volume contient :

- PDF.
- Audios.
- Images.
- Documents.
- Autres fichiers téléversés.

Une sauvegarde PostgreSQL ne protège pas ces fichiers.

Il faut donc configurer des sauvegardes indépendantes du volume.

Railway propose des sauvegardes de volumes :

- Quotidiennes.
- Hebdomadaires.
- Mensuelles.

Les durées de conservation documentées sont respectivement de 6, 27 et 89 jours. Leur disponibilité et leur facturation dépendent du plan.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://docs.railway.com\&sz=32)

Railway Docs



Pour eCampus BBT, une sauvegarde quotidienne des médias serait souhaitable si elle est disponible dans le plan retenu.

#### **11.3. Prévoir une sauvegarde indépendante**

Même si Railway propose des sauvegardes intégrées, il est préférable de ne pas dépendre exclusivement d'un seul fournisseur.

Une stratégie plus robuste consiste à :

1. Exporter périodiquement PostgreSQL.
2. Archiver le dossier média.
3. Chiffrer les archives contenant des données sensibles.
4. Stocker les sauvegardes dans un emplacement indépendant.
5. Vérifier périodiquement leur intégrité.
6. Tester leur restauration.

Il ne faut pas confondre une sauvegarde réussie avec une restauration fonctionnelle.

#### **11.4. Définir une procédure de restauration**

En cas de perte de données :

**Pour PostgreSQL :**

1. Identifier la dernière sauvegarde valide.
2. Créer une base de restauration.
3. Restaurer les données.
4. Vérifier les relations et les enregistrements.
5. Tester les opérations Django.
6. Basculer l'application vers la base restaurée.

**Pour les médias :**

1. Identifier l'archive ou le snapshot valide.
2. Restaurer le contenu sur le volume.
3. Vérifier les permissions.
4. Vérifier les chemins.
5. Vérifier les fichiers associés aux enregistrements Django.
6. Tester les PDF et les audios.

Les deux restaurations doivent correspondre à des points temporels cohérents.

Par exemple, restaurer une base du lundi avec un volume du vendredi pourrait entraîner des incohérences entre les références de fichiers et les fichiers disponibles.

### **12. Sécurité de la production**

La sécurité doit être vérifiée avant d'ouvrir les inscriptions.

#### **12.1. Paramètres Django**

Contrôler :

```python
DEBUG = False
```

Et :

- Une `SECRET_KEY` unique.
- `ALLOWED_HOSTS` correctement renseigné.
- `CSRF_TRUSTED_ORIGINS` correctement renseigné.
- Les cookies de session sécurisés.
- Les cookies CSRF sécurisés.
- Les redirections HTTPS.
- Les en-têtes de sécurité.
- Les permissions d'administration.

Exécuter :

```bash
python manage.py check --deploy
```

Corriger les avertissements importants.

#### **12.2. Protection de Django Admin**

L'administration permet de modifier :

- Les plans de paiement.
- Les notions.
- Les quiz.
- Les fichiers.
- Les comptes.
- Les transactions.

Il faut donc limiter son accès.

Recommandations :

- Utiliser un mot de passe robuste.
- Limiter les comptes superutilisateurs.
- Ne pas partager un compte administrateur.
- Retirer les permissions inutiles.
- Vérifier les permissions personnalisées.
- Contrôler les tentatives de connexion.
- Prévoir une protection contre les attaques par force brute.

Le rôle `admin` de l'application ne doit pas être confondu avec le statut `is_staff` ou `is_superuser` de Django.

#### **12.3. Protection des fichiers pédagogiques**

Il faut déterminer si les PDF et audios sont publics ou réservés aux élèves ayant souscrit un abonnement.

Si les fichiers sont payants ou soumis à des droits d'accès, il ne suffit pas de cacher leurs liens dans l'interface.

Le serveur doit vérifier les droits d'accès avant de transmettre les fichiers.

Par exemple :

1. L'élève demande un PDF.
2. Django identifie l'utilisateur connecté.
3. Django vérifie son abonnement.
4. Django vérifie que la notion est accessible.
5. Si l'accès est autorisé, Django transmet le document.
6. Sinon, Django refuse l'accès.

Il faut éviter de servir directement les fichiers privés par une URL statique accessible à tout le monde.

Pour les fichiers audio, la gestion des requêtes Range doit également respecter les autorisations d'accès.

#### **12.4. Protection des secrets**

Les clés suivantes doivent rester confidentielles :

- `DJANGO_SECRET_KEY`.
- `FEDAPAY_SECRET_KEY`.
- `EMAIL_HOST_PASSWORD`.
- Clés historiques KkiaPay.
- Clés historiques Flutterwave.

Ne pas les écrire dans :

- Le dépôt GitHub.
- Les fichiers de logs.
- Les messages d'erreur exposés aux utilisateurs.
- Les réponses API.
- Les captures d'écran publiques.

Utiliser les variables Railway.

#### **12.5. Protection des webhooks**

Le webhook FedaPay doit être accessible publiquement, mais son traitement doit être sécurisé.

Il faut :

- Vérifier les données de transaction.
- Interroger l'API du prestataire.
- Contrôler le montant.
- Contrôler la devise.
- Contrôler l'identifiant.
- Contrôler le statut.
- Éviter les confirmations répétées.
- Journaliser les événements.
- Éviter d'exposer des secrets dans les logs.

Ne pas désactiver CSRF globalement pour faciliter les webhooks.

Si une exemption CSRF est nécessaire sur cette route, elle doit être strictement limitée à la vue du webhook, et remplacée par les mécanismes d'authentification et de vérification appropriés.

#### **12.6. Rate limiting**

Le projet utilise actuellement un cache local pour le rate limiting.

Cette solution présente une limite importante avec plusieurs workers.

Chaque worker peut avoir son propre cache.

Ainsi, un utilisateur peut théoriquement bénéficier d'un quota distinct selon le worker qui reçoit sa requête.

Avec deux workers, les limites peuvent donc être moins strictes que prévu.

Pour le moment, cela peut convenir à une protection élémentaire.

Pour une limite réellement partagée, il faudra utiliser un backend de cache centralisé, par exemple Redis.

Il faudra également vérifier si le cache actuel est persistant ou s'il disparaît au redémarrage.

### **13. Vérifications fonctionnelles avant ouverture**

Une fois les services démarrés, il faut procéder à une série de tests réels.

Je recommande de ne pas ouvrir immédiatement le site aux élèves.

Il faut d'abord utiliser un compte de test et effectuer un parcours complet.

#### **13.1. Vérification de disponibilité**

Ouvrir :

```plaintext
https://ecampus-bbt.com/healthz/
```

Résultat attendu :

```plaintext
ok
```

Le code HTTP doit être 200.

Vérifier ensuite la page d'accueil et les principales pages publiques.

#### **13.2. Test d'inscription**

1. Accéder à la page d'inscription.
2. Vérifier que les plans sont affichés.
3. Sélectionner un plan.
4. Renseigner les informations nécessaires.
5. Soumettre le formulaire.
6. Vérifier que le compte est créé.
7. Vérifier qu'aucune donnée incohérente n'est enregistrée.

Contrôler également le comportement en cas de doublon d'adresse e-mail ou de données invalides.

#### **13.3. Test de paiement MTN**

1. Ouvrir le compte élève.
2. Choisir le paiement MTN.
3. Vérifier le numéro affiché.
4. Effectuer un dépôt de test réel si possible.
5. Transmettre la preuve à l'administrateur.
6. Vérifier la transaction.
7. Confirmer le paiement.
8. Vérifier le déverrouillage de l'accès.
9. Vérifier l'envoi de l'e-mail.

#### **13.4. Test de paiement Moov**

Reproduire le même parcours avec Moov Money.

Il faut vérifier que le moyen de paiement est correctement identifié et que la transaction est associée au bon compte élève.

#### **13.5. Test FedaPay Sandbox**

Effectuer un paiement avec les moyens de test fournis par FedaPay.

Vérifier :

- La création de la transaction.
- La redirection vers le paiement.
- Le retour vers le site.
- La réception du webhook.
- La vérification côté serveur.
- La mise à jour du statut.
- Le déverrouillage du plan.
- La notification par e-mail.

Tester aussi les cas d'échec et d'annulation.

Un paiement échoué ne doit jamais débloquer un abonnement.

#### **13.6. Test des paiements répétés**

Simuler ou provoquer plusieurs notifications pour une même transaction.

Vérifier que le système :

- Ne crée pas plusieurs confirmations.
- Ne débloque pas plusieurs fois les mêmes avantages.
- Ne crée pas plusieurs abonnements involontaires.
- Conserve un historique cohérent.

Tester également une notification reçue après une transaction déjà confirmée.

#### **13.7. Test de progression pédagogique**

Avec un compte élève de test :

1. Se connecter.
2. Accéder à la première notion autorisée.
3. Ouvrir le PDF.
4. Écouter l'audio.
5. Répondre au quiz.
6. Échouer volontairement au quiz.
7. Vérifier que la progression n'est pas validée.
8. Recommencer et réussir le quiz.
9. Vérifier que la notion est terminée.
10. Vérifier le déblocage de la notion suivante.

Vérifier également qu'un élève ne peut pas accéder directement à une notion verrouillée en saisissant son URL.

#### **13.8. Test des PDF**

Tester :

- Un PDF de petite taille.
- Un PDF de taille plus importante.
- Un fichier avec un nom contenant des espaces.
- Un fichier avec des caractères accentués.
- Un fichier absent ou supprimé.
- Un fichier auquel l'élève n'a pas droit.

#### **13.9. Test des audios**

Tester :

- Le démarrage de la lecture.
- La mise en pause.
- La reprise.
- La navigation dans la piste.
- Le chargement après actualisation.
- La lecture sur Android.
- La lecture sur iPhone.
- Le comportement sur une connexion lente.

Le test de navigation dans l'audio est obligatoire.

#### **13.10. Test de persistance**

C'est l'un des tests les plus importants.

Procédure :

1. Ajouter un PDF depuis Django Admin.
2. Ajouter un audio.
3. Vérifier que les deux fichiers sont accessibles.
4. Redémarrer le service Web.
5. Vérifier que les deux fichiers sont toujours présents.
6. Déclencher un nouveau déploiement.
7. Vérifier à nouveau leur présence.
8. Vérifier que les URL enregistrées dans PostgreSQL fonctionnent toujours.

Si les fichiers disparaissent après un redéploiement, le volume n'est probablement pas correctement monté ou le backend de stockage n'utilise pas le bon chemin.

#### **13.11. Test des e-mails**

Effectuer une inscription de test.

Vérifier :

- La réception de l'e-mail.
- L'adresse d'expédition.
- Le sujet.
- Le contenu.
- Les liens.
- L'affichage sur mobile.
- L'arrivée dans la boîte de réception plutôt que dans les spams.

#### **13.12. Test du housekeeping**

Vérifier que la commande :

```bash
python manage.py payments_housekeeping
```

fonctionne indépendamment du service Web.

Puis attendre une exécution Cron et vérifier les logs.

#### **13.13. Test de charge élémentaire**

Avant l'ouverture, simuler plusieurs utilisateurs simultanés.

Surveiller :

- La mémoire consommée.
- Le CPU.
- Le nombre de connexions PostgreSQL.
- Les temps de réponse.
- Les erreurs 500.
- Les délais de traitement des requêtes.
- La capacité des deux workers.

Il ne s'agit pas de chercher immédiatement à supporter des centaines d'utilisateurs, mais d'identifier les problèmes de configuration les plus évidents.

### **14. Surveillance et maintenance après déploiement**

Une fois eCampus BBT en production, il faut surveiller le fonctionnement des services.

#### **14.1. Surveiller les logs du service Web**

Dans Railway :

`eCampus-BBT-Web → Logs`

Surveiller notamment :

- Les erreurs Django.
- Les erreurs PostgreSQL.
- Les erreurs Gunicorn.
- Les erreurs d'authentification.
- Les erreurs de stockage.
- Les erreurs de paiement.
- Les erreurs SMTP.

Les logs doivent fournir suffisamment d'informations pour identifier une erreur sans exposer les secrets ou les données personnelles.

#### **14.2. Surveiller les paiements**

Accorder une attention particulière aux messages :

```plaintext
Payment ... NOT confirmed
```

Et :

```plaintext
replay refused
```

Ces messages doivent être interprétés dans leur contexte.

Un paiement non confirmé n'est pas nécessairement une erreur : il peut s'agir d'un paiement abandonné ou en attente.

En revanche, une série de paiements non confirmés alors que les élèves déclarent avoir payé peut indiquer un problème d'intégration.

De même, un refus de rejeu peut être un comportement normal de protection contre les doublons.

Il faut distinguer les événements normaux des anomalies réelles.

#### **14.3. Surveiller le volume**

Contrôler régulièrement :

- L'espace occupé.
- La croissance des médias.
- Les fichiers inutilisés.
- Les éventuels doublons.
- Les fichiers trop volumineux.

Sur le plan Hobby, la limite de volume est de 5 Go.

Il faut anticiper son remplissage.

Un volume saturé peut empêcher les élèves d'envoyer de nouveaux fichiers ou l'administrateur d'ajouter du contenu.

#### **14.4. Surveiller PostgreSQL**

Contrôler :

- La taille de la base.
- Les connexions.
- Les erreurs SQL.
- Les requêtes lentes.
- Les éventuels verrous.
- La croissance des tables.
- Les sauvegardes.

Éviter de multiplier inutilement les connexions depuis Gunicorn et les tâches périodiques.

#### **14.5. Procédure de mise à jour**

Pour publier une nouvelle version :

1. Effectuer les modifications dans une branche de développement.
2. Tester localement.
3. Vérifier les migrations.
4. Vérifier les dépendances.
5. Pousser les modifications sur GitHub.
6. Déclencher le déploiement.
7. Consulter les logs du build.
8. Vérifier les migrations.
9. Vérifier le healthcheck.
10. Tester les fonctionnalités essentielles.

Pour une modification importante de la base, réaliser une sauvegarde avant le déploiement.

Ne jamais supprimer une colonne ou un modèle encore utilisé par l'ancienne version de l'application sans plan de migration approprié.

### **15. Estimation du coût mensuel**

Le budget cible est de 5 à 10 $/mois.

Railway utilise une facturation basée sur la consommation réelle des ressources.

Le plan Hobby coûte 5 $ minimum par mois et inclut 5 $ de consommation. Au-delà, les ressources supplémentaires sont facturées.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://docs.railway.com\&sz=32)

Railway Docs+1



Tarifs de référence :

| Ressource        | Prix               |
| ---------------- | ------------------ |
| CPU              | 20 $ / vCPU / mois |
| RAM              | 10 $ / Go / mois   |
| Stockage volume  | 0,15 $ / Go / mois |
| Trafic sortant   | 0,05 $ / Go        |
| Abonnement Hobby | 5 $ minimum        |

Les tarifs sont proportionnels au temps et à la consommation pour les ressources concernées.

#### **15.1. Exemple de budget**

Voici un scénario purement illustratif, pas une prédiction de consommation :

| Poste          | Hypothèse           | Coût      |
| -------------- | ------------------- | --------- |
| CPU Web        | 0,05 vCPU moyen     | 1,00 $    |
| RAM Web        | 0,25 Go             | 2,50 $    |
| Stockage média | 2 Go                | 0,30 $    |
| PostgreSQL     | Petite consommation | À mesurer |
| Trafic sortant | 5 Go                | 0,25 $    |
| Housekeeping   | Faible consommation | À mesurer |

Le montant final dépendra surtout de la mémoire et du CPU utilisés en continu par les services.

La somme de ces ressources est imputée au crédit inclus dans l'abonnement Hobby, puis facturée au-delà.

#### **15.2. Attention aux fichiers audio et PDF**

Le stockage n'est pas le seul coût lié aux médias.

Le trafic sortant est également facturé.

Par exemple, si les élèves téléchargent plusieurs dizaines de gigaoctets de PDF et d'audio par mois, le coût du trafic peut devenir supérieur à celui du stockage.

Il faudra donc surveiller les volumes de téléchargement.

#### **15.3. Contrôler les dépenses**

Dans Railway :

1. Ouvrir les paramètres du workspace.
2. Accéder à la facturation et à l'utilisation.
3. Vérifier la consommation par service.
4. Définir des limites de dépenses et des alertes si disponibles.
5. Contrôler régulièrement les tendances.

Ne pas considérer les 5 $ comme un forfait illimité.

Documentation : [Tarification Railway](https://docs.railway.com/pricing?utm_source=chatgpt.com) et [Comprendre sa facture](https://docs.railway.com/pricing/understanding-your-bill?utm_source=chatgpt.com).

### **16. Procédure de dépannage**

Cette section permet d'identifier rapidement les problèmes les plus susceptibles de survenir pendant le déploiement.

| Problème                          | Cause possible                              | Vérification / Solution                      |
| --------------------------------- | ------------------------------------------- | -------------------------------------------- |
| `Application failed to respond`   | Mauvais port ou mauvaise commande Start     | Vérifier `$PORT` et Gunicorn                 |
| `ModuleNotFoundError`             | Dépendance manquante                        | Vérifier `requirements.txt`                  |
| `No module named config`          | Mauvais répertoire racine                   | Vérifier le Root Directory et le module WSGI |
| `DisallowedHost`                  | Domaine absent des hôtes autorisés          | Corriger `DJANGO_ALLOWED_HOSTS`              |
| Erreur CSRF 403                   | Origine HTTPS non autorisée                 | Vérifier `CSRF_TRUSTED_ORIGINS`              |
| `OperationalError`                | PostgreSQL inaccessible                     | Vérifier `DATABASE_URL`                      |
| `relation does not exist`         | Migration non exécutée                      | Vérifier les migrations                      |
| CSS absent                        | `collectstatic` ou WhiteNoise mal configuré | Vérifier les fichiers statiques              |
| PDF introuvable                   | Mauvais `MEDIA_ROOT`                        | Vérifier `/data/media`                       |
| Médias perdus après redéploiement | Volume mal monté                            | Vérifier le point de montage                 |
| Audio non navigable               | Requêtes HTTP Range non prises en charge    | Vérifier les réponses HTTP                   |
| Paiement non confirmé             | Webhook ou vérification API en échec        | Examiner les logs FedaPay                    |
| E-mail non reçu                   | Configuration SMTP incorrecte               | Vérifier les identifiants et le port         |
| Cron non exécuté                  | Schedule ou configuration incorrecte        | Vérifier le service Housekeeping             |
| `Permission denied`               | Permissions du répertoire                   | Vérifier les droits d'écriture du volume     |

#### **16.1. Erreur de connexion PostgreSQL**

Vérifier :

```bash
python manage.py check --database default
```

Puis :

```bash
python manage.py showmigrations
```

Si les commandes échouent, vérifier :

- La référence `${{Postgres.DATABASE_URL}}`.
- Le nom du service PostgreSQL.
- L'existence de la variable `DATABASE_URL`.
- La configuration Django.
- Le driver PostgreSQL.

#### **16.2. Erreur de stockage média**

Vérifier les variables :

```env
MEDIA_ROOT=/data/media
```

Puis, depuis le shell du service :

```bash
echo "$MEDIA_ROOT"
```

Vérifier le montage :

```bash
echo "$RAILWAY_VOLUME_MOUNT_PATH"
```

Résultat attendu :

```plaintext
/data
```

Vérifier l'existence du dossier :

```bash
ls -lah /data
```

Et :

```bash
ls -lah /data/media
```

Si le dossier n'existe pas, vérifier le montage et les permissions avant de tenter de créer manuellement le répertoire.

#### **16.3. Erreur de migration**

Exécuter :

```bash
python manage.py showmigrations
```

Puis examiner les migrations en attente.

Ne jamais supprimer directement des migrations de production pour contourner un problème.

Avant toute correction manuelle, sauvegarder la base et comprendre l'état réel du schéma.

#### **16.4. Erreur de paiement**

Pour chaque transaction problématique, examiner :

- L'identifiant de la transaction.
- Le statut enregistré dans Django.
- Le statut réel chez FedaPay.
- Les événements reçus.
- Les réponses de l'API.
- Les logs du webhook.
- Les logs du housekeeping.

Ne jamais modifier directement le statut d'une transaction en base uniquement pour faire disparaître une erreur.

Une correction manuelle doit correspondre à une vérification réelle du paiement.

### **17. Checklist finale de mise en production**

Voici la liste de contrôle à suivre avant d'annoncer officiellement l'ouverture d'eCampus BBT.

**Progression de la mise en production**

# **0/55**

0 % des vérifications terminées

**1. Infrastructure Railway**

Projet Railway créé

Dépôt GitHub connecté

Service eCampus-BBT-Web créé

Service PostgreSQL créé

Référence DATABASE_URL configurée

Volume persistant créé et monté sur /data

Service Housekeeping créé

Domaine public généré

Commandes Build et Start configurées

Healthcheck /healthz/ configuré

**2. Configuration Django**

DEBUG désactivé

SECRET_KEY forte configurée

ALLOWED_HOSTS vérifié

CSRF_TRUSTED_ORIGINS vérifié

MEDIA_ROOT configuré

STATIC_ROOT configuré

Gunicorn opérationnel

Collectstatic fonctionnel

Migrations appliquées

Check --deploy vérifié

**3. Paiements et notifications**

Numéro MTN configuré

Numéro Moov configuré

Contact WhatsApp configuré

Clé FedaPay configurée

Webhook FedaPay enregistré

Paiement Sandbox testé

Idempotence vérifiée

SMTP configuré

E-mail de confirmation reçu

Anciennes transactions compatibles

**4. Contenu pédagogique**

Compte superutilisateur créé

PaymentPlan créé et activé

Niveaux créés

Notions ordonnées sans trou

Quiz créé pour chaque notion

Questions et bonnes réponses vérifiées

PDF ajoutés

Audios ajoutés

**5. Tests et sécurité**

Inscription test réussie

Paiement test réussi

Déblocage de la première notion

Progression pédagogique vérifiée

Accès aux notions verrouillées protégé

PDF accessibles

Audio navigable sur iPhone

Persistance après redéploiement vérifiée

Rate limiting vérifié

Logs contrôlés

**6. Maintenance et sauvegardes**

Cron toutes les 15 minutes configuré

Housekeeping testé

Sauvegarde PostgreSQL configurée

Sauvegarde du volume configurée

Restauration testée

Surveillance de la consommation activée

Procédure de retour arrière préparée

0 éléments validés sur 55

Réinitialiser

## **18. Points techniques à valider spécifiquement dans le dépôt eCampus BBT**

Le guide précédent décrit l'infrastructure cible. Il reste cependant des points qui ne peuvent pas être garantis sans examiner le code du projet.

Je les considère comme des vérifications obligatoires avant le premier déploiement.

| Élément                 | Ce qu'il faut examiner                          |
| ----------------------- | ----------------------------------------------- |
| `settings.py`           | Lecture effective des variables Railway         |
| `DATABASES`             | Prise en charge réelle de `DATABASE_URL`        |
| `STORAGES`              | Backend média et backend statique               |
| `urls.py`               | Route `/healthz/` et routes média               |
| `wsgi.py`               | Existence de `config.wsgi:application`          |
| `build.sh`              | Installation et collecte des fichiers statiques |
| `payments_housekeeping` | Existence et comportement de la commande        |
| Webhook FedaPay         | Vérification réelle auprès de l'API             |
| Progression             | Blocage et déblocage selon la réussite du quiz  |
| Permissions             | Protection des PDF et audios payants            |
| SMTP                    | Gestion des échecs d'envoi                      |
| Rate limiting           | Partage ou non du cache entre workers           |

Deux corrections importantes à retenir par rapport au plan initial :

1. **Railway ne configure pas automatiquement les paramètres Django&#x20;**`ALLOWED_HOSTS`**&#x20;et&#x20;**`CSRF_TRUSTED_ORIGINS`**.** Il faut que le code du projet les construise explicitement à partir des variables.
2. `DATABASE_URL`**&#x20;n'est pas automatiquement interprété par Django.** Il faut vérifier le mécanisme de connexion existant.

## **19. Recommandation finale pour eCampus BBT**

Je conserverais cette architecture pour le lancement :

**Configuration de départ**

Recommandée

| Élément            | Configuration                     |
| ------------------ | --------------------------------- |
| Hébergeur          | Railway Hobby                     |
| Application        | Django                            |
| Serveur            | Gunicorn                          |
| Workers            | 2                                 |
| Base de données    | PostgreSQL                        |
| Stockage           | Volume `/data`                    |
| Médias             | `/data/media`                     |
| Statique           | WhiteNoise si compatible          |
| Tâches périodiques | Railway Cron                      |
| Fréquence          | 15 minutes                        |
| Domaine            | Railway puis domaine personnalisé |
| Paiement carte     | FedaPay                           |
| Paiement mobile    | MTN / Moov manuel                 |
| E-mails            | SMTP                              |
| Réplicas Web       | 1                                 |

**Budget**

# **5–10 $ / mois**

Objectif budgétaire, à confirmer avec la consommation réelle de Django, PostgreSQL, des médias et du trafic.

Je ne chercherais pas à ajouter Redis, un stockage externe ou d'autres services dès le départ. L'architecture est suffisamment simple pour commencer ainsi.

En revanche, je ne ferais aucun compromis sur trois points :

- La persistance et la sauvegarde des médias.
- La vérification serveur des paiements.
- La protection des contenus pédagogiques payants.

**Mon conseil pour l'ordre d'exécution :** déployer d'abord Django et PostgreSQL, vérifier le fonctionnement de la base, ajouter le volume et tester les médias, puis intégrer les paiements et le housekeeping. Enfin, effectuer le parcours complet d'un élève avant l'ouverture.

C'est le moyen le plus simple de diagnostiquer les éventuels problèmes sans mélanger les erreurs d'infrastructure, de configuration Django et de logique métier.

**Documentation officielle à conserver comme référence :**

- [Railway — Tarification](https://docs.railway.com/pricing?utm_source=chatgpt.com)
- [Railway — Volumes persistants](https://docs.railway.com/volumes?utm_source=chatgpt.com)
- [Railway — Sauvegardes](https://docs.railway.com/volumes/backups?utm_source=chatgpt.com)
- [Railway — PostgreSQL](https://docs.railway.com/databases/postgresql?utm_source=chatgpt.com)
- [Railway — Cron Jobs](https://docs.railway.com/cron-jobs?utm_source=chatgpt.com)
- [Railway — Healthchecks](https://docs.railway.com/deployments/healthchecks?utm_source=chatgpt.com)
- [Railway — Variables d'environnement](https://docs.railway.com/variables?utm_source=chatgpt.com)
- [Railway — Domaines et HTTPS](https://docs.railway.com/networking/domains/working-with-domains?utm_source=chatgpt.com)