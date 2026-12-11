"""Audit jurnali: kim, qachon, nimani o‘zgartirdi (baho, davomat, to‘lov, rol)."""
from ..models import AuditLog


def log(actor, action, entity, entity_id="", **data):
    AuditLog.objects.create(actor=actor if getattr(actor, "pk", None) else None, action=action, entity=entity,
                            entity_id=str(entity_id), data=data)
