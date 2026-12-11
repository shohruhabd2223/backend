import re

from rest_framework import serializers


def clean_phone(v):
    d = re.sub(r"\D", "", str(v or ""))
    if len(d) > 9 and d.startswith("998"):
        d = d[3:]
    if len(d) != 9:
        raise serializers.ValidationError("Telefon raqamini to‘liq kiriting — 9 ta raqam")
    return d


class PhoneField(serializers.CharField):
    def to_internal_value(self, data):
        return clean_phone(super().to_internal_value(data))


class OTPRequestSerializer(serializers.Serializer):
    phone = PhoneField()


class OTPVerifySerializer(serializers.Serializer):
    phone = PhoneField()
    code = serializers.RegexField(r"^\d{4,6}$", error_messages={"invalid": "Kod 4 ta raqamdan iborat"})
