import random
import time
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from auth import login_required, student_required
from database import get_db
from config import Config

student_bp = Blueprint('student', __name__)

@student_bp.route('/dashboard')
@student_required
def dashboard():
    """Student dashboard showing metrics, categories, weak areas, and recent attempts."""
    user_id = session.get('user_id')
    db = get_db()
    cursor = db.cursor()

    # 1. Fetch available categories with question count and student's average score per category
    cursor.execute("""
        SELECT c.id, c.name, c.description, c.icon,
               COUNT(DISTINCT q.id) as question_count,
               (SELECT COUNT(*) FROM topics t WHERE t.category_id = c.id) as topic_count,
               (SELECT COUNT(*) FROM results r WHERE r.category_id = c.id AND r.user_id = ?) as my_attempts,
               (SELECT ROUND(AVG(r.score_percentage), 1) FROM results r WHERE r.category_id = c.id AND r.user_id = ?) as my_avg_score
        FROM categories c
        LEFT JOIN questions q ON c.id = q.category_id
        GROUP BY c.id
        ORDER BY c.id
    """, (user_id, user_id))
    categories = cursor.fetchall()

    # 2. Student performance stats
    cursor.execute("""
        SELECT COUNT(*) as total_tests,
               AVG(score_percentage) as avg_score,
               MAX(score_percentage) as best_score
        FROM results
        WHERE user_id = ?
    """, (user_id,))
    stats_row = cursor.fetchone()
    total_tests = stats_row['total_tests'] or 0
    avg_score = round(stats_row['avg_score'], 1) if stats_row['avg_score'] is not None else 0
    best_score = round(stats_row['best_score'], 1) if stats_row['best_score'] is not None else 0

    # 3. Recent test attempts
    cursor.execute("""
        SELECT r.id, r.total_questions, r.correct_answers, r.score_percentage, r.test_date,
               c.name as category_name, c.icon as category_icon,
               t.name as topic_name
        FROM results r
        JOIN categories c ON r.category_id = c.id
        LEFT JOIN topics t ON r.topic_id = t.id
        WHERE r.user_id = ?
        ORDER BY r.test_date DESC
        LIMIT 5
    """, (user_id,))
    recent_attempts = cursor.fetchall()

    # 4. Weak topics identification (Rule-based recommendations)
    # Check topics where the student's recent average score is below 50%
    cursor.execute("""
        SELECT t.id as topic_id, t.name as topic_name, c.id as category_id, c.name as category_name,
               COUNT(rd.id) as total_attempted,
               SUM(rd.is_correct) as correct_count,
               ROUND((CAST(SUM(rd.is_correct) AS FLOAT) / COUNT(rd.id)) * 100, 1) as topic_pct
        FROM result_details rd
        JOIN results r ON rd.result_id = r.id
        JOIN questions q ON rd.question_id = q.id
        JOIN topics t ON q.topic_id = t.id
        JOIN categories c ON q.category_id = c.id
        WHERE r.user_id = ?
        GROUP BY t.id
        HAVING topic_pct < 50
        ORDER BY topic_pct ASC
        LIMIT 4
    """, (user_id,))
    weak_topics = cursor.fetchall()

    # 5. Core Technical Subjects quick-access list (only topics with active questions)
    cursor.execute("""
        SELECT t.id, t.category_id, t.name, COUNT(q.id) as question_count
        FROM topics t
        JOIN categories c ON t.category_id = c.id
        LEFT JOIN questions q ON t.id = q.topic_id
        WHERE c.name = 'Technical'
        GROUP BY t.id
        HAVING question_count > 0
        ORDER BY t.id ASC
    """)
    technical_topics = cursor.fetchall()

    return render_template(
        'student/dashboard.html',
        categories=categories,
        total_tests=total_tests,
        avg_score=avg_score,
        best_score=best_score,
        recent_attempts=recent_attempts,
        weak_topics=weak_topics,
        technical_topics=technical_topics
    )

