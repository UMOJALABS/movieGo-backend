from django.contrib import admin

from .models import Abonnement, MaisonCinema, Salle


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
