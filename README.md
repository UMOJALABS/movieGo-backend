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

L'admin Django est disponible sous `/admin/`. Les nouveaux gestionnaires peuvent choisir ce role directement lors de leur inscription publique; sans role precise, l'inscription cree un compte `client`. Le role `admin` reste reserve aux administrateurs.

## Authentification

- `POST /api/accounts/register/` : creer un compte client (`email`, `password`, `first_name`, `last_name`, `phone`).
- `POST /api/accounts/token/` : obtenir les jetons JWT (`email`, `password`).
- `POST /api/accounts/token/refresh/` : renouveler le jeton d'acces.
- `GET/PATCH /api/accounts/me/` : lire ou modifier son profil avec `Authorization: Bearer <access>`.

## API Movie

Toutes les routes sont sous `/api/`. Les endpoints de lecture des cinemas, films, genres et seances sont publics. Les mutations sont reservees aux gestionnaires responsables ou aux administrateurs, selon la ressource.

| Ressource | Routes |
| --- | --- |
| Cinemas | `cinemas/` |
| Salles | `salles/` |
| Abonnements | `abonnements/` |
| Films et genres | `films/`, `genres/` |
| Demandes de film | `demandes-films/`, `demandes-films/{id}/approuver/`, `demandes-films/{id}/rejeter/` |
| Seances | `seances/` |
| Reservations | `reservations/`, `reservations/{id}/annuler/` |
| Paiements | `paiements/` |
| Notifications | `notifications/`, `notifications/{id}/marquer_lue/` |
| Cinemas suivis / genres preferes | `mes-suivis/`, `mes-preferences-genres/` |

La reservation diminue atomiquement le nombre de places. Les frais de service sont fixes a 0,50 par place. Une reservation est confirmee quand un administrateur marque son paiement comme reussi. Les paiements peuvent etre enregistres en attente, mais aucun prestataire de paiement en ligne n'est configure. L'import TMDB est accepte via `tmdb_id` et les donnees envoyees a `films/`; aucune cle TMDB ni recherche distante n'est configuree.

## Base de donnees

Les migrations versionnent les modeles du compte et du catalogue. Pour verifier ou generer les migrations apres modification des modeles :

```powershell
python manage.py check
python manage.py makemigrations
python manage.py migrate
```
## Tester les API

Lancer d'abord Django avec `python manage.py runserver`, puis PHP dans un autre terminal depuis la racine :

```powershell
php -S 127.0.0.1:8080
```

Ouvrir `http://127.0.0.1:8080/test_api.php`. Selectionner `Connexion JWT` avant d'appeler les routes protegees. Le client a des exemples pour les routes MovieGo, utilise `Authorization: Bearer`, et tente de renouveler le jeton quand il expire. L'extension PHP cURL doit etre activee.

Le guide complet des payloads et l'exemple Flutter sont dans `api.md`.