@student_bp.route('/tests')
@student_required
def test_select():
    """Page to select a category and optional topic to begin test."""
    db = get_db()
    cursor = db.cursor()

    cursor.execute("SELECT * FROM categories ORDER BY id")
    categories = cursor.fetchall()

    cursor.execute("""
        SELECT t.id, t.category_id, t.name, t.description,
               COUNT(q.id) as question_count
        FROM topics t
        LEFT JOIN questions q ON t.id = q.topic_id
        GROUP BY t.id
        ORDER BY t.category_id, t.id
    """)
    topics = cursor.fetchall()

    # Group topics by category_id for easier template rendering
    topics_by_category = {}
    for t in topics:
        topics_by_category.setdefault(t['category_id'], []).append(t)

    return render_template(
        'student/test_select.html',
        categories=categories,
        topics_by_category=topics_by_category
    )

@student_bp.route('/test/start', methods=['GET', 'POST'])
@student_required
def start_test():
    """Initializes and renders an MCQ test session."""
    if request.method == 'POST':
        category_id = request.form.get('category_id')
        topic_id = request.form.get('topic_id')
    else:
        category_id = request.args.get('category_id')
        topic_id = request.args.get('topic_id')

    if not category_id:
        flash('Please select a test category.', 'warning')
        return redirect(url_for('student.test_select'))

    db = get_db()
    cursor = db.cursor()

    # Validate category
    cursor.execute("SELECT * FROM categories WHERE id = ?", (category_id,))
    category = cursor.fetchone()
    if not category:
        flash('Invalid category selected.', 'danger')
        return redirect(url_for('student.test_select'))

    # Validate topic if provided
    topic = None
    if topic_id and topic_id != 'all':
        cursor.execute("SELECT * FROM topics WHERE id = ? AND category_id = ?", (topic_id, category_id))
        topic = cursor.fetchone()
        if not topic:
            flash('Invalid topic selected for this category.', 'danger')
            return redirect(url_for('student.test_select'))

    # Fetch questions
    # Note: Correct answer and explanation are deliberately EXCLUDED from client-side template!
    if topic:
        cursor.execute("""
            SELECT id, category_id, topic_id, question_text,
                   option_a, option_b, option_c, option_d
            FROM questions
            WHERE category_id = ? AND topic_id = ?
        """, (category_id, topic['id']))
    else:
        cursor.execute("""
            SELECT id, category_id, topic_id, question_text,
                   option_a, option_b, option_c, option_d
            FROM questions
            WHERE category_id = ?
        """, (category_id,))

    all_questions = cursor.fetchall()

    if not all_questions:
        flash('No questions currently available in this section. Please choose another.', 'warning')
        return redirect(url_for('student.test_select'))

    # Convert to list and limit to test size (up to 10)
    questions_list = [dict(q) for q in all_questions]
    random.shuffle(questions_list)
    selected_questions = questions_list[:Config.DEFAULT_QUESTIONS_PER_TEST]

    # Save active test configuration in session for server verification
    session['active_test'] = {
        'category_id': int(category_id),
        'topic_id': int(topic['id']) if topic else None,
        'question_ids': [q['id'] for q in selected_questions],
        'start_timestamp': int(time.time()),
        'time_limit_seconds': len(selected_questions) * Config.TIME_PER_QUESTION_SECONDS
    }

    return render_template(
        'student/test.html',
        category=category,
        topic=topic,
        questions=selected_questions,
        total_questions=len(selected_questions),
        time_limit_seconds=len(selected_questions) * Config.TIME_PER_QUESTION_SECONDS
    )

