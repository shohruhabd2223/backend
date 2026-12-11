"""API testlari: python manage.py test"""
from datetime import timedelta

from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import Attendance, Grade, Homework, Invoice, Message, Role, Thread, User
from .services import seed

ADMIN, TEACHER_EN, TEACHER_MATH, STUDENT, PARENT, STUDENT_2B, OTHER_PARENT = (
    "900000001", "900000002", "900000006", "900000003", "900000004", "900000005", "902001001")


def monday():
    d = timezone.localdate()
    return d - timedelta(days=d.weekday())  # shu hafta dushanbasi — bugun yoki o‘tgan kun (5-A: 1-soat matematika)


@override_settings(KT_DEMO=True, REST_FRAMEWORK={
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "app.pagination.StandardPagination",
    "DEFAULT_THROTTLE_RATES": {"otp": "1000/min", "verify": "1000/min"},
    "EXCEPTION_HANDLER": "app.services.errors.exception_handler",
})
class Base(APITestCase):
    @classmethod
    def setUpTestData(cls):
        seed.seed()

    def as_(self, phone):
        self.client.force_authenticate(User.objects.get(phone=phone))
        return self.client


class AuthTests(Base):
    def test_otp_login_flow(self):
        c = self.client
        r = c.post("/api/v1/auth/otp/request/", {"phone": "+998 90 999 99 99"}, format="json")
        self.assertEqual(r.status_code, 404)
        self.assertIn("detail", r.json())
        r = c.post("/api/v1/auth/otp/request/", {"phone": "90 000 00 03"}, format="json")
        self.assertEqual(r.status_code, 200)
        code = r.json()["devCode"]
        bad = "0000" if code != "0000" else "1111"
        self.assertEqual(c.post("/api/v1/auth/otp/verify/", {"phone": STUDENT, "code": bad}, format="json").status_code, 400)
        r = c.post("/api/v1/auth/otp/verify/", {"phone": STUDENT, "code": code}, format="json")
        self.assertEqual(r.status_code, 200)
        tok = r.json()
        self.assertEqual(tok["user"]["role"], "student")  # rol raqamga qarab
        self.assertEqual(c.post("/api/v1/auth/otp/verify/", {"phone": STUDENT, "code": code}, format="json").status_code, 400)  # kod bir martalik
        c.credentials(HTTP_AUTHORIZATION="Bearer " + tok["access"])
        self.assertEqual(c.get("/api/v1/auth/me/").json()["phone"], STUDENT)
        r = c.post("/api/v1/auth/refresh/", {"refresh": tok["refresh"]}, format="json")
        self.assertEqual(r.status_code, 200)
        new_refresh = r.json()["refresh"]
        self.assertEqual(c.post("/api/v1/auth/logout/", {"refresh": new_refresh}, format="json").status_code, 204)
        self.assertEqual(c.post("/api/v1/auth/refresh/", {"refresh": new_refresh}, format="json").status_code, 401)

    def test_requires_auth(self):
        self.assertEqual(self.client.get("/api/v1/bootstrap/").status_code, 401)
        self.assertEqual(self.client.get("/api/v1/health/").status_code, 200)
        self.assertTrue(self.client.get("/api/v1/config/").json()["demo"])

    def test_inactive_user_cannot_login(self):
        User.objects.filter(phone=STUDENT).update(is_active=False)
        self.assertEqual(self.client.post("/api/v1/auth/otp/request/", {"phone": STUDENT}, format="json").status_code, 404)


