"""Ochiq sayt: filiallar, kurslar va ariza formasi."""
import re

from rest_framework import serializers

from ..models import Application, Branch, Course, Service
from .auth import PhoneField

SHORT_LIST = serializers.ListField(child=serializers.CharField(max_length=80), max_length=20, required=False)


def slug(text):
    tr = str.maketrans({"‘": "", "’": "", "ʻ": "", "'": "", "`": ""})
    return re.sub(r"[^a-z0-9]+", "-", text.lower().translate(tr)).strip("-")[:40] or "x"


class BranchSerializer(serializers.Serializer):
    code = serializers.SlugField(max_length=40, required=False)
    name = serializers.CharField(min_length=2, max_length=60)
    service = serializers.ChoiceField(choices=Service.choices)
    address = serializers.CharField(max_length=200, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=40, required=False, allow_blank=True)
    hours = serializers.CharField(max_length=80, required=False, allow_blank=True)
    lat = serializers.FloatField(min_value=-90, max_value=90, required=False, allow_null=True)
    lng = serializers.FloatField(min_value=-180, max_value=180, required=False, allow_null=True)
    aliases = serializers.ListField(child=serializers.CharField(max_length=40), max_length=10, required=False)
    order = serializers.IntegerField(min_value=0, max_value=999, required=False)
    active = serializers.BooleanField(required=False)


class CourseSerializer(serializers.Serializer):
    code = serializers.SlugField(max_length=40, required=False)
    kind = serializers.ChoiceField(choices=Course.Kind.choices)
    title = serializers.CharField(min_length=2, max_length=60)
    emoji = serializers.CharField(max_length=8, required=False, allow_blank=True)
    color = serializers.RegexField(r"^#[0-9a-fA-F]{6}$", required=False)
    desc = serializers.CharField(max_length=400, required=False, allow_blank=True)
    points = SHORT_LIST
    units = SHORT_LIST
    grade_min = serializers.IntegerField(min_value=1, max_value=11, required=False, allow_null=True)
    grade_max = serializers.IntegerField(min_value=1, max_value=11, required=False, allow_null=True)
    age_min = serializers.IntegerField(min_value=2, max_value=18, required=False, allow_null=True)
    age_max = serializers.IntegerField(min_value=2, max_value=18, required=False, allow_null=True)
    price = serializers.IntegerField(min_value=0, max_value=100_000_000, required=False, allow_null=True)
    teacher = serializers.CharField(max_length=40, required=False, allow_blank=True)
    order = serializers.IntegerField(min_value=0, max_value=999, required=False)
    active = serializers.BooleanField(required=False)

    def validate(self, a):
        for lo, hi, what in (("grade_min", "grade_max", "Sinf"), ("age_min", "age_max", "Yosh")):
            if a.get(lo) and a.get(hi) and a[lo] > a[hi]:
                raise serializers.ValidationError({hi: f"{what} oralig‘i noto‘g‘ri"})
        return a


class ApplicationCreateSerializer(serializers.Serializer):
    service = serializers.ChoiceField(choices=Service.choices)
    branch = serializers.CharField(max_length=40)
    course = serializers.CharField(max_length=40, required=False, allow_blank=True)
    grade = serializers.IntegerField(min_value=1, max_value=11, required=False, allow_null=True)
    parent = serializers.CharField(min_length=2, max_length=60)
    phone = PhoneField()
    child = serializers.CharField(min_length=2, max_length=60)
    age = serializers.IntegerField(min_value=2, max_value=18)
    now = serializers.CharField(max_length=30, required=False, allow_blank=True)
    pref = serializers.CharField(max_length=60, required=False, allow_blank=True)
    diag = serializers.RegexField(r"^(A1|A2|B1|B2)?$", required=False, allow_blank=True)
    consent_data = serializers.BooleanField()
    consent_photo = serializers.BooleanField(required=False, default=False)
    source = serializers.CharField(max_length=60, required=False, allow_blank=True)

    def validate_consent_data(self, v):
        if not v:
            raise serializers.ValidationError("Ma’lumotlarni qayta ishlashga ota-ona roziligi kerak")
        return v

    def validate(self, a):
        b = Branch.objects.filter(code=a["branch"], is_active=True).first()
        if not b or b.service != a["service"]:
            raise serializers.ValidationError({"branch": "Bu yo‘nalish uchun filial topilmadi"})
        a["branch_obj"], a["course_obj"] = b, None
        if a.get("course"):
            c = Course.objects.filter(code=a["course"], kind=Course.Kind.CLUB, is_active=True).first()
            if not c or a["service"] != Service.CENTER:
                raise serializers.ValidationError({"course": "Kurs topilmadi"})
            a["course_obj"] = c
        if a["service"] != Service.SCHOOL:
            a["grade"] = None
        for f in ("parent", "child"):
            a[f] = " ".join(a[f].split())
        return a


class ApplicationPatchSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Application.Status.choices, required=False)
    note = serializers.CharField(max_length=500, required=False, allow_blank=True)
