from django.urls import include, path

from accounts.views import RegisterView, TokenView

urlpatterns = [
    path("api/auth/register/", RegisterView.as_view()),
    path("api/auth/token/", TokenView.as_view()),
    path("api/wallet/", include("wallet.urls")),
    path("api/sessions/", include("consultations.urls")),
]
