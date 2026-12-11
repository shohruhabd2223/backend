"""Saytning boshlang‘ich katalogi: 4 filial, maktab fanlari va o‘quv markazi kurslari (oldin frontend/static/js/kt-data.js da edi).
Tasdiqlanmagan ma’lumot (manzil, telefon, ish vaqti, narx) bo‘sh — saytda “Ma’lumot aniqlashtirilmoqda” chiqadi; administrator to‘ldiradi."""

BRANCHES = [
    ("novza", "Novza", "markaz", ["novza"]),
    ("yunusobod", "Yunusobod", "markaz", ["yunusobod", "yunusabad"]),
    ("bobur-bogi", "Bobur bog‘i", "bogcha", ["bobur bog‘i", "bobur bogi", "bobur", "babur"]),
    ("uchtepa", "Uchtepa", "maktab", ["uchtepa", "uchtepa tumani"]),
]

SUBJECTS = [
    dict(code="english", title="Ingliz tili", emoji="🔤", color="#1f86d9", grade_min=1, grade_max=11, teacher="alisher",
         desc="1-sinfdan boshlab: suhbat, grammatika va lug‘at. Yuqori sinflarda — IELTS tayyorgarligi.",
         points=["Kundalik suhbat", "Grammatika", "Lug‘at boyitish", "Yozma nutq", "IELTS tayyorgarligi (9–11-sinflar)"],
         units=["Present Simple", "Daily routines", "Past Simple", "Past Continuous", "Vocabulary: School", "Comparatives", "Reading: short stories", "Listening: dialogues"]),
    dict(code="math", title="Matematika", emoji="🔢", color="#0f9f6e", grade_min=1, grade_max=11, teacher="gulnora",
         desc="Chuqurlashtirilgan dastur: mantiqiy fikrlash, masala yechish, olimpiada va DTM tayyorgarligi.",
         points=["Algebra", "Geometriya", "Mantiqiy masalalar", "Olimpiada masalalari", "DTM tayyorgarligi"],
         units=["Kasrlar", "Tenglamalar", "Tengsizliklar", "Foizlar", "Geometriya: burchaklar", "Mantiqiy masalalar"]),
    dict(code="it", title="Informatika va dasturlash", emoji="💻", color="#0ea5e9", grade_min=6, grade_max=11, teacher="sarvar",
         desc="Python, web va sun’iy intellekt asoslari — amaliy loyihalar bilan.",
         points=["Python", "HTML va CSS", "JavaScript asoslari", "AI asoslari", "Yakuniy loyiha"],
         units=["Python asoslari", "Shart va sikllar", "HTML/CSS", "JavaScript", "Mini loyiha"]),
    dict(code="robotics", title="Robotika", emoji="🤖", color="#e11d48", grade_min=2, grade_max=9, teacher="sarvar",
         desc="Arduino bilan haqiqiy robotlar yasash: sensorlar, motorlar va dasturlash.",
         points=["Elektr zanjir", "Arduino", "Sensorlar", "Motorlar", "Robot musobaqasi"],
         units=["Elektr zanjir", "Arduino IDE", "Sensorlar", "Motorlar", "Robot loyihasi"]),
    dict(code="mental", title="Mental arifmetika", emoji="🧮", color="#e8890c", grade_min=1, grade_max=4, teacher="jahongir",
         desc="Boshlang‘ich sinflarda abakus bilan tez hisoblash: xotira va diqqatni kuchaytiradi.",
         points=["Abakus asoslari", "Qo‘shish va ayirish", "Ko‘paytirish", "Bo‘lish", "Xayoliy abakus"],
         units=["Abakus bilan tanishuv", "Kichik do‘stlar", "Katta do‘stlar", "Tez hisob", "Flesh-kartalar"]),
    dict(code="pe", title="Jismoniy tarbiya", emoji="🏃", color="#16a34a", grade_min=1, grade_max=11, teacher="bahodir",
         desc="Har bir sinf uchun sport darslari: chaqqonlik, chidamlilik va jamoa o‘yinlari.",
         points=["Umumiy jismoniy tayyorgarlik", "Jamoa o‘yinlari", "Yengil atletika"], units=[]),
]

CLUBS = [
    dict(code="taekwondo", title="Taekwondo", emoji="🥋", color="#e11d48", age_min=5, age_max=17,
         desc="Olimpiya sport turi: intizom, kuch va o‘ziga ishonch. Kamar imtihonlari va musobaqalarga tayyorgarlik.",
         points=["Intizom va o‘zini boshqarish", "Kuch va chaqqonlik", "Kamar imtihonlari", "Musobaqalar"]),
    dict(code="gymnastics", title="Gimnastika", emoji="🤸", color="#a855f7", age_min=4, age_max=14,
         desc="Egiluvchanlik, muvozanat va to‘g‘ri qad-qomat. Kichkintoylardan boshlab.",
         points=["Egiluvchanlik", "Muvozanat", "To‘g‘ri qad-qomat", "Chiqishlar va bayramlar"]),
]


def ensure_defaults(Branch, Course):
    """Bo‘sh jadvallarni to‘ldiradi (mavjud yozuvlarga tegmaydi). Migratsiya va seed_demo chaqiradi."""
    if not Branch.objects.exists():
        for i, (code, name, service, aliases) in enumerate(BRANCHES):
            Branch.objects.create(code=code, name=name, service=service, aliases=aliases, order=i)
    if not Course.objects.exists():
        for i, c in enumerate(SUBJECTS):
            Course.objects.create(kind="subject", order=i, **c)
        for i, c in enumerate(CLUBS):
            Course.objects.create(kind="club", order=i, **c)
