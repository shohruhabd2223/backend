"""Demo maktab: 2 sinf (5-A, 2-B), 7 ustoz, 17 o‘quvchi, 16 ota-ona; 2-chorak boshidan bugungacha davomat, baholar,
uy vazifalari, xabarlar, e’lonlar va to‘lovlar. Ismlar va raqamlar shartli. Buyruq: python manage.py seed_demo"""
import hashlib
import random
from datetime import date, datetime, time, timedelta

from django.db import transaction
from django.utils import timezone

from ..models import (DEFAULT_BELLS, Announcement, Assignment, Attendance, AuditLog, Excuse, Grade, Homework, Invoice, Lesson,
                      Message, OTPCode, PracticeResult, Remark, Role, School, SchoolClass, Subject, Submission, Term, Thread,
                      ThreadRead, TimetableSlot, User)

SUBJECTS = [
    ("ona-tili", "Ona tili", "📝", "#e8590c"), ("adabiyot", "Adabiyot", "📖", "#c2255c"), ("oqish", "O‘qish", "📚", "#d6336c"),
    ("matematika", "Matematika", "🔢", "#0c8599"), ("ingliz", "Ingliz tili", "🔤", "#1c7ed6"), ("rus", "Rus tili", "📕", "#5f3dc4"),
    ("tabiiy", "Tabiiy fanlar", "🌿", "#2f9e44"), ("tarix", "Tarix", "🏛️", "#a0522d"), ("informatika", "Informatika", "💻", "#1098ad"),
    ("jismoniy", "Jismoniy tarbiya", "🏃", "#37b24d"), ("musiqa", "Musiqa", "🎵", "#ae3ec9"),
]
# Taxmin: 2026–2027 o‘quv yili choraklari (administrator Sozlamalarda o‘zgartiradi)
TERMS = [(1, date(2026, 9, 2), date(2026, 10, 31)), (2, date(2026, 11, 9), date(2026, 12, 26)),
         (3, date(2027, 1, 12), date(2027, 3, 20)), (4, date(2027, 3, 30), date(2027, 5, 25))]
TOPICS = {
    "ona-tili": ["Ot so‘z turkumi", "Sifat va uning turlari", "Son so‘z turkumi", "Olmosh", "Fe’l zamonlari", "Gap bo‘laklari", "Uyushiq bo‘laklar", "Imlo qoidalari"],
    "adabiyot": ["Xalq og‘zaki ijodi", "Ertaklar", "Alisher Navoiy hikoyatlari", "She’riyat asoslari", "Hikoya tahlili", "Ifodali o‘qish"],
    "oqish": ["Alifbo takrori", "Ertak o‘qish", "She’r yodlash", "Hikoya mazmuni", "Ifodali o‘qish"],
    "matematika": ["Natural sonlar", "Kasrlar", "Kasrlarni qo‘shish", "Kasrlarni ayirish", "O‘nli kasrlar", "Tenglamalar", "Burchaklar", "Perimetr va yuza", "Foizlar"],
    "ingliz": ["Present Simple", "Daily routines", "Past Simple", "Past Continuous", "Vocabulary: School", "Comparatives", "Reading: short stories", "Listening: dialogues"],
    "rus": ["Имя существительное", "Падежи", "Имя прилагательное", "Глагол", "Правописание", "Чтение и пересказ"],
    "tabiiy": ["Tirik va notirik tabiat", "O‘simliklar", "Hayvonlar", "Suv va havo", "Yer va Quyosh", "Ekologiya"],
    "tarix": ["Qadimgi dunyo", "Ilk davlatlar", "Qadimgi Misr", "Buyuk ipak yo‘li", "Qadimgi Turon"],
    "informatika": ["Kompyuter qurilmalari", "Fayllar va papkalar", "Matn muharriri", "Algoritmlar", "Scratch: harakat", "Scratch: sikllar"],
    "jismoniy": ["Yugurish", "Sakrash", "Koptok o‘yinlari", "Gimnastika", "Chidamlilik"],
    "musiqa": ["Ritm", "Qo‘shiq kuylash", "Cholg‘u asboblari", "Xalq kuylari"],
}
HW_TEXT = {
    "ona-tili": "Darslikdagi mashqni bajaring va 5 ta misol yozing.", "adabiyot": "Asarni o‘qib, qisqacha mazmunini yozing.",
    "oqish": "Matnni ifodali o‘qing, savollarga javob bering.", "matematika": "Darslikdagi 4 ta misolni yeching, yechimini yozing.",
    "ingliz": "Write 6 sentences using today’s grammar. Learn 10 new words.", "rus": "Выполните упражнение и выучите правило.",
    "tabiiy": "Mavzu bo‘yicha 5 ta savolga javob yozing.", "tarix": "Paragrafni o‘qing, xronologik jadval tuzing.",
    "informatika": "Scratch’da kichik loyiha tuzing va tavsifini yozing.",
}
TEACHERS = [("900000002", "Dilnoza Karimova", "Ingliz tili"), ("900000006", "Gulnora Saidova", "Matematika"),
            ("900000007", "Rustam Hakimov", "Ona tili va adabiyot, tarix"), ("900000008", "Sarvar Toshmatov", "Informatika, tabiiy fanlar"),
            ("900000009", "Bahodir Ergashev", "Jismoniy tarbiya"), ("900000010", "Zarina Yusupova", "Boshlang‘ich sinf"), ("900000011", "Olga Kim", "Rus tili")]
