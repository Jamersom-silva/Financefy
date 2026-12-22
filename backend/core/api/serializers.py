from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Sum
from decimal import Decimal

from ..models import Account, Category, Transaction, Attachment

User = get_user_model()

# ================================================================
# 🔹 REGISTRO DE USUÁRIO
# ================================================================
class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    class Meta:
        model = User
        fields = ["id", "username", "email", "password"]

    def validate_username(self, value):
        value = value.strip()

        if len(value) < 3:
            raise serializers.ValidationError("O nome de usuário deve ter pelo menos 3 caracteres.")

        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("Este nome de usuário já está em uso.")

        return value

    def validate_email(self, value):
        if value and User.objects.filter(email=value).exists():
            raise serializers.ValidationError("Este e-mail já está em uso.")
        return value

    def validate(self, attrs):
        user = User(username=attrs.get("username"), email=attrs.get("email", ""))
        try:
            validate_password(attrs["password"], user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages})
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(
            username=validated_data["username"],
            email=validated_data.get("email"),
            password=validated_data["password"],
        )


# ================================================================
# 🔹 CONTA
# ================================================================
class AccountSerializer(serializers.ModelSerializer):
    owner = serializers.ReadOnlyField(source="owner.username")
    current_balance = serializers.SerializerMethodField()

    def get_current_balance(self, obj):
        totals = obj.transactions.values("type").annotate(total=Sum("amount"))
        amounts = {item["type"]: item["total"] for item in totals}
        return str(obj.initial_balance + amounts.get("income", Decimal("0")) - amounts.get("expense", Decimal("0")))

    class Meta:
        model = Account
        fields = [
            "id",
            "name",
            "initial_balance",
            "current_balance",
            "created_at",
            "owner",
        ]
        read_only_fields = ["id", "created_at", "owner", "current_balance"]

    def validate_initial_balance(self, value):
        if value < 0:
            raise serializers.ValidationError("O saldo inicial não pode ser negativo.")
        return value


# ================================================================
# 🔹 CATEGORIA
# ================================================================
class CategorySerializer(serializers.ModelSerializer):
    owner = serializers.ReadOnlyField(source="owner.username")

    class Meta:
        model = Category
        fields = ["id", "name", "type", "owner", "created_at"]
        read_only_fields = ["id", "created_at", "owner"]

    def validate(self, attrs):
        name = attrs.get("name", getattr(self.instance, "name", None))
        kind = attrs.get("type", getattr(self.instance, "type", None))
        qs = Category.objects.filter(owner=self.context["request"].user, name=name, type=kind)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
            if kind != self.instance.type and self.instance.transactions.exists():
                raise serializers.ValidationError({"type": "Não altere o tipo de uma categoria que possui transações."})
        if qs.exists():
            raise serializers.ValidationError({"name": "Esta categoria já existe."})
        return attrs

    def validate_name(self, value):
        value = value.strip()

        if len(value) < 2:
            raise serializers.ValidationError("O nome da categoria deve ter pelo menos 2 caracteres.")

        return value


# ================================================================
# 🔹 TRANSAÇÃO
# ================================================================
class TransactionSerializer(serializers.ModelSerializer):
    owner = serializers.ReadOnlyField(source="owner.username")
    account_name = serializers.ReadOnlyField(source="account.name")
    category_name = serializers.ReadOnlyField(source="category.name")

    account = serializers.PrimaryKeyRelatedField(queryset=Account.objects.all())
    category = serializers.PrimaryKeyRelatedField(queryset=Category.objects.all())

    class Meta:
        model = Transaction
        fields = [
            "id",
            "owner",
            "account",
            "account_name",
            "category",
            "category_name",
            "description",
            "amount",
            "type",
            "date",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "owner",
            "created_at",
            "account_name",
            "category_name",
        ]

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("O valor da transação deve ser positivo.")
        return value

    def validate(self, data):
        category = data.get("category", getattr(self.instance, "category", None))
        kind = data.get("type", getattr(self.instance, "type", None))
        if category.type != kind:
            raise serializers.ValidationError(
                "A categoria e a transação devem ter o mesmo tipo."
            )
        return data

    def validate_account(self, value):
        if value.owner != self.context["request"].user:
            raise serializers.ValidationError("Essa conta não pertence ao usuário logado.")
        return value

    def validate_category(self, value):
        if value.owner != self.context["request"].user:
            raise serializers.ValidationError("Essa categoria não pertence ao usuário logado.")
        return value


# ================================================================
# 🔹 UPDATE PROFILE
# ================================================================
class UpdateProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["username", "email"]

    def validate_username(self, value):
        value = value.strip()

        if len(value) < 3:
            raise serializers.ValidationError("O nome de usuário deve ter pelo menos 3 caracteres.")

        return value


    def validate_email(self, value):
        if value and User.objects.filter(email__iexact=value).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError("Este e-mail já está em uso.")
        return value


# ================================================================
# 🔹 CHANGE PASSWORD
# ================================================================
class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_new_password(self, value):
        try:
            validate_password(value, user=self.context["request"].user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)
        return value


# ================================================================
# 🔹 ANEXOS (PDFs)
# ================================================================
class AttachmentSerializer(serializers.ModelSerializer):
    owner = serializers.ReadOnlyField(source="owner.username")
    file = serializers.FileField(write_only=True)
    download_url = serializers.HyperlinkedIdentityField(view_name="attachments-download")
    name = serializers.CharField(required=False)

    class Meta:
        model = Attachment
        fields = ["id", "owner", "name", "type", "record", "file", "download_url", "uploaded_at"]
        read_only_fields = ["id", "owner", "uploaded_at"]

    def validate_record(self, value):
        if value and value.group.owner_id != self.context["request"].user.id:
            raise serializers.ValidationError("Registro não pertence ao usuário.")
        return value

    def validate_file(self, value):
        if value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError("O arquivo não pode ultrapassar 5 MB.")
        signature = value.read(5)
        value.seek(0)
        if signature != b"%PDF-" or not value.name.lower().endswith(".pdf"):
            raise serializers.ValidationError("Somente arquivos PDF são permitidos.")
        return value

    def create(self, validated_data):
        validated_data.setdefault("name", validated_data["file"].name[:255])
        return super().create(validated_data)


# ================================================================
# 🔹 LOGIN
# ================================================================
class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)