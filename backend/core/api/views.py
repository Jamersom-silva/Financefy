# ================================================================
#  FINANCEFY — VIEWS.PY (VERSÃO FINAL, 100% CORRIGIDA E FUNCIONAL)
# ================================================================

from django.utils import timezone
from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.db import models, transaction, IntegrityError
from django.db.models.deletion import ProtectedError
from django.http import FileResponse, Http404
from rest_framework.exceptions import ValidationError, PermissionDenied
from rest_framework.decorators import action, authentication_classes
from rest_framework_simplejwt.exceptions import TokenError, InvalidToken
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken
from ..services import update_account_balance
from django_filters.rest_framework import DjangoFilterBackend

from rest_framework import viewsets, permissions, status, filters
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.generics import GenericAPIView
from rest_framework.throttling import AnonRateThrottle

from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken

from drf_spectacular.utils import extend_schema, OpenApiResponse

# Models
from ..models import Account, Category, Transaction, Attachment

# Serializers
from .serializers import (
    LoginSerializer,
    RegisterSerializer,
    AccountSerializer,
    CategorySerializer,
    TransactionSerializer,
    UpdateProfileSerializer,
    ChangePasswordSerializer,
    AttachmentSerializer,
)

# Permissions
from .permissions import IsOwner

User = get_user_model()


# ================================================================
# 🔹 THROTTLE PARA LOGIN
# ================================================================
class LoginThrottle(AnonRateThrottle):
    scope = "login"


# ================================================================
# 🔹 Cookies HttpOnly (Refresh Token)
# ================================================================
def set_refresh_cookie(response, token_str):
    response.set_cookie(
        settings.JWT_REFRESH_COOKIE_NAME,
        token_str,
        httponly=True,
        secure=settings.SIMPLE_JWT["AUTH_COOKIE_SECURE"],
        samesite=settings.SIMPLE_JWT["AUTH_COOKIE_SAMESITE"],
        path=settings.SIMPLE_JWT["AUTH_COOKIE_PATH"],
        max_age=int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()),
    )


def delete_refresh_cookie(response):
    response.delete_cookie(
        settings.JWT_REFRESH_COOKIE_NAME,
        path=settings.SIMPLE_JWT["AUTH_COOKIE_PATH"],
        samesite=settings.SIMPLE_JWT["AUTH_COOKIE_SAMESITE"],
    )


# ================================================================
# 🔹 REGISTER
# ================================================================
@extend_schema(
    request=RegisterSerializer,
    responses={201: OpenApiResponse(description="Usuário criado.")},
    tags=["Autenticação"]
)
@api_view(["POST"])
@permission_classes([permissions.AllowAny])
@authentication_classes([])
def register_user(request):
    validate_origin(request)
    serializer = RegisterSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    user = serializer.save()

    refresh = RefreshToken.for_user(user)

    response = Response({
        "user": {"id": user.id, "username": user.username, "email": user.email},
        "access": str(refresh.access_token)
    }, status=201)

    set_refresh_cookie(response, str(refresh))
    return response


# ================================================================
# 🔹 LOGIN
# ================================================================
@extend_schema(
    request=LoginSerializer,
    responses={200: OpenApiResponse(description="Login realizado.")},
    tags=["Autenticação"]
)
@api_view(["POST"])
@permission_classes([permissions.AllowAny])
@authentication_classes([])
@throttle_classes([LoginThrottle])
def login_user(request):
    validate_origin(request)
    serializer = LoginSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    username = serializer.validated_data["username"]
    password = serializer.validated_data["password"]

    user = authenticate(username=username, password=password)

    if not user:
        return Response({"detail": "Credenciais inválidas."}, status=401)

    refresh = RefreshToken.for_user(user)

    response = Response({
        "user": {"id": user.id, "username": user.username, "email": user.email},
        "access": str(refresh.access_token)
    })

    set_refresh_cookie(response, str(refresh))
    return response


# ================================================================
# 🔹 REFRESH VIA COOKIE
# ================================================================
@extend_schema(tags=["Autenticação"])
@api_view(["POST"])
@permission_classes([permissions.AllowAny])
@authentication_classes([])
def token_refresh_from_cookie(request):
    validate_origin(request)
    raw = request.COOKIES.get(settings.JWT_REFRESH_COOKIE_NAME)
    if not raw:
        return Response({"detail": "Refresh token ausente."}, status=401)
    try:
        token = RefreshToken(raw)
        user = User.objects.get(id=token["user_id"], is_active=True)
        serializer = TokenRefreshSerializer(data={"refresh": raw})
        serializer.is_valid(raise_exception=True)
    except (TokenError, InvalidToken, User.DoesNotExist):
        response = Response({"detail": "Refresh token inválido."}, status=401)
        delete_refresh_cookie(response)
        return response
    data = serializer.validated_data
    response = Response({"access": data["access"], "user": user_data(user)})
    if data.get("refresh"):
        set_refresh_cookie(response, data["refresh"])
    return response


def user_data(user):
    return {"id": user.id, "username": user.username, "email": user.email}


def validate_origin(request):
    # Cookies cross-site need an origin check against CSRF. Non-browser API clients
    # can omit Origin; browsers cannot forge an arbitrary Origin header.
    origin = request.headers.get("Origin")
    if origin and origin not in settings.CORS_ALLOWED_ORIGINS:
        raise PermissionDenied("Origem não autorizada.")


@extend_schema(tags=["Autenticação"])
@api_view(["POST"])
@permission_classes([permissions.AllowAny])
@authentication_classes([])
def logout_user(request):
    validate_origin(request)
    raw = request.COOKIES.get(settings.JWT_REFRESH_COOKIE_NAME)
    if raw:
        try:
            RefreshToken(raw).blacklist()
        except TokenError:
            pass
    response = Response({"detail": "Logout realizado."})
    delete_refresh_cookie(response)
    return response


