from django.contrib import admin

from .models import Abonnement, CinemaFollow, DemandeFilm, Film, Genre, MaisonCinema, Notification, Paiement, Reservation, Salle, Seance, UserGenrePreference


class SalleInline(admin.TabularInline):
    model = Salle
    extra = 0


@admin.register(MaisonCinema)
class MaisonCinemaAdmin(admin.ModelAdmin):
    list_display = ("nom", "ville", "gestionnaire", "actif")
    list_filter = ("actif", "ville")
    search_fields = ("nom", "ville", "adresse", "email")
    inlines = (SalleInline,)


@admin.register(Salle)
class SalleAdmin(admin.ModelAdmin):
    list_display = ("nom", "cinema", "capacite")
    list_filter = ("cinema",)
    search_fields = ("nom", "cinema__nom")


@admin.register(Abonnement)
class AbonnementAdmin(admin.ModelAdmin):
    list_display = ("cinema", "type_plan", "prix", "statut", "date_debut", "date_fin")
    list_filter = ("type_plan", "statut")
    search_fields = ("cinema__nom",)


@admin.register(Film)
class FilmAdmin(admin.ModelAdmin):
    list_display = ("titre", "source", "tmdb_id", "date_sortie")
    list_filter = ("source", "genres")
    search_fields = ("titre", "tmdb_id")
    filter_horizontal = ("genres",)


@admin.register(DemandeFilm)
class DemandeFilmAdmin(admin.ModelAdmin):
    list_display = ("titre_propose", "cinema", "statut", "date_demande", "traitee_par")
    list_filter = ("statut", "cinema")
    search_fields = ("titre_propose", "cinema__nom")
    readonly_fields = ("date_demande", "date_traitement")


@admin.register(Genre)
class GenreAdmin(admin.ModelAdmin):
    search_fields = ("nom",)


@admin.register(Seance)
class SeanceAdmin(admin.ModelAdmin):
    list_display = ("film", "salle", "date", "heure_debut", "places_disponibles")
    list_filter = ("date", "salle__cinema")


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ("reference", "utilisateur", "seance", "nb_places", "prix_total", "statut")
    list_filter = ("statut", "date_reservation")
    search_fields = ("reference", "utilisateur__email")
    readonly_fields = ("reference", "date_reservation")


@admin.register(Paiement)
class PaiementAdmin(admin.ModelAdmin):
    list_display = ("type", "montant", "statut", "reference_transaction", "date_paiement")
    list_filter = ("type", "statut")
    search_fields = ("reference_transaction",)


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("titre", "utilisateur", "cinema", "lu", "date_envoi")
    list_filter = ("lu", "type")
    search_fields = ("titre", "utilisateur__email")


@admin.register(CinemaFollow)
class CinemaFollowAdmin(admin.ModelAdmin):
    list_display = ("utilisateur", "cinema", "notifications_activees")


@admin.register(UserGenrePreference)
class UserGenrePreferenceAdmin(admin.ModelAdmin):
    list_display = ("utilisateur", "genre", "score")
    list_filter = ("genre",)