ST5 = [("900000003", "Sardor Rahimov"), ("900001001", "Aziza Karimova"), ("900001002", "Bekzod Tursunov"), ("900001003", "Dilshod Nazarov"),
       ("900001004", "Elina Sobirova"), ("900001005", "Jahongir Aliyev"), ("900001006", "Kamola Ismoilova"), ("900001007", "Muhammadali Yo‘ldoshev"),
       ("900001008", "Nodira Xasanova"), ("900001009", "Otabek Rasulov")]
ST2 = [("900000005", "Madina Rahimova"), ("900001101", "Asal Qodirova"), ("900001102", "Bobur Mirzayev"), ("900001103", "Diyora Salimova"),
       ("900001104", "Ibrohim Hamidov"), ("900001105", "Laylo Ergasheva"), ("900001106", "Samir Usmonov")]
PARENTS = {"900001001": "Feruza Karimova", "900001002": "Nodir Tursunov", "900001003": "Gulchehra Nazarova", "900001004": "Sevara Sobirova",
           "900001005": "Anvar Aliyev", "900001006": "Dildora Ismoilova", "900001007": "Shoira Yo‘ldosheva", "900001008": "Ravshan Xasanov",
           "900001009": "Lola Rasulova", "900001101": "Nargiza Qodirova", "900001102": "Sherzod Mirzayev", "900001103": "Umida Salimova",
           "900001104": "Jamshid Hamidov", "900001105": "Mohira Ergasheva", "900001106": "Kamola Usmonova"}
ASSIGN = {
    "5-A": [("ona-tili", "900000007"), ("adabiyot", "900000007"), ("tarix", "900000007"), ("matematika", "900000006"), ("ingliz", "900000002"),
            ("rus", "900000011"), ("tabiiy", "900000008"), ("informatika", "900000008"), ("jismoniy", "900000009")],
    "2-B": [("ona-tili", "900000010"), ("oqish", "900000010"), ("matematika", "900000010"), ("tabiiy", "900000010"), ("musiqa", "900000010"),
            ("ingliz", "900000002"), ("rus", "900000011"), ("jismoniy", "900000009")],
}
TT = {
    "5-A": {1: ["matematika", "ona-tili", "ingliz", "tarix", "jismoniy", "informatika"], 2: ["ona-tili", "matematika", "rus", "tabiiy", "adabiyot"],
            3: ["ingliz", "matematika", "ona-tili", "informatika", "tarix"], 4: ["matematika", "adabiyot", "rus", "tabiiy", "jismoniy"],
            5: ["ona-tili", "ingliz", "matematika", "tarix", "adabiyot"], 6: ["tabiiy", "rus", "ingliz", "informatika"]},
    "2-B": {1: ["ona-tili", "matematika", "oqish", "rus"], 2: ["matematika", "ona-tili", "ingliz", "jismoniy"], 3: ["oqish", "matematika", "rus", "tabiiy"],
            4: ["ona-tili", "ingliz", "matematika", "musiqa"], 5: ["matematika", "oqish", "jismoniy", "rus"]},
}


def rng(seed):
    return random.Random(int(hashlib.md5(str(seed).encode()).hexdigest()[:12], 16))


def at(day, hh=12, mm=0):
    return timezone.make_aware(datetime.combine(day, time(hh, mm)))


def wipe():
    from ..models import Application, Branch, Course
    for m in (Application, Course, Branch, AuditLog, OTPCode, PracticeResult, Excuse, Invoice, Message, ThreadRead, Thread, Announcement, Remark, Submission, Grade,
              Homework, Attendance, Lesson, TimetableSlot, Assignment):
        m.objects.all().delete()
    User.objects.update(school_class=None)
    SchoolClass.objects.all().delete()
    User.objects.all().delete()
    Subject.objects.all().delete()
    Term.objects.all().delete()


