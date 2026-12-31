# MovieGo API - guide Flutter

Ce document decrit les routes exposees par Django REST Framework pour integrer l'application Flutter.

## 1. Adresse du serveur

Toutes les routes commencent par `/api/`.

| Environnement | URL de base conseillee |
| --- | --- |
| Navigateur / PHP / simulateur iOS | `http://127.0.0.1:8000` ou `http://localhost:8000` |
| Emulateur Android | `http://10.0.2.2:8000` |
| Telephone physique | `http://IP_LOCALE_DU_PC:8000` (PC et telephone sur le meme reseau) |

Dans Flutter natif, CORS n'est pas applique; il faut surtout choisir la bonne URL selon l'appareil. Pour Flutter Web, declarer son origine exacte dans `CORS_ALLOWED_ORIGINS` cote Django. En production, utiliser l'URL HTTPS publique de l'API. Le deploiement VPS est decrit dans `DEPLOYMENT.md`.

Lancer Django avec `python manage.py runserver 0.0.0.0:8000` pour permettre l'acces depuis un appareil du reseau. Une URL HTTPS doit etre utilisee en production.

Les noms de champs JSON sont ceux presentes ci-dessous (snake_case). Les relations sont envoyees sous forme d'identifiants entiers. Les listes sont des tableaux JSON simples, sans enveloppe `results` ni pagination configuree.

Les fichiers image s'envoient avec `multipart/form-data` sur les routes `POST` ou `PATCH`; ne pas encoder l'image en JSON. Utiliser `profile_photo` pour le profil, `photo` pour un cinema ou une salle, et `affiche` pour un film. La reponse contient l'URL du fichier ou `null` si aucune image n'est definie.

## 2. Authentification

Les routes privees attendent le JWT dans l'entete :

```http
Authorization: Bearer <access>
Content-Type: application/json
```

### Creer un compte client ou gestionnaire

`POST /api/accounts/register/` (public)

Le champ `role` est facultatif et accepte `client` ou `gestionnaire`. S'il est absent, le compte cree est un client. Le role `admin` ne peut pas etre choisi lors de l'inscription. Une photo de profil facultative peut etre envoyee avec `profile_photo`; utiliser `multipart/form-data` (par exemple via un formulaire Flutter avec `MultipartRequest`) au lieu de JSON pour joindre un fichier.

```text
email: gestionnaire@example.com
password: MotDePasse123!
first_name: Amina
last_name: Kabeya
phone: +243900000000
role: gestionnaire
profile_photo: <fichier image>
```

Pour creer un compte client, omettre `role` ou envoyer `"role": "client"`.

### Mot de passe oublie

`POST /api/accounts/password-reset/` (public) demande l'envoi d'un lien de réinitialisation.

```json
{"email": "client@example.com"}
```

La réponse est volontairement identique si l'adresse ne correspond à aucun compte actif, afin de ne pas révéler si un compte existe. Le lien reçu contient un `uidb64` et un `token`; l'application cliente doit les récupérer puis demander le nouveau mot de passe avec :

`POST /api/accounts/password-reset/confirm/<uidb64>/<token>/` (public)

```json
{"new_password": "NouveauMotDePasse123!"}
```

Le mot de passe est contrôlé par les validateurs Django. Un lien invalide, expiré ou déjà utilisé est refusé.

### Se connecter

`POST /api/accounts/token/`

```json
{"email": "client@example.com", "password": "MotDePasse123!"}
```

Reponse :

```json
{"refresh": "<refresh-jwt>", "access": "<access-jwt>"}
```

### Se connecter avec Google

Dans l'application mobile, lancer Google Sign-In et transmettre au backend le `id_token` retourné par Google. Le backend vérifie le jeton avec django-allauth et le client ID Google configuré côté serveur.

`POST /_allauth/app/v1/auth/provider/token/` (public)

```json
{
  "provider": "google",
  "process": "login",
  "token": {
    "id_token": "<google-id-token>",
    "client_id": "<google-oauth-client-id>"
  }
}
```

