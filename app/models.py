"""Katta Tanaffus — ma’lumotlar modeli (TZ: 16-bo‘lim).

Foydalanuvchi telefon raqami bilan kiradi (9 raqam, +998 siz). Rol — student | teacher | parent | admin.
Sinf, fan va ustoz biriktirish, dars jadvali, davomat, baholar, uy vazifalari, xabarlar, e’lonlar, to‘lovlar."""
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone

phone_validator = RegexValidator(r"^\d{9}$", "Telefon raqami 9 ta raqamdan iborat bo‘lsin (masalan 901234567).")


class Role(models.TextChoices):
    STUDENT = "student", "O‘quvchi"
    TEACHER = "teacher", "Ustoz"
    PARENT = "parent", "Ota-ona"
    ADMIN = "admin", "Administrator"


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, phone, name, role=Role.STUDENT, password=None, **extra):
        if not phone:
            raise ValueError("Telefon raqami kerak")
        user = self.model(phone=phone, name=name, role=role, **extra)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()  # kirish — SMS kod bilan
        user.full_clean(exclude=["password"])
        user.save(using=self._db)
        return user

    def create_superuser(self, phone, name, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        return self.create_user(phone, name, Role.ADMIN, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    phone = models.CharField("telefon", max_length=9, unique=True, validators=[phone_validator])
    name = models.CharField("ism familiya", max_length=60)
    role = models.CharField("rol", max_length=10, choices=Role.choices, default=Role.STUDENT, db_index=True)
    # o‘quvchi
    school_class = models.ForeignKey("SchoolClass", verbose_name="sinf", null=True, blank=True, on_delete=models.SET_NULL, related_name="students")
    lang = models.CharField("ta’lim tili", max_length=2, choices=[("uz", "O‘zbekcha"), ("ru", "Русский")], default="uz")
    branch = models.CharField("filial", max_length=40, blank=True, default="uchtepa")
    # ustoz
    subject = models.CharField("mutaxassislik", max_length=60, blank=True)
    # ota-ona → farzandlar
    children = models.ManyToManyField("self", symmetrical=False, related_name="parents", blank=True, verbose_name="farzandlar")
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    objects = UserManager()
    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS = ["name"]

    class Meta:
        ordering = ["name"]
        verbose_name = "foydalanuvchi"
        verbose_name_plural = "foydalanuvchilar"

    def __str__(self):
        return f"{self.name} ({self.get_role_display()})"

    @property
    def grade(self):
        return self.school_class.grade if self.school_class_id else None

    def save(self, *args, **kwargs):
        if self.role == Role.ADMIN:
            self.is_staff = True
        super().save(*args, **kwargs)


class School(models.Model):
    """Yagona yozuv (id=1): maktab sozlamalari."""
    name = models.CharField(max_length=80, default="Katta Tanaffus maktabi")
    year = models.CharField(max_length=12, default="2026–2027")
    fee = models.PositiveIntegerField("oylik to‘lov, so‘m", default=0)
    fee_day = models.PositiveSmallIntegerField("to‘lov sanasi", default=5, validators=[MinValueValidator(1), MaxValueValidator(28)])
    bells = models.JSONField("qo‘ng‘iroq vaqtlari", default=list)

    class Meta:
        verbose_name = verbose_name_plural = "maktab sozlamalari"

    @classmethod
    def get(cls):
        obj, _ = cls.objects.get_or_create(pk=1, defaults={"bells": DEFAULT_BELLS})
        return obj

    def __str__(self):
        return self.name


DEFAULT_BELLS = [["08:00", "08:45"], ["08:55", "09:40"], ["09:55", "10:40"], ["10:50", "11:35"], ["11:45", "12:30"], ["12:40", "13:25"], ["13:35", "14:20"]]


class Term(models.Model):
    n = models.PositiveSmallIntegerField("chorak", unique=True, validators=[MinValueValidator(1), MaxValueValidator(4)])
    start = models.DateField()
    end = models.DateField()

    class Meta:
        ordering = ["n"]
        verbose_name = "chorak"
        verbose_name_plural = "choraklar"

    def __str__(self):
        return f"{self.n}-chorak"


class Subject(models.Model):
    code = models.SlugField(max_length=40, unique=True)
    name = models.CharField(max_length=60)
    icon = models.CharField(max_length=8, default="📘")
    color = models.CharField(max_length=9, default="#7c3aed")
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "name"]
        verbose_name = "fan"
        verbose_name_plural = "fanlar"

    def __str__(self):
        return self.name


class SchoolClass(models.Model):
    name = models.CharField("sinf", max_length=10, unique=True)  # 5-A
    grade = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(11)])
    homeroom = models.ForeignKey(User, verbose_name="sinf rahbari", null=True, blank=True, on_delete=models.SET_NULL, related_name="homeroom_classes")
    room = models.CharField("xona", max_length=10, blank=True)
    branch = models.CharField("filial", max_length=40, default="uchtepa")

    class Meta:
        ordering = ["grade", "name"]
        verbose_name = "sinf"
        verbose_name_plural = "sinflar"

    def __str__(self):
        return self.name


