#!/usr/bin/env bash
set -euo pipefail

echo ">>> Running migrations & collectstatic"
python manage.py migrate --noinput
python manage.py collectstatic --noinput