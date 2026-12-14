from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from auth import admin_required
from database import get_db

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

@admin_bp.route('/dashboard')
@admin_required
def dashboard():
    """Admin dashboard overview."""
    db = get_db()
    cursor = db.cursor()

    # 1. Total Students
    cursor.execute("SELECT COUNT(*) FROM users WHERE role = 'student'")
    total_students = cursor.fetchone()[0]

    # 2. Total Questions
    cursor.execute("SELECT COUNT(*) FROM questions")
    total_questions = cursor.fetchone()[0]

    # 3. Total Tests Attempted
    cursor.execute("SELECT COUNT(*), AVG(score_percentage) FROM results")
    res_stats = cursor.fetchone()
    total_tests = res_stats[0]
    avg_system_score = round(res_stats[1], 1) if res_stats[1] is not None else 0

    # 4. Category breakdown
    cursor.execute("""
        SELECT c.id, c.name, c.icon,
               COUNT(DISTINCT q.id) as question_count,
               COUNT(DISTINCT r.id) as tests_taken
        FROM categories c
        LEFT JOIN questions q ON c.id = q.category_id
        LEFT JOIN results r ON c.id = r.category_id
        GROUP BY c.id
    """)
    category_stats = cursor.fetchall()

    # 5. Recent Tests
    cursor.execute("""
        SELECT r.id, r.total_questions, r.correct_answers, r.score_percentage, r.test_date,
               u.name as student_name, u.email as student_email,
               c.name as category_name
        FROM results r
        JOIN users u ON r.user_id = u.id
        JOIN categories c ON r.category_id = c.id
        ORDER BY r.test_date DESC
        LIMIT 6
    """)
    recent_tests = cursor.fetchall()

    return render_template(
        'admin/dashboard.html',
        total_students=total_students,
        total_questions=total_questions,
        total_tests=total_tests,
        avg_system_score=avg_system_score,
        category_stats=category_stats,
        recent_tests=recent_tests
    )

