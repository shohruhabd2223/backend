"""Swagger (OpenAPI) uchun: endpointlarni bo‘limlarga (tag) ajratish. Tartib — settings.SPECTACULAR_SETTINGS["TAGS"]."""

# /api/v1/ dan keyingi yo‘l boshlanishi → bo‘lim. Birinchi mos kelgani olinadi (aniqrog‘i yuqorida).
RULES = [
    ("auth/", "Auth"), ("config/", "Auth"),
    ("bootstrap/", "Kabinet"),
    ("users/", "Foydalanuvchilar"),
    ("classes/<>/timetable/", "Dars jadvali"),
    ("classes/", "Sinflar"),
    ("subjects/", "Fanlar"),
    ("school/", "Maktab sozlamalari"),
    ("lessons/", "Darslar va davomat"),
    ("grades/", "Baholar"),
    ("homework/", "Uy vazifalari"),
    ("remarks/", "Izohlar"),
    ("practice/", "Mashqlar"),
    ("threads/", "Xabarlar"),
    ("announcements/", "E’lonlar"),
    ("excuses/", "Sabablar"),
    ("invoices/", "To‘lovlar"),
    ("site/", "Sayt katalogi"),
    ("applications/", "Arizalar"),
    ("branches/", "Filiallar"),
    ("courses/", "Kurslar"),
    ("", "Tizim"),
]


def _tag(rest):
    for prefix, tag in RULES:
        if "<>" in prefix:
            head, tail = prefix.split("<>")
            if rest.startswith(head) and rest.rstrip("/").endswith(tail.rstrip("/")):
                return tag
        elif rest.startswith(prefix):
            return tag
    return "Tizim"


def tag_by_path(result, generator, request, public):
    for path, ops in result.get("paths", {}).items():
        rest = path.split("/api/v1/", 1)[-1]
        tag = _tag(rest)
        for op in ops.values():
            if isinstance(op, dict):
                op["tags"] = [tag]
    return result