class Assignment(models.Model):
    """Sinfda qaysi fanni qaysi ustoz o‘tadi."""
    school_class = models.ForeignKey(SchoolClass, on_delete=models.CASCADE, related_name="assignments")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="assignments")
    teacher = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="assignments")

    class Meta:
        unique_together = [("school_class", "subject")]
        verbose_name = "fan biriktirish"
        verbose_name_plural = "fan biriktirishlar"


class TimetableSlot(models.Model):
    school_class = models.ForeignKey(SchoolClass, on_delete=models.CASCADE, related_name="slots")
    weekday = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(6)])  # 1 = Dushanba
    period = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(8)])
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)

    class Meta:
        unique_together = [("school_class", "weekday", "period")]
        ordering = ["weekday", "period"]
        verbose_name = "dars jadvali katagi"
        verbose_name_plural = "dars jadvali"


class Lesson(models.Model):
    """O‘tilgan dars haqida: mavzu va ota-onalarga yuborilgan xabarlar."""
    school_class = models.ForeignKey(SchoolClass, on_delete=models.CASCADE, related_name="lessons")
    date = models.DateField()
    period = models.PositiveSmallIntegerField()
    topic = models.CharField(max_length=120, blank=True)
    teacher = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    notified = models.JSONField(default=list, blank=True)  # xabar yuborilgan o‘quvchilar telefonlari

    class Meta:
        unique_together = [("school_class", "date", "period")]
        verbose_name = "dars"
        verbose_name_plural = "darslar"


class Attendance(models.Model):
    class Status(models.TextChoices):
        PRESENT = "p", "Keldi"
        LATE = "l", "Kechikdi"
        ABSENT = "a", "Kelmadi"
        EXCUSED = "e", "Sababli"

    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name="attendance")
    school_class = models.ForeignKey(SchoolClass, on_delete=models.CASCADE, related_name="attendance")
    date = models.DateField(db_index=True)
    period = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=1, choices=Status.choices)
    marked_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("student", "date", "period")]
        verbose_name = "davomat"
        verbose_name_plural = "davomat"


class Homework(models.Model):
    school_class = models.ForeignKey(SchoolClass, on_delete=models.CASCADE, related_name="homework")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    teacher = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="given_homework")
    title = models.CharField(max_length=100)
    text = models.TextField(max_length=2000)
    given = models.DateField(default=timezone.localdate)
    due = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-due", "-id"]
        verbose_name = "uy vazifasi"
        verbose_name_plural = "uy vazifalari"

    def __str__(self):
        return self.title


class Grade(models.Model):
    class Kind(models.TextChoices):
        LESSON = "dars", "Darsdagi javob"
        TEST = "nazorat", "Nazorat ishi"
        HOMEWORK = "uy", "Uy vazifasi"
        TERM = "chorak", "Chorak bahosi"

    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name="grades")
    school_class = models.ForeignKey(SchoolClass, on_delete=models.CASCADE, related_name="grades")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    date = models.DateField(db_index=True)
    period = models.PositiveSmallIntegerField(default=0)
    value = models.PositiveSmallIntegerField(validators=[MinValueValidator(2), MaxValueValidator(5)])
    kind = models.CharField(max_length=8, choices=Kind.choices, default=Kind.LESSON)
    term = models.PositiveSmallIntegerField(null=True, blank=True)  # faqat chorak bahosi uchun
    note = models.CharField(max_length=200, blank=True)
    teacher = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="given_grades")
    homework = models.ForeignKey(Homework, null=True, blank=True, on_delete=models.CASCADE, related_name="grades")
    created_at = models.DateTimeField(default=timezone.now)
    edited_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["date", "created_at"]
        indexes = [models.Index(fields=["student", "subject"]), models.Index(fields=["school_class", "subject"])]
        verbose_name = "baho"
        verbose_name_plural = "baholar"