Pour les connexions réussies, `meta.access` et `meta.refresh` contiennent les JWT MovieGo, compatibles avec `Authorization: Bearer <access>`. Un compte créé par Google est actif immédiatement; aucun e-mail d'activation MovieGo n'est envoyé. Google doit fournir une adresse vérifiée. Les comptes locaux existants ayant la même adresse vérifiée peuvent également se connecter avec Google.

### Renouveler le jeton

`POST /api/accounts/token/refresh/`

```json
{"refresh": "<refresh-jwt>"}
```

Reponse : `{"access": "<nouvel-access-jwt>"}`. En cas de `401`, tenter un renouvellement puis rejouer la requete une seule fois; si le renouvellement echoue, renvoyer l'utilisateur a l'ecran de connexion.

### Profil courant

`GET /api/accounts/me/` retourne `id`, `email`, `first_name`, `last_name`, `phone`, `profile_photo` (URL ou `null`), `role`, `latitude`, `longitude` et `date_creation`.

`PATCH /api/accounts/me/` accepte `first_name`, `last_name`, `phone`, `profile_photo` (fichier image via `multipart/form-data`), `latitude` et `longitude`. Le role et l'email ne sont pas modifiables ici.

En developpement, les fichiers sont servis sous `/media/`. En production, configurer un stockage de fichiers/media accessible par l'application et le client.

## 3. Catalogue des routes

Pour un detail, remplacer `{id}` par l'identifiant renvoye par l'API. Sauf indication contraire, les ViewSets acceptent `GET collection`, `GET/{id}/`, `POST collection`, `PATCH/{id}/`, `PUT/{id}/` et `DELETE/{id}/` selon les droits du compte.

| Ressource | Routes | Acces |
| --- | --- | --- |
| Cinemas | `/api/cinemas/` | Lecture publique des cinemas actifs; gestionnaire pour ses cinemas; admin pour tous |
| Salles | `/api/salles/` | Gestionnaire proprietaire ou admin (lecture et ecriture) |
| Abonnements | `/api/abonnements/` | Gestionnaire proprietaire ou admin |
| Films | `/api/films/` | Lecture publique; gestionnaire (recherche et ajout TMDB) ou admin |
| Genres | `/api/genres/` | Lecture publique; ecriture admin |
| Demandes de films | `/api/demandes-films/` | Gestionnaire pour ses cinemas; admin pour toutes les demandes |
| Seances | `/api/seances/` | Lecture publique des seances futures des cinemas actifs; `?historique=true` retourne les seances passees; gestionnaire proprietaire ou admin |
| Reservations | `/api/reservations/` | Client: ses reservations; gestionnaire: reservations de ses cinemas; admin: toutes |
| Recommandations | `/api/films/recommandations/` | Utilisateur authentifie; films disponibles classes selon ses preferences de genres |
| Notifications | `/api/notifications/` | Utilisateur authentifie; chaque notification peut contenir le type et l'identifiant de sa ressource cible |
| Appareils et jetons push | `/api/mes-appareils/` | JWT obligatoire; chaque compte ne voit et ne gere que ses propres jetons FCM |
| Cinemas suivis | `/api/mes-suivis/` | JWT obligatoire, donnees du compte courant seulement |
| Preferences de genres | `/api/mes-preferences-genres/` | JWT obligatoire, donnees du compte courant seulement |

Les actions supplementaires sont `GET /api/films/recherche_tmdb/?query=...` (gestionnaire ou admin), `POST /api/demandes-films/{id}/approuver/`, `POST /api/demandes-films/{id}/rejeter/`, `POST /api/reservations/{id}/annuler/`, `POST /api/reservations/valider_billet/` (gestionnaire proprietaire ou admin) et `POST /api/notifications/{id}/marquer_lue/`. Les routes de lecture du programme acceptent les filtres `genre`, `date`, `date_debut`, `date_fin` et `cinema`, par exemple `/api/seances/?genre=2&date_debut=2026-10-20&date_fin=2026-10-25`.

La recherche TMDB est un proxy serveur: configurer `TMDB_API_READ_ACCESS_TOKEN` dans l'environnement Django avec le jeton API Read Access de TMDB. Le jeton n'est jamais renvoye a Flutter. `query` est obligatoire; `language` est facultatif et vaut `fr-FR` par defaut. Sans jeton configure, la route retourne `503`; en cas d'indisponibilite TMDB, elle retourne `502`.