class ScopeTests(Base):
    def test_student_sees_only_own_data(self):
        d = self.as_(STUDENT).get("/api/v1/bootstrap/").json()
        self.assertEqual(d["me"]["role"], "student")
        self.assertTrue(d["grades"])
        self.assertEqual({g["st"] for g in d["grades"]}, {STUDENT})
        self.assertEqual(d["inv"], [])  # bolaga to‘lov ko‘rsatilmaydi
        self.assertEqual([c["id"] for c in d["classes"]], ["5-A"])
        for marks in d["att"].values():
            self.assertEqual(set(marks), {STUDENT})

    def test_parent_sees_children_and_class_average(self):
        d = self.as_(PARENT).get("/api/v1/bootstrap/").json()
        self.assertEqual({g["st"] for g in d["grades"]}, {STUDENT, STUDENT_2B})
        self.assertEqual({i["st"] for i in d["inv"]}, {STUDENT, STUDENT_2B})
        self.assertTrue(d["classAvg"])

    def test_teacher_sees_only_own_subjects(self):
        d = self.as_(TEACHER_MATH).get("/api/v1/bootstrap/").json()
        self.assertEqual({g["sub"] for g in d["grades"]}, {"matematika"})
        self.assertEqual(d["inv"], [])

    def test_admin_only_endpoints(self):
        for ph in (STUDENT, PARENT, TEACHER_EN):
            self.assertEqual(self.as_(ph).get("/api/v1/users/").status_code, 403)
            self.assertEqual(self.as_(ph).get("/api/v1/export/").status_code, 403)
        self.assertEqual(self.as_(STUDENT).get("/api/v1/invoices/").status_code, 403)
        r = self.as_(ADMIN).get("/api/v1/users/?role=teacher")
        self.assertEqual(r.json()["count"], 7)