class Submission(models.Model):
    class Status(models.TextChoices):
        SENT = "sent", "Tekshiruvda"
        CHECKED = "checked", "Tekshirildi"
        RETURNED = "returned", "Qayta topshirish"

    homework = models.ForeignKey(Homework, on_delete=models.CASCADE, related_name="submissions")
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name="submissions")
    text = models.TextField(max_length=4000, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.SENT)
    value = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(2), MaxValueValidator(5)])
    note = models.CharField(max_length=200, blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    checked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = [("homework", "student")]
        verbose_name = "javob"
        verbose_name_plural = "javoblar"


class Remark(models.Model):
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name="remarks")
    teacher = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="+")
    subject = models.ForeignKey(Subject, null=True, blank=True, on_delete=models.SET_NULL)
    kind = models.CharField(max_length=1, choices=[("+", "Yutuq"), ("-", "E’tibor")], default="+")
    text = models.CharField(max_length=400)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "ustoz izohi"
        verbose_name_plural = "ustoz izohlari"


class Thread(models.Model):
    """Ota-ona ↔ ustoz yozishmasi (bitta o‘quvchi bo‘yicha). 13 yoshgacha bola bilan chat yo‘q (TZ: AI-G3)."""
    parent = models.ForeignKey(User, on_delete=models.CASCADE, related_name="parent_threads")
    teacher = models.ForeignKey(User, on_delete=models.CASCADE, related_name="teacher_threads")
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("parent", "teacher", "student")]
        verbose_name = "yozishma"
        verbose_name_plural = "yozishmalar"


class Message(models.Model):
    thread = models.ForeignKey(Thread, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name="+")
    text = models.TextField(max_length=2000)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["created_at", "id"]
        verbose_name = "xabar"
        verbose_name_plural = "xabarlar"


class ThreadRead(models.Model):
    thread = models.ForeignKey(Thread, on_delete=models.CASCADE, related_name="reads")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="+")
    read_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = [("thread", "user")]


class Announcement(models.Model):
    class Audience(models.TextChoices):
        ALL = "all", "Hammaga"
        PARENTS = "parents", "Ota-onalarga"
        STUDENTS = "students", "O‘quvchilarga"
        TEACHERS = "teachers", "Ustozlarga"

    title = models.CharField(max_length=80)
    text = models.TextField(max_length=1000)
    audience = models.CharField(max_length=10, choices=Audience.choices, default=Audience.ALL)
    school_class = models.ForeignKey(SchoolClass, null=True, blank=True, on_delete=models.CASCADE)
    author = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "e’lon"
        verbose_name_plural = "e’lonlar"


class Invoice(models.Model):
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name="invoices")
    month = models.CharField(max_length=7, validators=[RegexValidator(r"^\d{4}-\d{2}$")])  # 2026-12
    amount = models.PositiveIntegerField()
    due = models.DateField()
    paid_at = models.DateTimeField(null=True, blank=True)
    method = models.CharField(max_length=30, blank=True)
    marked_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        unique_together = [("student", "month")]
        ordering = ["-month"]
        verbose_name = "hisob"
        verbose_name_plural = "hisoblar"


class Excuse(models.Model):
    """Ota-ona yozgan qoldirish sababi."""
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name="excuses")
    date = models.DateField()
    text = models.CharField(max_length=500)
    author = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = [("student", "date")]
        verbose_name = "sabab"
        verbose_name_plural = "sabablar"


class PracticeResult(models.Model):
    """Uy vazifasi ilovasidagi mashq natijasi (uy-vazifasi/)."""
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name="practice")
    subject = models.CharField(max_length=40)
    grade = models.PositiveSmallIntegerField(default=1)
    topic = models.CharField(max_length=60, blank=True)
    score = models.PositiveSmallIntegerField()
    total = models.PositiveSmallIntegerField()
    duration = models.PositiveIntegerField(default=0)  # soniya
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]


class OTPCode(models.Model):
    phone = models.CharField(max_length=9, db_index=True)
    code_hash = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)


class AuditLog(models.Model):
    """Baho, davomat, to‘lov, rol o‘zgarishlari tarixi (TZ: NFR-10, DS-3)."""
    actor = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="+")
    action = models.CharField(max_length=40)
    entity = models.CharField(max_length=30)
    entity_id = models.CharField(max_length=40, blank=True)
    data = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "audit yozuvi"
        verbose_name_plural = "audit jurnali"


# ---------- ochiq sayt: filiallar, kurslar, arizalar ----------
class Service(models.TextChoices):
    SCHOOL = "maktab", "Maktab"
    KINDERGARTEN = "bogcha", "Bog‘cha"
    CENTER = "markaz", "O‘quv markazi"


