"""Compatibilidade para imports antigos; as implementações ativas são centralizadas."""
from .attachment_groups import AttachmentGroupViewSet, AttachmentGroupSerializer
from .attachment_records import AttachmentRecordViewSet, AttachmentRecordSerializer
from .views import AttachmentViewSet
from .serializers import AttachmentSerializer
