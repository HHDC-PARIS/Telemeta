# -*- coding: utf-8 -*-
# Django 5.2 LTS settings for Telemeta.

import os
import sys
import environ
from django.core.exceptions import ImproperlyConfigured

env = environ.Env(
    DEBUG=(bool, True),
    CELERY_TASK_ALWAYS_EAGER=(bool, True),
)

DEBUG = env('DEBUG')
ALLOWED_HOSTS = env.list('ALLOWED_HOSTS', default=['localhost', '127.0.0.1'])

ADMINS = (
    ('Guillaume Pellerin', 'yomguy@parisson.com'),
)
MANAGERS = ADMINS

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(PROJECT_ROOT)

DB_ENGINE = env('ENGINE', default='django.db.backends.sqlite3')
if DB_ENGINE == 'django.db.backends.sqlite3':
    DATABASES = {
        'default': {
            'ENGINE': DB_ENGINE,
            'NAME': env('SQLITE_PATH', default=os.path.join(BASE_DIR, 'db.sqlite3')),
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': DB_ENGINE,
            'USER': env('DB_USER', default=env('MYSQL_USER', default='')),
            'PASSWORD': env('DB_PASSWORD', default=env('MYSQL_PASSWORD', default='')),
            'NAME': env('DB_NAME', default=env('MYSQL_DATABASE', default='telemeta')),
            'HOST': env('DB_HOST', default=env('MYSQL_HOST', default='db')),
            'PORT': env('DB_PORT', default=env('MYSQL_PORT', default='5432')),
        }
    }

DEFAULT_AUTO_FIELD = 'django.db.models.AutoField'

TIME_ZONE = 'Europe/Paris'
USE_TZ = False
USE_I18N = True

LANGUAGES = [
    ('fr', 'French'),
    ('en', 'English'),
    ('de', 'German'),
    ('zh-hans', 'Simplified Chinese'),
    ('ar', 'Arabic'),
    ('pt-br', 'Portuguese'),
    ('es', 'Spanish'),
]

SITE_ID = 1

MEDIA_ROOT = env('MEDIA_ROOT', default=os.path.join(BASE_DIR, 'data', 'media'))
MEDIA_URL = '/media/'

STATIC_ROOT = env('STATIC_ROOT', default=os.path.join(BASE_DIR, 'data', 'static'))
STATIC_URL = '/static/'
STATICFILES_DIRS = ()
STATICFILES_FINDERS = (
    'django.contrib.staticfiles.finders.FileSystemFinder',
    'django.contrib.staticfiles.finders.AppDirectoriesFinder',
)

DEVELOPMENT_SECRET_KEY = 'dev-insecure-change-me-in-production'
SECRET_KEY = env('SECRET_KEY', default=DEVELOPMENT_SECRET_KEY)
if not DEBUG and SECRET_KEY == DEVELOPMENT_SECRET_KEY:
    raise ImproperlyConfigured('Set a unique SECRET_KEY when DEBUG is disabled.')
if not DEBUG and '*' in ALLOWED_HOSTS:
    raise ImproperlyConfigured('Set explicit ALLOWED_HOSTS when DEBUG is disabled.')

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.template.context_processors.debug',
                'django.template.context_processors.i18n',
                'django.template.context_processors.media',
                'django.template.context_processors.static',
                'django.template.context_processors.tz',
                'telemeta.context_processors.menu',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.locale.LocaleMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'telemeta.middleware.MembersOnlyMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
]
if not DEBUG:
    MIDDLEWARE.append('django.middleware.clickjacking.XFrameOptionsMiddleware')
else:
    SECURE_CROSS_ORIGIN_OPENER_POLICY = None

ROOT_URLCONF = 'urls'
WSGI_APPLICATION = 'wsgi.application'

INSTALLED_APPS = (
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.sites',
    'django.contrib.messages',
    'django.contrib.admin',
    'django.contrib.staticfiles',
    'django_extensions',
    'extra_views',
    'rest_framework',
    'telemeta',
)

AUTHENTICATION_BACKENDS = (
    'django.contrib.auth.backends.ModelBackend',
)

SESSION_ENGINE = 'django.contrib.sessions.backends.signed_cookies'
SESSION_EXPIRE_AT_BROWSER_CLOSE = False
AUTH_USER_MODEL = 'auth.User'

LOGIN_URL = '/login/'
LOGIN_REDIRECT_URL = '/desk/lists/'

# Telemeta configuration
TELEMETA_ORGANIZATION = env('TELEMETA_ORGANIZATION', default='Telemeta')
TELEMETA_SUBJECTS = ('Telemeta', 'web', 'platform', 'audio', 'semantics')
TELEMETA_DESCRIPTION = "Open web audio platform with semantics"
TELEMETA_LOGO = STATIC_URL + 'telemeta/images/logo_telemeta_2.png'

TELEMETA_CACHE_DIR = os.path.join(MEDIA_ROOT, 'cache')
TELEMETA_EXPORT_CACHE_DIR = os.path.join(MEDIA_ROOT, 'export')
TELEMETA_DATA_CACHE_DIR = os.path.join(TELEMETA_CACHE_DIR, 'data')
FILE_UPLOAD_TEMP_DIR = os.path.join(MEDIA_ROOT, 'tmp')
FILE_UPLOAD_PERMISSIONS = 0o644

TELEMETA_DOWNLOAD_ENABLED = True
TELEMETA_STREAMING_FORMATS = ('mp3', 'ogg', 'wav')
TELEMETA_DOWNLOAD_FORMATS = ('wav', 'mp3', 'ogg', 'flac')
TELEMETA_PUBLIC_ACCESS_PERIOD = 51

TELEMETA_STRICT_CODE = False
COLLECTION_PUBLISHED_CODE_REGEX = '[A-Za-z0-9._-]*'
COLLECTION_UNPUBLISHED_CODE_REGEX = '[A-Za-z0-9._-]*'
ITEM_PUBLISHED_CODE_REGEX = COLLECTION_PUBLISHED_CODE_REGEX
ITEM_UNPUBLISHED_CODE_REGEX = COLLECTION_UNPUBLISHED_CODE_REGEX
RESOURCE_CODE_REGEX = '[A-Za-z0-9._-]*'

EMAIL_HOST = env('EMAIL_HOST', default='localhost')
DEFAULT_FROM_EMAIL = env('DEFAULT_FROM_EMAIL', default='webmaster@parisson.com')

REST_FRAMEWORK = {
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticatedOrReadOnly',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 25,
}

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    'loggers': {
        'django.request': {
            'handlers': ['console'],
            'level': 'ERROR',
            'propagate': True,
        },
    },
}

CELERY_BROKER_URL = env('BROKER_URL', default='redis://localhost:6379/0')
CELERY_TASK_ALWAYS_EAGER = env('CELERY_TASK_ALWAYS_EAGER')

SILENCED_SYSTEM_CHECKS = ['fields.W342']

FIRST_YEAR_PUBLISHED = 1857  # Year of patent filing of the 1st sound recorder by Édouard-Léon Scott de Martinville
