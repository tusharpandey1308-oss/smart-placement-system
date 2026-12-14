import os

# Base directory of the project
BASE_DIR = os.path.abspath(os.path.dirname(__file__))

class Config:
    # Secret key for session management and CSRF security
    SECRET_KEY = os.environ.get('SECRET_KEY', 'smart-placement-secret-key-2026-bca-project')
    
    # SQLite Database file path
    DATABASE_PATH = os.path.join(BASE_DIR, 'placement_system.db')
    
    # Test settings
    DEFAULT_QUESTIONS_PER_TEST = 10
    TIME_PER_QUESTION_SECONDS = 60  # 1 minute per question
