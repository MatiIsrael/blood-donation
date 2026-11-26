"""
URL configuration for blood donation project.
"""
from pathlib import Path

from django.contrib import admin
from django.http import FileResponse, Http404
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static


def serve_frontend(request, path=''):
    """Serve the bundled Vite build, falling back to index.html for SPA routes."""
    dist = Path(settings.FRONTEND_DIST_DIR) if settings.FRONTEND_DIST_DIR else None
    if not dist or not dist.is_dir():
        raise Http404('Frontend build not available')

    root = dist.resolve()
    target = (dist / path).resolve()
    if root not in target.parents and target != root:
        raise Http404('Invalid path')

    if target.is_file():
        return FileResponse(open(target, 'rb'))

    index = dist / 'index.html'
    if index.is_file():
        return FileResponse(open(index, 'rb'))

    raise Http404('Frontend build not available')


urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('blood_donation.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

if settings.FRONTEND_DIST_DIR:
    urlpatterns += [re_path(r'^(?P<path>.*)$', serve_frontend)]
