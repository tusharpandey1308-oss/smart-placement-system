import sqlite3
from flask import g, current_app
from werkzeug.security import generate_password_hash
from config import Config

def get_db():
    """
    Connect to the SQLite database and store connection in Flask 'g' context.
    Row factory is set to sqlite3.Row for dictionary-like column access.
    """
    if 'db' not in g:
        db_path = current_app.config.get('DATABASE_PATH', Config.DATABASE_PATH)
        g.db = sqlite3.connect(db_path)
        g.db.row_factory = sqlite3.Row
        # Enable Foreign Key support in SQLite
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

def close_db(e=None):
    """Close the database connection at the end of the request."""
    db = g.pop('db', None)
    if db is not None:
        db.close()

def init_db(app=None):
    """
    Create all tables and seed initial sample data if tables are empty.
    Can be called directly or with Flask app context.
    """
    db_path = Config.DATABASE_PATH if app is None else app.config['DATABASE_PATH']
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    cursor = conn.cursor()

    # 1. Users Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT DEFAULT 'student',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # 2. Categories Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            description TEXT,
            icon TEXT DEFAULT 'bi-journal-code'
        )
    """)

    # 3. Topics Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS topics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            description TEXT,
            FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE
        )
    """)

    # 4. Questions Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category_id INTEGER NOT NULL,
            topic_id INTEGER NOT NULL,
            question_text TEXT NOT NULL,
            option_a TEXT NOT NULL,
            option_b TEXT NOT NULL,
            option_c TEXT NOT NULL,
            option_d TEXT NOT NULL,
            correct_option TEXT NOT NULL,
            explanation TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE,
            FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE
        )
    """)

    # 5. Results Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            category_id INTEGER NOT NULL,
            topic_id INTEGER,
            total_questions INTEGER NOT NULL,
            correct_answers INTEGER NOT NULL,
            incorrect_answers INTEGER NOT NULL,
            unattempted INTEGER DEFAULT 0,
            score_percentage REAL NOT NULL,
            time_taken_seconds INTEGER DEFAULT 0,
            test_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE,
            FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE SET NULL
        )
    """)

    # 6. Result Details Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS result_details (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            result_id INTEGER NOT NULL,
            question_id INTEGER NOT NULL,
            selected_option TEXT,
            is_correct INTEGER NOT NULL,
            FOREIGN KEY (result_id) REFERENCES results(id) ON DELETE CASCADE,
            FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
        )
    """)

    conn.commit()

    # Seed Default Users if none exist
    seed_users(conn)

    # Seed Categories & Topics if none exist
    seed_categories_and_topics(conn)

    # Ensure the 8 core CS subjects exist under Technical (non-destructive)
    ensure_technical_core_subjects(conn)

    # Seed Questions if none exist
    seed_questions(conn)

    # Seed placement-level MCQs for the 8 core CS subjects (idempotent)
    seed_technical_cs_questions(conn)

    conn.close()

def seed_users(conn):
    """Seed initial Admin and Student accounts."""
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        # Default Admin: admin@placement.com / admin123
        admin_pass = generate_password_hash("admin123")
        cursor.execute("""
            INSERT INTO users (name, email, password_hash, role)
            VALUES (?, ?, ?, ?)
        """, ("System Administrator", "admin@placement.com", admin_pass, "admin"))

        # Default Student: student@placement.com / student123
        student_pass = generate_password_hash("student123")
        cursor.execute("""
            INSERT INTO users (name, email, password_hash, role)
            VALUES (?, ?, ?, ?)
        """, ("Rahul Sharma", "student@placement.com", student_pass, "student"))

        conn.commit()

def seed_categories_and_topics(conn):
    """Seed the standard categories and topics."""
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM categories")
    if cursor.fetchone()[0] == 0:
        # Categories
        categories_data = [
            ("Aptitude", "Quantitative ability, mathematical problem solving, numbers and speed math for campus placement tests.", "bi-calculator"),
            ("Reasoning", "Logical deduction, analytical thinking, patterns, series and verbal reasoning for aptitude rounds.", "bi-puzzle"),
            ("Technical", "Core computer science fundamentals: Python programming, Database & SQL, Data Structures and Web concepts.", "bi-code-slash")
        ]
        cursor.executemany("INSERT INTO categories (name, description, icon) VALUES (?, ?, ?)", categories_data)
        conn.commit()

        # Retrieve Category IDs
        cursor.execute("SELECT id, name FROM categories")
        cat_map = {name: cid for cid, name in cursor.fetchall()}

        # Topics
        topics_data = [
            # Aptitude Topics
            (cat_map["Aptitude"], "Time & Work", "Problems based on worker efficiency, pipe & cisterns, work completion time."),
            (cat_map["Aptitude"], "Percentages & Profit/Loss", "Calculation of percentages, profit margins, cost price and discount."),
            (cat_map["Aptitude"], "Speed, Time & Distance", "Relative speed, trains, boats, streams, and average speed."),
            (cat_map["Aptitude"], "Simple & Compound Interest", "Principal, rate of interest, compounding periods and formula problems."),

            # Reasoning Topics
            (cat_map["Reasoning"], "Number & Alphabet Series", "Identifying next terms, missing letters, and arithmetic/geometric sequences."),
            (cat_map["Reasoning"], "Blood Relations", "Family tree relations, coded relationship deductions."),
            (cat_map["Reasoning"], "Coding & Decoding", "Alphabet shifts, matrix substitution, pattern reversal."),
            (cat_map["Reasoning"], "Syllogism & Deductive Logic", "Venn diagram conclusions, statement-assumption evaluation."),

            # Technical Topics
            (cat_map["Technical"], "Python Programming", "Syntax, data types, mutable vs immutable, list comprehensions, slicing."),
            (cat_map["Technical"], "Database Management & SQL", "Relational concepts, primary keys, SQL joins, ACID properties."),
            (cat_map["Technical"], "Data Structures & Algorithms", "Arrays, stacks, queues, binary search, time complexities."),
            (cat_map["Technical"], "Web Basics & Networking", "HTTP methods, status codes, OSI model layers, IP addressing.")
        ]
        cursor.executemany("INSERT INTO topics (category_id, name, description) VALUES (?, ?, ?)", topics_data)
        conn.commit()

def seed_questions(conn):
    """Seed comprehensive sample MCQs for each category and topic."""
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM questions")
    if cursor.fetchone()[0] == 0:
        # Build category and topic mapping
        cursor.execute("SELECT id, name FROM categories")
        cat_map = {name: cid for cid, name in cursor.fetchall()}

        cursor.execute("SELECT id, category_id, name FROM topics")
        topics = cursor.fetchall()
        topic_map = {(t['category_id'], t['name']): t['id'] for t in topics}

        questions_list = [
            # ==========================================
            # APTITUDE QUESTIONS
            # ==========================================
            # Topic: Time & Work
            (
                cat_map["Aptitude"],
                topic_map[(cat_map["Aptitude"], "Time & Work")],
                "A can do a piece of work in 10 days, and B can do the same work in 15 days. How many days will they take to complete the work together?",
                "5 days",
                "6 days",
                "8 days",
                "7.5 days",
                "B",
                "Formula: (A * B) / (A + B) = (10 * 15) / (10 + 15) = 150 / 25 = 6 days."
            ),
            (
                cat_map["Aptitude"],
                topic_map[(cat_map["Aptitude"], "Time & Work")],
                "Pipe A can fill a tank in 4 hours while Pipe B can empty it in 6 hours. If both pipes are opened simultaneously, in how many hours will the tank be full?",
                "10 hours",
                "12 hours",
                "8 hours",
                "14 hours",
                "B",
                "Net work in 1 hour = 1/4 - 1/6 = (3 - 2) / 12 = 1/12. So the tank will be full in 12 hours."
            ),
            (
                cat_map["Aptitude"],
                topic_map[(cat_map["Aptitude"], "Time & Work")],
                "12 men can complete a project in 20 days. How many men are needed to complete the same project in 15 days?",
                "14 men",
                "16 men",
                "18 men",
                "20 men",
                "B",
                "Using M1 * D1 = M2 * D2: 12 * 20 = M2 * 15 => M2 = 240 / 15 = 16 men."
            ),

            # Topic: Percentages & Profit/Loss
            (
                cat_map["Aptitude"],
                topic_map[(cat_map["Aptitude"], "Percentages & Profit/Loss")],
                "A trader buys an item for Rs. 500 and sells it for Rs. 650. What is his percentage profit?",
                "25%",
                "30%",
                "35%",
                "20%",
                "B",
                "Profit = 650 - 500 = Rs. 150. Profit % = (Profit / Cost Price) * 100 = (150 / 500) * 100 = 30%."
            ),
            (
                cat_map["Aptitude"],
                topic_map[(cat_map["Aptitude"], "Percentages & Profit/Loss")],
                "If the price of sugar increases by 25%, by what percentage must a household reduce consumption to keep the expenditure unchanged?",
                "20%",
                "25%",
                "16.66%",
                "15%",
                "A",
                "Reduction % = [r / (100 + r)] * 100 = [25 / 125] * 100 = 20%."
            ),
            (
                cat_map["Aptitude"],
                topic_map[(cat_map["Aptitude"], "Percentages & Profit/Loss")],
                "An article marked at Rs. 1200 is sold with a 15% discount. What is the selling price?",
                "Rs. 1000",
                "Rs. 1020",
                "Rs. 1050",
                "Rs. 980",
                "B",
                "Discount = 15% of 1200 = 180. Selling Price = 1200 - 180 = Rs. 1020."
            ),

            # Topic: Speed, Time & Distance
            (
                cat_map["Aptitude"],
                topic_map[(cat_map["Aptitude"], "Speed, Time & Distance")],
                "A train 150 meters long passes an electric pole in 10 seconds. What is the speed of the train in km/hr?",
                "45 km/hr",
                "54 km/hr",
                "60 km/hr",
                "72 km/hr",
                "B",
                "Speed in m/s = 150 / 10 = 15 m/s. In km/hr = 15 * (18 / 5) = 3 * 18 = 54 km/hr."
            ),
            (
                cat_map["Aptitude"],
                topic_map[(cat_map["Aptitude"], "Speed, Time & Distance")],
                "A car travels 60 km at 30 km/hr and the next 60 km at 60 km/hr. What is the average speed for the whole journey?",
                "45 km/hr",
                "40 km/hr",
                "50 km/hr",
                "42 km/hr",
                "B",
                "Average speed for equal distances = 2xy / (x + y) = (2 * 30 * 60) / (30 + 60) = 3600 / 90 = 40 km/hr."
            ),

            # Topic: Simple & Compound Interest
            (
                cat_map["Aptitude"],
                topic_map[(cat_map["Aptitude"], "Simple & Compound Interest")],
                "What is the Simple Interest on a sum of Rs. 8,000 at 5% per annum for 3 years?",
                "Rs. 1,000",
                "Rs. 1,200",
                "Rs. 1,400",
                "Rs. 1,600",
                "B",
                "SI = (P * R * T) / 100 = (8000 * 5 * 3) / 100 = 1200."
            ),
            (
                cat_map["Aptitude"],
                topic_map[(cat_map["Aptitude"], "Simple & Compound Interest")],
                "A sum of money doubles itself in 8 years at Simple Interest. What is the rate of interest per annum?",
                "10%",
                "12.5%",
                "15%",
                "8.5%",
                "B",
                "If sum doubles, SI = P. Formula: SI = (P * R * T) / 100 => P = (P * R * 8) / 100 => R = 100 / 8 = 12.5%."
            ),

            # ==========================================
            # REASONING QUESTIONS
            # ==========================================
            # Topic: Number & Alphabet Series
            (
                cat_map["Reasoning"],
                topic_map[(cat_map["Reasoning"], "Number & Alphabet Series")],
                "Find the missing number in the series: 3, 7, 15, 31, 63, ?",
                "95",
                "127",
                "115",
                "132",
                "B",
                "Pattern: each number is (previous number * 2) + 1. 63 * 2 + 1 = 126 + 1 = 127."
            ),
            (
                cat_map["Reasoning"],
                topic_map[(cat_map["Reasoning"], "Number & Alphabet Series")],
                "Find the missing term: B, D, G, K, P, ?",
                "S",
                "T",
                "V",
                "W",
                "C",
                "Alphabet positions: B(2) + 2 = D(4), D(4) + 3 = G(7), G(7) + 4 = K(11), K(11) + 5 = P(16), P(16) + 6 = V(22)."
            ),
            (
                cat_map["Reasoning"],
                topic_map[(cat_map["Reasoning"], "Number & Alphabet Series")],
                "Find the odd one out: 27, 64, 125, 144, 216",
                "27",
                "64",
                "144",
                "216",
                "C",
                "27 = 3^3, 64 = 4^3, 125 = 5^3, 216 = 6^3 are perfect cubes. 144 = 12^2 is a square, not a cube."
            ),

            # Topic: Blood Relations
            (
                cat_map["Reasoning"],
                topic_map[(cat_map["Reasoning"], "Blood Relations")],
                "Pointing to a photograph, Amit said, 'She is the daughter of my grandfather's only son.' How is the girl related to Amit?",
                "Mother",
                "Sister",
                "Cousin",
                "Aunt",
                "B",
                "Grandfather's only son is Amit's father. The daughter of Amit's father is Amit's sister."
            ),
            (
                cat_map["Reasoning"],
                topic_map[(cat_map["Reasoning"], "Blood Relations")],
                "If P is the brother of Q, Q is the mother of R, and R is the sister of S, how is P related to S?",
                "Father",
                "Maternal Uncle",
                "Paternal Uncle",
                "Brother",
                "B",
                "Q is mother of R and S. P is brother of Q. Therefore, P is maternal uncle (mama) to S."
            ),

            # Topic: Coding & Decoding
            (
                cat_map["Reasoning"],
                topic_map[(cat_map["Reasoning"], "Coding & Decoding")],
                "In a certain code, 'ROSE' is written as 'TQUG'. How is 'BLUE' written in that code?",
                "DNWF",
                "DNWG",
                "DMWG",
                "COVF",
                "B",
                "Each letter is shifted forward by +2 positions in the alphabet: B(+2)=D, L(+2)=N, U(+2)=W, E(+2)=G. Hence, DNWG."
            ),
            (
                cat_map["Reasoning"],
                topic_map[(cat_map["Reasoning"], "Coding & Decoding")],
                "If 'CAT' is coded as 24 (3 + 1 + 20), what will be the code for 'DOG'?",
                "22",
                "26",
                "28",
                "30",
                "B",
                "D=4, O=15, G=7. Sum = 4 + 15 + 7 = 26."
            ),

            # Topic: Syllogism & Deductive Logic
            (
                cat_map["Reasoning"],
                topic_map[(cat_map["Reasoning"], "Syllogism & Deductive Logic")],
                "Statements: All roses are flowers. Some flowers are red.\nConclusions:\nI. Some roses are red.\nII. Some flowers are roses.",
                "Only conclusion I follows",
                "Only conclusion II follows",
                "Both I and II follow",
                "Neither I nor II follows",
                "B",
                "Since all roses are flowers, some flowers must be roses (Conclusion II is valid). We cannot definitively deduce that some roses are red."
            ),
            (
                cat_map["Reasoning"],
                topic_map[(cat_map["Reasoning"], "Syllogism & Deductive Logic")],
                "A person travels 4 km North, turns right and walks 3 km. How far is he from his starting point?",
                "7 km",
                "5 km",
                "6 km",
                "1 km",
                "B",
                "By Pythagoras theorem: Distance = sqrt(4^2 + 3^2) = sqrt(16 + 9) = sqrt(25) = 5 km."
            ),

            # ==========================================
            # TECHNICAL QUESTIONS
            # ==========================================
            # Topic: Python Programming
            (
                cat_map["Technical"],
                topic_map[(cat_map["Technical"], "Python Programming")],
                "Which of the following data types in Python is IMMUTABLE?",
                "List",
                "Dictionary",
                "Set",
                "Tuple",
                "D",
                "Tuples, strings, and integers in Python are immutable; lists, dictionaries, and sets are mutable."
            ),
            (
                cat_map["Technical"],
                topic_map[(cat_map["Technical"], "Python Programming")],
                "What will be the output of `print(type([1, 2]))` in Python?",
                "<class 'tuple'>",
                "<class 'list'>",
                "<class 'array'>",
                "<class 'set'>",
                "B",
                "Square brackets `[...]` denote a list in Python."
            ),
            (
                cat_map["Technical"],
                topic_map[(cat_map["Technical"], "Python Programming")],
                "What is the output of `bool('False')` in Python?",
                "False",
                "True",
                "None",
                "SyntaxError",
                "B",
                "Any non-empty string in Python evaluates to `True` when passed to `bool()`."
            ),

            # Topic: Database Management & SQL
            (
                cat_map["Technical"],
                topic_map[(cat_map["Technical"], "Database Management & SQL")],
                "Which SQL constraint uniquely identifies each record in a database table and does NOT allow NULL values?",
                "FOREIGN KEY",
                "UNIQUE",
                "PRIMARY KEY",
                "CHECK",
                "C",
                "A PRIMARY KEY constraint uniquely identifies each row and strictly disallows NULL values."
            ),
            (
                cat_map["Technical"],
                topic_map[(cat_map["Technical"], "Database Management & SQL")],
                "Which SQL clause is used to filter records resulting from a GROUP BY operation?",
                "WHERE",
                "HAVING",
                "ORDER BY",
                "LIMIT",
                "B",
                "The `HAVING` clause is used to filter aggregated groups, whereas `WHERE` filters individual rows prior to grouping."
            ),
            (
                cat_map["Technical"],
                topic_map[(cat_map["Technical"], "Database Management & SQL")],
                "What does the 'A' stand for in the ACID properties of database transactions?",
                "Authenticity",
                "Atomicity",
                "Availability",
                "Accuracy",
                "B",
                "ACID stands for Atomicity, Consistency, Isolation, and Durability."
            ),

            # Topic: Data Structures & Algorithms
            (
                cat_map["Technical"],
                topic_map[(cat_map["Technical"], "Data Structures & Algorithms")],
                "Which data structure operates on a Last-In, First-Out (LIFO) principle?",
                "Queue",
                "Stack",
                "Linked List",
                "Array",
                "B",
                "A Stack follows the Last-In First-Out (LIFO) principle (e.g. push and pop operations)."
            ),
            (
                cat_map["Technical"],
                topic_map[(cat_map["Technical"], "Data Structures & Algorithms")],
                "What is the worst-case time complexity of Binary Search on a sorted array of size N?",
                "O(1)",
                "O(N)",
                "O(log N)",
                "O(N log N)",
                "C",
                "Binary search repeatedly divides the search interval in half, resulting in O(log N) time complexity."
            ),

            # Topic: Web Basics & Networking
            (
                cat_map["Technical"],
                topic_map[(cat_map["Technical"], "Web Basics & Networking")],
                "Which HTTP status code represents 'Page Not Found'?",
                "200",
                "403",
                "404",
                "500",
                "C",
                "HTTP 404 indicates that the requested resource could not be found on the server."
            ),
            (
                cat_map["Technical"],
                topic_map[(cat_map["Technical"], "Web Basics & Networking")],
                "How many layers are defined in the standard OSI networking reference model?",
                "4",
                "5",
                "7",
                "6",
                "C",
                "The OSI model has 7 layers: Physical, Data Link, Network, Transport, Session, Presentation, and Application."
            )
        ]

        cursor.executemany("""
            INSERT INTO questions (
                category_id, topic_id, question_text,
                option_a, option_b, option_c, option_d,
                correct_option, explanation
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, questions_list)

        conn.commit()


