"""Vercel serverless entry point for the Django REST backend."""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

# In the source tree this file is <root>/api/index.py. Vercel flattens it to
# /var/task/index.py, so look for the Django project in both layouts.
BACKEND_CANDIDATES = (
    HERE / 'backend',
    HERE.parent / 'backend',
    HERE.parent / 'blood-v2' / 'backend',
)
for candidate in BACKEND_CANDIDATES:
    if (candidate / 'config' / 'settings.py').is_file():
        BACKEND_DIR = candidate
        break
else:
    BACKEND_DIR = HERE.parent / 'backend'

sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

from django.core.wsgi import get_wsgi_application  # noqa: E402

# Vercel's Python runtime looks for a WSGI callable named `app`.
app = get_wsgi_application()
