from __future__ import absolute_import
import os, sys
from celery import Celery
from django.conf import settings

APP_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(APP_DIR)
for _p in (APP_DIR, ROOT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# set the default Django settings module for the 'celery' program.
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'settings')

app = Celery('app')

# Using a string here means the worker will not have to
# pickle the object when using Windows.
app.config_from_object('django.conf:settings')
app.autodiscover_tasks(lambda: settings.INSTALLED_APPS)
# app.conf.update(
#     CELERY_RESULT_BACKEND='djcelery.backends.database:DatabaseBackend',
# )

@app.task(bind=True)
def debug_task(self):
    print('Request: {0!r}'.format(self.request))