def ensure_technical_core_subjects(conn):
    """
    Idempotently add the 8 core CS subjects under the existing Technical category
    without deleting, merging, or modifying any existing topics or questions.
    """
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM categories WHERE name = 'Technical'")
    row = cursor.fetchone()
    if not row:
        return

    tech_cat_id = row['id']
    core_subjects = [
        ("DBMS", "Normalization, keys, SQL joins & aggregations, transactions, concurrency control, and B+ tree indexing."),
        ("Operating Systems", "Process scheduling, deadlocks, virtual memory, paging, semaphores, and POSIX process management."),
        ("Computer Networks", "IPv4 subnetting, TCP/UDP, ARP, congestion control, routing, and transport protocols."),
        ("OOPs", "Encapsulation, inheritance, runtime polymorphism, abstract classes, constructors, and SOLID design."),
        ("Data Structures", "Trees, BSTs, heaps, stacks, queues, linked lists, hash tables, and graph traversals."),
        ("Algorithms", "Sorting, searching, recurrence relations, greedy algorithms, dynamic programming, and shortest paths."),
        ("C Programming", "Pointers, static storage, macros, memory allocation, strings, and debugging C code."),
        ("Java", "String pool, JVM behavior, exception handling, autoboxing cache, collections, and OOP semantics.")
    ]

    for subject_name, subject_desc in core_subjects:
        cursor.execute(
            "SELECT id FROM topics WHERE category_id = ? AND name = ?",
            (tech_cat_id, subject_name)
        )
        if not cursor.fetchone():
            cursor.execute(
                "INSERT INTO topics (category_id, name, description) VALUES (?, ?, ?)",
                (tech_cat_id, subject_name, subject_desc)
            )

    conn.commit()


