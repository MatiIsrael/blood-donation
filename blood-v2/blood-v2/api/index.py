"""Vercel serverless entry point for the Django REST backend and built SPA."""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

# In the source tree this file is <root>/api/index.py. Vercel flattens it to
# /var/task/index.py, so look for the project in both layouts.
PROJECT_ROOT = HERE
for candidate in (HERE.parent, HERE, HERE.parent / 'blood-v2'):
    if (candidate / 'backend' / 'config' / 'settings.py').is_file():
        PROJECT_ROOT = candidate
        break

BACKEND_DIR = PROJECT_ROOT / 'backend'
sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

# Let Django serve the committed Vite build from the same Lambda.
DIST_DIR = PROJECT_ROOT / 'frontend' / 'dist'
if DIST_DIR.is_dir():
    os.environ.setdefault('FRONTEND_DIST_DIR', str(DIST_DIR))

from django.core.wsgi import get_wsgi_application  # noqa: E402

# Vercel's Python runtime looks for a WSGI callable named `app`.
app = get_wsgi_application()