# ================================================================
# 🔹 UPDATE PROFILE
# ================================================================
class UpdateProfileView(GenericAPIView):
    serializer_class = UpdateProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(user_data(request.user))

    def put(self, request):
        serializer = self.get_serializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"message": "Perfil atualizado.", "user": user_data(request.user)})


# ================================================================
# 🔹 CHANGE PASSWORD
# ================================================================
class ChangePasswordView(GenericAPIView):
    serializer_class = ChangePasswordSerializer
    permission_classes = [permissions.IsAuthenticated]

    def put(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        if not request.user.check_password(serializer.validated_data["old_password"]):
            return Response({"detail": "Senha antiga incorreta."}, status=400)

        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save()

        for token in OutstandingToken.objects.filter(user=request.user):
            BlacklistedToken.objects.get_or_create(token=token)
        response = Response({"message": "Senha alterada com sucesso!"})
        delete_refresh_cookie(response)
        return response


# ================================================================
# 🔹 SWAGGER SAFE QUERYSET
# ================================================================
def safe_queryset(self, Model):
    if getattr(self, "swagger_fake_view", False):
        return Model.objects.none()
    if not self.request or not self.request.user.is_authenticated:
        return Model.objects.none()
    return Model.objects.filter(owner=self.request.user)


# ================================================================
# 🔹 VIEWSETS
# ================================================================
class AccountViewSet(viewsets.ModelViewSet):
    serializer_class = AccountSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return safe_queryset(self, Account)

    @transaction.atomic
    def perform_create(self, serializer):
        account = serializer.save(owner=self.request.user)
        update_account_balance(account)

    @transaction.atomic
    def perform_update(self, serializer):
        Account.objects.select_for_update().get(pk=serializer.instance.pk)
        account = serializer.save()
        update_account_balance(account)


class CategoryViewSet(viewsets.ModelViewSet):
    serializer_class = CategorySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return safe_queryset(self, Category)

    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                serializer.save(owner=self.request.user)
        except IntegrityError:
            raise ValidationError({"name": "Esta categoria já existe."})

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError:
            raise ValidationError("Não é possível excluir uma categoria com transações.")


class TransactionViewSet(viewsets.ModelViewSet):
    serializer_class = TransactionSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwner]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["type", "category", "account"]
    search_fields = ["description"]
    ordering_fields = ["date", "amount"]

    def get_queryset(self):
        return safe_queryset(self, Transaction)

    @transaction.atomic
    def perform_create(self, serializer):
        account = Account.objects.select_for_update().get(pk=serializer.validated_data["account"].pk)
        serializer.save(owner=self.request.user)
        update_account_balance(account)

    @transaction.atomic
    def perform_update(self, serializer):
        old = serializer.instance.account_id
        new = serializer.validated_data.get("account", serializer.instance.account).pk
        accounts = list(Account.objects.select_for_update().filter(pk__in=[old, new]).order_by("pk"))
        serializer.save()
        for account in accounts:
            update_account_balance(account)

    @transaction.atomic
    def perform_destroy(self, instance):
        account = Account.objects.select_for_update().get(pk=instance.account_id)
        instance.delete()
        update_account_balance(account)

    # ============================================================
    # 🔥 MÉTODO RECENT — necessário para o FRONTEND
    # ============================================================
    def recent(self, request):
        qs = self.get_queryset().order_by("-date")[:5]

        data = [
            {
                "description": tx.description,
                "account": tx.account.name,
                "category": tx.category.name,
                "type": tx.type,
                "amount": tx.amount,
                "date": tx.date,
            }
            for tx in qs
        ]

        return Response(data)


# ================================================================
# 🔹 RELATÓRIOS
# ================================================================
def report_period(request):
    today = timezone.localdate()
    try:
        month = int(request.query_params.get("month", today.month))
        year = int(request.query_params.get("year", today.year))
        if not 1 <= month <= 12 or not 1 <= year <= 9999:
            raise ValueError
    except (ValueError, TypeError):
        raise ValidationError("Mês ou ano inválido.")
    return month, year


class MonthlyReportView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        month, year = report_period(request)

        qs = Transaction.objects.filter(owner=request.user, date__month=month, date__year=year)

        income = qs.filter(type="income").aggregate(total=models.Sum("amount"))["total"] or 0
        expense = qs.filter(type="expense").aggregate(total=models.Sum("amount"))["total"] or 0

        return Response({
            "month": month,
            "year": year,
            "total_income": income,
            "total_expense": expense,
            "balance": income - expense,
        })


class CategoryReportView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        month, year = report_period(request)

        qs = Transaction.objects.filter(owner=request.user, date__month=month, date__year=year)

        data = {row["category__name"]: row["total"] for row in qs.filter(type="expense").values("category__name").annotate(total=models.Sum("amount"))}

        return Response({
            "month": month,
            "year": year,
            "categories": data,
        })


# ================================================================
# 🔹 ANEXOS (PDFs)
# ================================================================
class AttachmentViewSet(viewsets.ModelViewSet):
    serializer_class = AttachmentSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwner]

    def get_queryset(self):
        qs = safe_queryset(self, Attachment)
        record = self.request.query_params.get("record")
        if record is not None:
            try:
                qs = qs.filter(record_id=int(record))
            except ValueError:
                raise ValidationError({"record": "Registro inválido."})
        return qs

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    @action(detail=True, methods=["get"])
    def download(self, request, pk=None):
        attachment = self.get_object()
        try:
            return FileResponse(attachment.file.open("rb"), as_attachment=True, filename=attachment.name or "documento.pdf", content_type="application/pdf")
        except FileNotFoundError:
            raise Http404("Arquivo não encontrado.")
