from django.contrib import admin

from .models import (Announcement, Assignment, Attendance, AuditLog, Excuse, Grade, Homework, Invoice, Lesson, Message, OTPCode,
                     PracticeResult, Remark, School, SchoolClass, Subject, Submission, Term, Thread, TimetableSlot, User)


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    """Parol yo‘q: kirish faqat telefon + SMS kod orqali."""
    ordering = ["role", "name"]
    list_display = ["name", "phone", "role", "school_class", "subject", "is_active"]
    list_filter = ["role", "school_class", "is_active", "branch"]
    search_fields = ["name", "phone"]
    filter_horizontal = ["children", "groups", "user_permissions"]
    fieldsets = [(None, {"fields": ["phone", "name", "role", "is_active"]}),
                 ("Maktab", {"fields": ["school_class", "lang", "subject", "branch", "children"]}),
                 ("Huquqlar", {"classes": ["collapse"], "fields": ["is_staff", "is_superuser", "groups", "user_permissions"]})]

    def save_model(self, request, obj, form, change):
        if not change:
            obj.set_unusable_password()
        super().save_model(request, obj, form, change)


class AssignmentInline(admin.TabularInline):
    model = Assignment
    extra = 0


@admin.register(SchoolClass)
class SchoolClassAdmin(admin.ModelAdmin):
    list_display = ["name", "grade", "homeroom", "room", "branch"]
    inlines = [AssignmentInline]


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "icon", "order"]
    prepopulated_fields = {"code": ["name"]}


@admin.register(Grade)
class GradeAdmin(admin.ModelAdmin):
    list_display = ["student", "subject", "value", "kind", "date", "teacher"]
    list_filter = ["kind", "subject", "school_class"]
    search_fields = ["student__name", "student__phone"]
    date_hierarchy = "date"
    raw_id_fields = ["student", "teacher", "homework"]


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ["student", "date", "period", "status", "marked_by"]
    list_filter = ["status", "school_class"]
    date_hierarchy = "date"
    raw_id_fields = ["student", "marked_by"]


@admin.register(Homework)
class HomeworkAdmin(admin.ModelAdmin):
    list_display = ["title", "school_class", "subject", "given", "due", "teacher"]
    list_filter = ["school_class", "subject"]


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0


@admin.register(Thread)
class ThreadAdmin(admin.ModelAdmin):
    list_display = ["parent", "teacher", "student", "created_at"]
    inlines = [MessageInline]


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ["student", "month", "amount", "due", "paid_at", "method"]
    list_filter = ["month", "method"]
    search_fields = ["student__name", "student__phone"]


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ["created_at", "actor", "action", "entity", "entity_id"]
    list_filter = ["action", "entity"]

    def has_change_permission(self, request, obj=None):
        return False

    def has_add_permission(self, request):
        return False


@admin.register(OTPCode)
class OTPAdmin(admin.ModelAdmin):
    list_display = ["phone", "created_at", "expires_at", "attempts", "used"]
    exclude = ["code_hash"]

    def has_add_permission(self, request):
        return False


for m in (School, Term, TimetableSlot, Lesson, Submission, Remark, Announcement, Excuse, PracticeResult):
    admin.site.register(m)


from .models import Application, Branch, Course  # noqa: E402


@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ["name", "service", "address", "phone", "is_active", "order"]
    list_editable = ["is_active", "order"]


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ["title", "kind", "price", "is_active", "order"]
    list_filter = ["kind", "is_active"]
    list_editable = ["is_active", "order"]


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ["id", "created_at", "child_name", "child_age", "service", "branch", "parent_name", "phone", "status"]
    list_filter = ["status", "service", "branch"]
    search_fields = ["child_name", "parent_name", "phone"]
    date_hierarchy = "created_at"