Les routes de paiement ne sont pas exposees tant qu'un agregateur n'est pas integre. Les anciens enregistrements de paiement restent conserves dans la base.
Les seances acceptent `devise: "USD"` ou `devise: "CDF"`; USD est la valeur par defaut. Le prix saisi est dans la devise choisie, sans conversion automatique. Les reservations reprennent et conservent la devise de la seance. Une devise ne peut plus etre modifiee apres la creation d'une reservation. Les abonnements restent exprimes en USD.

## 4. Corps des requetes principaux

Les champs non listes sont facultatifs ou generes par le serveur. Les champs d'identifiant relationnel prennent un entier.

### Cinema - POST `/api/cinemas/`

Droits : gestionnaire ou admin. Le gestionnaire est pris depuis le JWT.

```json
{
  "nom": "Cinema Central",
  "description": "Salle de cinema du centre-ville",
  "adresse": "12 avenue du Commerce",
  "ville": "Kinshasa",
  "latitude": -4.325,
  "longitude": 15.322,
  "telephone": "+243900000000",
  "email": "contact@cinema.example",
  "actif": true
}
```

Le champ image `photo` est facultatif et peut etre envoye au POST ou ajoute plus tard avec `PATCH /api/cinemas/{id}/` en `multipart/form-data`.

### Salle - POST `/api/salles/`

```json
{"cinema": 1, "nom": "Salle 1", "capacite": 120}
```

Le nom doit etre unique dans ce cinema. Une photo facultative peut etre envoyee sous le champ `photo`, au POST ou via `PATCH /api/salles/{id}/` en `multipart/form-data`.

### Abonnement - POST `/api/abonnements/`

```json
{
  "cinema": 1,
  "type_plan": "mensuel",
  "prix": "25.00",
  "statut": "actif",
  "date_debut": "2026-09-01",
  "date_fin": "2026-09-30"
}
```

`type_plan`: `mensuel` ou `annuel`. `statut`: `actif`, `expire` ou `annule`.
La reponse inclut toujours `devise: "USD"`; les abonnements ne prennent pas encore en charge CDF.

### Film TMDB - POST `/api/films/`

Un gestionnaire recherche d'abord le titre via `GET /api/films/recherche_tmdb/?query=...`, puis transmet le film selectionne avec les champs ci-dessous. La recherche est effectuee par le backend et son jeton TMDB n'est pas expose a Flutter. L'admin peut aussi creer des fiches manuelles avec `source: "manuel"` et `tmdb_id: null`.

```json
{
  "titre": "Exemple de film",
  "description": "Resume du film",
  "duree": 110,
  "langue": "fr",
  "classification_age": "13+",
  "date_sortie": "2026-08-15",
  "affiche_url": "https://example.com/affiches/exemple.jpg",
  "tmdb_id": 12345,
  "source": "tmdb",
  "genres": [1, 3]
}
```

`tmdb_id` est unique. `affiche_url` est facultatif; s'il est vide, l'application peut utiliser un visuel de remplacement avec les initiales du titre. `genres` est une liste d'identifiants deja presents dans `/api/genres/`.
Une image de poster peut aussi etre televersee sous le champ `affiche` avec `multipart/form-data` au POST ou au `PATCH /api/films/{id}/`. Les reponses incluent `affiche` (URL ou `null`) ainsi que `affiche_url`, qui reste disponible pour les posters heberges ailleurs.

### Demande de film - POST `/api/demandes-films/`

Un gestionnaire soumet une demande pour un de ses cinemas. Le statut initial est `en_attente` et ne se transmet pas dans le POST.

```json
{
  "cinema": 1,
  "titre_propose": "Film local",
  "description_proposee": "Description proposee",
  "duree_proposee": 95,
  "genre_propose": "Drame",
  "affiche_url": "https://example.com/affiche.jpg"
}
```