class GradeTests(Base):
    def payload(self, **kw):
        return {"student": STUDENT, "subject": "matematika", "date": monday().isoformat(), "period": 1, "value": 5, **kw}

    def test_teacher_grades_own_subject_only(self):
        self.assertEqual(self.as_(STUDENT).post("/api/v1/grades/", self.payload(), format="json").status_code, 403)
        self.assertEqual(self.as_(TEACHER_EN).post("/api/v1/grades/", self.payload(), format="json").status_code, 403)
        r = self.as_(TEACHER_MATH).post("/api/v1/grades/", self.payload(), format="json")
        self.assertEqual(r.status_code, 201, r.content)
        gid = r.json()["id"]
        r = self.client.patch(f"/api/v1/grades/{gid}/", {"value": 4}, format="json")
        self.assertEqual(r.json()["v"], 4)
        self.assertIn("edited", r.json())
        self.assertEqual(self.as_(TEACHER_EN).delete(f"/api/v1/grades/{gid}/").status_code, 403)
        self.assertEqual(self.as_(TEACHER_MATH).delete(f"/api/v1/grades/{gid}/").status_code, 204)

    def test_validation(self):
        c = self.as_(TEACHER_MATH)
        r = c.post("/api/v1/grades/", self.payload(value=7), format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("value", r.json()["errors"])
        future = (timezone.localdate() + timedelta(days=3)).isoformat()
        self.assertEqual(c.post("/api/v1/grades/", self.payload(date=future), format="json").status_code, 400)

    def test_final_grade(self):
        c = self.as_(TEACHER_MATH)
        r = c.put("/api/v1/grades/final/", {"student": STUDENT, "subject": "matematika", "term": 2, "value": 4}, format="json")
        self.assertEqual(r.json()["kind"], "chorak")
        c.put("/api/v1/grades/final/", {"student": STUDENT, "subject": "matematika", "term": 2, "value": 5}, format="json")
        self.assertEqual(Grade.objects.filter(student__phone=STUDENT, kind="chorak", term=2, subject__code="matematika").count(), 1)
        c.put("/api/v1/grades/final/", {"student": STUDENT, "subject": "matematika", "term": 2, "value": None}, format="json")
        self.assertFalse(Grade.objects.filter(student__phone=STUDENT, kind="chorak", term=2, subject__code="matematika").exists())


class LessonTests(Base):
    def url(self, tail=""):
        return f"/api/v1/lessons/5-A/{monday().isoformat()}/1/{tail}"

    def test_attendance_and_notify(self):
        self.assertEqual(self.as_("900000007").put(self.url("attendance/"), {"marks": {STUDENT: "a"}}, format="json").status_code, 403)  # bu darsni o‘tmaydi
        c = self.as_(TEACHER_MATH)
        c.post("/api/v1/grades/", {"student": STUDENT, "subject": "matematika", "date": monday().isoformat(), "period": 1, "value": 5}, format="json")
        r = c.put(self.url("attendance/"), {"marks": {STUDENT: "a"}}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["att"][STUDENT], "a")
        self.assertFalse(Grade.objects.filter(student__phone=STUDENT, date=monday(), period=1).exists())  # yo‘q o‘quvchiga baho yo‘q
        self.assertEqual(c.put(self.url("attendance/"), {"marks": {STUDENT_2B: "p"}}, format="json").status_code, 400)  # boshqa sinf
        before = Message.objects.count()
        r = c.post(self.url("notify/"))
        self.assertIn(STUDENT, r.json()["notified"])
        self.assertGreater(Message.objects.count(), before)
        again = Message.objects.count()
        c.post(self.url("notify/"))
        self.assertEqual(Message.objects.count(), again)  # ikkinchi marta yuborilmaydi
        r = c.put(self.url("attendance/"), {"marks": {STUDENT: None}}, format="json")
        self.assertNotIn(STUDENT, r.json()["att"])
        self.assertEqual(c.patch(self.url(), {"topic": "Kasrlar"}, format="json").json()["topic"], "Kasrlar")

    def test_no_lesson_slot(self):
        sunday = monday() - timedelta(days=1)
        r = self.as_(TEACHER_MATH).put(f"/api/v1/lessons/5-A/{sunday.isoformat()}/1/attendance/", {"marks": {STUDENT: "p"}}, format="json")
        self.assertEqual(r.status_code, 400)


class HomeworkTests(Base):
    def test_full_cycle(self):
        t = self.as_(TEACHER_MATH)
        due = (timezone.localdate() + timedelta(days=2)).isoformat()
        self.assertEqual(t.post("/api/v1/homework/", {"cls": "2-B", "subject": "matematika", "title": "Misollar", "text": "1–5 misollar", "due": due},
                                format="json").status_code, 403)
        r = t.post("/api/v1/homework/", {"cls": "5-A", "subject": "matematika", "title": "Kasrlar", "text": "12–15 misollar", "due": due}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        hid = r.json()["id"]
        self.assertEqual(self.as_(STUDENT_2B).post(f"/api/v1/homework/{hid}/submit/", {"text": "javob"}, format="json").status_code, 403)
        r = self.as_(STUDENT).post(f"/api/v1/homework/{hid}/submit/", {"text": "1) 3/4 2) 5/6"}, format="json")
        self.assertEqual(r.json()["status"], "sent")
        r = self.as_(TEACHER_MATH).post(f"/api/v1/homework/{hid}/check/", {"student": STUDENT, "value": 5, "note": "Barakalla"}, format="json")
        self.assertEqual(r.json()["sub"]["status"], "checked")
        self.assertEqual(r.json()["grade"]["kind"], "uy")
        self.assertEqual(self.as_(STUDENT).post(f"/api/v1/homework/{hid}/submit/", {"text": "yana"}, format="json").status_code, 400)
        d = self.as_(STUDENT).get("/api/v1/bootstrap/").json()
        self.assertIn(f"{hid}|{STUDENT}", d["subs"])
        self.assertEqual(self.as_(TEACHER_MATH).delete(f"/api/v1/homework/{hid}/").status_code, 204)
        self.assertFalse(Grade.objects.filter(homework_id=hid).exists())
        self.assertFalse(Homework.objects.filter(pk=hid).exists())

    def test_return_for_resubmission(self):
        h = Homework.objects.filter(school_class__name="5-A", subject__code="matematika").first()
        r = self.as_(TEACHER_MATH).post(f"/api/v1/homework/{h.pk}/check/", {"student": STUDENT, "value": None, "note": "Qayta"}, format="json")
        self.assertEqual(r.json()["sub"]["status"], "returned")
        self.assertIsNone(r.json()["grade"])


class CommsTests(Base):
    def test_parent_teacher_chat(self):
        p = self.as_(PARENT)
        self.assertEqual(p.post("/api/v1/threads/", {"student": STUDENT, "teacher": "900000010"}, format="json").status_code, 400)  # 5-A da dars bermaydi
        r = p.post("/api/v1/threads/", {"student": STUDENT, "teacher": TEACHER_MATH}, format="json")
        self.assertEqual(r.status_code, 201)
        tid = r.json()["id"]
        r = p.post(f"/api/v1/threads/{tid}/messages/", {"text": "Assalomu alaykum"}, format="json")
        self.assertEqual(r.json()["msgs"][-1]["t"], "Assalomu alaykum")
        self.assertEqual(self.as_(OTHER_PARENT).get(f"/api/v1/threads/{tid}/").status_code, 403)
        self.assertEqual(self.as_(TEACHER_MATH).post(f"/api/v1/threads/{tid}/read/").status_code, 200)
        self.assertEqual(self.as_(STUDENT).post("/api/v1/threads/", {"student": STUDENT, "teacher": TEACHER_MATH}, format="json").status_code, 403)

    def test_excuse_goes_to_homeroom(self):
        r = self.as_(PARENT).post("/api/v1/excuses/", {"student": STUDENT, "date": monday().isoformat(), "text": "Kasal bo‘ldi"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertTrue(r.json()["notified"])
        t = Thread.objects.get(parent__phone=PARENT, teacher__phone=TEACHER_EN, student__phone=STUDENT)
        self.assertIn("Kasal bo‘ldi", t.messages.last().text)
        self.assertEqual(self.as_(OTHER_PARENT).post("/api/v1/excuses/", {"student": STUDENT, "date": monday().isoformat(), "text": "x y z"},
                                                     format="json").status_code, 403)

    def test_announcements(self):
        t = self.as_(TEACHER_MATH)
        self.assertEqual(t.post("/api/v1/announcements/", {"title": "Test", "text": "Matn", "aud": "parents", "cls": "2-B"}, format="json").status_code, 400)
        r = t.post("/api/v1/announcements/", {"title": "Nazorat", "text": "Juma kuni", "aud": "parents", "cls": "5-A"}, format="json")
        aid = r.json()["id"]
        self.assertIn(aid, [a["id"] for a in self.as_(PARENT).get("/api/v1/announcements/").json()])
        self.assertNotIn(aid, [a["id"] for a in self.as_(STUDENT).get("/api/v1/announcements/").json()])  # o‘quvchilarga emas
        self.assertEqual(self.as_(TEACHER_EN).delete(f"/api/v1/announcements/{aid}/").status_code, 403)
        self.assertEqual(self.as_(ADMIN).delete(f"/api/v1/announcements/{aid}/").status_code, 204)
        self.assertEqual(self.as_(STUDENT).post("/api/v1/announcements/", {"title": "abc", "text": "abc", "aud": "all"}, format="json").status_code, 403)

    def test_invoices(self):
        a = self.as_(ADMIN)
        r = a.post("/api/v1/invoices/generate/", {"month": "2027-01"}, format="json")
        self.assertEqual(r.json()["created"], User.objects.filter(role=Role.STUDENT).count())
        self.assertEqual(a.post("/api/v1/invoices/generate/", {"month": "2027-01"}, format="json").json()["created"], 0)
        i = Invoice.objects.filter(month="2027-01").first()
        self.assertTrue(a.post(f"/api/v1/invoices/{i.pk}/pay/", {"method": "Click"}, format="json").json()["paid"])
        self.assertIsNone(a.post(f"/api/v1/invoices/{i.pk}/unpay/").json()["paid"])
        self.assertEqual(a.post(f"/api/v1/invoices/{i.pk}/pay/", {"method": "Bitcoin"}, format="json").status_code, 400)


class AdminTests(Base):
    def test_user_crud(self):
        a = self.as_(ADMIN)
        r = a.post("/api/v1/users/", {"phone": "+998 93 111 22 33", "name": "Yangi O‘quvchi", "role": "student", "cls": "5-A"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["phone"], "931112233")
        r = a.post("/api/v1/users/", {"phone": "931112233", "name": "Boshqa", "role": "teacher"}, format="json")
        self.assertEqual(r.status_code, 400)  # raqam band
        r = a.patch("/api/v1/users/931112233/", {"role": "teacher", "subject": "Kimyo"}, format="json")
        self.assertEqual(r.json()["role"], "teacher")
        self.assertEqual(a.patch(f"/api/v1/users/{ADMIN}/", {"role": "student", "cls": "5-A"}, format="json").status_code, 400)
        self.assertEqual(a.delete(f"/api/v1/users/{ADMIN}/").status_code, 400)
        self.assertEqual(a.delete("/api/v1/users/931112233/").status_code, 204)

    def test_bulk_move_and_classes(self):
        a = self.as_(ADMIN)
        r = a.post("/api/v1/users/bulk/", {"role": "student", "lines": "Ali Valiyev; 931000001; 5-A\nXato qator\nVali Aliyev; 931000002; 2-B"}, format="json")
        self.assertEqual(r.json()["added"], 2)
        self.assertEqual(r.json()["skipped"], [2])
        self.assertEqual(a.post("/api/v1/classes/", {"name": "6-v", "room": "301"}, format="json").json()["id"], "6-V")
        self.assertEqual(a.post("/api/v1/users/move/", {"cls": "6-V", "students": ["931000001", "931000002"]}, format="json").json()["moved"], 2)
        self.assertEqual(a.delete("/api/v1/classes/6-V/").status_code, 400)  # o‘quvchilari bor
        r = a.put("/api/v1/classes/6-V/subjects/matematika/", {"teacher": TEACHER_MATH}, format="json")
        self.assertEqual(r.json()["t"], TEACHER_MATH)
        r = a.put("/api/v1/classes/6-V/timetable/", {"weekday": 1, "period": 1, "subject": "matematika"}, format="json")
        self.assertTrue(any(c["t"] == TEACHER_MATH for c in r.json()["conflicts"]))  # 5-A da ham dushanba 1-soat

    def test_school_settings_and_demo_reset(self):
        a = self.as_(ADMIN)
        r = a.patch("/api/v1/school/", {"fee": 2500000, "feeDay": 10}, format="json")
        self.assertEqual(r.json()["fee"], 2500000)
        self.assertEqual(self.as_(TEACHER_EN).patch("/api/v1/school/", {"fee": 1}, format="json").status_code, 403)
        self.assertEqual(self.as_(ADMIN).post("/api/v1/demo/reset/").status_code, 200)
        self.assertEqual(User.objects.filter(role=Role.ADMIN).count(), 1)

    def test_audit_written(self):
        self.as_(ADMIN).post("/api/v1/invoices/generate/", {"month": "2027-02"}, format="json")
        r = self.as_(ADMIN).get("/api/v1/audit/")
        self.assertEqual(r.json()["results"][0]["action"], "generate")


class PracticeTests(Base):
    def test_student_posts_parent_reads(self):
        r = self.as_(STUDENT).post("/api/v1/practice/", {"s": "matematika", "g": 5, "tp": "Kasrlar", "sc": 8, "tot": 10, "dur": 300}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(self.as_(STUDENT).post("/api/v1/practice/", {"s": "m", "sc": 11, "tot": 10}, format="json").status_code, 400)
        self.assertEqual(self.as_(PARENT).get(f"/api/v1/practice/?student={STUDENT}").json()[0]["sc"], 8)
        self.assertEqual(self.as_(OTHER_PARENT).get(f"/api/v1/practice/?student={STUDENT}").status_code, 403)


class PagesTests(Base):
    def test_pages(self):
        self.assertIn(b"swagger", self.client.get("/").content.lower())  # 8008-port → Swagger
        for url in ("/", "/docs/", "/schema/"):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertEqual(self.client.get("/api/").status_code, 404)
        import yaml
        sch = yaml.safe_load(self.client.get("/schema/").content)
        tags = {t for ops in sch["paths"].values() for op in ops.values() for t in op.get("tags", [])}
        self.assertTrue({"Auth", "Foydalanuvchilar", "Baholar", "To‘lovlar"} <= tags)
        self.assertTrue(all(op["tags"] == ["Auth"] for p, ops in sch["paths"].items() if "/auth/" in p for op in ops.values()))


class SiteTests(Base):
    def payload(self, **kw):
        return {"service": "markaz", "branch": "novza", "course": "taekwondo", "parent": "Test Ota", "phone": "+998 90 111 22 33",
                "child": "Bola", "age": 9, "now": "3-sinf", "pref": "Farqi yo‘q", "consent_data": True, **kw}

    def test_public_catalog(self):
        d = self.client.get("/api/v1/site/").json()
        self.assertEqual(len(d["branches"]), 4)
        self.assertTrue(d["subjects"] and d["clubs"])
        self.assertEqual(d["clubs"][0]["service"], "markaz")

    def test_application_flow(self):
        r = self.client.post("/api/v1/applications/", self.payload(), format="json")  # kirishsiz
        self.assertEqual(r.status_code, 201, r.content)
        self.assertTrue(r.json()["number"].startswith("KT-"))
        self.assertEqual(self.client.post("/api/v1/applications/", self.payload(consent_data=False), format="json").status_code, 400)
        self.assertEqual(self.client.post("/api/v1/applications/", self.payload(branch="uchtepa"), format="json").status_code, 400)  # boshqa yo‘nalish
        self.assertEqual(self.client.get("/api/v1/applications/").status_code, 401)
        self.assertEqual(self.as_(TEACHER_EN).get("/api/v1/applications/").status_code, 403)
        lst = self.as_(ADMIN).get("/api/v1/applications/?status=new").json()
        self.assertGreaterEqual(lst["counts"]["new"], 1)
        aid = r.json()["id"]
        r = self.as_(ADMIN).patch(f"/api/v1/applications/{aid}/", {"status": "contacted", "note": "Qo‘ng‘iroq qilindi"}, format="json")
        self.assertEqual(r.json()["status"], "contacted")
        self.assertEqual(self.as_(ADMIN).delete(f"/api/v1/applications/{aid}/").status_code, 204)

    def test_admin_manages_catalog(self):
        a = self.as_(ADMIN)
        r = a.post("/api/v1/courses/", {"kind": "club", "title": "Shaxmat", "age_min": 6, "age_max": 16, "points": ["Mantiq"], "price": 400000}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["id"], "shaxmat")
        a.patch("/api/v1/courses/shaxmat/", {"active": False}, format="json")
        self.assertNotIn("shaxmat", [c["id"] for c in self.client.get("/api/v1/site/").json()["clubs"]])
        self.assertEqual(a.post("/api/v1/courses/", {"kind": "club", "title": "X", "age_min": 9, "age_max": 5}, format="json").status_code, 400)
        r = a.post("/api/v1/branches/", {"name": "Chilonzor", "service": "markaz", "address": "Chilonzor 5"}, format="json")
        self.assertEqual(r.json()["id"], "chilonzor")
        r = a.patch("/api/v1/branches/novza/", {"phone": "+998 71 200 00 00", "hours": "9:00–19:00"}, format="json")
        self.assertEqual(r.json()["phone"], "+998 71 200 00 00")
        self.assertEqual(r.json()["name"], "Novza")
        self.assertEqual(a.delete("/api/v1/branches/uchtepa/").status_code, 400)  # sinflar bor
        self.assertEqual(self.as_(TEACHER_EN).post("/api/v1/branches/", {"name": "Y", "service": "markaz"}, format="json").status_code, 403)
        self.assertEqual(self.as_(ADMIN).get("/api/v1/bootstrap/").json()["appsNew"], 2)
