"""
Configuration file for Flask Task Manager Application
"""
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

_WEAK_SECRET_DEFAULTS = {
    '',
    'dev-secret-key-change-in-production',
    'jwt-secret-key-change-in-production',
}


class Config:
    """Base configuration class"""

    # Flask Configuration
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')
    FLASK_ENV = os.getenv('FLASK_ENV', 'development')

    # MongoDB Configuration
    MONGO_URI = os.getenv('MONGO_URI', 'mongodb://localhost:27017/taskmanager')

    # JWT Configuration
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY', 'jwt-secret-key-change-in-production')
    JWT_ACCESS_TOKEN_EXPIRES = int(os.getenv('JWT_ACCESS_TOKEN_EXPIRES', 3600))

    # Security & CSRF Configuration
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600
    MAX_CONTENT_LENGTH = 1 * 1024 * 1024  # 1 MB max request size

    # Session Configuration
    SESSION_COOKIE_SECURE = os.getenv('SESSION_COOKIE_SECURE', 'False').lower() == 'true'
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    PERMANENT_SESSION_LIFETIME = 3600  # 1 hour

    # Email Configuration (Resend HTTPS API preferred on Render; SMTP fallback)
    RESEND_API_KEY = os.getenv('RESEND_API_KEY', '')
    EMAIL_FROM = os.getenv('EMAIL_FROM', 'Tasky <onboarding@resend.dev>')
    MAIL_SERVER = os.getenv('MAIL_SERVER', 'smtp.gmail.com')
    MAIL_PORT = int(os.getenv('MAIL_PORT', 587))
    MAIL_USE_TLS = os.getenv('MAIL_USE_TLS', 'True').lower() == 'true'
    MAIL_USERNAME = os.getenv('MAIL_USERNAME', '')
    MAIL_PASSWORD = os.getenv('MAIL_PASSWORD', '')

    # Gemini AI Assistant (Function Calling)
    GEMINI_API_KEY = os.getenv('GEMINI_API_KEY', '')
    GEMINI_MODEL = os.getenv('GEMINI_MODEL', 'gemini-2.5-flash')

    # Optional secret for scheduled email reminder cron webhook
    CRON_SECRET = os.getenv('CRON_SECRET', '')

    # Compression
    COMPRESS_MIN_SIZE = 500

    # Pagination
    TASKS_PER_PAGE = 12

    @classmethod
    def init_app(cls, app):
        """Hook for environment-specific initialization"""


class DevelopmentConfig(Config):
    """Development configuration"""
    DEBUG = True
    TESTING = False


class ProductionConfig(Config):
    """Production configuration"""
    DEBUG = False
    TESTING = False
    SESSION_COOKIE_SECURE = True

    @classmethod
    def init_app(cls, app):
        super().init_app(app)
        secret_key = app.config.get('SECRET_KEY', '')
        jwt_secret = app.config.get('JWT_SECRET_KEY', '')
        if secret_key in _WEAK_SECRET_DEFAULTS:
            raise ValueError(
                'SECRET_KEY environment variable must be set to a strong secret in production.'
            )
        if jwt_secret in _WEAK_SECRET_DEFAULTS:
            raise ValueError(
                'JWT_SECRET_KEY environment variable must be set to a strong secret in production.'
            )


class TestingConfig(Config):
    """Testing configuration"""
    DEBUG = True
    TESTING = True
    WTF_CSRF_ENABLED = False


# Configuration dictionary
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}
