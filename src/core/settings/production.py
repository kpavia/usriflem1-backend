import os
import dj_database_url


SECRET_KEY = os.environ.get('SECRET_KEY')
DEBUG = True if os.environ.get('DEBUG', 'False') == 'True' else False

DEFAULT_CONNECTION = dj_database_url.parse(os.environ.get('DATABASE_URL'))
DEFAULT_CONNECTION.update({'CONN_MAX_AGE': 600})
DATABASES = {
    'default': DEFAULT_CONNECTION
}

CORS_ALLOWED_ORIGINS = [
    "https://usriflem1.com",
    "https://www.usriflem1.com",
]

# HTTPS hardening. Heroku terminates TLS at its router and forwards plain HTTP,
# setting X-Forwarded-Proto; trust it so Django knows the original scheme
# (without this, SECURE_SSL_REDIRECT would redirect-loop).
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
# HSTS: start short (1 hour) and raise to 31536000 (1 year) once HTTPS is confirmed
# working. Subdomains/preload intentionally off for now.
SECURE_HSTS_SECONDS = 3600
