from django.contrib.auth.password_validation import validate_password
from django.contrib.auth import get_user_model
from rest_framework import serializers

User = get_user_model()


class RegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    role = serializers.ChoiceField(
        choices=(
            (User.Role.CLIENT, User.Role.CLIENT.label),
            (User.Role.GESTIONNAIRE, User.Role.GESTIONNAIRE.label),
        ),
        default=User.Role.CLIENT,
    )

    class Meta:
        model = User
        fields = ("id", "email", "password", "first_name", "last_name", "phone", "profile_photo", "role", "date_fin_essai")
        read_only_fields = ("date_fin_essai",)

    def create(self, validated_data):
        role = validated_data.pop("role", User.Role.CLIENT)
        return User.objects.create_user(role=role, is_active=False, **validated_data)


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_new_password(self, value):
        validate_password(value, user=self.context["user"])
        return value


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "first_name",
            "last_name",
            "phone",
            "profile_photo",
            "role",
            "latitude",
            "longitude",
            "date_creation",
            "date_fin_essai",
        )
        read_only_fields = ("id", "email", "role", "date_creation", "date_fin_essai")