@admin_bp.route('/questions')
@admin_required
def questions():
    """List questions with filtering, search, and pagination."""
    db = get_db()
    cursor = db.cursor()

    category_id = request.args.get('category_id', '').strip()
    topic_id = request.args.get('topic_id', '').strip()
    search = request.args.get('search', '').strip()
    page = max(1, request.args.get('page', 1, type=int))
    per_page = 20

    # Load categories for filter dropdown
    cursor.execute("SELECT * FROM categories ORDER BY id")
    categories = cursor.fetchall()

    # Load topics for filter dropdown
    if category_id:
        cursor.execute("SELECT * FROM topics WHERE category_id = ? ORDER BY name", (category_id,))
    else:
        cursor.execute("""
            SELECT t.*, c.name as category_name
            FROM topics t
            JOIN categories c ON t.category_id = c.id
            ORDER BY c.name, t.name
        """)
    topics = cursor.fetchall()

    # Build dynamic WHERE clause
    where_clause = " WHERE 1=1"
    params = []

    if category_id:
        where_clause += " AND q.category_id = ?"
        params.append(category_id)
    if topic_id:
        where_clause += " AND q.topic_id = ?"
        params.append(topic_id)
    if search:
        like_term = f"%{search}%"
        where_clause += """
            AND (q.question_text LIKE ?
                 OR q.option_a LIKE ?
                 OR q.option_b LIKE ?
                 OR q.option_c LIKE ?
                 OR q.option_d LIKE ?
                 OR COALESCE(q.explanation, '') LIKE ?
                 OR t.name LIKE ?)
        """
        params.extend([like_term] * 7)

    # Total count for pagination
    count_query = f"""
        SELECT COUNT(*)
        FROM questions q
        JOIN categories c ON q.category_id = c.id
        JOIN topics t ON q.topic_id = t.id
        {where_clause}
    """
    cursor.execute(count_query, params)
    total_count = cursor.fetchone()[0]
    total_pages = max(1, (total_count + per_page - 1) // per_page)
    if page > total_pages:
        page = total_pages
    offset = (page - 1) * per_page

    # Query paginated questions
    query = f"""
        SELECT q.*, c.name as category_name, t.name as topic_name
        FROM questions q
        JOIN categories c ON q.category_id = c.id
        JOIN topics t ON q.topic_id = t.id
        {where_clause}
        ORDER BY q.id DESC
        LIMIT ? OFFSET ?
    """
    cursor.execute(query, params + [per_page, offset])
    question_list = cursor.fetchall()

    return render_template(
        'admin/questions.html',
        questions=question_list,
        categories=categories,
        topics=topics,
        selected_category=category_id,
        selected_topic=topic_id,
        search_query=search,
        page=page,
        total_pages=total_pages,
        total_count=total_count
    )

@admin_bp.route('/questions/add', methods=['GET', 'POST'])
@admin_required
def add_question():
    """Add a new MCQ question to the system."""
    db = get_db()
    cursor = db.cursor()

    if request.method == 'POST':
        category_id = request.form.get('category_id')
        topic_id = request.form.get('topic_id')
        question_text = request.form.get('question_text', '').strip()
        option_a = request.form.get('option_a', '').strip()
        option_b = request.form.get('option_b', '').strip()
        option_c = request.form.get('option_c', '').strip()
        option_d = request.form.get('option_d', '').strip()
        correct_option = request.form.get('correct_option', '').strip().upper()
        explanation = request.form.get('explanation', '').strip()

        # Validation
        if not (category_id and topic_id and question_text and option_a and option_b and option_c and option_d and correct_option):
            flash('All question fields including 4 options and correct answer are required.', 'danger')
            return redirect(url_for('admin.add_question'))

        if correct_option not in ['A', 'B', 'C', 'D']:
            flash('Correct option must be one of A, B, C, or D.', 'danger')
            return redirect(url_for('admin.add_question'))

        # Verify topic belongs to category
        cursor.execute("SELECT id FROM topics WHERE id = ? AND category_id = ?", (topic_id, category_id))
        if not cursor.fetchone():
            flash('Selected topic does not belong to the chosen category.', 'danger')
            return redirect(url_for('admin.add_question'))

        cursor.execute("""
            INSERT INTO questions (
                category_id, topic_id, question_text,
                option_a, option_b, option_c, option_d,
                correct_option, explanation
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (category_id, topic_id, question_text, option_a, option_b, option_c, option_d, correct_option, explanation))
        db.commit()

        flash('Question added successfully to the question bank!', 'success')
        return redirect(url_for('admin.questions'))

    # Load categories and topics for form
    cursor.execute("SELECT * FROM categories ORDER BY id")
    categories = cursor.fetchall()

    cursor.execute("SELECT * FROM topics ORDER BY category_id, name")
    topics = cursor.fetchall()

    return render_template(
        'admin/question_form.html',
        action="Add",
        categories=categories,
        topics=topics,
        question=None
    )

@admin_bp.route('/questions/edit/<int:question_id>', methods=['GET', 'POST'])
@admin_required
def edit_question(question_id):
    """Edit an existing MCQ question."""
    db = get_db()
    cursor = db.cursor()

    cursor.execute("SELECT * FROM questions WHERE id = ?", (question_id,))
    question = cursor.fetchone()

    if not question:
        flash('Question not found.', 'danger')
        return redirect(url_for('admin.questions'))

    if request.method == 'POST':
        category_id = request.form.get('category_id')
        topic_id = request.form.get('topic_id')
        question_text = request.form.get('question_text', '').strip()
        option_a = request.form.get('option_a', '').strip()
        option_b = request.form.get('option_b', '').strip()
        option_c = request.form.get('option_c', '').strip()
        option_d = request.form.get('option_d', '').strip()
        correct_option = request.form.get('correct_option', '').strip().upper()
        explanation = request.form.get('explanation', '').strip()

        if not (category_id and topic_id and question_text and option_a and option_b and option_c and option_d and correct_option):
            flash('All question fields are required.', 'danger')
            return redirect(url_for('admin.edit_question', question_id=question_id))

        if correct_option not in ['A', 'B', 'C', 'D']:
            flash('Correct option must be A, B, C, or D.', 'danger')
            return redirect(url_for('admin.edit_question', question_id=question_id))

        # Verify topic belongs to category
        cursor.execute("SELECT id FROM topics WHERE id = ? AND category_id = ?", (topic_id, category_id))
        if not cursor.fetchone():
            flash('Selected topic does not belong to the chosen category.', 'danger')
            return redirect(url_for('admin.edit_question', question_id=question_id))

        cursor.execute("""
            UPDATE questions
            SET category_id = ?, topic_id = ?, question_text = ?,
                option_a = ?, option_b = ?, option_c = ?, option_d = ?,
                correct_option = ?, explanation = ?
            WHERE id = ?
        """, (category_id, topic_id, question_text, option_a, option_b, option_c, option_d, correct_option, explanation, question_id))
        db.commit()

        flash('Question updated successfully!', 'success')
        return redirect(url_for('admin.questions'))

    cursor.execute("SELECT * FROM categories ORDER BY id")
    categories = cursor.fetchall()

    cursor.execute("SELECT * FROM topics ORDER BY category_id, name")
    topics = cursor.fetchall()

    return render_template(
        'admin/question_form.html',
        action="Edit",
        categories=categories,
        topics=topics,
        question=question
    )

@admin_bp.route('/questions/delete/<int:question_id>', methods=['POST'])
@admin_required
def delete_question(question_id):
    """Delete a question from the question bank."""
    db = get_db()
    cursor = db.cursor()

    cursor.execute("DELETE FROM questions WHERE id = ?", (question_id,))
    db.commit()

    if cursor.rowcount > 0:
        flash('Question deleted successfully.', 'info')
    else:
        flash('Question not found or already deleted.', 'warning')
    return redirect(url_for('admin.questions'))

@admin_bp.route('/categories', methods=['GET', 'POST'])
@admin_required
def categories():
    """Manage categories and topics."""
    db = get_db()
    cursor = db.cursor()

    if request.method == 'POST':
        action_type = request.form.get('action_type')

        if action_type == 'add_category':
            name = request.form.get('name', '').strip()
            description = request.form.get('description', '').strip()
            icon = request.form.get('icon', 'bi-journal-code').strip() or 'bi-journal-code'

            if not name:
                flash('Category name is required.', 'danger')
            else:
                try:
                    cursor.execute("INSERT INTO categories (name, description, icon) VALUES (?, ?, ?)", (name, description, icon))
                    db.commit()
                    flash(f'Category "{name}" added successfully.', 'success')
                except Exception:
                    flash('A category with that name already exists.', 'danger')

        elif action_type == 'add_topic':
            category_id = request.form.get('category_id')
            name = request.form.get('name', '').strip()
            description = request.form.get('description', '').strip()

            if not category_id or not name:
                flash('Both parent category and topic name are required.', 'danger')
            else:
                cursor.execute(
                    "SELECT id FROM topics WHERE category_id = ? AND LOWER(name) = LOWER(?)",
                    (category_id, name)
                )
                if cursor.fetchone():
                    flash(f'Topic "{name}" already exists in this category.', 'warning')
                else:
                    cursor.execute(
                        "INSERT INTO topics (category_id, name, description) VALUES (?, ?, ?)",
                        (category_id, name, description)
                    )
                    db.commit()
                    flash(f'Topic "{name}" created successfully.', 'success')

        elif action_type == 'edit_topic':
            topic_id = request.form.get('topic_id')
            name = request.form.get('name', '').strip()
            description = request.form.get('description', '').strip()

            if not topic_id or not name:
                flash('Topic name cannot be empty.', 'danger')
            else:
                cursor.execute("SELECT category_id FROM topics WHERE id = ?", (topic_id,))
                topic_row = cursor.fetchone()
                if not topic_row:
                    flash('Topic not found.', 'danger')
                else:
                    cursor.execute(
                        "SELECT id FROM topics WHERE category_id = ? AND LOWER(name) = LOWER(?) AND id != ?",
                        (topic_row['category_id'], name, topic_id)
                    )
                    if cursor.fetchone():
                        flash(f'Another topic named "{name}" already exists in this category.', 'warning')
                    else:
                        cursor.execute(
                            "UPDATE topics SET name = ?, description = ? WHERE id = ?",
                            (name, description, topic_id)
                        )
                        db.commit()
                        flash(f'Topic "{name}" updated successfully.', 'success')

        return redirect(url_for('admin.categories'))

    # Query categories with counts
    cursor.execute("""
        SELECT c.*,
               COUNT(DISTINCT t.id) as topic_count,
               COUNT(DISTINCT q.id) as question_count
        FROM categories c
        LEFT JOIN topics t ON c.id = t.category_id
        LEFT JOIN questions q ON c.id = q.category_id
        GROUP BY c.id
        ORDER BY c.id
    """)
    category_list = cursor.fetchall()

    # Query all topics with category name and question count
    cursor.execute("""
        SELECT t.*, c.name as category_name,
               COUNT(q.id) as question_count
        FROM topics t
        JOIN categories c ON t.category_id = c.id
        LEFT JOIN questions q ON t.id = q.topic_id
        GROUP BY t.id
        ORDER BY t.category_id, t.name
    """)
    topic_list = cursor.fetchall()

    return render_template(
        'admin/categories.html',
        categories=category_list,
        topics=topic_list
    )

@admin_bp.route('/students')
@admin_required
def students():
    """View registered students and their test activity."""
    db = get_db()
    cursor = db.cursor()

    cursor.execute("""
        SELECT u.id, u.name, u.email, u.created_at,
               COUNT(r.id) as tests_taken,
               ROUND(AVG(r.score_percentage), 1) as avg_score,
               MAX(r.score_percentage) as best_score
        FROM users u
        LEFT JOIN results r ON u.id = r.user_id
        WHERE u.role = 'student'
        GROUP BY u.id
        ORDER BY u.created_at DESC
    """)
    student_list = cursor.fetchall()

    return render_template('admin/students.html', students=student_list)

@admin_bp.route('/results')
@admin_required
def results():
    """View all student test results with optional filtering."""
    db = get_db()
    cursor = db.cursor()

    category_id = request.args.get('category_id', '').strip()
    search = request.args.get('search', '').strip()

    cursor.execute("SELECT * FROM categories ORDER BY id")
    categories = cursor.fetchall()

    query = """
        SELECT r.id, r.total_questions, r.correct_answers, r.score_percentage,
               r.time_taken_seconds, r.test_date,
               u.name as student_name, u.email as student_email,
               c.name as category_name,
               t.name as topic_name
        FROM results r
        JOIN users u ON r.user_id = u.id
        JOIN categories c ON r.category_id = c.id
        LEFT JOIN topics t ON r.topic_id = t.id
        WHERE 1=1
    """
    params = []
    if category_id:
        query += " AND r.category_id = ?"
        params.append(category_id)
    if search:
        like_term = f"%{search}%"
        query += " AND (u.name LIKE ? OR u.email LIKE ? OR COALESCE(t.name, '') LIKE ?)"
        params.extend([like_term, like_term, like_term])

    query += " ORDER BY r.test_date DESC"
    cursor.execute(query, params)
    all_results = cursor.fetchall()

    return render_template(
        'admin/results.html',
        results=all_results,
        categories=categories,
        selected_category=category_id,
        search_query=search
    )
