import os

class Config:
    SECRET_KEY = 'xiaolan-library-secret-key'
    DATABASE = 'library.db'
    UPLOAD_FOLDER = 'static/uploads'
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024
    MAX_BORROW_PER_USER = 4
    LOAN_DAYS = 30
    RENEW_DAYS = 15
    RENEW_TIMES = 1
    FINE_PER_DAY = 0.1
    POINTS_PER_BORROW = 1
    POINTS_OVERDUE_PENALTY = -2
    MAIL_SERVER = 'smtp.qq.com'
    MAIL_PORT = 587
    MAIL_USE_TLS = True
    MAIL_USERNAME = ''
    MAIL_PASSWORD = ''
    MAIL_DEFAULT_SENDER = ''