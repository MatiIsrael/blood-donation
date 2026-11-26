"""Vercel serverless entry point for the Django REST backend."""
import os
import sys
from pathlib import Path

# The Django project (config/ + blood_donation/) lives in backend/.
BACKEND_DIR = Path(__file__).resolve().parent.parent / 'backend'
sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

from django.core.wsgi import get_wsgi_application  # noqa: E402

# Vercel's Python runtime looks for a WSGI callable named `app`.
app = get_wsgi_application()
