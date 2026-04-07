
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, send_file
from flask_bcrypt import Bcrypt
from flask_session import Session
from database import get_db_connection, Config, create_database, initialize_tables
from ai_module import ai_handler
import datetime
import json
import pandas as pd
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
import io

app = Flask(__name__)
app.config.from_object(Config)
app.config['SESSION_TYPE'] = 'filesystem'
Session(app)
bcrypt = Bcrypt(app)

# Custom Filter for JSON in Templates
@app.template_filter('from_json')
def from_json_filter(s):
    if s:
        return json.loads(s)
    return []

# Create database and tables on startup
create_database()
initialize_tables()

# Helper for DB connection
def get_db():
    conn = get_db_connection()
    if conn:
        return conn
    return None

# Auth Middlewares
def login_required(role=None):
    def decorator(f):
        from functools import wraps
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                return redirect(url_for('login'))
            if role and session.get('role') != role:
                return redirect(url_for('login'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# --- Routes ---

@app.route('/')
def index():
    if 'user_id' in session:
        if session['role'] == 'admin':
            return redirect(url_for('admin_dashboard'))
        return redirect(url_for('student_dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        
        conn = get_db()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if user:
            if bcrypt.check_password_hash(user['password'], password):
                session['user_id'] = user['id']
                session['username'] = user['username']
                session['role'] = user['role']
                if user['role'] == 'admin':
                    return redirect(url_for('admin_dashboard'))
                return redirect(url_for('student_dashboard'))
            else:
                flash('Incorrect password!', 'error')
        else:
            flash('User not found!', 'error')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM batches")
    batches = cursor.fetchall()
    
    if request.method == 'POST':
        username = request.form['username'].strip()
        email = request.form.get('email', '').strip()
        roll_number = request.form.get('roll_number', '').strip()
        batch_id = request.form.get('batch_id')
        password = request.form['password']
        role = request.form['role']
        
        # Check if user already exists
        cursor.execute("SELECT * FROM users WHERE username = %s OR email = %s OR roll_number = %s", 
                       (username, email, roll_number))
        if cursor.fetchone():
            flash('Username, Email or Roll Number already exists!', 'error')
            return render_template('register.html', batches=batches)
            
        hashed_pw = bcrypt.generate_password_hash(password).decode('utf-8')
        try:
            cursor.execute("""
                INSERT INTO users (username, email, roll_number, batch_id, password, role, ip_address) 
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (username, email, roll_number, batch_id if batch_id else None, hashed_pw, role, request.remote_addr))
            conn.commit()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            flash(f'Error during registration: {e}', 'error')
        finally:
            cursor.close()
            conn.close()
    return render_template('register.html', batches=batches)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# --- Admin Routes ---

@app.route('/admin/dashboard')
@login_required(role='admin')
def admin_dashboard():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    
    # Basic Stats
    cursor.execute("SELECT COUNT(*) as count FROM users WHERE role='student'")
    total_students = cursor.fetchone()['count']
    cursor.execute("SELECT COUNT(*) as count FROM tests")
    total_tests = cursor.fetchone()['count']
    cursor.execute("SELECT COUNT(*) as count FROM submissions WHERE status='completed'")
    total_submissions = cursor.fetchone()['count']
    
    # Completion Rate
    cursor.execute("SELECT COUNT(*) as count FROM submissions")
    all_subs = cursor.fetchone()['count']
    completion_rate = round((total_submissions / all_subs * 100) if all_subs > 0 else 0, 1)
    
    # Live Exams (Active within time window)
    now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    cursor.execute("""
        SELECT t.title, COUNT(s.id) as attempts 
        FROM tests t 
        LEFT JOIN submissions s ON t.id = s.test_id AND s.status = 'in_progress'
        WHERE t.start_time <= %s AND t.end_time >= %s
        GROUP BY t.id
    """, (now, now))
    active_exams = cursor.fetchall()
    
    # Recent Activity
    cursor.execute("""
        SELECT u.username, t.title, s.score, s.end_time 
        FROM submissions s 
        JOIN users u ON s.student_id = u.id 
        JOIN tests t ON s.test_id = t.id 
        WHERE s.status = 'completed' 
        ORDER BY s.end_time DESC LIMIT 5
    """)
    recent_activity = cursor.fetchall()
    
    cursor.close()
    conn.close()
    return render_template('admin/dashboard.html', 
                           students=total_students, 
                           tests=total_tests, 
                           submissions=total_submissions,
                           completion_rate=completion_rate,
                           active_exams=active_exams,
                           recent_activity=recent_activity)

@app.route('/admin/manage_tests')
@login_required(role='admin')
def manage_tests():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM tests WHERE created_by = %s", (session['user_id'],))
    tests = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('admin/manage_tests.html', tests=tests)

@app.route('/admin/create_test', methods=['GET', 'POST'])
@login_required(role='admin')
def create_test():
    if request.method == 'POST':
        title = request.form['title']
        desc = request.form['description']
        start = request.form['start_time']
        end = request.form['end_time']
        duration = request.form.get('duration', 60)
        behavior = request.form['result_behavior']
        
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO tests (title, description, start_time, end_time, duration, result_behavior, created_by) 
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (title, desc, start, end, duration, behavior, session['user_id']))
        test_id = cursor.lastrowid
        conn.commit()
        cursor.close()
        conn.close()
        return redirect(url_for('manage_questions', test_id=test_id))
    return render_template('admin/create_test.html')

@app.route('/admin/delete_test/<int:test_id>')
@login_required(role='admin')
def delete_test(test_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM tests WHERE id = %s AND created_by = %s", (test_id, session['user_id']))
    conn.commit()
    cursor.close()
    conn.close()
    flash('Test deleted successfully.', 'success')
    return redirect(url_for('manage_tests'))

@app.route('/admin/manage_questions/<int:test_id>', methods=['GET', 'POST'])
@login_required(role='admin')
def manage_questions(test_id):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    
    if request.method == 'POST':
        q_text = request.form['question_text']
        q_type = request.form['question_type']
        points = request.form['points']
        correct = request.form['correct_answer']
        options = None
        if q_type == 'MCQ':
            options = json.dumps([request.form['opt1'], request.form['opt2'], request.form['opt3'], request.form['opt4']])
        
        cursor.execute("INSERT INTO questions (test_id, question_text, question_type, options, correct_answer, points) VALUES (%s, %s, %s, %s, %s, %s)", 
                       (test_id, q_text, q_type, options, correct, points))
        conn.commit()
        flash('Question added successfully!', 'success')

    cursor.execute("SELECT * FROM tests WHERE id = %s", (test_id,))
    test = cursor.fetchone()
    cursor.execute("SELECT * FROM questions WHERE test_id = %s", (test_id,))
    questions = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('admin/manage_questions.html', test=test, questions=questions)

@app.route('/admin/delete_question/<int:test_id>/<int:question_id>')
@login_required(role='admin')
def delete_question(test_id, question_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM questions WHERE id = %s AND test_id = %s", (question_id, test_id))
    conn.commit()
    cursor.close()
    conn.close()
    flash('Question deleted.', 'success')
    return redirect(url_for('manage_questions', test_id=test_id))

@app.route('/admin/ai_generate', methods=['POST'])
@login_required(role='admin')
def ai_generate_questions():
    data = request.json
    topic = data.get('topic')
    types = data.get('types', ['MCQ', 'TF', 'FIB'])
    
    questions = ai_handler.generate_questions(topic, types)
    
    return jsonify({"success": True, "questions": questions})

# --- Student Routes ---

@app.route('/student/dashboard')
@login_required(role='student')
def student_dashboard():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    # Available Tests (Currently running)
    cursor.execute("SELECT * FROM tests WHERE start_time <= %s AND end_time > %s", (now, now))
    available_tests = cursor.fetchall()
    
    # Upcoming Tests (Future)
    cursor.execute("SELECT * FROM tests WHERE start_time > %s ORDER BY start_time ASC", (now,))
    upcoming_tests = cursor.fetchall()
    
    # Attempt History
    cursor.execute("""
        SELECT s.*, t.title, t.result_behavior, t.is_results_released 
        FROM submissions s 
        JOIN tests t ON s.test_id = t.id 
        WHERE s.student_id = %s AND s.status='completed'
        ORDER BY s.end_time DESC
    """, (session['user_id'],))
    history = cursor.fetchall()
    
    # Get last AI Insight
    cursor.execute("SELECT ai_feedback FROM submissions WHERE student_id = %s AND status='completed' AND ai_feedback IS NOT NULL ORDER BY end_time DESC LIMIT 1", (session['user_id'],))
    last_sub = cursor.fetchone()
    last_insight = json.loads(last_sub['ai_feedback']) if last_sub else None
    
    cursor.close()
    conn.close()
    return render_template('student/dashboard.html', 
                           tests=available_tests, 
                           upcoming=upcoming_tests,
                           history=history, 
                           last_insight=last_insight)

@app.route('/student/exam/<int:test_id>', methods=['GET', 'POST'])
@login_required(role='student')
def take_exam(test_id):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    
    # Check if already submitted
    cursor.execute("SELECT * FROM submissions WHERE test_id = %s AND student_id = %s", (test_id, session['user_id']))
    sub = cursor.fetchone()
    if sub and sub['status'] == 'completed':
        flash('Test already submitted!', 'info')
        return redirect(url_for('student_dashboard'))
    
    if request.method == 'POST':
        # Create submission if not exists
        if not sub:
            cursor.execute("INSERT INTO submissions (test_id, student_id, status) VALUES (%s, %s, 'in_progress')", (test_id, session['user_id']))
            sub_id = cursor.lastrowid
        else:
            sub_id = sub['id']
            
        # Process answers
        cursor.execute("SELECT * FROM questions WHERE test_id = %s", (test_id,))
        questions = cursor.fetchall()
        total_score = 0
        
        for q in questions:
            ans_text = request.form.get(f"q_{q['id']}")
            is_correct = False
            points_earned = 0
            
            if q['question_type'] in ['MCQ', 'TF', 'FIB']:
                if ans_text and ans_text.strip().lower() == q['correct_answer'].strip().lower():
                    is_correct = True
                    points_earned = q['points']
                    total_score += points_earned
            else: # Descriptive
                eval_res = ai_handler.evaluate_descriptive(q['question_text'], ans_text, q['correct_answer'])
                points_earned = (eval_res['score'] / 100) * q['points']
                total_score += points_earned
                is_correct = eval_res['score'] > 50
                
            cursor.execute("INSERT INTO student_answers (submission_id, question_id, answer_text, is_correct, points_earned) VALUES (%s, %s, %s, %s, %s)", 
                           (sub_id, q['id'], ans_text, is_correct, points_earned))
            
        # Generate AI Insights BEFORE closing connection
        perf_data = {"score": total_score, "test_id": test_id}
        insights = ai_handler.generate_student_insights(perf_data)
        
        cursor.execute("UPDATE submissions SET status='completed', score=%s, end_time=CURRENT_TIMESTAMP, ai_feedback=%s WHERE id=%s", 
                       (total_score, json.dumps(insights) if insights else None, sub_id))
            
        conn.commit()
        cursor.close()
        conn.close()
        return redirect(url_for('student_results', sub_id=sub_id))

    cursor.execute("SELECT * FROM tests WHERE id = %s", (test_id,))
    test = cursor.fetchone()
    cursor.execute("SELECT id, question_text, question_type, options, points FROM questions WHERE test_id = %s", (test_id,))
    questions = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('student/exam.html', test=test, questions=questions)

@app.route('/admin/release_results/<int:test_id>')
@login_required(role='admin')
def release_results(test_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE tests SET is_results_released = TRUE WHERE id = %s AND created_by = %s", (test_id, session['user_id']))
    conn.commit()
    cursor.close()
    conn.close()
    flash('Results have been released to all students!', 'success')
    return redirect(url_for('admin_analytics'))

@app.route('/admin/export_excel/<int:test_id>')
@login_required(role='admin')
def export_excel(test_id):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT u.username, u.roll_number, s.score, s.start_time, s.end_time 
        FROM submissions s 
        JOIN users u ON s.student_id = u.id 
        WHERE s.test_id = %s AND s.status = 'completed'
    """, (test_id,))
    results = cursor.fetchall()
    
    df = pd.DataFrame(results)
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Results')
    
    output.seek(0)
    cursor.close()
    conn.close()
    
    return send_file(output, download_name=f"test_{test_id}_results.xlsx", as_attachment=True)

@app.route('/admin/export_pdf/<int:test_id>')
@login_required(role='admin')
def export_pdf(test_id):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT title FROM tests WHERE id = %s", (test_id,))
    test_title = cursor.fetchone()['title']
    
    cursor.execute("""
        SELECT u.username, u.roll_number, s.score 
        FROM submissions s 
        JOIN users u ON s.student_id = u.id 
        WHERE s.test_id = %s AND s.status = 'completed'
    """, (test_id,))
    results = cursor.fetchall()
    
    buffer = io.BytesIO()
    p = canvas.Canvas(buffer, pagesize=letter)
    p.setFont("Helvetica-Bold", 16)
    p.drawString(100, 750, f"Result Report: {test_title}")
    p.setFont("Helvetica", 12)
    
    y = 700
    p.drawString(100, y, "Student Name")
    p.drawString(300, y, "Roll Number")
    p.drawString(450, y, "Score")
    y -= 20
    p.line(100, y+15, 500, y+15)
    
    for res in results:
        p.drawString(100, y, str(res['username']))
        p.drawString(300, y, str(res['roll_number'] or 'N/A'))
        p.drawString(450, y, str(res['score']))
        y -= 20
        if y < 50:
            p.showPage()
            y = 750
            
    p.save()
    buffer.seek(0)
    cursor.close()
    conn.close()
    
    return send_file(buffer, download_name=f"test_{test_id}_results.pdf", as_attachment=True)

@app.route('/student/results/<int:sub_id>')
@login_required(role='student')
def student_results(sub_id):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT s.*, t.title, t.result_behavior, t.is_results_released FROM submissions s JOIN tests t ON s.test_id = t.id WHERE s.id = %s", (sub_id,))
    sub = cursor.fetchone()
    
    # Security check: Student can only see their own results
    if session['role'] == 'student' and sub['student_id'] != session['user_id']:
        flash('Unauthorized access!', 'error')
        return redirect(url_for('student_dashboard'))
    
    # Check if results are released for manual tests
    if session['role'] == 'student' and sub['result_behavior'] == 'manual' and not sub['is_results_released']:
        return render_template('student/results_pending.html', sub=sub)
        
    cursor.execute("SELECT sa.*, q.question_text, q.correct_answer, q.question_type FROM student_answers sa JOIN questions q ON sa.question_id = q.id WHERE sa.submission_id = %s", (sub_id,))
    answers = cursor.fetchall()
    
    ai_feedback = json.loads(sub['ai_feedback']) if sub['ai_feedback'] else None
    
    cursor.close()
    conn.close()
    return render_template('student/results.html', sub=sub, answers=answers, ai_feedback=ai_feedback)

# --- Analytics & Reports ---

@app.route('/admin/analytics')
@login_required(role='admin')
def admin_analytics():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT t.id, t.title, t.result_behavior, t.is_results_released, 
        AVG(s.score) as avg_score, COUNT(s.id) as attempts 
        FROM tests t 
        LEFT JOIN submissions s ON t.id = s.test_id 
        WHERE t.created_by = %s
        GROUP BY t.id
    """, (session['user_id'],))
    stats = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('admin/analytics.html', stats=stats)

@app.route('/admin/students')
@login_required(role='admin')
def admin_students():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT u.id, u.username, u.created_at, 
        COUNT(s.id) as total_attempts, 
        AVG(s.score) as avg_score 
        FROM users u 
        LEFT JOIN submissions s ON u.id = s.student_id 
        WHERE u.role = 'student' 
        GROUP BY u.id
    """)
    students = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('admin/students.html', students=students)

@app.route('/admin/student_profile/<int:student_id>')
@login_required(role='admin')
def admin_student_profile(student_id):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM users WHERE id = %s AND role = 'student'", (student_id,))
    student = cursor.fetchone()
    if not student:
        flash("Student not found!", "error")
        return redirect(url_for('admin_students'))
    
    cursor.execute("""
        SELECT s.*, t.title 
        FROM submissions s 
        JOIN tests t ON s.test_id = t.id 
        WHERE s.student_id = %s AND s.status = 'completed'
    """, (student_id,))
    history = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('admin/student_profile.html', student=student, history=history)

@app.route('/profile')
@login_required()
def profile():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM users WHERE id = %s", (session['user_id'],))
    user = cursor.fetchone()
    
    if user['role'] == 'student':
        cursor.execute("SELECT COUNT(*) as attempts, AVG(score) as avg_score FROM submissions WHERE student_id = %s", (user['id'],))
        stats = cursor.fetchone()
    else:
        cursor.execute("SELECT COUNT(*) as tests_created FROM tests WHERE created_by = %s", (user['id'],))
        stats = cursor.fetchone()
        
    cursor.close()
    conn.close()
    return render_template('profile.html', user=user, stats=stats)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
