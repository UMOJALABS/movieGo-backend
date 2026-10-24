from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.http import HttpResponse, HttpResponseBadRequest
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import (
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    RegistrationSerializer,
    UserSerializer,
)

User = get_user_model()


class RegisterView(generics.CreateAPIView):
    serializer_class = RegistrationSerializer
    permission_classes = [permissions.AllowAny]

    def perform_create(self, serializer):
        with transaction.atomic():
            user = serializer.save()
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            activation_url = self.request.build_absolute_uri(
                reverse("activate", kwargs={"uidb64": uid, "token": token})
            )
            html_message = render_to_string(
                "accounts/acc_active_email.html",
                {"user": user, "activation_url": activation_url},
            )
            message = EmailMultiAlternatives(
                subject="Activez votre compte MovieGo",
                body=f"Activez votre compte MovieGo : {activation_url}",
                to=[user.email],
            )
            message.attach_alternative(html_message, "text/html")
            if message.send() != 1:
                raise RuntimeError(f"Activation email could not be sent to {user.email}.")


def activate(request, uidb64, token):
    try:
        user_id = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=user_id)
    except (TypeError, ValueError, OverflowError, UnicodeDecodeError, User.DoesNotExist):
        return HttpResponseBadRequest("Lien d’activation invalide ou expiré.")

    if not default_token_generator.check_token(user, token):
        return HttpResponseBadRequest("Lien d’activation invalide ou expiré.")

    user.is_active = True
    user.save(update_fields=["is_active"])
    return HttpResponse("Votre compte est activé. Vous pouvez vous connecter.")


class PasswordResetRequestView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = User.objects.filter(
            email__iexact=serializer.validated_data["email"],
            is_active=True,
        ).first()
        if user is not None:
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            reset_url = request.build_absolute_uri(
                reverse(
                    "password_reset_confirm",
                    kwargs={"uidb64": uid, "token": token},
                )
            )
            html_message = render_to_string(
                "accounts/password_reset_email.html",
                {"user": user, "reset_url": reset_url},
            )
            message = EmailMultiAlternatives(
                subject="Réinitialisez votre mot de passe MovieGo",
                body=f"Réinitialisez votre mot de passe MovieGo : {reset_url}",
                to=[user.email],
            )
            message.attach_alternative(html_message, "text/html")
            if message.send() != 1:
                raise RuntimeError(f"Password reset email could not be sent to {user.email}.")

        return Response(
            {"detail": "Si un compte actif correspond à cette adresse, un e-mail de réinitialisation a été envoyé."}
        )


class PasswordResetConfirmView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request, uidb64, token):
        try:
            user_id = force_str(urlsafe_base64_decode(uidb64))
            user = User.objects.get(pk=user_id, is_active=True)
        except (TypeError, ValueError, OverflowError, UnicodeDecodeError, User.DoesNotExist):
            return Response(
                {"detail": "Lien de réinitialisation invalide ou expiré."},
                status=400,
            )

        if not default_token_generator.check_token(user, token):
            return Response(
                {"detail": "Lien de réinitialisation invalide ou expiré."},
                status=400,
            )

        serializer = PasswordResetConfirmSerializer(
            data=request.data,
            context={"user": user},
        )
        serializer.is_valid(raise_exception=True)
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        return Response({"detail": "Votre mot de passe a été réinitialisé."})


class MeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        serializer = UserSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
