import re

from rest_framework import serializers

from ..models import Role, SchoolClass, Subject, User
from .auth import PhoneField

GRADE_RE = re.compile(r"^(\d{1,2})")


def grade_of(name):
    m = GRADE_RE.match(name or "")
    g = int(m.group(1)) if m else 0
    return g if 1 <= g <= 11 else 0


class UserWriteSerializer(serializers.Serializer):
    """Foydalanuvchi qo‘shish / tahrirlash (administrator)."""
    phone = PhoneField()
    name = serializers.CharField(min_length=2, max_length=60)
    role = serializers.ChoiceField(choices=Role.choices)
    cls = serializers.CharField(required=False, allow_blank=True)
    lang = serializers.ChoiceField(choices=["uz", "ru"], required=False, default="uz")
    branch = serializers.CharField(required=False, allow_blank=True, max_length=40)
    subject = serializers.CharField(required=False, allow_blank=True, max_length=60)
    children = serializers.ListField(child=PhoneField(), required=False)
    parent = PhoneField(required=False, allow_blank=True)  # o‘quvchini ota-onaga bog‘lash

    def validate_name(self, v):
        return " ".join(v.split())

    def validate(self, a):
        if a["role"] == Role.STUDENT:
            c = SchoolClass.objects.filter(name=(a.get("cls") or "").upper()).first()
            if not c:
                raise serializers.ValidationError({"cls": "Sinf topilmadi — avval “Sinflar” bo‘limida oching"})
            a["school_class"] = c
        if a.get("children"):
            found = set(User.objects.filter(phone__in=a["children"], role=Role.STUDENT).values_list("phone", flat=True))
            missing = [p for p in a["children"] if p not in found]
            if missing:
                raise serializers.ValidationError({"children": f"O‘quvchi topilmadi: {', '.join(missing)}"})
        return a


class BulkUsersSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=[Role.STUDENT, Role.TEACHER, Role.PARENT])
    lines = serializers.CharField(max_length=50000)


class MoveStudentsSerializer(serializers.Serializer):
    students = serializers.ListField(child=PhoneField(), min_length=1)
    cls = serializers.CharField()


class ClassSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=10)
    room = serializers.CharField(required=False, allow_blank=True, max_length=10)
    homeroom = PhoneField(required=False, allow_blank=True, allow_null=True)
    branch = serializers.CharField(required=False, allow_blank=True, max_length=40)

    def validate_name(self, v):
        v = v.strip().upper().replace(" ", "")
        if not grade_of(v):
            raise serializers.ValidationError("Nom 1–11 raqami bilan boshlansin, masalan 5-A")
        return v


class AssignmentSerializer(serializers.Serializer):
    teacher = PhoneField(required=False, allow_blank=True, allow_null=True)


class SlotSerializer(serializers.Serializer):
    weekday = serializers.IntegerField(min_value=1, max_value=6)
    period = serializers.IntegerField(min_value=1, max_value=8)
    subject = serializers.CharField(required=False, allow_blank=True, allow_null=True)


class SubjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Subject
        fields = ["name", "icon", "color"]


class TermSerializer(serializers.Serializer):
    """{"n": 2, "from": "2026-11-09", "to": "2026-12-26"}"""
    n = serializers.IntegerField(min_value=1, max_value=4)

    def to_internal_value(self, data):
        v = super().to_internal_value(data)
        f = serializers.DateField()
        try:
            v["start"], v["end"] = f.to_internal_value(data.get("from")), f.to_internal_value(data.get("to"))
        except serializers.ValidationError:
            raise serializers.ValidationError("Chorak sanalari noto‘g‘ri")
        if v["start"] > v["end"]:
            raise serializers.ValidationError("Chorak tugash sanasi boshlanishidan keyin bo‘lsin")
        return v


class SchoolSettingsSerializer(serializers.Serializer):
    name = serializers.CharField(required=False, max_length=80)
    year = serializers.CharField(required=False, max_length=12, allow_blank=True)
    fee = serializers.IntegerField(required=False, min_value=0)
    feeDay = serializers.IntegerField(required=False, min_value=1, max_value=28)
    terms = TermSerializer(many=True, required=False)
    bells = serializers.ListField(child=serializers.ListField(child=serializers.RegexField(r"^\d{2}:\d{2}$"), min_length=2, max_length=2),
                                  required=False, max_length=10)