class Branch(models.Model):
    """Filial (saytdagi “Filiallar”, ariza formasi, sinflarning filiali)."""
    code = models.SlugField("kod", max_length=40, unique=True)  # novza, uchtepa …
    name = models.CharField("nomi", max_length=60)
    service = models.CharField("yo‘nalish", max_length=10, choices=Service.choices)
    address = models.CharField("manzil", max_length=200, blank=True)
    phone = models.CharField("telefon", max_length=40, blank=True)
    hours = models.CharField("ish vaqti", max_length=80, blank=True)
    lat = models.FloatField(null=True, blank=True)
    lng = models.FloatField(null=True, blank=True)
    aliases = models.JSONField("boshqa nomlari (qidiruv uchun)", default=list, blank=True)
    order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField("saytda ko‘rinadi", default=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "filial"
        verbose_name_plural = "filiallar"

    def __str__(self):
        return f"{self.name} — {self.get_service_display()}"


class Course(models.Model):
    """Yo‘nalishlar sahifasidagi kurs: maktab fani (subject) yoki o‘quv markazi kursi/to‘garagi (club)."""
    class Kind(models.TextChoices):
        SUBJECT = "subject", "Maktab fani"
        CLUB = "club", "O‘quv markazi kursi"

    code = models.SlugField("kod", max_length=40, unique=True)
    kind = models.CharField("turi", max_length=10, choices=Kind.choices, default=Kind.CLUB)
    title = models.CharField("nomi", max_length=60)
    emoji = models.CharField(max_length=8, default="📘")
    color = models.CharField(max_length=9, default="#7c3aed")
    desc = models.CharField("tavsif", max_length=400, blank=True)
    points = models.JSONField("dastur / afzalliklar", default=list, blank=True)  # fan: mavzular; kurs: afzalliklar
    units = models.JSONField("bo‘limlar (mashqlar uchun)", default=list, blank=True)
    grade_min = models.PositiveSmallIntegerField(null=True, blank=True)
    grade_max = models.PositiveSmallIntegerField(null=True, blank=True)
    age_min = models.PositiveSmallIntegerField(null=True, blank=True)
    age_max = models.PositiveSmallIntegerField(null=True, blank=True)
    price = models.PositiveIntegerField("oylik narx (so‘m)", null=True, blank=True)
    teacher = models.CharField("ustoz (sayt ko‘rgazmasi)", max_length=40, blank=True)
    order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField("saytda ko‘rinadi", default=True)

    class Meta:
        ordering = ["kind", "order", "id"]
        verbose_name = "kurs"
        verbose_name_plural = "kurslar"

    def __str__(self):
        return self.title


class Application(models.Model):
    """Saytdagi “Yozilish” formasidan kelgan ariza. Qabul bo‘limi (administrator) ko‘rib chiqadi."""
    class Status(models.TextChoices):
        NEW = "new", "Yangi"
        CONTACTED = "contacted", "Bog‘lanildi"
        MEETING = "meeting", "Uchrashuv belgilandi"
        ENROLLED = "enrolled", "Qabul qilindi"
        REJECTED = "rejected", "Rad etildi"

    service = models.CharField("yo‘nalish", max_length=10, choices=Service.choices)
    branch = models.ForeignKey(Branch, verbose_name="filial", null=True, blank=True, on_delete=models.SET_NULL, related_name="applications")
    course = models.ForeignKey(Course, verbose_name="kurs", null=True, blank=True, on_delete=models.SET_NULL, related_name="applications")
    grade = models.PositiveSmallIntegerField("sinf", null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(11)])
    parent_name = models.CharField("ota-ona ismi", max_length=60)
    phone = models.CharField("telefon", max_length=9, validators=[phone_validator])
    child_name = models.CharField("farzand ismi", max_length=60)
    child_age = models.PositiveSmallIntegerField("yoshi", validators=[MinValueValidator(2), MaxValueValidator(18)])
    now = models.CharField("hozir", max_length=30, blank=True)
    pref = models.CharField("qulay vaqt", max_length=60, blank=True)
    diag = models.CharField("diagnostika", max_length=10, blank=True)
    consent_data = models.BooleanField(default=False)
    consent_photo = models.BooleanField(default=False)
    source = models.CharField("manba", max_length=60, blank=True, default="sayt")
    status = models.CharField("holat", max_length=10, choices=Status.choices, default=Status.NEW, db_index=True)
    note = models.CharField("izoh (qabul bo‘limi)", max_length=500, blank=True)
    handled_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "ariza"
        verbose_name_plural = "arizalar"

    def __str__(self):
        return f"#{self.pk} {self.child_name} ({self.get_service_display()})"
