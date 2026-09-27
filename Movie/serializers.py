from rest_framework import serializers

from .models import Abonnement, MaisonCinema, Salle


class MaisonCinemaSerializer(serializers.ModelSerializer):
    gestionnaire = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = MaisonCinema
        fields = "__all__"
        read_only_fields = ("id", "gestionnaire")


class SalleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Salle
        fields = "__all__"

    def validate_cinema(self, cinema):
        user = self.context["request"].user
        if not user.is_staff and cinema.gestionnaire_id != user.pk:
            raise serializers.ValidationError("Vous ne pouvez utiliser que vos propres cinemas.")
        return cinema


class AbonnementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Abonnement
        fields = "__all__"

    def validate(self, attrs):
        cinema = attrs.get("cinema", getattr(self.instance, "cinema", None))
        user = self.context["request"].user
        if cinema and not user.is_staff and cinema.gestionnaire_id != user.pk:
            raise serializers.ValidationError({"cinema": "Vous ne pouvez gerer que les abonnements de vos cinemas."})
        debut = attrs.get("date_debut", getattr(self.instance, "date_debut", None))
        fin = attrs.get("date_fin", getattr(self.instance, "date_fin", None))
        if debut and fin and fin < debut:
            raise serializers.ValidationError({"date_fin": "La date de fin doit Ãªtre posterieure ou egale a la date de debut."})
        return attrs

