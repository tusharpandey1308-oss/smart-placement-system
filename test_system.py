"""
Automated Test Suite for Smart Placement Preparation & Skill Assessment System.
Uses an isolated temporary SQLite database so live records in placement_system.db
are never modified or polluted during test runs.
"""

import os
import shutil
import tempfile
import unittest
from app import create_app
from config import Config
from database import get_db


class SmartPlacementSystemTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._orig_db_path = Config.DATABASE_PATH
        cls._tmp_dir = tempfile.TemporaryDirectory()
        cls._test_db_path = os.path.join(cls._tmp_dir.name, 'test_placement.db')
        Config.DATABASE_PATH = cls._test_db_path

        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.app.config['DATABASE_PATH'] = cls._test_db_path
        cls.client = cls.app.test_client()

    @classmethod
    def tearDownClass(cls):
        Config.DATABASE_PATH = cls._orig_db_path
        cls._tmp_dir.cleanup()

    # =========================================================================
    # 1. DATABASE CONSISTENCY, LEGACY PRESERVATION & 8 CORE CS SUBJECTS
    # =========================================================================
    def test_01_database_integrity_and_seed_data(self):
        """Audit schema, foreign keys, legacy topics, and the 8 core CS subjects."""
        with self.app.app_context():
            db = get_db()
            cursor = db.cursor()

            integrity = cursor.execute("PRAGMA integrity_check;").fetchone()[0]
            self.assertEqual(integrity, 'ok', "Database integrity check failed!")

            fk_violations = cursor.execute("PRAGMA foreign_key_check;").fetchall()
            self.assertEqual(len(fk_violations), 0, f"Foreign key violations found: {fk_violations}")

            cat_names = [row['name'] for row in cursor.execute("SELECT name FROM categories").fetchall()]
            self.assertIn("Aptitude", cat_names)
            self.assertIn("Reasoning", cat_names)
            self.assertIn("Technical", cat_names)

            # Verify both the 4 legacy Technical topics and the 8 new core CS subjects exist
            tech_topics = {
                row['name']: row['q_count']
                for row in cursor.execute("""
                    SELECT t.name, COUNT(q.id) as q_count
                    FROM topics t
                    JOIN categories c ON t.category_id = c.id
                    LEFT JOIN questions q ON t.id = q.topic_id
                    WHERE c.name = 'Technical'
                    GROUP BY t.id
                """).fetchall()
            }

            legacy_topics = [
                "Python Programming",
                "Database Management & SQL",
                "Data Structures & Algorithms",
                "Web Basics & Networking"
            ]
            for name in legacy_topics:
                self.assertIn(name, tech_topics)
                self.assertGreaterEqual(tech_topics[name], 2)

            core_cs_subjects = [
                "DBMS",
                "Operating Systems",
                "Computer Networks",
                "OOPs",
                "Data Structures",
                "Algorithms",
                "C Programming",
                "Java"
            ]
            for subject in core_cs_subjects:
                self.assertIn(subject, tech_topics, f"Missing CS subject: {subject}")
                self.assertGreaterEqual(tech_topics[subject], 7, f"Expected >= 7 MCQs for {subject}")

            total_q = cursor.execute("SELECT COUNT(*) FROM questions").fetchone()[0]
            self.assertGreaterEqual(total_q, 85)

    # =========================================================================
    # 2. AUTHENTICATION, VALIDATION & OPEN-REDIRECT SECURITY
    # =========================================================================
    def test_02_student_registration_validation(self):
        """Test student registration form validation and duplicate protection."""
        client = self.app.test_client()

        res = client.post('/register', data={'name': '', 'email': '', 'password': '', 'confirm_password': ''}, follow_redirects=True)
        self.assertIn(b'All fields are required', res.data)

        res = client.post('/register', data={
            'name': 'Test Candidate',
            'email': 'invalid-email@.',
            'password': 'password123',
            'confirm_password': 'password123'
        }, follow_redirects=True)
        self.assertIn(b'valid email address', res.data)

        res = client.post('/register', data={
            'name': 'Test Candidate',
            'email': 'mismatch@test.com',
            'password': 'password123',
            'confirm_password': 'different123'
        }, follow_redirects=True)
        self.assertIn(b'Passwords do not match', res.data)

        res = client.post('/register', data={
            'name': 'Test Candidate',
            'email': 'short@test.com',
            'password': '123',
            'confirm_password': '123'
        }, follow_redirects=True)
        self.assertIn(b'at least 6 characters', res.data)

        unique_email = "candidate_audit@test.com"
        res = client.post('/register', data={
            'name': 'Audit Student',
            'email': unique_email,
            'password': 'securepassword',
            'confirm_password': 'securepassword'
        }, follow_redirects=True)
        self.assertIn(b'Registration successful', res.data)

        res_dup = client.post('/register', data={
            'name': 'Audit Student Duplicate',
            'email': unique_email,
            'password': 'securepassword',
            'confirm_password': 'securepassword'
        }, follow_redirects=True)
        self.assertIn(b'already exists', res_dup.data)

    def test_03_student_login_logout_and_open_redirect_guard(self):
        """Test login, session creation, safe next redirect, open-redirect block, and logout."""
        client = self.app.test_client()

        res = client.post('/login', data={'email': 'student@placement.com', 'password': 'wrongpassword'}, follow_redirects=True)
        self.assertIn(b'Invalid email or password', res.data)

        # Open redirect attempt via //evil.com must be ignored
        res_open = client.post('/login?next=//evil.com', data={
            'email': 'student@placement.com',
            'password': 'student123'
        }, follow_redirects=False)
        self.assertEqual(res_open.status_code, 302)
        self.assertNotIn('evil.com', res_open.headers['Location'])
        self.assertIn('/dashboard', res_open.headers['Location'])

        with client.session_transaction() as sess:
            self.assertEqual(sess.get('role'), 'student')
            self.assertEqual(sess.get('user_email'), 'student@placement.com')

        res_logout = client.get('/logout', follow_redirects=True)
        self.assertIn(b'You have been logged out successfully', res_logout.data)
        with client.session_transaction() as sess:
            self.assertNotIn('user_id', sess)

    # =========================================================================
    # 3. ACCESS CONTROL & ROLE ISOLATION TESTS
    # =========================================================================
    def test_04_route_protection_and_role_isolation(self):
        """Verify unauthenticated redirects, student->admin block, and admin->student isolation."""
        anon_client = self.app.test_client()

        for protected_url in ['/dashboard', '/tests', '/history']:
            res = anon_client.get(protected_url, follow_redirects=False)
            self.assertEqual(res.status_code, 302)
            self.assertIn('/login', res.headers['Location'])

        for admin_url in ['/admin/dashboard', '/admin/questions', '/admin/categories', '/admin/students', '/admin/results']:
            res = anon_client.get(admin_url, follow_redirects=False)
            self.assertEqual(res.status_code, 302)
            self.assertIn('/login', res.headers['Location'])

        # Student blocked from admin routes
        student_client = self.app.test_client()
        student_client.post('/login', data={'email': 'student@placement.com', 'password': 'student123'}, follow_redirects=True)
        for admin_url in ['/admin/dashboard', '/admin/questions', '/admin/categories', '/admin/students', '/admin/results']:
            res = student_client.get(admin_url, follow_redirects=True)
            self.assertIn(b'Administrator rights required', res.data)

        # Admin redirected away from student test-taking routes
        admin_client = self.app.test_client()
        admin_client.post('/login', data={'email': 'admin@placement.com', 'password': 'admin123'}, follow_redirects=True)
        for student_url in ['/dashboard', '/tests', '/test/start?category_id=1', '/history']:
            res = admin_client.get(student_url, follow_redirects=True)
            self.assertIn(b'Administrator Portal', res.data)

    # =========================================================================
    # 4. CATEGORY & 8 CORE CS SUBJECT ASSESSMENTS + ANTI-CHEAT
    # =========================================================================
    def test_05_category_and_cs_subject_assessments(self):
        """Test Aptitude, Reasoning, Technical, and all 8 CS subject tests + code block formatting."""
        client = self.app.test_client()
        client.post('/login', data={'email': 'student@placement.com', 'password': 'student123'}, follow_redirects=True)

        # Student dashboard displays CS Subject Drills
        dash_res = client.get('/dashboard')
        self.assertEqual(dash_res.status_code, 200)
        self.assertIn(b'Technical CS Subject Drills', dash_res.data)
        self.assertIn(b'Operating Systems', dash_res.data)
        self.assertIn(b'C Programming', dash_res.data)

        with self.app.app_context():
            db = get_db()
            categories = db.execute("SELECT id, name FROM categories").fetchall()
            cs_topics = db.execute("""
                SELECT t.id, t.category_id, t.name
                FROM topics t
                JOIN categories c ON t.category_id = c.id
                WHERE c.name = 'Technical'
                  AND t.name IN ('DBMS', 'Operating Systems', 'Computer Networks', 'OOPs',
                                 'Data Structures', 'Algorithms', 'C Programming', 'Java')
            """).fetchall()

        self.assertEqual(len(cs_topics), 8)

        for cat in categories:
            res = client.get(f"/test/start?category_id={cat['id']}")
            self.assertEqual(res.status_code, 200)
            self.assertIn(cat['name'].encode('utf-8'), res.data)
            self.assertIn(b'Question 1', res.data)
            self.assertNotIn(b'Correct Answer', res.data)
            self.assertNotIn(b'Explanation &amp; Solution', res.data)

        subjects_with_code_blocks = {
            'DBMS', 'Operating Systems', 'OOPs',
            'Data Structures', 'Algorithms', 'C Programming', 'Java'
        }
        for top in cs_topics:
            res = client.get(f"/test/start?category_id={top['category_id']}&topic_id={top['id']}")
            self.assertEqual(res.status_code, 200, f"Failed starting test for {top['name']}")
            self.assertIn(top['name'].encode('utf-8'), res.data)
            self.assertIn(b'Question 7 of 7', res.data)
            if top['name'] in subjects_with_code_blocks:
                self.assertIn(b'code-snippet', res.data, f"Expected formatted code blocks in {top['name']}")
            self.assertNotIn(b'Correct Answer', res.data)

        # Invalid topic_id for category should warn cleanly
        bad_topic_res = client.get('/test/start?category_id=1&topic_id=99999', follow_redirects=True)
        self.assertIn(b'Invalid topic selected', bad_topic_res.data)

    def test_06_mcq_scoring_recommendations_and_history(self):
        """Test accurate scoring (both 100% and 0%), recommendations, Chart labels, and history."""
        client = self.app.test_client()
        client.post('/login', data={'email': 'student@placement.com', 'password': 'student123'}, follow_redirects=True)

        # Test 1: Submit wrong answers -> 0%, triggers < 50% recommendations
        res_test = client.get('/test/start?category_id=1')
        self.assertEqual(res_test.status_code, 200)

        with client.session_transaction() as sess:
            q_ids = sess['active_test']['question_ids']

        form_data = {f'q_{qid}': 'Z' for qid in q_ids}
        res_submit = client.post('/test/submit', data=form_data, follow_redirects=True)
        self.assertEqual(res_submit.status_code, 200)
        self.assertIn(b'0.0%', res_submit.data)
        self.assertIn(b'Actionable Practice Recommendations', res_submit.data)
        self.assertIn(b'Recommend practising again', res_submit.data)
        self.assertNotIn(
            b'&amp;',
            res_submit.data.split(b'const topicLabels = ')[1].split(b';')[0],
            "HTML entity '&amp;' found inside Chart.js topicLabels!"
        )

        # Test 2: Submit 100% correct answers on C Programming
        with self.app.app_context():
            db = get_db()
            c_topic = db.execute("SELECT id, category_id FROM topics WHERE name = 'C Programming'").fetchone()

        client.get(f"/test/start?category_id={c_topic['category_id']}&topic_id={c_topic['id']}")
        with client.session_transaction() as sess:
            c_qids = sess['active_test']['question_ids']

        with self.app.app_context():
            db = get_db()
            placeholders = ','.join(['?'] * len(c_qids))
            ans_rows = db.execute(f"SELECT id, correct_option FROM questions WHERE id IN ({placeholders})", c_qids).fetchall()
            ans_map = {r['id']: r['correct_option'] for r in ans_rows}

        res_c_submit = client.post('/test/submit', data={f'q_{qid}': ans_map[qid] for qid in c_qids}, follow_redirects=True)
        self.assertEqual(res_c_submit.status_code, 200)
        self.assertIn(b'100.0%', res_c_submit.data)
        self.assertIn(b'Excellent Performance', res_c_submit.data)
        self.assertIn(b'code-snippet', res_c_submit.data)

        # Verify history persists
        res_hist = client.get('/history')
        self.assertEqual(res_hist.status_code, 200)
        self.assertIn(b'C Programming', res_hist.data)
        self.assertIn(b'100.0%', res_hist.data)

    # =========================================================================
    # 5. ADMIN PANEL OPERATIONS (CRUD, SEARCH, PAGINATION & MONITORING)
    # =========================================================================
    def test_07_admin_question_crud_search_and_pagination(self):
        """Test adding, editing, searching, paginating, and deleting questions."""
        admin_client = self.app.test_client()
        admin_client.post('/login', data={'email': 'admin@placement.com', 'password': 'admin123'}, follow_redirects=True)

        # Pagination page 1 & page 2
        res_p1 = admin_client.get('/admin/questions?page=1')
        self.assertEqual(res_p1.status_code, 200)
        self.assertIn(b'Page 1 of', res_p1.data)

        res_p2 = admin_client.get('/admin/questions?page=2')
        self.assertEqual(res_p2.status_code, 200)
        self.assertIn(b'Page 2 of', res_p2.data)

        # Search across options/explanation/topic
        res_search = admin_client.get('/admin/questions?search=LinkedHashSet')
        self.assertEqual(res_search.status_code, 200)
        self.assertIn(b'LinkedHashSet', res_search.data)

        # Reject mismatched category and topic
        res_mismatch = admin_client.post('/admin/questions/add', data={
            'category_id': 1,
            'topic_id': 20,  # Technical topic under Aptitude
            'question_text': 'Invalid pair',
            'option_a': 'A', 'option_b': 'B', 'option_c': 'C', 'option_d': 'D',
            'correct_option': 'A', 'explanation': 'None'
        }, follow_redirects=True)
        self.assertIn(b'does not belong to the chosen category', res_mismatch.data)

        # Add, edit, filter, and delete valid question
        new_q_text = "Audit Question Test Unique"
        res_add = admin_client.post('/admin/questions/add', data={
            'category_id': 1,
            'topic_id': 1,
            'question_text': new_q_text,
            'option_a': 'Opt A', 'option_b': 'Opt B', 'option_c': 'Opt C', 'option_d': 'Opt D',
            'correct_option': 'C',
            'explanation': 'Detailed explanation.'
        }, follow_redirects=True)
        self.assertIn(b'Question added successfully', res_add.data)

        with self.app.app_context():
            db = get_db()
            q_id = db.execute("SELECT id FROM questions WHERE question_text = ?", (new_q_text,)).fetchone()['id']

        updated_q_text = "Audit Question Test Unique (Updated)"
        res_edit = admin_client.post(f"/admin/questions/edit/{q_id}", data={
            'category_id': 1,
            'topic_id': 1,
            'question_text': updated_q_text,
            'option_a': 'Opt A2', 'option_b': 'Opt B2', 'option_c': 'Opt C2', 'option_d': 'Opt D2',
            'correct_option': 'A',
            'explanation': 'Updated explanation.'
        }, follow_redirects=True)
        self.assertIn(b'Question updated successfully', res_edit.data)

        res_filter = admin_client.get(f"/admin/questions?search={new_q_text}")
        self.assertIn(updated_q_text.encode('utf-8'), res_filter.data)

        res_del = admin_client.post(f"/admin/questions/delete/{q_id}", follow_redirects=True)
        self.assertIn(b'Question deleted successfully', res_del.data)

        # Deleting non-existent ID should warn cleanly
        res_del_missing = admin_client.post(f"/admin/questions/delete/{q_id}", follow_redirects=True)
        self.assertIn(b'not found', res_del_missing.data)

    def test_08_admin_categories_and_topics_crud(self):
        """Test creating, duplicate-checking, and editing topics."""
        admin_client = self.app.test_client()
        admin_client.post('/login', data={'email': 'admin@placement.com', 'password': 'admin123'}, follow_redirects=True)

        res_empty = admin_client.post('/admin/categories', data={
            'action_type': 'add_topic', 'category_id': 3, 'name': '   '
        }, follow_redirects=True)
        self.assertIn(b'required', res_empty.data)

        res_dup = admin_client.post('/admin/categories', data={
            'action_type': 'add_topic', 'category_id': 3, 'name': 'dbms'
        }, follow_redirects=True)
        self.assertIn(b'already exists', res_dup.data)

        topic_name = "System Design Basics"
        res_topic = admin_client.post('/admin/categories', data={
            'action_type': 'add_topic',
            'category_id': 3,
            'name': topic_name,
            'description': 'Initial description'
        }, follow_redirects=True)
        self.assertIn(b'created successfully', res_topic.data)

        with self.app.app_context():
            db = get_db()
            t_id = db.execute("SELECT id FROM topics WHERE name = ?", (topic_name,)).fetchone()['id']

        res_edit = admin_client.post('/admin/categories', data={
            'action_type': 'edit_topic',
            'topic_id': t_id,
            'name': 'System Design & Scalability',
            'description': 'Updated description'
        }, follow_redirects=True)
        self.assertIn(b'updated successfully', res_edit.data)

        # Verify 0-question topics are hidden from student test selection view
        student_client = self.app.test_client()
        student_client.post('/login', data={'email': 'student@placement.com', 'password': 'student123'}, follow_redirects=True)
        res_tests = student_client.get('/tests')
        self.assertEqual(res_tests.status_code, 200)
        self.assertNotIn(b'System Design &amp; Scalability', res_tests.data)
        self.assertNotIn(b'No Questions Yet', res_tests.data)

    def test_09_admin_students_and_results_filtering(self):
        """Test student registry and results ledger with search/category filters."""
        admin_client = self.app.test_client()
        admin_client.post('/login', data={'email': 'admin@placement.com', 'password': 'admin123'}, follow_redirects=True)

        res_students = admin_client.get('/admin/students')
        self.assertEqual(res_students.status_code, 200)
        self.assertIn(b'Rahul Sharma', res_students.data)

        res_results = admin_client.get('/admin/results?category_id=1&search=Rahul')
        self.assertEqual(res_results.status_code, 200)
        self.assertIn(b'Student Test Submissions', res_results.data)

    # =========================================================================
    # 6. LIGHT/DARK THEME & RESPONSIVE UI CONTRACTS
    # =========================================================================
    def test_10_theme_and_responsive_ui_assets(self):
        """Verify persistent Light/Dark theme, Plus Jakarta Sans / JetBrains Mono, glass navbar, and Bento UI."""
        client = self.app.test_client()
        res = client.get('/')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'<html lang="en" data-bs-theme="light">', res.data)
        self.assertIn(b'Plus+Jakarta+Sans', res.data)
        self.assertIn(b'JetBrains+Mono', res.data)
        self.assertIn(b'id="themeToggle"', res.data)
        self.assertIn(b'localStorage.getItem(\'smartplacement_theme\')', res.data)
        self.assertIn(b'hero-ambient', res.data)
        self.assertIn(b'bento-grid', res.data)
        self.assertIn(b'overview-bar', res.data)
        self.assertNotIn(b'Demo Credentials', res.data)
        self.assertNotIn(b'student123', res.data)
        self.assertNotIn(b'admin123', res.data)

        with open('static/css/style.css', 'r', encoding='utf-8') as f:
            css = f.read()
        self.assertIn("'Plus Jakarta Sans'", css)
        self.assertIn("'JetBrains Mono'", css)
        self.assertIn('backdrop-filter: blur(12px)', css)
        for token in ['--bg:', '--surface:', '--text:', '--muted:', '--border:', '--primary:']:
            self.assertIn(token, css)
        self.assertIn('.code-snippet', css)
        self.assertIn('@media (max-width: 767.98px)', css)
        self.assertIn('[data-bs-theme="dark"]', css)

        with open('static/js/main.js', 'r', encoding='utf-8') as f:
            js = f.read()
        self.assertIn('initTheme', js)
        self.assertIn('themeChanged', js)
        self.assertIn("localStorage.getItem('smartplacement_theme')", js)
        self.assertIn("localStorage.setItem('smartplacement_theme'", js)


if __name__ == '__main__':
    unittest.main()
