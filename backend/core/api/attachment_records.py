# src/core/api/attachment_records.py
from rest_framework import serializers, viewsets, permissions
from ..models import AttachmentRecord, AttachmentGroup
from rest_framework.exceptions import ValidationError
from django.db import transaction, IntegrityError

# ================================================================
# 🔹 SERIALIZER
# ================================================================
class AttachmentRecordSerializer(serializers.ModelSerializer):
    group_name = serializers.ReadOnlyField(source="group.name")

    def validate_group(self, value):
        if value.owner_id != self.context["request"].user.id:
            raise ValidationError("Grupo não pertence ao usuário.")
        return value

    def validate_year(self, value):
        if not 1 <= value <= 9999:
            raise ValidationError("Ano inválido.")
        return value

    class Meta:
        model = AttachmentRecord
        fields = ["id", "group", "group_name", "month", "year", "created_at"]
        read_only_fields = ["id", "group_name", "created_at"]


# ================================================================
# 🔹 VIEWSET
# ================================================================
class AttachmentRecordViewSet(viewsets.ModelViewSet):
    serializer_class = AttachmentRecordSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        """Filtra registros apenas do usuário + filtro por grupo (opcional)"""
        qs = AttachmentRecord.objects.filter(group__owner=self.request.user)

        group_id = self.request.query_params.get("group")
        if group_id:
            try:
                qs = qs.filter(group_id=int(group_id))
            except ValueError:
                raise ValidationError({"group": "Grupo inválido."})

        return qs.order_by("-year", "-month")

    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                serializer.save()
        except IntegrityError:
            raise ValidationError("Este mês já está cadastrado no grupo.")
