"""Kiruvchi ma’lumotlarni tekshirish (validatsiya). Javoblar shakli — services/snapshot.py."""
from .auth import OTPRequestSerializer, OTPVerifySerializer  # noqa: F401
from .school import (AssignmentSerializer, BulkUsersSerializer, ClassSerializer, MoveStudentsSerializer, SchoolSettingsSerializer,  # noqa: F401
                     SlotSerializer, SubjectSerializer, UserWriteSerializer)
from .academic import (AttendanceSerializer, CheckSerializer, FinalGradeSerializer, GradeSerializer, GradePatchSerializer,  # noqa: F401
                       HomeworkSerializer, LessonPatchSerializer, PracticeSerializer, RemarkSerializer, SubmitSerializer)
from .comms import (AnnouncementSerializer, ExcuseSerializer, InvoiceGenerateSerializer, MessageSerializer, PaySerializer,  # noqa: F401
                    ThreadOpenSerializer)
from .site import ApplicationCreateSerializer, ApplicationPatchSerializer, BranchSerializer, CourseSerializer  # noqa: F401,E402
