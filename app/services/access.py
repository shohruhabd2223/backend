"""Ruxsatlar: kim nimani ko‘radi va o‘zgartiradi (TZ: 9-bo‘lim, ruxsatlar matritsasi; NFR-06 — obyekt darajasida).

- O‘quvchi — faqat o‘zini; ota-ona — faqat o‘z farzandlarini (BR-02).
- Ustoz — o‘zi dars beradigan sinflar; baho va davomat — faqat o‘z fani bo‘yicha (BR-03). Sinf rahbari sinfning barcha fanlarini ko‘radi.
- Administrator — hammasi."""
from django.db.models import Q

from ..models import Assignment, Role, SchoolClass, User
from .errors import Denied


def is_admin(u):
    return u.is_authenticated and u.role == Role.ADMIN


def require_role(u, *roles):
    if u.role not in roles:
        raise Denied()


def teacher_classes(u):
    """Ustoz dars beradigan yoki rahbar bo‘lgan sinflar."""
    return SchoolClass.objects.filter(Q(assignments__teacher=u) | Q(homeroom=u)).distinct()


def teaches(u, school_class, subject):
    return Assignment.objects.filter(school_class=school_class, subject=subject, teacher=u).exists()


def require_teaches(u, school_class, subject):
    if is_admin(u):
        return
    if u.role != Role.TEACHER or not teaches(u, school_class, subject):
        raise Denied("Bu sinfda bu fanni siz o‘tmaysiz")


def visible_students(u):
    if u.role == Role.ADMIN:
        return User.objects.filter(role=Role.STUDENT)
    if u.role == Role.TEACHER:
        return User.objects.filter(role=Role.STUDENT, school_class__in=teacher_classes(u))
    if u.role == Role.PARENT:
        return u.children.filter(role=Role.STUDENT)
    return User.objects.filter(pk=u.pk)


def can_see_student(u, student):
    return visible_students(u).filter(pk=student.pk).exists()


def require_student_access(u, student):
    if not can_see_student(u, student):
        raise Denied("Bu o‘quvchi ma’lumotiga ruxsat yo‘q")
