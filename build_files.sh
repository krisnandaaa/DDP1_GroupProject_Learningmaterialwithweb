#!/usr/bin/env bash
set -euo pipefail

BUILD_VENV="/tmp/studyeasy-build-venv"
rm -rf "$BUILD_VENV"
python3 -m venv "$BUILD_VENV"
"$BUILD_VENV/bin/pip" install --upgrade pip
"$BUILD_VENV/bin/pip" install -r requirements.txt

"$BUILD_VENV/bin/python" manage.py collectstatic --noinput

if [ -n "${DATABASE_URL:-}" ] || [ -n "${POSTGRES_URL:-}" ] || [ "${DB_ENGINE:-}" = "postgresql" ]; then
  "$BUILD_VENV/bin/python" manage.py migrate --noinput
  "$BUILD_VENV/bin/python" manage.py ensure_admin
fi

rm -rf "$BUILD_VENV"
