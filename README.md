# Katta Tanaffus — backend (Django REST Framework)

O‘quvchi, ustoz, ota-ona va administrator kabinetlari uchun API. Backend faqat API beradi; frontend (`../frontend`) alohida ochiladi va API ga `frontend/static/js/kt-config.js` dagi `KT_API_URL` orqali ulanadi.

## Ishga tushirish

**Windows:** `run.bat` ni ikki marta bosing.

**Qo‘lda (PyCharm terminali):**
```bash
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python manage.py runserver
```
Birinchi ishga tushirishda o‘zi: `.env` (tasodifiy `SECRET_KEY` bilan) yaratadi, migratsiyalarni qo‘llaydi va baza bo‘sh bo‘lsa demo maktabni yozadi.

| Manzil | Nima |
|---|---|
| http://127.0.0.1:8008/ | **Swagger** — barcha endpointlar bo‘limlarga ajratilgan (Auth, Foydalanuvchilar, Sinflar, Baholar, To‘lovlar …), shu yerda sinab ko‘rish mumkin |
| http://127.0.0.1:8008/api/v1/… | Endpointlarning o‘zi (frontend shularga ulanadi) |
| http://127.0.0.1:8008/schema/ | OpenAPI sxema (YAML) |
| http://127.0.0.1:8008/admin/ | Django admin (`python manage.py createsuperuser` — telefon, ism, parol) |

**Demo kirishlar** (kod ekranda chiqadi va o‘zi to‘ladi): o‘quvchi `90 000 00 03`, ustoz `90 000 00 02`, ota-ona `90 000 00 04`, administrator `90 000 00 01`.

## Frontend ↔ backend ulanishi
Backend manzili bitta o‘zgaruvchida: `frontend/static/js/kt-config.js` → `KT_API_URL = 'http://127.0.0.1:8008'` (test).
Frontendni ochish: `frontend/index.html` ni ikki marta bosing (fayldan ochish `DEBUG=1` da ishlaydi), yoki `frontend/run_front.bat` (http://127.0.0.1:5500/), yoki PyCharm’dan. Bu portlar `.env` dagi `CORS_ALLOWED_ORIGINS` da bor.
Bitta domenga qo‘yishda frontendni ham Django bersin desangiz: `.env` → `KT_SERVE_FRONTEND=1`.
Serverga qo‘yganda faqat `KT_API_URL` ni o‘zgartirasiz va `.env` dagi `CORS_ALLOWED_ORIGINS` ga frontend domenini yozasiz.

`db.sqlite3` tayyor demo ma’lumot bilan keladi. Qayta to‘ldirish: `python manage.py seed_demo` (eski ma’lumot o‘chadi).

## Kirish qanday ishlaydi
1. `POST /api/v1/auth/otp/request/` `{"phone": "901234567"}` — SMS kod (demo rejimda javobda `devCode`).
2. `POST /api/v1/auth/otp/verify/` `{"phone", "code"}` → `access`, `refresh`, `user`. Rol raqamga qarab aniqlanadi.
3. So‘rovlarda: `Authorization: Bearer <access>`. Yangilash: `POST /api/v1/auth/refresh/`. Chiqish: `POST /api/v1/auth/logout/`.

## Endpointlar (`/api/v1/`)
| Bo‘lim | Endpointlar |
|---|---|
| Kirish | `config/`, `auth/otp/request/`, `auth/otp/verify/`, `auth/refresh/`, `auth/logout/`, `auth/me/` |
| Umumiy | `bootstrap/` (kabinet ma’lumoti — rolga qarab), `health/`, `export/`, `audit/`, `demo/reset/` |
| Administrator | `users/` (+`bulk/`, `move/`, `<telefon>/`), `classes/` (+`<sinf>/`, `<sinf>/subjects/<fan>/`, `<sinf>/timetable/`), `subjects/`, `school/` |
| Dars va baholar | `lessons/<sinf>/<sana>/<soat>/` (+`attendance/`, `notify/`), `grades/` (+`<id>/`, `final/`), `homework/` (+`<id>/`, `submit/`, `check/`), `remarks/`, `practice/` |
| Aloqa va to‘lovlar | `threads/` (+`<id>/`, `messages/`, `read/`), `announcements/`, `excuses/`, `invoices/` (+`generate/`, `<id>/pay/`, `<id>/unpay/`) |
| Ochiq sayt | `site/` (filiallar, fanlar, kurslar — kirishsiz), `applications/` (POST — sayt formasi, kirishsiz; GET/PATCH/DELETE — administrator) |
| Sayt katalogi (administrator) | `branches/` (+`<kod>/`), `courses/` (+`<kod>/`) |

Xatolar bir xil shaklda: `{"detail": "...", "errors": {...}}`. To‘liq ro‘yxat va namunalar — Swagger (http://127.0.0.1:8008/).

## Ruxsatlar (qisqacha)
- O‘quvchi — faqat o‘zi; to‘lovlarni ko‘rmaydi. Ota-ona — faqat o‘z farzandlari; sinf bo‘yicha faqat ismsiz o‘rtacha.
- Ustoz — o‘zi dars beradigan sinflar; baho va davomat — faqat o‘z fani (sinf rahbari — sinfining barcha fanlarini ko‘radi).
- Administrator — hammasi. Baho, davomat, to‘lov va rol o‘zgarishlari audit jurnaliga yoziladi.

## Tuzilma
```
backend/
├── app/
│   ├── management/commands/   run.py, seed_demo.py
│   ├── migrations/
│   ├── serializers/           auth, school, academic, comms — kiruvchi ma’lumot tekshiruvi
│   ├── services/              access (ruxsatlar), snapshot (javob shakli), schema (Swagger bo‘limlari), otp, sms, seed, audit, errors, texts
│   ├── views/                 auth, data, people, teaching, comms
│   ├── admin.py  apps.py  models.py  pagination.py  tests.py
├── root/                      settings.py, urls.py, wsgi.py, asgi.py
├── templates/
├── manage.py  requirements.txt  .env.example  run.bat
```

## Testlar
```bash
python manage.py test
```

## Ishga chiqarishdan oldin
`.env`: `DJANGO_DEBUG=0`, `KT_DEMO=0`, `DJANGO_ALLOWED_HOSTS=maktab.uz`, kerak bo‘lsa `DATABASE_URL=postgres://...` (+ `pip install psycopg`).
`python manage.py collectstatic`. SMS provayderini `app/services/sms.py` ga ulang (hozir `console` — kod server konsoliga yoziladi).