@student_bp.route('/test/submit', methods=['POST'])
@student_required
def submit_test():
    """Receives submitted test answers, calculates scores, saves results to database."""
    active_test = session.get('active_test')
    if not active_test or not active_test.get('question_ids'):
        flash('No active test session found. Please start a test.', 'warning')
        return redirect(url_for('student.test_select'))

    user_id = session.get('user_id')
    category_id = active_test['category_id']
    topic_id = active_test.get('topic_id')
    question_ids = active_test['question_ids']
    start_timestamp = active_test.get('start_timestamp', int(time.time()))
    time_taken_seconds = max(1, int(time.time()) - start_timestamp)

    db = get_db()
    cursor = db.cursor()

    # Fetch correct answers for the question IDs in the test
    placeholders = ','.join(['?'] * len(question_ids))
    cursor.execute(f"""
        SELECT id, topic_id, correct_option
        FROM questions
        WHERE id IN ({placeholders})
    """, question_ids)
    correct_data = {row['id']: {'correct': row['correct_option'], 'topic_id': row['topic_id']} for row in cursor.fetchall()}

    valid_question_ids = [qid for qid in question_ids if qid in correct_data]
    if not valid_question_ids:
        session.pop('active_test', None)
        flash('The test questions are no longer available. Please start a new test.', 'warning')
        return redirect(url_for('student.test_select'))

    total_questions = len(valid_question_ids)
    correct_count = 0
    incorrect_count = 0
    unattempted_count = 0
    detailed_answers = []

    for qid in valid_question_ids:
        submitted_option = request.form.get(f'q_{qid}')
        correct_option = correct_data[qid]['correct']

        if not submitted_option:
            unattempted_count += 1
            is_correct = 0
            selected_val = None
        elif submitted_option.strip().upper() == correct_option.strip().upper():
            correct_count += 1
            is_correct = 1
            selected_val = submitted_option.strip().upper()
        else:
            incorrect_count += 1
            is_correct = 0
            selected_val = submitted_option.strip().upper()

        detailed_answers.append({
            'question_id': qid,
            'selected_option': selected_val,
            'is_correct': is_correct
        })

    score_percentage = round((correct_count / total_questions) * 100, 2) if total_questions > 0 else 0.0

    # Insert into results table
    cursor.execute("""
        INSERT INTO results (
            user_id, category_id, topic_id,
            total_questions, correct_answers, incorrect_answers, unattempted,
            score_percentage, time_taken_seconds
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        user_id, category_id, topic_id,
        total_questions, correct_count, incorrect_count, unattempted_count,
        score_percentage, time_taken_seconds
    ))
    result_id = cursor.lastrowid

    # Insert into result_details table
    for ans in detailed_answers:
        cursor.execute("""
            INSERT INTO result_details (result_id, question_id, selected_option, is_correct)
            VALUES (?, ?, ?, ?)
        """, (result_id, ans['question_id'], ans['selected_option'], ans['is_correct']))

    db.commit()

    # Clear active test session
    session.pop('active_test', None)

    flash('Test submitted successfully! Here is your detailed performance analysis.', 'success')
    return redirect(url_for('student.view_result', result_id=result_id))

@student_bp.route('/result/<int:result_id>')
@login_required
def view_result(result_id):
    """View comprehensive result and rule-based topic recommendations."""
    user_id = session.get('user_id')
    db = get_db()
    cursor = db.cursor()

    # Fetch result summary
    cursor.execute("""
        SELECT r.*, c.name as category_name, c.icon as category_icon,
               t.name as topic_name, u.name as user_name
        FROM results r
        JOIN categories c ON r.category_id = c.id
        LEFT JOIN topics t ON r.topic_id = t.id
        JOIN users u ON r.user_id = u.id
        WHERE r.id = ? AND (r.user_id = ? OR ? = 'admin')
    """, (result_id, user_id, session.get('role')))
    result = cursor.fetchone()

    if not result:
        flash('Result not found or access denied.', 'danger')
        return redirect(url_for('student.dashboard'))

    # Fetch detailed questions review
    cursor.execute("""
        SELECT rd.selected_option, rd.is_correct,
               q.id as question_id, q.question_text,
               q.option_a, q.option_b, q.option_c, q.option_d,
               q.correct_option, q.explanation,
               t.name as topic_name, t.id as topic_id
        FROM result_details rd
        JOIN questions q ON rd.question_id = q.id
        JOIN topics t ON q.topic_id = t.id
        WHERE rd.result_id = ?
        ORDER BY rd.id ASC
    """, (result_id,))
    review_items = cursor.fetchall()

    # Compute Topic-Wise Breakdown
    topic_stats = {}
    for item in review_items:
        tname = item['topic_name']
        if tname not in topic_stats:
            topic_stats[tname] = {'total': 0, 'correct': 0, 'incorrect': 0, 'unattempted': 0, 'topic_id': item['topic_id']}
        
        topic_stats[tname]['total'] += 1
        if item['is_correct'] == 1:
            topic_stats[tname]['correct'] += 1
        elif item['selected_option'] is None:
            topic_stats[tname]['unattempted'] += 1
        else:
            topic_stats[tname]['incorrect'] += 1

    # Apply Rule-Based Recommendation Logic
    topic_analysis = []
    recommended_topics = []

    for tname, data in topic_stats.items():
        pct = round((data['correct'] / data['total']) * 100, 1) if data['total'] > 0 else 0
        needs_practice = pct < 50.0

        if needs_practice:
            status_text = "Needs Practice"
            badge_class = "bg-danger"
            recommendation = f"Score is {pct}%. We strongly recommend practising {tname} again to master core placement patterns."
            recommended_topics.append({
                'topic_name': tname,
                'topic_id': data['topic_id'],
                'category_id': result['category_id'],
                'score_pct': pct
            })
        elif pct < 75.0:
            status_text = "Average"
            badge_class = "bg-warning text-dark"
            recommendation = f"Score is {pct}%. Good grasp, but practice further tricky questions to score full marks."
        else:
            status_text = "Proficient"
            badge_class = "bg-success"
            recommendation = f"Score is {pct}%. Excellent performance! You are well prepared in {tname}."

        topic_analysis.append({
            'topic_name': tname,
            'total': data['total'],
            'correct': data['correct'],
            'incorrect': data['incorrect'],
            'unattempted': data['unattempted'],
            'percentage': pct,
            'status_text': status_text,
            'badge_class': badge_class,
            'needs_practice': needs_practice,
            'recommendation': recommendation
        })

    # Overall feedback
    overall_pct = result['score_percentage']
    if overall_pct >= 75:
        overall_feedback = "Outstanding Performance! You demonstrate strong placement readiness in this category."
        badge_variant = "success"
    elif overall_pct >= 50:
        overall_feedback = "Good Performance! Review the missed questions and weak topics to boost your scores."
        badge_variant = "warning"
    else:
        overall_feedback = "Needs Improvement! Focus on the recommended topics below and re-attempt practice tests."
        badge_variant = "danger"

    return render_template(
        'student/result.html',
        result=result,
        review_items=review_items,
        topic_analysis=topic_analysis,
        recommended_topics=recommended_topics,
        overall_feedback=overall_feedback,
        badge_variant=badge_variant
    )

@student_bp.route('/history')
@student_required
def history():
    """Shows all previous test attempts for the logged in student."""
    user_id = session.get('user_id')
    db = get_db()
    cursor = db.cursor()

    cursor.execute("""
        SELECT r.id, r.total_questions, r.correct_answers, r.incorrect_answers,
               r.unattempted, r.score_percentage, r.time_taken_seconds, r.test_date,
               c.name as category_name, c.icon as category_icon,
               t.name as topic_name
        FROM results r
        JOIN categories c ON r.category_id = c.id
        LEFT JOIN topics t ON r.topic_id = t.id
        WHERE r.user_id = ?
        ORDER BY r.test_date DESC
    """, (user_id,))
    history_records = cursor.fetchall()

    return render_template('student/history.html', history_records=history_records)