def seed_technical_cs_questions(conn):
    """
    Idempotently seed placement-level conceptual, output-based, and debugging MCQs
    for the 8 core CS subjects under the Technical category.
    """
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM categories WHERE name = 'Technical'")
    cat_row = cursor.fetchone()
    if not cat_row:
        return

    tech_cat_id = cat_row['id']
    cursor.execute("SELECT id, name FROM topics WHERE category_id = ?", (tech_cat_id,))
    topic_map = {row['name']: row['id'] for row in cursor.fetchall()}

    cs_questions = [
        # ==========================================
        # 1. DBMS (7 Questions)
        # ==========================================
        (
            "DBMS",
            "Which normal form eliminates all transitive dependencies of non-prime attributes on candidate keys, while still permitting a prime attribute to depend on a non-key attribute?",
            "1NF (First Normal Form)",
            "2NF (Second Normal Form)",
            "3NF (Third Normal Form)",
            "BCNF (Boyce-Codd Normal Form)",
            "C",
            "3NF removes partial and transitive dependencies of non-prime attributes on candidate keys. BCNF is stricter and requires the left-hand side of every non-trivial FD to be a superkey."
        ),
        (
            "DBMS",
            "Suppose table Employees has 5 rows where the bonus column is NULL in 2 rows and non-null in 3 rows. What is the output of:\n```sql\nSELECT COUNT(*), COUNT(bonus)\nFROM Employees;\n```",
            "5, 5",
            "5, 3",
            "3, 3",
            "5, 2",
            "B",
            "COUNT(*) counts every row in the result set including NULLs (5), whereas COUNT(column_name) ignores NULL values and counts only non-null entries (3)."
        ),
        (
            "DBMS",
            "A developer wants to list departments whose average salary exceeds 50000, but gets a grouping error when running:\n```sql\nSELECT dept_id, AVG(salary)\nFROM Employee\nWHERE AVG(salary) > 50000\nGROUP BY dept_id;\n```\nHow should this query be fixed?",
            "Move WHERE AVG(salary) > 50000 before FROM Employee",
            "Replace WHERE with HAVING AVG(salary) > 50000 placed after GROUP BY dept_id",
            "Use GROUP BY salary instead of GROUP BY dept_id",
            "Wrap AVG(salary) inside DISTINCT",
            "B",
            "Aggregate functions like AVG() cannot be used in a WHERE clause because WHERE filters rows before grouping. Use HAVING after GROUP BY to filter aggregated groups."
        ),
        (
            "DBMS",
            "In database transaction management, which concurrency anomaly occurs when Transaction T1 executes the same range query twice and observes a newly inserted row committed by Transaction T2 in between?",
            "Dirty Read",
            "Lost Update",
            "Phantom Read",
            "Deadlock",
            "C",
            "A Phantom Read happens when a re-executed range query returns new 'phantom' rows inserted and committed by another concurrent transaction."
        ),
        (
            "DBMS",
            "Why are B+ Trees preferred over standard B-Trees for relational database indexing?",
            "B+ Trees do not require balanced leaf depths",
            "Internal nodes store full table records, reducing disk reads",
            "All data pointers reside in sequentially linked leaf nodes, enabling higher fan-out and fast range scans",
            "B+ Trees allow duplicate primary keys in internal nodes",
            "C",
            "In a B+ Tree, internal nodes store only keys (maximizing fan-out and minimizing tree height) and all record pointers live in linked leaf nodes for fast range queries."
        ),
        (
            "DBMS",
            "Table A has id values (1, 2, 3) and Table B has id values (2, 3, 4). How many rows are returned by:\n```sql\nSELECT A.id\nFROM A\nLEFT JOIN B ON A.id = B.id\nWHERE B.id IS NULL;\n```",
            "0 rows",
            "1 row (id = 1)",
            "2 rows (id = 1, 4)",
            "3 rows (id = 1, 2, 3)",
            "B",
            "LEFT JOIN keeps all rows from A: (1, NULL), (2, 2), (3, 3). Filtering with WHERE B.id IS NULL yields only the unmatched row from A, which is id = 1."
        ),
        (
            "DBMS",
            "Given a relation R(A, B, C, D) with functional dependencies A -> B, B -> C, and C -> D, what is the minimal candidate key of R?",
            "A",
            "AB",
            "AD",
            "ABCD",
            "A",
            "Computing the attribute closure of A gives A+ = {A, B, C, D}, which covers all attributes of R. Since A is a single attribute, it is minimal."
        ),

        # ==========================================
        # 2. Operating Systems (7 Questions)
        # ==========================================
        (
            "Operating Systems",
            "Which CPU scheduling algorithm suffers from the 'Convoy Effect', where multiple short I/O-bound processes wait behind one long CPU-bound process?",
            "Round Robin (RR)",
            "Shortest Remaining Time First (SRTF)",
            "First-Come, First-Served (FCFS)",
            "Multilevel Feedback Queue",
            "C",
            "In non-preemptive FCFS, if a long CPU-bound job arrives first, all shorter jobs queue behind it, lowering overall CPU and I/O device utilization (Convoy Effect)."
        ),
        (
            "Operating Systems",
            "How many total times is 'Hello' printed when the following C program runs on a POSIX OS (assuming all fork() calls succeed)?\n```c\nint main() {\n    fork();\n    fork();\n    printf(\"Hello\\n\");\n    return 0;\n}\n```",
            "2 times",
            "3 times",
            "4 times",
            "8 times",
            "C",
            "With n consecutive fork() calls, 2^n processes exist. Here 2^2 = 4 processes (1 parent + 3 descendants) each execute printf(\"Hello\\n\")."
        ),
        (
            "Operating Systems",
            "Which four Coffman conditions must hold simultaneously for a resource deadlock to occur?",
            "Mutual Exclusion, Starvation, Preemption, Linear Wait",
            "Mutual Exclusion, Hold and Wait, No Preemption, Circular Wait",
            "Thrashing, Hold and Wait, No Preemption, Context Switch",
            "Paging, Circular Wait, Mutual Exclusion, Spooling",
            "B",
            "Deadlock occurs if and only if Mutual Exclusion, Hold and Wait, No Preemption, and Circular Wait all hold simultaneously."
        ),
        (
            "Operating Systems",
            "A system uses 32-bit virtual addresses and a page size of 4 KB (4096 bytes). How many bits are used for the Virtual Page Number (VPN)?",
            "12 bits",
            "16 bits",
            "20 bits",
            "24 bits",
            "C",
            "Page size = 4 KB = 2^12 bytes, so 12 bits are needed for the page offset. Remaining bits for VPN = 32 - 12 = 20 bits."
        ),
        (
            "Operating Systems",
            "A developer protects a shared counter with a binary semaphore (initialized to 1), but the thread hangs indefinitely:\n```c\nsem_wait(&s);\ncount++;\nsem_wait(&s);\n```\nWhat is the bug in this synchronization code?",
            "count++ is not atomic inside a critical section",
            "The semaphore should be initialized to 0",
            "The second sem_wait(&s) should be sem_post(&s) to release the semaphore",
            "sem_wait(&s) must be called twice before count++",
            "C",
            "Calling sem_wait(&s) a second time tries to acquire an already locked binary semaphore (value 0), causing self-deadlock. It must call sem_post(&s) to release the lock."
        ),
        (
            "Operating Systems",
            "What does 'Belady's Anomaly' describe in virtual memory management?",
            "Page faults always decrease when frame count increases",
            "In FIFO page replacement, giving a process more physical frames can paradoxically increase page faults",
            "LRU replacement performs worse than random replacement on loops",
            "TLB hits drop when page size increases",
            "B",
            "Under FIFO (which lacks the stack property), certain reference strings experience more page faults when allocated 4 frames instead of 3."
        ),
        (
            "Operating Systems",
            "Three processes P1, P2, and P3 arrive at t = 0 with CPU burst times 24 ms, 3 ms, and 3 ms respectively. Under non-preemptive Shortest Job First (SJF) scheduling, what is the average waiting time?",
            "3 ms",
            "6 ms",
            "9 ms",
            "10 ms",
            "A",
            "SJF order: P2 (wait 0), P3 (wait 3), P1 (wait 6). Average waiting time = (0 + 3 + 6) / 3 = 3 ms."
        ),

        # ==========================================
        # 3. Computer Networks (7 Questions)
        # ==========================================
        (
            "Computer Networks",
            "An organization is assigned the IPv4 subnet 192.168.10.0/26. How many usable host IP addresses are available in this subnet?",
            "30",
            "62",
            "64",
            "126",
            "B",
            "With a /26 mask, 32 - 26 = 6 bits are left for hosts. Total addresses = 2^6 = 64. Subtracting network and broadcast addresses leaves 64 - 2 = 62 usable host IPs."
        ),
        (
            "Computer Networks",
            "Which protocol resolves a known IPv4 address to its corresponding physical MAC address on a local Ethernet LAN?",
            "DNS",
            "DHCP",
            "ARP",
            "ICMP",
            "C",
            "ARP (Address Resolution Protocol) broadcasts a request on the local subnet to discover the MAC address mapped to a target IPv4 address."
        ),
        (
            "Computer Networks",
            "During a TCP 3-way handshake, the Client sends SYN (seq = 100). The Server replies with SYN-ACK (seq = 500, ack = X). What are X and the acknowledgment number in the Client's final ACK?",
            "X = 100, Client ack = 500",
            "X = 101, Client ack = 501",
            "X = 501, Client ack = 101",
            "X = 101, Client ack = 102",
            "B",
            "The SYN flag consumes 1 sequence number. Thus the Server acknowledges Client's seq 100 with X = 101, and the Client acknowledges Server's seq 500 with ack = 501."
        ),
        (
            "Computer Networks",
            "In standard TCP congestion control (Tahoe/Reno), what happens immediately when a packet timeout occurs?",
            "cwnd doubles to recover lost packets faster",
            "ssthresh is set to cwnd / 2 and cwnd resets to 1 MSS (entering Slow Start)",
            "TCP switches permanently to UDP mode",
            "cwnd remains unchanged while only RTT is halved",
            "B",
            "A timeout signals severe congestion: TCP sets slow-start threshold ssthresh = cwnd / 2 and resets cwnd to 1 MSS to probe network capacity safely."
        ),
        (
            "Computer Networks",
            "A workstation is configured with IP 192.168.1.10, Subnet Mask 255.255.255.0, and Default Gateway 192.168.2.1. It can ping 192.168.1.25 on the LAN, but cannot reach any external IP. What is the configuration bug?",
            "Subnet mask 255.255.255.0 blocks external traffic",
            "192.168.1.10 is a reserved loopback address",
            "The default gateway 192.168.2.1 is not inside the host's 192.168.1.0/24 subnet",
            "ICMP ping cannot cross a router",
            "C",
            "A host can only reach its default gateway directly at Layer 2 if the gateway IP resides in the same IP subnet (192.168.1.0/24)."
        ),
        (
            "Computer Networks",
            "Which transport layer protocol is connectionless, uses a compact 8-byte header, and is commonly chosen for DNS queries and live VoIP audio?",
            "TCP",
            "UDP",
            "SCTP",
            "HTTP",
            "B",
            "UDP provides low-overhead, connectionless datagram delivery with an 8-byte header and no handshake or retransmission delay."
        ),
        (
            "Computer Networks",
            "In a Stop-and-Wait ARQ protocol over a link with one-way propagation delay of 20 ms (ignoring transmission and processing times), what is the minimum Round-Trip Time (RTT) before the sender receives an ACK?",
            "10 ms",
            "20 ms",
            "40 ms",
            "80 ms",
            "C",
            "RTT = 2 * one-way propagation delay = 2 * 20 ms = 40 ms."
        ),

        # ==========================================
        # 4. OOPs (7 Questions)
        # ==========================================
        (
            "OOPs",
            "Which object-oriented programming mechanism enables a base-class reference to invoke the overridden method of a derived object at runtime?",
            "Method Overloading",
            "Data Abstraction",
            "Runtime Polymorphism (Dynamic Dispatch)",
            "Friend Function",
            "C",
            "Runtime polymorphism resolves overridden method calls dynamically based on the actual runtime type of the object rather than the reference type."
        ),
        (
            "OOPs",
            "What is the output of the following C++ program?\n```cpp\nclass Base {\npublic:\n    virtual void show() { cout << \"Base \"; }\n};\nclass Derived : public Base {\npublic:\n    void show() override { cout << \"Derived \"; }\n};\nint main() {\n    Base* b = new Derived();\n    b->show();\n}\n```",
            "Base",
            "Derived",
            "Base Derived",
            "Compilation Error",
            "B",
            "Because show() is declared virtual in Base, dynamic dispatch invokes Derived::show() through the Base pointer pointing to a Derived object."
        ),
        (
            "OOPs",
            "Why does the following C++ code fail to compile?\n```cpp\nclass Shape {\npublic:\n    virtual void draw() = 0;\n};\nint main() {\n    Shape s;\n}\n```",
            "Virtual functions cannot return void",
            "Shape is an abstract class due to the pure virtual function draw() = 0 and cannot be instantiated",
            "The main() function must return 0 explicitly",
            "Classes in C++ require a user-defined constructor",
            "B",
            "Any class with at least one pure virtual function (= 0) is abstract. Objects of an abstract class cannot be instantiated directly."
        ),
        (
            "OOPs",
            "What is the 'Diamond Problem' in multiple inheritance, and how does C++ resolve it?",
            "Memory leak from circular references; resolved by garbage collection",
            "Ambiguity when two parent classes inherit from the same grandparent class; resolved using virtual inheritance",
            "Slow constructor execution; resolved by inline constructors",
            "Private members becoming public; resolved by protected keyword",
            "B",
            "When D inherits from B and C, and both B and C inherit from A, D gets two copies of A. Declaring B and C to inherit virtually from A ensures a single shared copy of A."
        ),
        (
            "OOPs",
            "In C++, if class Derived inherits publicly from class Base, in what order are constructors and destructors invoked when a Derived object is created and then goes out of scope?",
            "Constructor: Derived -> Base; Destructor: Derived -> Base",
            "Constructor: Base -> Derived; Destructor: Derived -> Base",
            "Constructor: Base -> Derived; Destructor: Base -> Derived",
            "Constructor: Derived -> Base; Destructor: Base -> Derived",
            "B",
            "Base class subobjects are constructed first (Base -> Derived) and destroyed in exact reverse order (Derived -> Base)."
        ),
        (
            "OOPs",
            "A class BankAccount declares 'public double balance;' allowing external code to set negative balances directly, instead of keeping it private with validated deposit/withdraw methods. Which OOP principle is violated?",
            "Encapsulation",
            "Polymorphism",
            "Multiple Inheritance",
            "Operator Overloading",
            "A",
            "Encapsulation binds data and methods together while hiding internal state (private fields) behind controlled public interfaces to preserve invariants."
        ),
        (
            "OOPs",
            "Which statement accurately distinguishes Method Overloading from Method Overriding?",
            "Overloading happens across subclasses; overriding happens in the same class",
            "Overloading uses the same method name with different parameter signatures (compile-time); overriding redefines an inherited method with the same signature (runtime)",
            "Overriding requires different return types; overloading requires identical parameter lists",
            "Both are resolved strictly at compile time",
            "B",
            "Overloading is compile-time polymorphism (different parameters in same scope); overriding is runtime polymorphism (same signature in derived class)."
        ),

        # ==========================================
        # 5. Data Structures (7 Questions)
        # ==========================================
        (
            "Data Structures",
            "Which traversal of a Binary Search Tree (BST) always visits node keys in sorted (non-decreasing) order?",
            "Preorder (Root, Left, Right)",
            "Inorder (Left, Root, Right)",
            "Postorder (Left, Right, Root)",
            "Level-order (BFS)",
            "B",
            "Because every left-subtree key <= root <= right-subtree key, Inorder traversal (Left, Root, Right) visits BST keys in sorted order."
        ),
        (
            "Data Structures",
            "Evaluate the following postfix expression using a stack:\n`6 2 3 + - 3 8 2 / + *`",
            "1",
            "7",
            "12",
            "14",
            "B",
            "Step-by-step: (2+3)=5 -> (6-5)=1; next (8/2)=4 -> (3+4)=7; finally 1 * 7 = 7."
        ),
        (
            "Data Structures",
            "To insert newNode at the beginning of a singly linked list, a student accidentally reverses the two pointer assignments:\n```c\nhead = newNode;\nnewNode->next = head;\n```\nWhat bug does this cause?",
            "Syntax error due to uninitialized pointer",
            "newNode->next points to itself (self-loop) and the original linked list is lost",
            "newNode is inserted at the tail instead of head",
            "head becomes NULL",
            "B",
            "Overwriting head first discards the address of the original first node, and setting newNode->next = head creates a cycle pointing to newNode itself."
        ),
        (
            "Data Structures",
            "What is the worst-case time complexity of inserting a new key into a Binary Min-Heap containing N elements?",
            "O(1)",
            "O(log N)",
            "O(N)",
            "O(N log N)",
            "B",
            "A new element is placed at the next available leaf and 'bubbled up' along at most the height of the complete binary tree, which is O(log N)."
        ),
        (
            "Data Structures",
            "In a full binary tree where every internal node has exactly 2 children, if the tree has 15 leaf nodes, how many total nodes does it contain?",
            "28",
            "29",
            "30",
            "31",
            "B",
            "In a full binary tree, internal nodes I = L - 1 = 15 - 1 = 14. Total nodes = I + L = 14 + 15 = 29."
        ),
        (
            "Data Structures",
            "When deleting a node with two children from a Binary Search Tree, why is replacing it with its inorder successor safe?",
            "The inorder successor is always a leaf node with zero children",
            "The inorder successor is the minimum key in the right subtree and has at most one child (right child), preserving BST ordering",
            "The inorder successor is always smaller than the left subtree",
            "Replacing with the inorder successor balances the tree like an AVL rotation",
            "B",
            "The minimum element in the right subtree is larger than all left-subtree keys and smaller than all remaining right-subtree keys, and has no left child."
        ),
        (
            "Data Structures",
            "Which data structure is used by Breadth-First Search (BFS) to explore graph vertices level by level?",
            "Stack",
            "Queue",
            "Priority Queue",
            "Disjoint Set Union",
            "B",
            "BFS uses a FIFO Queue so vertices discovered earlier (closer to the source) are expanded before deeper vertices."
        ),

        # ==========================================
        # 6. Algorithms (7 Questions)
        # ==========================================
        (
            "Algorithms",
            "Which sorting algorithm guarantees O(N log N) worst-case time complexity and stability, while requiring O(N) auxiliary space in its standard array implementation?",
            "QuickSort",
            "HeapSort",
            "Merge Sort",
            "Insertion Sort",
            "C",
            "Merge Sort always splits arrays in half and merges in linear time (worst-case O(N log N)), preserves relative order (stable), and uses an O(N) temporary buffer."
        ),
        (
            "Algorithms",
            "Using the Master Theorem, what is the tight asymptotic bound for the recurrence T(n) = 2T(n/2) + n?",
            "Theta(n)",
            "Theta(n log n)",
            "Theta(n^2)",
            "Theta(log n)",
            "B",
            "Here a = 2, b = 2, so n^(log_b a) = n^1 = n. Since f(n) = n matches n^(log_b a) (Case 2), T(n) = Theta(n log n)."
        ),
        (
            "Algorithms",
            "How many total '*' characters are printed by the following nested loop?\n```c\nfor (int i = 1; i <= 4; i++) {\n    for (int j = 1; j <= i; j++) {\n        printf(\"*\");\n    }\n}\n```",
            "4",
            "8",
            "10",
            "16",
            "C",
            "The inner loop executes i times for i = 1, 2, 3, 4. Total prints = 1 + 2 + 3 + 4 = 10."
        ),
        (
            "Algorithms",
            "In a binary search implementation, a developer writes:\n```c\nint mid = (low + high) / 2;\n```\nWhat subtle bug occurs when low and high are large 32-bit signed integers (around 2 * 10^9), and how should it be fixed?",
            "Division by zero; fix using (low + high) * 0.5",
            "Signed integer overflow in (low + high); fix using low + (high - low) / 2",
            "Infinite loop; fix using mid = low",
            "Off-by-one error; fix using (low + high + 1) / 2",
            "B",
            "Adding two large positive ints can overflow INT_MAX into a negative value. Computing low + (high - low) / 2 avoids overflow while yielding the exact same midpoint."
        ),
        (
            "Algorithms",
            "Why can Dijkstra's shortest-path algorithm produce incorrect results on a graph containing negative-weight edges?",
            "Priority queues cannot store negative numbers",
            "It greedily finalizes the nearest unvisited vertex assuming future paths through remaining vertices cannot shorten it",
            "It only works on undirected acyclic trees",
            "Negative weights always create an infinite cycle even without negative cycles",
            "B",
            "Dijkstra assumes edge weights are non-negative so extending a path never decreases total cost; a negative edge later could offer a shorter path to an already finalized node."
        ),
        (
            "Algorithms",
            "Which algorithmic technique solves optimization problems by breaking them into overlapping subproblems and caching each subproblem's solution (memoization or tabulation)?",
            "Divide and Conquer",
            "Backtracking",
            "Dynamic Programming",
            "Branch and Bound",
            "C",
            "Dynamic Programming relies on optimal substructure and overlapping subproblems, storing subproblem results to avoid exponential recomputation."
        ),
        (
            "Algorithms",
            "Why does naive QuickSort (always picking the last element as pivot) degrade to O(N^2) time on an already sorted array?",
            "Because sorted arrays cannot be partitioned",
            "Each partition produces maximally unbalanced subarrays of sizes N-1 and 0",
            "The swap operation takes O(N) time on sorted arrays",
            "Pivot selection causes stack underflow",
            "B",
            "When the array is sorted and the last element is chosen as pivot, every partition leaves N-1 elements on one side and 0 on the other, giving T(N) = T(N-1) + O(N) = O(N^2)."
        ),

        # ==========================================
        # 7. C Programming (7 Questions)
        # ==========================================
        (
            "C Programming",
            "What is the output of the following C program?\n```c\n#include <stdio.h>\nint main() {\n    int arr[] = {10, 20, 30, 40};\n    int *p = arr;\n    printf(\"%d %d\", *(p + 2), *p + 2);\n    return 0;\n}\n```",
            "30 30",
            "30 12",
            "12 30",
            "20 12",
            "B",
            "*(p + 2) advances the pointer by 2 ints to arr[2] = 30. *p + 2 dereferences arr[0] (10) and adds 2, yielding 12."
        ),
        (
            "C Programming",
            "What is the output of the following C code?\n```c\n#include <stdio.h>\nvoid fun() {\n    static int x = 5;\n    printf(\"%d \", x++);\n}\nint main() {\n    fun(); fun(); fun();\n    return 0;\n}\n```",
            "5 5 5",
            "6 7 8",
            "5 6 7",
            "5 6 6",
            "C",
            "A static local variable is initialized once and persists across function calls. Post-increment x++ prints 5, then 6, then 7."
        ),
        (
            "C Programming",
            "What is the critical bug in this C function?\n```c\nint* createVal() {\n    int x = 42;\n    return &x;\n}\n```",
            "x must be declared double before taking its address",
            "Returning the address of a local stack variable creates a dangling pointer after createVal() returns",
            "The & operator cannot be used on int variables",
            "Memory leak on the heap",
            "B",
            "Local variable x lives on createVal's stack frame, which is popped when the function returns. Dereferencing the returned pointer is undefined behavior."
        ),
        (
            "C Programming",
            "What does the following C program print?\n```c\n#include <stdio.h>\n#define SQ(x) x * x\nint main() {\n    printf(\"%d\", SQ(2 + 3));\n    return 0;\n}\n```",
            "25",
            "11",
            "13",
            "10",
            "B",
            "Macros perform blind textual substitution: SQ(2 + 3) expands to 2 + 3 * 2 + 3. Due to operator precedence (* before +), 2 + 6 + 3 = 11."
        ),
        (
            "C Programming",
            "A C programmer allocates a buffer for the 5-letter word \"hello\":\n```c\nchar *s = (char*)malloc(5);\nstrcpy(s, \"hello\");\n```\nWhat bug is present?",
            "malloc(5) returns an int pointer",
            "Buffer overflow: \"hello\" requires 6 bytes (5 characters plus the '\\0' null terminator)",
            "strcpy cannot copy string literals",
            "Memory is automatically zeroed causing truncation",
            "B",
            "C strings are null-terminated. \"hello\" consists of 6 bytes ('h','e','l','l','o','\\0'), so allocating only 5 bytes causes a 1-byte heap buffer overflow."
        ),
        (
            "C Programming",
            "Assuming sizeof(int) is 4 bytes, what is the output of:\n```c\nint a = 5;\nprintf(\"%zu %d\", sizeof(a++), a);\n```",
            "4 6",
            "4 5",
            "8 6",
            "Compilation Error",
            "B",
            "sizeof is evaluated at compile time using only the operand's type (unless it's a VLA). The expression a++ is never evaluated at runtime, so a remains 5."
        ),
        (
            "C Programming",
            "What is the primary difference between malloc() and calloc() in C?",
            "malloc() allocates on the stack while calloc() allocates on the heap",
            "malloc() leaves allocated memory uninitialized, whereas calloc() initializes all allocated bytes to zero",
            "calloc() does not require free() after use",
            "malloc() can only allocate character arrays",
            "B",
            "malloc(size) allocates raw uninitialized memory; calloc(num, size) allocates num * size bytes and zero-initializes every byte."
        ),

        # ==========================================
        # 8. Java (7 Questions)
        # ==========================================
        (
            "Java",
            "What is the output of the following Java snippet?\n```java\nString s1 = \"Java\";\nString s2 = new String(\"Java\");\nSystem.out.println((s1 == s2) + \" \" + s1.equals(s2));\n```",
            "true true",
            "false true",
            "true false",
            "false false",
            "B",
            "s1 points to the String Constant Pool literal, whereas new String(\"Java\") creates a distinct heap object. Thus s1 == s2 (reference equality) is false, while s1.equals(s2) (content equality) is true."
        ),
        (
            "Java",
            "What value does test() return in the following Java method?\n```java\nstatic int test() {\n    try {\n        return 1;\n    } finally {\n        return 2;\n    }\n}\n```",
            "1",
            "2",
            "0",
            "Compilation Error",
            "B",
            "The finally block always executes before the method exits; returning from finally overrides the pending return value from the try block, returning 2."
        ),
        (
            "Java",
            "Why will the following Java class fail to compile?\n```java\nclass Test {\n    int x = 10;\n    public static void main(String[] args) {\n        System.out.println(x);\n    }\n}\n```",
            "x must be declared final",
            "A non-static instance variable (x) cannot be directly referenced from a static context (main)",
            "Class Test is missing a public modifier",
            "println does not accept int values",
            "B",
            "Instance fields belong to an object instance, whereas static methods belong to the class and execute without an implicit 'this' reference."
        ),
        (
            "Java",
            "What is the output of the following Java code?\n```java\nInteger a = 100, b = 100;\nInteger c = 200, d = 200;\nSystem.out.println((a == b) + \" \" + (c == d));\n```",
            "true true",
            "false false",
            "true false",
            "false true",
            "C",
            "Java's IntegerCache caches autoboxed Integer instances in the range [-128, 127]. So a and b share the same object (true), while 200 creates two separate objects (false)."
        ),
        (
            "Java",
            "Why does this Java try-catch block fail to compile?\n```java\ntry {\n    int r = 10 / 0;\n} catch (Exception e) {\n    System.out.println(\"General\");\n} catch (ArithmeticException ae) {\n    System.out.println(\"Math\");\n}\n```",
            "Division by zero is a checked error",
            "Unreachable catch block: ArithmeticException is a subclass of Exception and must be caught before Exception",
            "Two catch blocks cannot exist for one try block",
            "Exception cannot be caught in Java",
            "B",
            "Catch blocks are evaluated top-to-bottom. Placing the superclass Exception first makes the more specific ArithmeticException handler unreachable, causing a compile error."
        ),
        (
            "Java",
            "Which combination of reasons best explains why Java Strings are designed to be immutable?",
            "To allow String concatenation using - operator",
            "Security (classloading/URLs), thread safety, hashCode caching, and safe String Pool sharing",
            "To make String objects stored on the CPU stack instead of heap",
            "To prevent Strings from implementing Comparable",
            "B",
            "Immutability enables safe sharing of literals in the String Pool, thread-safe access without synchronization, cached hash codes for HashMaps, and security for sensitive parameters."
        ),
        (
            "Java",
            "Which Java Collection class stores only unique elements while strictly preserving insertion order?",
            "HashSet",
            "TreeSet",
            "LinkedHashSet",
            "ArrayList",
            "C",
            "HashSet offers no ordering guarantee, TreeSet sorts elements naturally, ArrayList allows duplicates, and LinkedHashSet guarantees uniqueness while preserving insertion order."
        )
    ]

    for topic_name, q_text, opt_a, opt_b, opt_c, opt_d, correct_opt, explanation in cs_questions:
        topic_id = topic_map.get(topic_name)
        if not topic_id:
            continue
        cursor.execute(
            "SELECT id FROM questions WHERE category_id = ? AND topic_id = ? AND question_text = ?",
            (tech_cat_id, topic_id, q_text)
        )
        if not cursor.fetchone():
            cursor.execute("""
                INSERT INTO questions (
                    category_id, topic_id, question_text,
                    option_a, option_b, option_c, option_d,
                    correct_option, explanation
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (tech_cat_id, topic_id, q_text, opt_a, opt_b, opt_c, opt_d, correct_opt, explanation))

    conn.commit()
