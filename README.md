# Smart Placement Preparation & Skill Assessment System

A comprehensive, production-ready web application built for the **BCA Mini Project**. It provides campus placement candidates with structured practice in Quantitative Aptitude, Logical Reasoning, and Technical CS fundamentals. The system includes automated scoring, rule-based recommendations for weak areas, and a full-featured admin management panel.

---

## 🛠️ Technology Stack (Strictly Implemented)

- **Frontend**: HTML5, CSS3, JavaScript (ES6), [Bootstrap 5.3](https://getbootstrap.com/), [Bootstrap Icons](https://icons.getbootstrap.com/), [Chart.js](https://www.chartjs.org/)
- **Theme Support**: Seamless Light Mode & Dark Mode (Deep Navy / Charcoal) with instant toggle and `localStorage` persistence
- **Backend**: Python 3, [Flask](https://flask.palletsprojects.com/)
- **Database**: SQLite3 (`placement_system.db`)
- **Security**: Werkzeug password hashing (`pbkdf2:sha256`), secure Flask sessions
- **Virtual Environment**: `.venv`

---

## 🚀 Key Modules & Architecture

### 1. Student Registration & Authentication Module
- Secure registration with name, email validation, and password confirmation.
- Passwords stored securely using `werkzeug.security.generate_password_hash`.
- State managed through encrypted Flask sessions (`session['user_id']`, `session['role']`).
- Route protection decorators: `@login_required` and `@admin_required`.

### 2. Student Dashboard
- Welcome greeting with user's name.
- Metric summary cards: Total tests attempted, average score percentage, highest score.
- Categorized access to all 3 core domains: **Quantitative Aptitude**, **Logical Reasoning**, and **Technical Assessment**.
- **Rule-based recommendation alert**: Automatically flags topics where historical scores are below 50% with one-click direct re-practice links.
- Recent test history table with status badges and quick review links.

### 3. Interactive MCQ Test Module
- Option to take a **Comprehensive Category Assessment** or drill down into a **Specific Topic**.
- Clean, responsive MCQ layout featuring 4 distinct options (A, B, C, D).
- **Anti-cheat & integrity**: Correct answers and explanations are **never** rendered in client HTML or JavaScript.
- Countdown timer (60 seconds per question) with automatic submission when time expires.
- Real-time question palette tracking answered vs. unattempted questions with instant navigation.
- "Clear Selection" option per question and submission confirmation modal.

### 4. Result & Feedback Module
- Circular score percentage badge with accuracy breakdown: Total Questions, Correct, Incorrect, Unattempted.
- Interactive **Chart.js** visualizations:
  - Doughnut chart: Score accuracy distribution.
  - Bar chart: Topic-wise performance comparison.
- **Rule-Based Recommendation Engine**:
  - Automatically analyzes performance topic-by-topic.
  - If a topic score is `< 50%`, the system generates an explicit recommendation: *"Recommend practising [Topic] again"* with a quick re-attempt button.
  - If score is `50% - 74%`: "Average - Brush up key concepts".
  - If score is `≥ 75%`: "Proficient - Strong readiness".
- Detailed question-by-question solution review displaying selected option, correct answer, and step-by-step solving explanations.

### 5. Administrator Control Panel
- Role-restricted access (`/admin/*`) requiring admin credentials.
- **System Overview Dashboard**: Total registered students, total questions, total tests taken, and overall system average score.
- **Question Bank CRUD**:
  - Filter questions by Category, Topic, or search by keyword.
  - Add new MCQs with 4 options, correct answer, and detailed solution explanation.
  - Edit existing questions.
  - Delete questions with confirmation prompt.
- **Category & Topic Manager**: Add new categories and syllabus topics.
- **Student Monitor**: View all registered students, join dates, tests attempted, and individual average/best scores.
- **All Submissions Ledger**: Review every test attempt across the entire system.

---

## 📂 Project Directory Structure

```text
Smart_Placement_System/
│
├── .venv/                      # Existing Python Virtual Environment
├── app.py                     # Main application factory, error handlers, and route loader
├── config.py                  # App configuration (secret key, DB path, test limits)
├── database.py                # SQLite schema creation & seed data initialization
├── auth.py                    # Login, registration, logout routes & auth decorators
├── student.py                 # Student dashboard, test session, submission & results
├── admin.py                   # Admin dashboard, question CRUD, students & results view
├── placement_system.db        # SQLite database (auto-created on startup)
├── requirements.txt           # Project dependencies
├── README.md                  # Project documentation & viva guide
│
├── static/
│   ├── css/
│   │   └── style.css          # Custom styling, test UI, cards, badges & animations
│   └── js/
│       ├── main.js            # General UI helpers, auto-dismiss alerts, tooltips
│       └── test.js            # Test timer, live status tracking & question palette
│
└── templates/
    ├── base.html              # Master layout with navbar, alerts, footer & libraries
    ├── index.html             # Landing page with feature showcases & quick demo login
    ├── auth/
    │   ├── login.html         # Login page with demo account quick-fill buttons
    │   └── register.html      # Student registration form with validation
    ├── student/
    │   ├── dashboard.html     # Student dashboard with stats, categories & recommendations
    │   ├── test_select.html   # Assessment selection & guidelines
    │   ├── test.html          # Timed MCQ test interface
    │   ├── result.html        # Score report, rule-based recommendations & answer review
    │   └── history.html       # Student's past test history
    ├── admin/
    │   ├── dashboard.html     # Admin system overview & analytics
    │   ├── questions.html     # Question bank table with filters & actions
    │   ├── question_form.html # Add / Edit question form
    │   ├── categories.html    # Manage categories & syllabus topics
    │   ├── students.html      # Registered students list & activity
    │   └── results.html       # Complete ledger of all student test submissions
    └── errors/
        ├── 404.html           # Custom 404 Page Not Found
        └── 500.html           # Custom 500 Server Error
```

---

## 🗄️ Database Design (SQLite Tables)

1. **`users`**:
   - `id` (INTEGER PRIMARY KEY)
   - `name` (TEXT)
   - `email` (TEXT UNIQUE)
   - `password_hash` (TEXT)
   - `role` (TEXT DEFAULT 'student') -- `'student'` or `'admin'`
   - `created_at` (TIMESTAMP)

2. **`categories`**:
   - `id` (INTEGER PRIMARY KEY)
   - `name` (TEXT UNIQUE) -- *Aptitude, Reasoning, Technical*
   - `description` (TEXT)
   - `icon` (TEXT)

3. **`topics`**:
   - `id` (INTEGER PRIMARY KEY)
   - `category_id` (FOREIGN KEY -> `categories.id`)
   - `name` (TEXT)
   - `description` (TEXT)

4. **`questions`**:
   - `id` (INTEGER PRIMARY KEY)
   - `category_id` (FOREIGN KEY -> `categories.id`)
   - `topic_id` (FOREIGN KEY -> `topics.id`)
   - `question_text` (TEXT)
   - `option_a`, `option_b`, `option_c`, `option_d` (TEXT)
   - `correct_option` (TEXT: 'A' | 'B' | 'C' | 'D')
   - `explanation` (TEXT)

5. **`results`**:
   - `id` (INTEGER PRIMARY KEY)
   - `user_id` (FOREIGN KEY -> `users.id`)
   - `category_id` (FOREIGN KEY -> `categories.id`)
   - `topic_id` (FOREIGN KEY -> `topics.id` or NULL)
   - `total_questions`, `correct_answers`, `incorrect_answers`, `unattempted` (INTEGER)
   - `score_percentage` (REAL)
   - `time_taken_seconds` (INTEGER)
   - `test_date` (TIMESTAMP)

6. **`result_details`**:
   - `id` (INTEGER PRIMARY KEY)
   - `result_id` (FOREIGN KEY -> `results.id`)
   - `question_id` (FOREIGN KEY -> `questions.id`)
   - `selected_option` (TEXT)
   - `is_correct` (INTEGER: 1 or 0)

---

## 🔑 Pre-Configured Demo Accounts

For testing and viva demonstrations, the system seeds the following default accounts automatically upon initial startup:

| Role | Email | Password |
|---|---|---|
| **Student** | `student@placement.com` | `student123` |
| **Admin** | `admin@placement.com` | `admin123` |

*Note: The login page includes convenient "Demo Quick-Fill" buttons to populate these credentials in one click.*

---

## 💻 Exact Commands to Run Locally

Follow these exact steps from the project root folder:

### Step 1: Open Terminal in Project Directory
```powershell
cd C:\Users\tusha\Desktop\Smart_Placement_System
```

### Step 2: Activate the Existing Virtual Environment
```powershell
.\.venv\Scripts\Activate.ps1
```
*(Or in Command Prompt: `.\.venv\Scripts\activate.bat`)*

### Step 3: Run the Application
```powershell
python app.py
```

### Step 4: (Optional) Run Automated Test Suite
```powershell
python -m unittest -v test_system.py
```

### Step 5: Open in Web Browser
Navigate to:
```text
http://127.0.0.1:5000
```

---

## 🎓 Viva Voce Preparation & Key Technical Questions

When presenting this project in your BCA viva examination, professors frequently ask the following questions:

### Q1: Why did you choose SQLite instead of MySQL or MongoDB for this project?
> **Answer**: SQLite is a serverless, zero-configuration, file-based relational database that is built directly into Python's standard library. For a local desktop mini project, it eliminates the need to install and configure separate database servers, while still fully supporting standard SQL, ACID transactions, primary keys, and foreign keys with CASCADE deletion.

### Q2: How does the system prevent students from cheating or inspecting correct answers before submitting?
> **Answer**: In our Flask route (`/test/start`), we specifically query only `id`, `question_text`, and `option_a` through `option_d`. The `correct_option` and `explanation` columns are strictly excluded from the template and JavaScript payload. When the student clicks Submit, the selected answers are posted to `/test/submit`, where the server retrieves the true answers from SQLite and calculates the score securely.

### Q3: How is password security implemented?
> **Answer**: Passwords are never stored in plain text. We use `werkzeug.security.generate_password_hash` which implements salted SHA-256 / PBKDF2 cryptographic hashing. When a user logs in, `check_password_hash` compares the provided password with the stored hash, protecting user credentials against database breaches.

### Q4: How is user session management handled?
> **Answer**: Flask provides cryptographically signed client-side cookies managed via `flask.session`. On successful authentication, we store `user_id`, `user_name`, and `role`. We use Python decorators (`@login_required` and `@admin_required`) using `functools.wraps` to protect routes from unauthorized access.

### Q5: How does the rule-based recommendation system work?
> **Answer**: After a student completes an assessment, the system groups questions by topic using `result_details` joined with `questions` and `topics`. It calculates the percentage score for each topic:
> - If `percentage < 50%`: The system flags the topic as "Needs Practice" and displays an alert recommending the student to re-practice that specific topic with a direct drill link.
> - If `percentage >= 50%` and `< 75%`: Marked as "Average".
> - If `percentage >= 75%`: Marked as "Proficient".
> This provides transparent, explainable recommendations without unnecessary complexity.