@transaction.atomic
def seed(today=None):
    today = today or timezone.localdate()
    wipe()
    s = School.get()
    s.name, s.year, s.fee, s.fee_day, s.bells = "Katta Tanaffus maktabi", "2026–2027", 2400000, 5, DEFAULT_BELLS
    s.save()
    for n, a, b in TERMS:
        Term.objects.create(n=n, start=a, end=b)
    subj = {code: Subject.objects.create(code=code, name=name, icon=icon, color=color, order=i) for i, (code, name, icon, color) in enumerate(SUBJECTS)}

    U = {}
    U["900000001"] = User.objects.create_user("900000001", "Shahlo Qodirova", Role.ADMIN)
    for ph, name, sp in TEACHERS:
        U[ph] = User.objects.create_user(ph, name, Role.TEACHER, subject=sp)
    cls = {"5-A": SchoolClass.objects.create(name="5-A", grade=5, homeroom=U["900000002"], room="204"),
           "2-B": SchoolClass.objects.create(name="2-B", grade=2, homeroom=U["900000010"], room="105")}
    for ph, name in ST5:
        U[ph] = User.objects.create_user(ph, name, Role.STUDENT, school_class=cls["5-A"], lang="uz")
    for ph, name in ST2:
        U[ph] = User.objects.create_user(ph, name, Role.STUDENT, school_class=cls["2-B"], lang="ru")
    mal = User.objects.create_user("900000004", "Malika Rahimova", Role.PARENT)
    mal.children.set([U["900000003"], U["900000005"]])
    for i, (child, name) in enumerate(PARENTS.items()):
        p = User.objects.create_user(f"90200{1001 + i:04d}", name, Role.PARENT)
        p.children.set([U[child]])
    for c, lst in ASSIGN.items():
        for code, t in lst:
            Assignment.objects.create(school_class=cls[c], subject=subj[code], teacher=U[t])
    for c, days in TT.items():
        for w, arr in days.items():
            for i, code in enumerate(arr):
                if code:
                    TimetableSlot.objects.create(school_class=cls[c], weekday=w, period=i + 1, subject=subj[code])

    teacher_of = {(c, code): U[t] for c, lst in ASSIGN.items() for code, t in lst}
    students = {c: [u for u in U.values() if u.role == Role.STUDENT and u.school_class_id == cls[c].pk] for c in cls}
    lvl = {u.phone: (4.3 if u.phone == "900000003" else 4.6 if u.phone == "900000005" else 3.2 + rng("lvl" + u.phone).random() * 1.7)
           for lst in students.values() for u in lst}

    def grade_for(ph, r, code):
        x = lvl[ph] + (-0.9 if ph == "900000003" and code == "matematika" else 0) + (r.random() - 0.5) * 1.6
        return max(2, min(5, round(x)))

    t1, t2 = TERMS[0], TERMS[1]
    start = t2[1] if t2[1] <= today else t1[1]
    att, les, grades, hws, subs = [], [], [], [], []
    tidx = {}
    day = start
    while day < today:
        wd = day.isoweekday()
        for c, cobj in cls.items():
            for i, code in enumerate(TT[c].get(wd, [])):
                if not code:
                    continue
                p, k = i + 1, f"{c}|{day}|{i + 1}"
                r, t = rng(k), teacher_of[(c, code)]
                tidx[(c, code)] = tidx.get((c, code), 0) + (1 if r.random() < 0.55 else 0)
                topic = TOPICS[code][tidx[(c, code)] % len(TOPICS[code])]
                les.append(Lesson(school_class=cobj, date=day, period=p, topic=topic, teacher=t))
                marks = {}
                for u in students[c]:
                    x = r.random()
                    marks[u.phone] = "a" if x < 0.035 else "l" if x < 0.06 else "e" if x < 0.07 else "p"
                    att.append(Attendance(student=u, school_class=cobj, date=day, period=p, status=marks[u.phone], marked_by=t))
                for u in students[c]:
                    if marks[u.phone] in ("a", "e"):
                        continue
                    if r.random() < (0.12 if code == "jismoniy" else 0.18):
                        grades.append(Grade(student=u, school_class=cobj, subject=subj[code], date=day, period=p, value=grade_for(u.phone, r, code),
                                            kind="nazorat" if r.random() < 0.12 else "dars", teacher=t, created_at=at(day, 10)))
                if code in HW_TEXT and r.random() < 0.4:
                    due = day + timedelta(days=2 if r.random() < 0.5 else 3)
                    hws.append((Homework(school_class=cobj, subject=subj[code], teacher=t, title=topic, text=HW_TEXT[code], given=day, due=due), c, code, r))
        day += timedelta(days=1)
    Lesson.objects.bulk_create(les)
    Attendance.objects.bulk_create(att)
    for h, c, code, r in hws:
        h.save()
        if h.due >= today:
            continue
        for u in students[c]:
            if r.random() < (0.02 if lvl[u.phone] > 4.2 else 0.08):
                continue
            v = grade_for(u.phone, r, code)
            note = "Barakalla!" if v >= 5 else "Xatolar ustida ishlang." if v <= 3 else ""
            subs.append(Submission(homework=h, student=u, text="Bajarildi.", status="checked", value=v, note=note,
                                   submitted_at=at(h.due, 8), checked_at=at(h.due, 18)))
            grades.append(Grade(student=u, school_class=h.school_class, subject=h.subject, date=h.due, value=v, kind="uy",
                                note=f"Uy vazifasi: {h.title}", teacher=h.teacher, homework=h, created_at=at(h.due, 18)))
    # 1-chorak yakuniy baholari
    for c, lst in students.items():
        codes = sorted({x for arr in TT[c].values() for x in arr if x})
        for u in lst:
            r = rng("ch1" + u.phone)
            for code in codes:
                grades.append(Grade(student=u, school_class=cls[c], subject=subj[code], date=t1[2], value=grade_for(u.phone, r, code),
                                    kind="chorak", term=1, teacher=teacher_of[(c, code)], created_at=at(t1[2])))
    Grade.objects.bulk_create(grades)
    Submission.objects.bulk_create(subs)

    # amaldagi vazifalar
    nxt = today + timedelta(days=1)
    while nxt.isoweekday() == 7:
        nxt += timedelta(days=1)
    for i, (c, code, title, text) in enumerate([
            ("5-A", "matematika", "Kasrlarni qo‘shish va ayirish", "Darslik 112-bet, 1–6-misollar. Yechimni bosqichma-bosqich yozing."),
            ("5-A", "ingliz", "Past Continuous", "Write 8 sentences about what you were doing yesterday at 7 pm. Learn the new words (p. 46)."),
            ("5-A", "ona-tili", "Fe’l zamonlari", "78-mashq. Gaplardagi fe’llarning zamonini aniqlang."),
            ("2-B", "matematika", "Ikki xonali sonlarni qo‘shish", "Daftardagi 10 ta misolni yeching."),
            ("2-B", "oqish", "Ertak o‘qish", "“Zumrad va Qimmat” ertagini o‘qing, savollarga javob bering.")]):
        h = Homework.objects.create(school_class=cls[c], subject=subj[code], teacher=teacher_of[(c, code)], title=title, text=text,
                                    given=today - timedelta(days=1 + i % 2), due=today if i == 1 else nxt)
        if i == 2:
            Submission.objects.create(homework=h, student=U["900000003"], text="Mashqni bajardim, daftarda.", status="sent",
                                      submitted_at=timezone.now() - timedelta(hours=1))
    now = timezone.now()
    Remark.objects.create(student=U["900000003"], teacher=U["900000002"], subject=subj["ingliz"], kind="+",
                          text="Darsda faol, savollarga to‘g‘ri javob beradi. Lug‘atni takrorlash kerak.", created_at=now - timedelta(days=3))
    Remark.objects.create(student=U["900000003"], teacher=U["900000006"], subject=subj["matematika"], kind="-",
                          text="Kasrlar mavzusida qiynalmoqda, uyda qo‘shimcha mashq tavsiya qilaman.", created_at=now - timedelta(days=6))
    Remark.objects.create(student=U["900000005"], teacher=U["900000010"], subject=subj["oqish"], kind="+",
                          text="Ifodali o‘qishda sinfda eng yaxshilardan.", created_at=now - timedelta(days=2))
    t = Thread.objects.create(parent=mal, teacher=U["900000002"], student=U["900000003"])
    for who, text, ago in [(mal, "Assalomu alaykum, Dilnoza opa. Sardor ingliz tilidan uyda qanday mashq qilsa bo‘ladi?", 48),
                           (U["900000002"], "Va alaykum assalom! Har kuni 10 ta yangi so‘z va “Uy vazifasi” bo‘limidagi ingliz tili mashqlari yetarli. Past Simple mavzusini takrorlasin.", 47),
                           (mal, "Rahmat, kuzatib boraman.", 46)]:
        Message.objects.create(thread=t, sender=who, text=text, created_at=now - timedelta(hours=ago))
    ThreadRead.objects.create(thread=t, user=mal, read_at=now)
    ThreadRead.objects.create(thread=t, user=U["900000002"], read_at=now - timedelta(hours=46))
    t2_ = Thread.objects.create(parent=mal, teacher=U["900000010"], student=U["900000005"])
    Message.objects.create(thread=t2_, sender=U["900000010"], created_at=now - timedelta(hours=1),
                           text="Malika opa, Madina bugun “Zumrad va Qimmat” ertagini juda yaxshi o‘qidi. Uyda ham o‘qib bersa, yanada ravon bo‘ladi.")
    adm = U["900000001"]
    Announcement.objects.create(title="Ota-onalar majlisi", audience="parents", author=adm, created_at=now - timedelta(days=1),
                                text="13-dekabr, shanba, soat 10:00 da maktab majlislar zalida 2-chorak natijalari bo‘yicha ota-onalar majlisi bo‘ladi.")
    Announcement.objects.create(title="Qishki ta’til", audience="all", author=adm, created_at=now - timedelta(days=3),
                                text="Qishki ta’til 28-dekabrdan 11-yanvargacha (taxminiy sana — tasdiqlanadi). 3-chorak 12-yanvardan boshlanadi.")
    Announcement.objects.create(title="Matematika olimpiadasi", audience="students", author=U["900000006"], created_at=now - timedelta(days=4),
                                text="5–11-sinf o‘quvchilari uchun maktab bosqichi 18-dekabrda. Qatnashmoqchilar sinf rahbariga yozilsin.")
    Announcement.objects.create(title="5-A: ingliz tili nazorat ishi", audience="all", school_class=cls["5-A"], author=U["900000002"],
                                created_at=now - timedelta(hours=2), text="Juma kuni Past Simple va Past Continuous bo‘yicha nazorat ishi. Lug‘atni takrorlang.")
    # to‘lovlar: sentabrdan joriy oygacha
    months, y, m = [], 2026, 9
    while (y, m) <= (today.year, today.month) and len(months) < 12:
        months.append((y, m))
        m += 1
        if m > 12:
            y, m = y + 1, 1
    inv = []
    for lst in students.values():
        for u in lst:
            for i, (yy, mm) in enumerate(months):
                r = rng(f"inv{u.phone}{yy}{mm}")
                last = i == len(months) - 1
                due = date(yy, mm, s.fee_day)
                paid = (not last or r.random() < 0.6 or u.phone == "900000005") and not (last and u.phone == "900000003")
                inv.append(Invoice(student=u, month=f"{yy}-{mm:02d}", amount=s.fee, due=due,
                                   paid_at=at(due - timedelta(days=1 + int(r.random() * 4)), 15) if paid else None,
                                   method=("Click" if r.random() < 0.5 else "Payme") if paid else ""))
    Invoice.objects.bulk_create(inv)
    # sayt katalogi va namunaviy arizalar (qabul bo‘limi uchun)
    from ..models import Application, Branch, Course
    from .site_defaults import ensure_defaults
    ensure_defaults(Branch, Course)
    br = {b.code: b for b in Branch.objects.all()}
    tk = Course.objects.filter(code="taekwondo").first()
    for i, (svc, b, course, grade, parent, ph, child, age, st, note) in enumerate([
        ("maktab", "uchtepa", None, 5, "Dilfuza Hamroyeva", "901112233", "Javohir", 10, "new", ""),
        ("markaz", "novza", tk, None, "Rustam Aliyev", "935554433", "Sardorbek", 9, "new", ""),
        ("bogcha", "bobur-bogi", None, None, "Nigora Saidova", "977778899", "Mohinur", 4, "contacted", "Shanba kuni 10:00 ga uchrashuv kelishildi"),
        ("maktab", "uchtepa", None, 1, "Akmal Yusupov", "998887766", "Ozoda", 7, "meeting", "Suhbat: 12-dekabr, 11:00"),
        ("markaz", "yunusobod", None, None, "Lola Karimova", "903332211", "Amir", 12, "enrolled", "Taekwondo, kechki guruh"),
    ]):
        Application.objects.create(service=svc, branch=br[b], course=course, grade=grade, parent_name=parent, phone=ph, child_name=child,
                                   child_age=age, now=f"{grade - 1}-sinf" if grade and grade > 1 else ("Maktabgacha" if age < 7 else f"{age - 6}-sinf"),
                                   pref="Ish kunlari, tushdan keyin", consent_data=True, consent_photo=i % 2 == 0, status=st, note=note,
                                   created_at=now - timedelta(days=i * 2, hours=i + 1))
    return {"users": User.objects.count(), "grades": Grade.objects.count(), "attendance": Attendance.objects.count()}
