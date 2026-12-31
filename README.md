# MovieGo API

API Django REST pour MovieGo. Le schema du MCD est reparti entre `accounts` (utilisateurs) et `Movie` (cinemas, films, seances et operations associees).

## Demarrage

```powershell
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Le fichier `.env` local peut rester sur `DB_ENGINE=sqlite`. Pour le reseau local, Django ecoute sur toutes les interfaces avec `python manage.py runserver 0.0.0.0:8000`; autoriser le port 8000 dans le pare-feu du PC si necessaire. Ajouter aussi `10.0.2.2` et l'adresse LAN du PC a `DJANGO_ALLOWED_HOSTS` pour l'emulateur Android et un telephone physique.

L'admin Django est disponible sous `/admin/`. Les nouveaux gestionnaires peuvent choisir ce role directement lors de leur inscription publique; sans role precise, l'inscription cree un compte `client`. Le role `admin` reste reserve aux administrateurs.

## Reinitialiser avec des donnees de demonstration

Pour remplacer les donnees locales par un catalogue de demonstration utilisable dans l'application mobile :

```powershell
python manage.py seed_demo --reset
```

Cette commande est reservee a SQLite en mode `DEBUG`. Elle sauvegarde d'abord la base actuelle dans un fichier `db-backup-<date>.sqlite3`, applique les migrations, efface les donnees courantes et cree des comptes, cinemas, salles, films, genres, seances (billetterie externe et paiement sur place), preferences, reservations et notifications. Le mot de passe temporaire est genere aleatoirement et affiche dans le terminal; les trois comptes de demonstration partagent ce mot de passe :

- `demo.client@moviego.cd`
- `demo.gestionnaire@moviego.cd`
- `demo.admin@moviego.cd`

La commande refuse de s'executer sans l'option explicite `--reset`. Ces comptes et mots de passe sont uniquement destines aux environnements de demonstration.

## Authentification

- `POST /api/accounts/register/` : creer un compte client (`email`, `password`, `first_name`, `last_name`, `phone`).
- `POST /api/accounts/token/` : obtenir les jetons JWT (`email`, `password`).
- `POST /api/accounts/token/refresh/` : renouveler le jeton d'acces.
- `GET/PATCH /api/accounts/me/` : lire ou modifier son profil avec `Authorization: Bearer <access>`.

## API Movie

Un compte gestionnaire cree depuis l'inscription publique dispose de 30 jours d'essai gratuit; `date_fin_essai` est renvoye a l'inscription et dans `GET /api/accounts/me/`. Le rappel est cree automatiquement lorsque le gestionnaire consulte `GET /api/notifications/` pendant les sept derniers jours de son essai. Pour le creer meme s'il ne consulte pas l'application, planifier quotidiennement cette commande avec le planificateur du serveur (par exemple le Planificateur de taches Windows) :

```powershell
python manage.py send_trial_expiry_notifications
```

La commande cree une notification interne une seule fois par gestionnaire. Elle ne cree pas d'abonnement et ne lance aucun paiement; aucun envoi push n'est configure.

Toutes les routes sont sous `/api/`. Les endpoints de lecture des cinemas, films, genres et seances sont publics. Les mutations sont reservees aux gestionnaires responsables ou aux administrateurs, selon la ressource.

| Ressource | Routes |
| --- | --- |
| Cinemas | `cinemas/` |
| Salles | `salles/` |
| Abonnements | `abonnements/` |
| Films et genres | `films/`, `genres/` |
| Demandes de film | `demandes-films/`, `demandes-films/{id}/approuver/`, `demandes-films/{id}/rejeter/` |
| Seances | `seances/` (billetterie externe ou reservation avec paiement sur place; filtres genre/date/cinema) |
| Reservations | `reservations/`, `reservations/{id}/annuler/` |
| Recommandations | `films/recommandations/` |
| Notifications | `notifications/`, `notifications/{id}/marquer_lue/` (ressource cible disponible) |
| Appareils / jetons push | `mes-appareils/` (inscription FCM par compte) |
| Cinemas suivis / genres preferes | `mes-suivis/`, `mes-preferences-genres/` |

Pour chaque seance, le gestionnaire choisit une billetterie externe (`mode_billetterie: "lien_externe"` avec `lien_billetterie`) ou une reservation limitee avec paiement sur place (`mode_billetterie: "reservation_sur_place"`). Une reservation reserve atomiquement les places et son montant correspond au prix des billets, sans frais de service. Les routes de paiement sont desactivees jusqu'a l'integration d'un agregateur; les donnees de paiement existantes sont conservees. Les prix sont exprimes en USD. Les lectures de seances fournissent les donnees imbriquees du film et du cinema, et acceptent les filtres de genre, de date et de cinema. `GET /api/films/recommandations/` propose aux utilisateurs connectes des films disponibles selon leurs preferences de genres. Les jetons FCM peuvent etre enregistres par compte sous `mes-appareils/`; l'envoi push attend la configuration Firebase Admin. L'import TMDB reste manuel via `tmdb_id`; aucune cle TMDB ni recherche distante n'est configuree.

## Base de donnees

Le backend choisit la base via `.env`: `DB_ENGINE=sqlite` (defaut, fichier local `db.sqlite3`) ou `DB_ENGINE=postgresql` (VPS, variables `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`). Les migrations Django sont communes aux deux bases. Ne copie pas le fichier SQLite local sur le VPS comme mecanisme de deploiement: si des donnees doivent etre migrees, il faut les exporter/importer explicitement.

Les migrations versionnent les modeles du compte et du catalogue. Pour verifier ou generer les migrations apres modification des modeles :

```powershell
python manage.py check
python manage.py makemigrations
python manage.py migrate
```

## Deploiement VPS et Flutter

Le guide d'installation Linux, Gunicorn, PostgreSQL, Nginx/HTTPS, sauvegardes et variables de production est dans [DEPLOYMENT.md](DEPLOYMENT.md). Sur le VPS, le serveur doit utiliser `DEBUG=False`, une cle `DJANGO_SECRET_KEY` unique et les domaines exacts dans `DJANGO_ALLOWED_HOSTS`.

Pour Flutter Android/iOS natif, renseigner l'URL publique HTTPS de l'API dans la configuration de l'application. CORS ne s'applique pas aux clients mobiles natifs; `CORS_ALLOWED_ORIGINS` sert au build Flutter Web et doit contenir son origine HTTPS exacte, sans `/` final. En local, l'emulateur Android utilise `http://10.0.2.2:8000`, le simulateur iOS `http://127.0.0.1:8000`, et un telephone physique l'adresse IP du PC. Pour Flutter Web, ajouter son origine locale exacte a `CORS_ALLOWED_ORIGINS`.
## Tester les API

Lancer d'abord Django avec `python manage.py runserver`, puis PHP dans un autre terminal depuis la racine :

```powershell
php -S 127.0.0.1:8080
```

Ouvrir `http://127.0.0.1:8080/test_api.php`. Selectionner `Connexion JWT` avant d'appeler les routes protegees. Le client a des exemples pour les routes MovieGo, utilise `Authorization: Bearer`, et tente de renouveler le jeton quand il expire. L'extension PHP cURL doit etre activee.

Le guide complet des payloads et l'exemple Flutter sont dans `api.md`.
