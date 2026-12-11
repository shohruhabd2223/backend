from rest_framework import serializers

from .auth import PhoneField

STATUS = ["p", "l", "a", "e"]


class AttendanceSerializer(serializers.Serializer):
    """{"marks": {"901234567": "p" | "l" | "a" | "e" | null}} — null belgini o‘chiradi."""
    marks = serializers.DictField(child=serializers.ChoiceField(choices=STATUS, allow_null=True))


class LessonPatchSerializer(serializers.Serializer):
    topic = serializers.CharField(max_length=120, allow_blank=True)


class GradeSerializer(serializers.Serializer):
    student = PhoneField()
    subject = serializers.CharField()
    date = serializers.DateField()
    period = serializers.IntegerField(min_value=0, max_value=8, required=False, default=0)
    value = serializers.IntegerField(min_value=2, max_value=5)
    kind = serializers.ChoiceField(choices=["dars", "nazorat", "uy"], default="dars")
    note = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")


class GradePatchSerializer(serializers.Serializer):
    value = serializers.IntegerField(min_value=2, max_value=5, required=False)
    kind = serializers.ChoiceField(choices=["dars", "nazorat", "uy"], required=False)
    note = serializers.CharField(max_length=200, required=False, allow_blank=True)


class FinalGradeSerializer(serializers.Serializer):
    student = PhoneField()
    subject = serializers.CharField()
    term = serializers.IntegerField(min_value=1, max_value=4)
    value = serializers.IntegerField(min_value=2, max_value=5, allow_null=True)


class HomeworkSerializer(serializers.Serializer):
    cls = serializers.CharField()
    subject = serializers.CharField()
    title = serializers.CharField(min_length=2, max_length=100)
    text = serializers.CharField(min_length=3, max_length=2000)
    date = serializers.DateField(required=False)
    due = serializers.DateField()

    def validate(self, a):
        if a.get("date") and a["due"] < a["date"]:
            raise serializers.ValidationError({"due": "Muddat berilgan kundan oldin bo‘lmasin"})
        return a


class SubmitSerializer(serializers.Serializer):
    text = serializers.CharField(min_length=2, max_length=4000)


class CheckSerializer(serializers.Serializer):
    student = PhoneField()
    value = serializers.IntegerField(min_value=2, max_value=5, allow_null=True)  # null — qayta topshirishga qaytarish
    note = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")


class RemarkSerializer(serializers.Serializer):
    student = PhoneField()
    subject = serializers.CharField(required=False, allow_blank=True, default="")
    kind = serializers.ChoiceField(choices=["+", "-"])
    text = serializers.CharField(min_length=5, max_length=400)


class PracticeSerializer(serializers.Serializer):
    s = serializers.CharField(max_length=40)
    g = serializers.IntegerField(min_value=1, max_value=11, required=False, default=1)
    tp = serializers.CharField(max_length=60, required=False, allow_blank=True, default="")
    sc = serializers.IntegerField(min_value=0, max_value=100)
    tot = serializers.IntegerField(min_value=1, max_value=100)
    dur = serializers.IntegerField(min_value=0, max_value=36000, required=False, default=0)

    def validate(self, a):
        if a["sc"] > a["tot"]:
            raise serializers.ValidationError("Natija noto‘g‘ri")
        return a
