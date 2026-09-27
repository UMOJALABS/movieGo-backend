from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied

from .models import Abonnement, MaisonCinema, Salle
from .permissions import CinemaAccessPermission, ManagerOwnedDataPermission
from .serializers import AbonnementSerializer, MaisonCinemaSerializer, SalleSerializer


class MaisonCinemaViewSet(viewsets.ModelViewSet):
    serializer_class = MaisonCinemaSerializer
    permission_classes = (CinemaAccessPermission,)

    def get_queryset(self):
        queryset = MaisonCinema.objects.select_related("gestionnaire")
        user = self.request.user
        if user.is_authenticated and user.is_staff:
            return queryset
        if user.is_authenticated and user.role == "gestionnaire":
            return queryset.filter(gestionnaire=user)
        return queryset.filter(actif=True)

    def perform_create(self, serializer):
        serializer.save(gestionnaire=self.request.user)


class SalleViewSet(viewsets.ModelViewSet):
    serializer_class = SalleSerializer
    permission_classes = (ManagerOwnedDataPermission,)

    def get_queryset(self):
        queryset = Salle.objects.select_related("cinema")
        user = self.request.user
        if user.is_staff:
            return queryset
        return queryset.filter(cinema__gestionnaire=user)

    def perform_create(self, serializer):
        cinema = serializer.validated_data["cinema"]
        if not self.request.user.is_staff and cinema.gestionnaire_id != self.request.user.pk:
            raise PermissionDenied("Vous ne pouvez gerer que les salles de vos cinemas.")
        serializer.save()


class AbonnementViewSet(viewsets.ModelViewSet):
    serializer_class = AbonnementSerializer
    permission_classes = (ManagerOwnedDataPermission,)

    def get_queryset(self):
        queryset = Abonnement.objects.select_related("cinema")
        user = self.request.user
        if user.is_staff:
            return queryset
        return queryset.filter(cinema__gestionnaire=user)

    def perform_create(self, serializer):
        cinema = serializer.validated_data["cinema"]
        if not self.request.user.is_staff and cinema.gestionnaire_id != self.request.user.pk:
            raise PermissionDenied("Vous ne pouvez gerer que les abonnements de vos cinemas.")
        serializer.save()

