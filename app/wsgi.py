#!/usr/bin/python
# -*- coding: utf-8 -*-

import os
import sys
from django.core.wsgi import get_wsgi_application

APP_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(APP_DIR)
for _p in (APP_DIR, ROOT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "settings")
application = get_wsgi_application()
