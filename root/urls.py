"""Manzillar: / — Swagger (barcha endpointlar bo‘limlarga ajratilgan), /api/v1/ — endpointlar, /schema/ — OpenAPI, /admin/ — Django admin."""
from django.conf import settings
from django.contrib import admin
from django.urls import include, path, register_converter
from drf_spectacular.utils import extend_schema, extend_schema_view
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework_simplejwt.views import TokenRefreshView

from app.views import auth, comms, data, people, site, teaching


class DayConverter:
    regex = r"\d{4}-\d{2}-\d{2}"

    def to_python(self, v):
        return v

    def to_url(self, v):
        return v


register_converter(DayConverter, "day")

api_v1 = [
    # kirish
    path("config/", auth.config, name="config"),
    path("auth/otp/request/", auth.otp_request, name="otp-request"),
    path("auth/otp/verify/", auth.otp_verify, name="otp-verify"),
    path("auth/refresh/", extend_schema_view(post=extend_schema(summary="Access tokenni yangilash (refresh → yangi access va refresh)"))(TokenRefreshView).as_view(), name="token-refresh"),
    path("auth/logout/", auth.logout, name="logout"),
    path("auth/me/", auth.me, name="me"),
    # umumiy
    path("health/", data.health, name="health"),
    path("bootstrap/", data.bootstrap, name="bootstrap"),
    path("export/", data.export, name="export"),
    path("demo/reset/", data.demo_reset, name="demo-reset"),
    path("audit/", data.audit, name="audit"),
    # administrator: odamlar va maktab
    path("users/", people.users, name="users"),
    path("users/bulk/", people.users_bulk, name="users-bulk"),
    path("users/move/", people.users_move, name="users-move"),
    path("users/<str:phone>/", people.user_detail, name="user-detail"),
    path("classes/", people.classes, name="classes"),
    path("classes/<str:name>/", people.class_detail, name="class-detail"),
    path("classes/<str:name>/subjects/<slug:code>/", people.class_subject, name="class-subject"),
    path("classes/<str:name>/timetable/", people.timetable_slot, name="timetable-slot"),
    path("subjects/", people.subjects, name="subjects"),
    path("subjects/<slug:code>/", people.subject_detail, name="subject-detail"),
    path("school/", people.school, name="school"),
    # dars, baho, uy vazifasi
    path("lessons/<str:cls>/<day:day>/<int:period>/", teaching.lesson, name="lesson"),
    path("lessons/<str:cls>/<day:day>/<int:period>/attendance/", teaching.attendance, name="attendance"),
    path("lessons/<str:cls>/<day:day>/<int:period>/notify/", teaching.lesson_notify, name="lesson-notify"),
    path("grades/", teaching.grades, name="grades"),
    path("grades/final/", teaching.grade_final, name="grade-final"),
    path("grades/<int:pk>/", teaching.grade_detail, name="grade-detail"),
    path("homework/", teaching.homework, name="homework"),
    path("homework/<int:pk>/", teaching.homework_detail, name="homework-detail"),
    path("homework/<int:pk>/submit/", teaching.homework_submit, name="homework-submit"),
    path("homework/<int:pk>/check/", teaching.homework_check, name="homework-check"),
    path("remarks/", teaching.remarks, name="remarks"),
    path("remarks/<int:pk>/", teaching.remark_detail, name="remark-detail"),
    path("practice/", teaching.practice, name="practice"),
    # aloqa va to‘lovlar
    path("threads/", comms.threads, name="threads"),
    path("threads/<int:pk>/", comms.thread_detail, name="thread-detail"),
    path("threads/<int:pk>/messages/", comms.thread_messages, name="thread-messages"),
    path("threads/<int:pk>/read/", comms.thread_read, name="thread-read"),
    path("announcements/", comms.announcements, name="announcements"),
    path("announcements/<int:pk>/", comms.announcement_detail, name="announcement-detail"),
    path("excuses/", comms.excuses, name="excuses"),
    path("invoices/", comms.invoices, name="invoices"),
    path("invoices/generate/", comms.invoices_generate, name="invoices-generate"),
    path("invoices/<int:pk>/pay/", comms.invoice_pay, name="invoice-pay"),
    path("invoices/<int:pk>/unpay/", comms.invoice_unpay, name="invoice-unpay"),
    # ochiq sayt: katalog va arizalar
    path("site/", site.site_catalog, name="site"),
    path("applications/", site.applications, name="applications"),
    path("applications/<int:pk>/", site.application_detail, name="application-detail"),
    path("branches/", site.branches, name="branches"),
    path("branches/<slug:code>/", site.branch_detail, name="branch-detail"),
    path("courses/", site.courses, name="courses"),
    path("courses/<slug:code>/", site.course_detail, name="course-detail"),
]

swagger = SpectacularSwaggerView.as_view(url_name="schema")
urlpatterns = [
    path("api/v1/", include((api_v1, "api"))),
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path("docs/", swagger, name="docs"),
    path("admin/", admin.site.urls),
]
if not settings.KT_SERVE_FRONTEND:  # 8008-port ochilganda — darhol Swagger
    urlpatterns.insert(0, path("", swagger, name="home"))

admin.site.site_header = "Katta Tanaffus — boshqaruv"
admin.site.site_title = "Katta Tanaffus"
admin.site.index_title = "Ma’lumotlar"
