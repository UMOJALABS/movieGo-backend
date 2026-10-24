from allauth.headless.tokens.strategies.sessions import SessionTokenStrategy
from rest_framework_simplejwt.tokens import RefreshToken


class MovieGoTokenStrategy(SessionTokenStrategy):
    def create_access_token_payload(self, request):
        refresh = RefreshToken.for_user(request.user)
        return {
            "access": str(refresh.access_token),
            "refresh": str(refresh),
        }