Un admin traite la demande avec `POST /api/demandes-films/{id}/approuver/` ou `POST /api/demandes-films/{id}/rejeter/`. Corps facultatif : `{"commentaire_admin": "Motif ou precision"}`. L'approbation cree le film manuel et le lie a la demande.

### Seance - POST `/api/seances/`

Un gestionnaire programme uniquement dans ses salles. Le nombre de places disponibles est initialise a la capacite de la salle et ne doit pas etre envoye. Le mode par defaut est la reservation avec paiement sur place.

```json
{
  "film": 1,
  "salle": 1,
  "date": "2026-10-20",
  "heure_debut": "18:30:00",
  "heure_fin": "20:20:00",
  "prix": "8.50",
  "mode_billetterie": "lien_externe",
  "lien_billetterie": "https://billetterie.example.com/seance/1"
}
```

`mode_billetterie` accepte `lien_externe` ou `reservation_sur_place`. Le lien est obligatoire en mode `lien_externe`; les utilisateurs le suivent pour acheter leurs billets sur le site du gestionnaire. En mode `reservation_sur_place`, aucun lien n'est requis et les places sont reservees dans MovieGo, a payer au cinema. La date doit etre future ou aujourd'hui, l'heure de fin apres l'heure de debut, et les seances de la meme salle ne peuvent pas se chevaucher. Les personnes qui suivent le cinema avec notifications activees recoivent une notification lors de la publication d'une seance.

`devise` accepte `USD` ou `CDF` et vaut `USD` par defaut. Saisir `prix` dans cette devise (par exemple `25000.00` avec `CDF`); le backend ne convertit pas les montants. Les photos du cinema et de la salle sont exposees par `cinema_photo` et `salle_photo` dans la reponse d'une seance.

### Lecture du programme - GET `/api/seances/`

Les seances publiques exposent les metadonnees du film (`film_details`) et les informations de cinema (`cinema_id`, `cinema_nom`, `cinema_ville`) et de salle (`salle_nom`). L'identifiant relationnel `film` et l'identifiant `salle` restent disponibles. La lecture n'exige donc pas l'acces gestionnaire a `/api/salles/`.

```json
{
  "id": 12,
  "film": 4,
  "film_details": {
    "id": 4,
    "titre": "Exemple de film",
    "description": "Resume du film",
    "duree": 110,
    "langue": "fr",
    "classification_age": "13+",
    "date_sortie": "2026-08-15",
    "affiche_url": "https://example.com/affiches/exemple.jpg",
    "affiche": "http://localhost:8000/media/films/exemple.png",
    "genres": [{"id": 1, "nom": "Action"}]
  },
  "salle": 2,
  "salle_nom": "Salle 1",
  "salle_photo": null,
  "cinema_id": 1,
  "cinema_nom": "Cinema Central",
  "cinema_ville": "Kinshasa",
  "cinema_photo": null,
  "date": "2026-10-20",
  "heure_debut": "18:30:00",
  "heure_fin": "20:20:00",
  "prix": "8.50",
  "devise": "USD",
  "places_disponibles": 120,
  "mode_billetterie": "reservation_sur_place",
  "lien_billetterie": ""
}
```

Filtres facultatifs (combinables) : `genre` (identifiant du genre du film), `date` (date exacte), `date_debut` et `date_fin` (bornes inclusives au format `AAAA-MM-JJ`), `cinema` (identifiant du cinema). Pour charger les seances passees des cinemas actifs, ajouter `historique=true`; sans ce parametre, les clients obtiennent les seances du jour et a venir. Une date invalide ou une date de debut posterieure a la date de fin retourne `400`.

### Reservation - POST `/api/reservations/`

Disponible uniquement pour une seance en mode `reservation_sur_place`.

```json
{"seance": 1, "nb_places": 2}
```

Le serveur calcule prix unitaire, total, reference et statut. La reservation demarre en `en_attente`, diminue atomiquement le stock et ne comporte pas de frais de service. Le total correspond au montant a regler sur place. Les champs calcules ne doivent pas etre envoyes. Une reservation en attente peut etre annulee via `/api/reservations/{id}/annuler/`. Les reservations pour une seance en mode `lien_externe` sont refusees (`400`).

