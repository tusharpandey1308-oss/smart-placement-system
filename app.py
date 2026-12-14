import os
import re
from flask import Flask, render_template, redirect, url_for, session
from markupsafe import Markup, escape
from config import Config
from database import init_db, close_db
from auth import auth_bp
from student import student_bp
from admin import admin_bp


def format_question_text(text):
    """
    Safely render question text or explanations containing fenced code blocks
    (```lang ... ```), inline code (`...`), and line breaks without XSS risks.
    """
    if not text:
        return ''

    parts = re.split(r'(```[a-zA-Z0-9_+-]*\n[\s\S]*?```)', str(text))
    rendered = []

    for part in parts:
        if part.startswith('```') and part.endswith('```'):
            # Extract optional language and code body
            inner = part[3:-3]
            first_nl = inner.find('\n')
            if first_nl != -1:
                lang = inner[:first_nl].strip()
                code_body = inner[first_nl + 1:]
            else:
                lang = ''
                code_body = inner
            code_body = code_body.strip('\r\n')
            lang_badge = (
                f'<span class="code-lang-badge">{escape(lang.upper())}</span>'
                if lang else ''
            )
            rendered.append(
                f'<div class="code-block-wrapper">{lang_badge}'
                f'<pre class="code-snippet"><code>{escape(code_body)}</code></pre></div>'
            )
        else:
            # Handle inline code `...` safely inside normal prose
            inline_parts = re.split(r'(`[^`\n]+`)', part)
            prose_chunks = []
            for ip in inline_parts:
                if ip.startswith('`') and ip.endswith('`') and len(ip) >= 2:
                    prose_chunks.append(
                        f'<code class="inline-code">{escape(ip[1:-1])}</code>'
                    )
                else:
                    escaped = str(escape(ip)).replace('\r\n', '\n').replace('\n', '<br>')
                    prose_chunks.append(escaped)
            rendered.append(''.join(prose_chunks))

    return Markup(''.join(rendered))


def create_app():
    """Application factory for Smart Placement Preparation & Skill Assessment System."""
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY') or app.config.get('SECRET_KEY')

    # Register safe template filter for formatted questions & explanations
    app.jinja_env.filters['format_question'] = format_question_text

    # Register database teardown
    app.teardown_appcontext(close_db)

    # Automatically create tables and seed default data on startup
    with app.app_context():
        init_db(app)

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(admin_bp)

    # Context processor to make current_user available in all templates
    @app.context_processor
    def inject_user():
        return {
            'current_user': {
                'is_authenticated': 'user_id' in session,
                'id': session.get('user_id'),
                'name': session.get('user_name'),
                'email': session.get('user_email'),
                'role': session.get('role')
            }
        }

    # Public landing page
    @app.route('/')
    def index():
        if 'user_id' in session:
            if session.get('role') == 'admin':
                return redirect(url_for('admin.dashboard'))
            return redirect(url_for('student.dashboard'))
        return render_template('index.html')

    # Error handlers
    @app.errorhandler(404)
    def page_not_found(e):
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def internal_error(e):
        return render_template('errors/500.html'), 500

    return app

app = create_app()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    is_render_or_prod = 'PORT' in os.environ
    host = os.environ.get('HOST', '0.0.0.0' if is_render_or_prod else '127.0.0.1')
    debug = os.environ.get('FLASK_DEBUG', '0' if is_render_or_prod else '1') == '1'

    print("=" * 60)
    print(" Starting Smart Placement Preparation & Skill Assessment System")
    print(f" Access URL: http://{host}:{port}")
    print(" Default Student: student@placement.com / student123")
    print(" Default Admin:   admin@placement.com / admin123")
    print("=" * 60)
    app.run(debug=debug, host=host, port=port)
