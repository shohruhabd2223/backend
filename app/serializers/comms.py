from rest_framework import serializers

from .auth import PhoneField


class ThreadOpenSerializer(serializers.Serializer):
    """Ota-ona ustozga yoki ustoz ota-onaga yozishma ochadi (o‘quvchi bo‘yicha)."""
    student = PhoneField()
    teacher = PhoneField(required=False)
    parent = PhoneField(required=False)


class MessageSerializer(serializers.Serializer):
    text = serializers.CharField(min_length=1, max_length=2000)


class AnnouncementSerializer(serializers.Serializer):
    title = serializers.CharField(min_length=3, max_length=80)
    text = serializers.CharField(min_length=3, max_length=1000)
    aud = serializers.ChoiceField(choices=["all", "parents", "students", "teachers"])
    cls = serializers.CharField(required=False, allow_blank=True, default="")


class ExcuseSerializer(serializers.Serializer):
    student = PhoneField()
    date = serializers.DateField()
    text = serializers.CharField(min_length=3, max_length=500)


class InvoiceGenerateSerializer(serializers.Serializer):
    month = serializers.RegexField(r"^\d{4}-(0[1-9]|1[0-2])$")


class PaySerializer(serializers.Serializer):
    method = serializers.ChoiceField(choices=["Naqd (kassa)", "Bank o‘tkazmasi", "Click", "Payme"])