Un gestionnaire ne voit que les reservations de ses cinemas. Pour scanner un billet, le QR code doit contenir la valeur `reference` UUID renvoyee par l'API; envoyer `POST /api/reservations/valider_billet/` avec `{"reference": "<uuid>"}`. La premiere validation passe le statut a `confirmee`; une seconde validation ou une reference hors de ses cinemas retourne `400`. Cette action confirme la reservation et ne remplace pas une integration de paiement.

La reponse expose aussi `seance_details`, contenant les memes informations de film, cinema, salle, date/heure, mode de billetterie et devise que la route de lecture des seances. La devise de la reservation est conservee meme si les informations de la seance changent. La `reference` UUID est le numero a afficher ou scanner sur le billet; elle est generee par le serveur. Exemple (champs representatifs) :

```json
{
  "id": 7,
  "reference": "bdbf8a90-6865-47c2-8ad6-ef632ed0cfa9",
  "utilisateur": 3,
  "seance": 12,
  "seance_details": {
    "id": 12,
    "film": 4,
    "film_details": {"id": 4, "titre": "Exemple de film", "affiche_url": ""},
    "salle": 2,
    "salle_nom": "Salle 1",
    "cinema_id": 1,
    "cinema_nom": "Cinema Central",
    "cinema_ville": "Kinshasa",
    "date": "2026-10-20",
    "heure_debut": "18:30:00",
    "heure_fin": "20:20:00",
    "prix": "8.50",
    "devise": "USD",
    "mode_billetterie": "reservation_sur_place",
    "lien_billetterie": ""
  },
  "nb_places": 2,
  "prix_unitaire": "8.50",
  "frais_service": "0.00",
  "prix_total": "17.00",
  "devise": "USD",
  "statut": "en_attente",
  "date_reservation": "2026-10-14T21:30:00Z"
}
```

### Recommandations - GET `/api/films/recommandations/`

Cette route demande un JWT et utilise les preferences definies dans `/api/mes-preferences-genres/`. Elle ne retourne que les films ayant une seance future dans un cinema actif avec des places disponibles; les films sont classes selon le poids des genres preferes. En l'absence de preferences correspondantes, le nombre de seances disponibles sert de critere secondaire.

Chaque resultat reprend les champs du film et ajoute `score_recommandation` (entre 0 et 1) et `genres_correspondants` (noms des genres preferes qui correspondent). Une liste vide signifie qu'aucun film actuellement disponible ne peut etre recommande.

### Notification lue - POST `/api/notifications/{id}/marquer_lue/`

Pas de corps requis. Un `PATCH /api/notifications/{id}/` avec `{"lu": true}` convient aussi.

Une notification peut contenir `ressource_type` et `ressource_id` (les deux sont presents ensemble ou tous deux vides) pour permettre a l'application d'ouvrir l'ecran cible. Valeurs connues de `ressource_type` : `cinema`, `film`, `seance`, `reservation`. Les notifications de nouvelle seance lient deja la seance publiee.

### Enregistrer un appareil pour les notifications push

`POST /api/mes-appareils/` enregistre ou actualise le jeton FCM du compte connecte. Le jeton ne peut pas etre reutilise par un autre compte.

```json
{
  "token": "<jeton-fcm-fourni-par-le-sdk-mobile>",
  "plateforme": "android",
  "nom_appareil": "Pixel"
}
```

`plateforme` accepte `android`, `ios` ou `web`. `GET /api/mes-appareils/` ne retourne que les appareils du compte connecte. `DELETE /api/mes-appareils/{id}/` desactive l'inscription en supprimant le jeton (par exemple a la deconnexion). Le backend stocke les jetons, mais n'envoie pas encore de push : les identifiants et la configuration du service Firebase Admin restent a fournir. Les notifications in-app existantes continuent de fonctionner.

### Suivre un cinema - POST `/api/mes-suivis/`

```json
{"cinema": 1, "notifications_activees": true}
```

### Preference de genre - POST `/api/mes-preferences-genres/`

```json
{"genre": 1, "score": 0.8}
```

`score` doit etre compris entre 0 et 1. Les suivis et preferences peuvent etre listes, modifies ou supprimes par leur proprietaire.

