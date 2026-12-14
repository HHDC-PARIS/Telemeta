# -*- coding: utf-8 -*-
import os
from django.contrib import admin
from django.http import HttpResponse
from django.urls import include, path, re_path
from django.views.i18n import JavaScriptCatalog

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(PROJECT_ROOT, 'robots.txt'), 'r') as _robots_file:
    robots_rules = _robots_file.read()

from telemeta.api import api_urlpatterns

urlpatterns = [
    path('admin/django/', admin.site.urls),
    path('api/', include(api_urlpatterns)),

    # Telemeta
    path('', include('telemeta.urls')),

    # Languages
    path('i18n/', include('django.conf.urls.i18n')),
    path('jsi18n/', JavaScriptCatalog.as_view(packages=['telemeta']), name='javascript-catalog'),
    re_path(r'^robots\.txt$', lambda r: HttpResponse(robots_rules, content_type="text/plain")),
]
