#!/bin/bash
# Katta Tanaffus — PythonAnywhere'ga o'rnatish (Bash konsolida bir marta ishga tushiriladi):
#   bash ~/katta-tanaffus/backend/deploy/pythonanywhere.sh
# Oldin: Web bo'limida "Manual configuration" bilan veb-ilova yaratilgan bo'lsin.
# Natija: https://<username>.pythonanywhere.com — sayt va kabinetlar, /docs/ — Swagger, /api/v1/ — API.
set -e
APP="$HOME/katta-tanaffus/backend"
VENV="$HOME/.virtualenvs/kt"
HOST="$USER.pythonanywhere.com"
PY=$(command -v python3.12 || command -v python3.11 || command -v python3.10 || command -v python3)
cd "$APP"

echo "1/5 Virtual muhit ($PY)…"
[ -x "$VENV/bin/python" ] || "$PY" -m venv "$VENV"
"$VENV/bin/pip" install -q --upgrade pip
"$VENV/bin/pip" install -q -r requirements.txt

echo "2/5 .env…"
if [ ! -f .env ]; then
  KEY=$("$VENV/bin/python" -c "import secrets;print(secrets.token_urlsafe(50))")
  cat > .env <<ENV
DJANGO_DEBUG=0
DJANGO_SECRET_KEY=$KEY
DJANGO_ALLOWED_HOSTS=$HOST
# Taqdimot uchun demo rejim: SMS o'rniga kod ekranda chiqadi. Haqiqiy foydalanishda 0 qiling.
KT_DEMO=1
# Bitta domen: frontendni ham Django beradi, Swagger — /docs/
KT_SERVE_FRONTEND=1
KT_FRONTEND_DIR=$HOME/katta-tanaffus/frontend
CORS_ALLOWED_ORIGINS=https://$HOST
DATABASE_URL=
ENV
fi

echo "3/5 Baza…"
"$VENV/bin/python" manage.py migrate --noinput
"$VENV/bin/python" - <<'PYEOF'
import os, django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "root.settings"); django.setup()
from django.core.management import call_command
from app.models import User
if not User.objects.exists():
    call_command("seed_demo")
PYEOF

echo "4/5 Statik fayllar…"
"$VENV/bin/python" manage.py collectstatic --noinput -v0

echo "5/5 WSGI…"
WSGI="/var/www/${USER}_pythonanywhere_com_wsgi.py"
cat > "$WSGI" <<PYEOF
import os, sys
path = "$APP"
if path not in sys.path:
    sys.path.insert(0, path)
os.chdir(path)
os.environ["DJANGO_SETTINGS_MODULE"] = "root.settings"
from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()
PYEOF
touch "$WSGI"
echo ""
echo "Tayyor: https://$HOST  (Swagger: https://$HOST/docs/)"
echo "Web bo'limida Virtualenv maydoniga yozing: $VENV  — so'ng Reload tugmasini bosing."
