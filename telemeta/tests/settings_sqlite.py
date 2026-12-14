SECRET_KEY = 'test_key'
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

ROOT_URLCONF = 'urls'
ADMINS = (('Admin', 'admin@telemeta.local'),)
TELEMETA_ORGANIZATION = 'Telemeta'
TELEMETA_SUBJECTS = ('Telemeta', 'audio', 'ethnomusicology')
TELEMETA_CACHE_DIR = '/tmp/telemeta_test_cache'
MEDIA_ROOT = '/tmp/telemeta_test_media'
TELEMETA_PUBLIC_ACCESS_PERIOD = 51

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
]

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'telemeta.context_processors.menu',
            ],
        },
    },
]

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    },
}

DEFAULT_AUTO_FIELD = 'django.db.models.AutoField'
USE_TZ = False
SITE_ID = 1
STATIC_URL = '/static/'
MEDIA_URL = '/media/'
