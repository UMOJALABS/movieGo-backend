# MCD — MovieGo

Modèle Conceptuel de Données (formalisme Merise) de l'application MovieGo.

---

## 1. Entités et attributs

**UTILISATEUR**
- `id_utilisateur` (identifiant)
- nom
- prénom
- email
- mot_de_passe
- téléphone
- rôle (client / gestionnaire / admin)
- latitude
- longitude
- date_creation

**MAISON_CINEMA**
- `id_cinema` (identifiant)
- nom
- description
- adresse
- ville
- latitude
- longitude
- téléphone
- email
- actif (oui/non)

**SALLE**
- `id_salle` (identifiant)
- nom
- capacité

**ABONNEMENT**
- `id_abonnement` (identifiant)
- type_plan (mensuel / annuel)
- prix
- statut (actif / expiré / annulé)
- date_debut
- date_fin

**FILM**
- `id_film` (identifiant)
- titre
- description
- durée
- langue
- classification_age
- date_sortie
- affiche_url *(URL facultative)*
- tmdb_id *(référence externe TMDB, unique, null si film ajouté manuellement)*
- source (tmdb / manuel)
- ajouté_par *(admin qui a créé/validé la fiche)*

**DEMANDE_FILM** *(quand un film n'existe pas encore sur TMDB)*
- `id_demande` (identifiant)
- titre_propose
- description_proposee
- durée_proposee
- genre_propose
- affiche_url
- statut (en_attente / validée / rejetée)
- date_demande
- date_traitement
- commentaire_admin

**GENRE**
- `id_genre` (identifiant)
- nom

**SEANCE** *(le "programme" publié par le cinéma)*
- `id_seance` (identifiant)
- date
- heure_debut
- heure_fin
- prix
- places_disponibles
- mode_billetterie (reservation_sur_place / lien_externe)
- lien_billetterie *(URL facultative; obligatoire si le mode est externe)*
- devise *(USD pour le prix de la seance et les reservations)*

**RESERVATION**
- `id_reservation` (identifiant)
- référence
- nb_places
- prix_unitaire
- frais_service
- prix_total
- statut (en attente / confirmée / annulée)
- date_reservation

**PAIEMENT**
- `id_paiement` (identifiant)
- type (abonnement / billet)
- montant
- statut
- référence_transaction
- date_paiement
*(Traitement des paiements temporairement desactive; les donnees existantes sont conservees en attendant l'integration d'un agregateur.)*

**NOTIFICATION**
- `id_notification` (identifiant)
- type
- titre
- message
- ressource_type / ressource_id *(cible facultative, renseignee ensemble)*
- lu (oui/non)
- date_envoi

**APPAREIL** *(inscription aux notifications push)*
- `id_appareil` (identifiant)
- jeton_fcm (unique)
- plateforme (android / ios / web)
- nom_appareil
- actif
- date_creation
- date_modification

---

## 2. Associations et cardinalités

| Association | Entité 1 | Card. | Entité 2 | Card. | Attributs portés |
|---|---|---|---|---|---|
| GÈRE | UTILISATEUR | (0,n) | MAISON_CINEMA | (1,1) | — |
| POSSÈDE | MAISON_CINEMA | (1,1) | SALLE | (1,n) | — |
| SOUSCRIT | MAISON_CINEMA | (1,1) | ABONNEMENT | (0,n) | — |
| PROGRAMME | MAISON_CINEMA | (1,n) | SEANCE | (1,1) | — |
| A_LIEU_DANS | SALLE | (1,n) | SEANCE | (1,1) | — |
| DIFFUSE | FILM | (1,n) | SEANCE | (1,1) | — |
| APPARTIENT_A | FILM | (0,n) | GENRE | (0,n) | — |
| RESERVE | UTILISATEUR | (1,n) | SEANCE | (0,n) | nb_places, prix_total, statut *(porté par RESERVATION)* |
| CONCERNE | RESERVATION | (1,1) | SEANCE | (1,n) | — |
| EFFECTUE | UTILISATEUR | (1,n) | RESERVATION | (0,1) | — |
| RÈGLE | RESERVATION | (0,1) | PAIEMENT | (0,n) | — |
| RÈGLE_ABO | ABONNEMENT | (0,1) | PAIEMENT | (0,n) | — |
| SUIT | UTILISATEUR | (0,n) | MAISON_CINEMA | (0,n) | notifications_activées |
| PRÉFÈRE | UTILISATEUR | (0,n) | GENRE | (0,n) | score |
| REÇOIT | UTILISATEUR | (1,n) | NOTIFICATION | (0,1) | — |
| CONCERNE_CINEMA | NOTIFICATION | (0,1) | MAISON_CINEMA | (0,n) | — |
| SOUMET | MAISON_CINEMA | (1,1) | DEMANDE_FILM | (0,n) | — |
| TRAITE | UTILISATEUR *(admin)* | (0,1) | DEMANDE_FILM | (0,n) | — |
| ABOUTIT_A | DEMANDE_FILM | (0,1) | FILM | (0,1) | — *(rempli seulement si validée)* |

---

## 3. Diagramme

```mermaid
erDiagram
    UTILISATEUR ||--o{ MAISON_CINEMA : gere
    MAISON_CINEMA ||--|{ SALLE : possede
    MAISON_CINEMA ||--o{ ABONNEMENT : souscrit
    MAISON_CINEMA ||--|{ SEANCE : programme
    SALLE ||--|{ SEANCE : accueille
    FILM ||--|{ SEANCE : diffuse
    FILM }o--o{ GENRE : appartient_a
    UTILISATEUR ||--o{ RESERVATION : effectue
    SEANCE ||--o{ RESERVATION : concerne
    RESERVATION |o--o{ PAIEMENT : regle
    ABONNEMENT |o--o{ PAIEMENT : regle
    UTILISATEUR }o--o{ MAISON_CINEMA : suit
    UTILISATEUR }o--o{ GENRE : prefere
    UTILISATEUR ||--o{ NOTIFICATION : recoit
    UTILISATEUR ||--o{ APPAREIL : enregistre
    MAISON_CINEMA |o--o{ NOTIFICATION : concerne
    MAISON_CINEMA ||--o{ DEMANDE_FILM : soumet
    UTILISATEUR |o--o{ DEMANDE_FILM : traite
    DEMANDE_FILM |o--o| FILM : aboutit_a

    UTILISATEUR {
        int id_utilisateur PK
        string nom
        string email
        string role
        float latitude
        float longitude
    }
    MAISON_CINEMA {
        int id_cinema PK
        string nom
        string adresse
        float latitude
        float longitude
        bool actif
    }
    SALLE {
        int id_salle PK
        string nom
        int capacite
    }
    ABONNEMENT {
        int id_abonnement PK
        string type_plan
        decimal prix
        string statut
    }
    FILM {
        int id_film PK
        string titre
        int duree
        string classification_age
        string tmdb_id
        string source
    }
    DEMANDE_FILM {
        int id_demande PK
        string titre_propose
        string statut
        date date_demande
    }
    GENRE {
        int id_genre PK
        string nom
    }
    SEANCE {
        int id_seance PK
        date date
        time heure_debut
        decimal prix
        int places_disponibles
    }
    RESERVATION {
        int id_reservation PK
        string reference
        int nb_places
        decimal prix_total
        string statut
    }
    PAIEMENT {
        int id_paiement PK
        string type
        decimal montant
        string statut
    }
    NOTIFICATION {
        int id_notification PK
        string type
        string titre
        string ressource_type
        int ressource_id
        bool lu
    }
    APPAREIL {
        int id_appareil PK
        string jeton_fcm UK
        string plateforme
        bool actif
    }
```

---

## 4. Notes de lecture

- **RESERVATION** est une entité-association issue de la relation ternaire *UTILISATEUR – SEANCE*, avec ses propres attributs (nb_places, prix_total, statut).
- **PAIEMENT** demeure dans le schéma pour conserver l'historique, mais son traitement est désactivé en attendant un agrégateur. Les réservations actuelles sont payées au cinéma ou via un lien de billetterie externe géré par le cinéma.
- **SUIT** et **PRÉFÈRE** sont deux associations *plusieurs-à-plusieurs* : la première alimente les notifications, la seconde (avec l'attribut `score`) alimente le moteur de recommandation à partir de l'historique de réservations.
- Ce MCD correspond directement au schéma Django déjà produit (`models.py`) — chaque entité ≈ un modèle, chaque association avec attributs ≈ une table intermédiaire ou un modèle dédié (ex: `Booking`, `Payment`, `CinemaFollow`, `UserGenrePreference`).

### Workflow de création d'un FILM (option TMDB + validation admin)

1. Le gestionnaire de cinéma cherche un titre → l'appli interroge l'API TMDB.
2. **Trouvé sur TMDB** → il sélectionne le résultat, une fiche `FILM` est créée automatiquement (`source = tmdb`, `tmdb_id` renseigné, `titre/description/durée/genre/affiche` pré-remplis). Aucune saisie manuelle, aucun doublon possible (on vérifie `tmdb_id` avant de recréer une ligne).
3. **Introuvable sur TMDB** (film local, africain, indépendant...) → le gestionnaire crée une `DEMANDE_FILM` (`statut = en_attente`) avec les infos qu'il propose.
4. Un **admin MovieGo** consulte les demandes en attente, vérifie/corrige, puis :
   - la **valide** → une fiche `FILM` est créée (`source = manuel`, `tmdb_id = null`, `ajouté_par = admin`), et `DEMANDE_FILM.statut = validée` + lien vers ce nouveau `FILM`.
   - la **rejette** → `statut = rejetée` avec un `commentaire_admin` expliquant pourquoi.
5. Une fois le `FILM` créé (par l'une ou l'autre voie), le gestionnaire peut créer ses `SEANCE` dessus normalement.