## 5. Reponses et erreurs

- `200`: lecture, modification ou action reussie.
- `201`: ressource creee.
- `204`: suppression reussie.
- `400`: champs invalides, capacite insuffisante, chevauchement de seances ou conflit de statut. Le corps indique souvent le champ fautif.
- `401`: jeton absent, invalide ou expire; tenter le refresh.
- `403`: role insuffisant.
- `404`: ressource absente ou non visible pour ce compte.
- `405`: methode HTTP non disponible sur cette route.

Exemple d'erreur de validation :

```json
{"nb_places": ["Il ne reste pas assez de places."]}
```

## 6. Exemple Flutter avec package `http`

Ajouter `http` au projet Flutter. Garder `baseUrl` selon l'appareil de test. En production, stocker le refresh token dans un stockage securise (par exemple `flutter_secure_storage`), jamais dans le code source.

```dart
import 'dart:convert';
import 'package:http/http.dart' as http;

class MovieGoApi {
  MovieGoApi({required this.baseUrl});

  final String baseUrl;
  String? accessToken;

  Map<String, String> get _headers => {
    'Accept': 'application/json',
    'Content-Type': 'application/json',
    if (accessToken != null) 'Authorization': 'Bearer $accessToken',
  };

  Future<Map<String, dynamic>> login(String email, String password) async {
    final response = await http.post(
      Uri.parse('$baseUrl/api/accounts/token/'),
      headers: _headers,
      body: jsonEncode({'email': email, 'password': password}),
    );
    final data = jsonDecode(response.body) as Map<String, dynamic>;
    if (response.statusCode != 200) {
      throw Exception(data);
    }
    accessToken = data['access'] as String;
    // Conserver data['refresh'] dans un stockage securise pour le renouvellement.
    return data;
  }

  Future<List<dynamic>> cinemas() async {
    final response = await http.get(
      Uri.parse('$baseUrl/api/cinemas/'),
      headers: _headers,
    );
    if (response.statusCode != 200) {
      throw Exception('HTTP ${response.statusCode}: ${response.body}');
    }
    return jsonDecode(response.body) as List<dynamic>;
  }

  Future<Map<String, dynamic>> reserver(int seanceId, int nombrePlaces) async {
    final response = await http.post(
      Uri.parse('$baseUrl/api/reservations/'),
      headers: _headers,
      body: jsonEncode({'seance': seanceId, 'nb_places': nombrePlaces}),
    );
    final data = jsonDecode(response.body) as Map<String, dynamic>;
    if (response.statusCode != 201) {
      throw Exception(data);
    }
    return data;
  }
}
```

Exemple d'initialisation locale :

```dart
final api = MovieGoApi(baseUrl: 'http://10.0.2.2:8000'); // emulateur Android
await api.login('client@example.com', 'MotDePasse123!');
final cinemas = await api.cinemas();
```

## 7. Tester l'API dans le navigateur

`test_api.php` fournit une interface locale de type Postman avec des pre-reglages pour les routes MovieGo. Il accepte les methodes `GET`, `POST`, `PUT`, `PATCH` et `DELETE`, un chemin relatif a `/api/`, un corps JSON libre et un jeton JWT.

1. Demarrer Django : `python manage.py runserver`.
2. Depuis le dossier du projet, demarrer PHP : `php -S 127.0.0.1:8080` (l'extension PHP cURL doit etre activee).
3. Ouvrir `http://127.0.0.1:8080/test_api.php`.
4. Choisir `Connexion JWT`, remplacer l'email/mot de passe, puis envoyer. Le tester memorise `access` et `refresh` dans le stockage local de ce navigateur.
5. Selectionner les routes protegees. Si l'access token a expire, le tester tente le refresh puis rejoue la requete.

L'URL de base du formulaire inclut `/api` par defaut (`http://127.0.0.1:8000/api`). Les chemins des presets n'incluent donc pas `/api`. Les IDs `1`, `2` et les exemples de compte sont des exemples a remplacer par ceux de la base. Le bouton `Effacer les jetons` supprime les JWT du navigateur.
