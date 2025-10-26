import os
basedir = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'change-me-to-a-secure-random-value'
    SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(basedir, 'vedaaai.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
