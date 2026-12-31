web: python manage.py migrate --noinput && python manage.py ensure_deploy_superuser && gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 4 --timeout 30
