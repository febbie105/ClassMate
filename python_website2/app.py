from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash
from models import db, User, Classroom, Student, Teacher, Attendance, Assignment, StudyMaterial, Announcement, Submission

def create_app():
    app = Flask(__name__, instance_relative_config=True)
    app.config['SECRET_KEY'] = 'dev-secret'  # change in production
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///classmate.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    db.init_app(app)

    with app.app_context():
        db.create_all()
        seed_demo_data()

    return app

def seed_demo_data():
    if not User.query.first():
        # Users
        t_user = User(username='teacher1', password='teacher', role='teacher')
        s_user = User(username='student1', password='student', role='student')
        a_user = User(username='admin', password='admin', role='admin')

        # Classroom
        c = Classroom(name='Class A')

        db.session.add_all([t_user, s_user, a_user, c])
        db.session.commit()

        # Profiles
        t = Teacher(user_id=t_user.id, name='Ms. Rao', classroom_id=c.id)
        s = Student(user_id=s_user.id, name='Febbie A', classroom_id=c.id)

        # Demo content
        assign = Assignment(classroom_id=c.id, title='Math HW 1', description='Solve problems 1-10', due_date=datetime.today().date())
        mat = StudyMaterial(classroom_id=c.id, title='Algebra Notes', file_url='/static/algebra.pdf')
        ann = Announcement(classroom_id=c.id, title='Welcome', content='Class starts at 9 AM', posted_by='teacher1')

        db.session.add_all([t, s, assign, mat, ann])
        db.session.commit()

app = create_app()

def require_login():
    if 'user_id' not in session:
        return redirect(url_for('login'))

# --- Auth ---
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        uname = request.form.get('username')
        pwd = request.form.get('password')
        user = User.query.filter_by(username=uname, password=pwd).first()
        if user:
            session['user_id'] = user.id
            session['username'] = user.username
            session['role'] = user.role
            return redirect(url_for('dashboard'))
        flash('Invalid credentials')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# --- Dashboard ---
@app.route('/')
@app.route('/dashboard')
def dashboard():
    if require_login(): return require_login()
    # Show counts for the user's classroom (simple demo)
    role = session.get('role')
    classroom_id = None
    if role == 'teacher':
        teacher = Teacher.query.filter_by(user_id=session['user_id']).first()
        classroom_id = teacher.classroom_id if teacher else None
    elif role == 'student':
        student = Student.query.filter_by(user_id=session['user_id']).first()
        classroom_id = student.classroom_id if student else None

    stats = {
        'classrooms': Classroom.query.count(),
        'students': Student.query.count(),
        'teachers': Teacher.query.count(),
        'assignments': Assignment.query.count(),
        'materials': StudyMaterial.query.count(),
        'announcements': Announcement.query.count(),
    }
    return render_template('dashboard.html', stats=stats, role=role, classroom_id=classroom_id)

# --- Attendance ---
@app.route('/attendance', methods=['GET', 'POST'])
def attendance():
    if require_login(): return require_login()
    role = session.get('role')
    if role != 'teacher':
        flash('Only teachers can mark attendance')
        return redirect(url_for('dashboard'))

    teacher = Teacher.query.filter_by(user_id=session['user_id']).first()
    students = Student.query.filter_by(classroom_id=teacher.classroom_id).all()

    if request.method == 'POST':
        date_str = request.form.get('date') or datetime.today().strftime('%Y-%m-%d')
        for s in students:
            status = request.form.get(f'status_{s.id}') or 'absent'
            att = Attendance(classroom_id=teacher.classroom_id, student_id=s.id, date=datetime.strptime(date_str, '%Y-%m-%d').date(), status=status)
            db.session.add(att)
        db.session.commit()
        flash('Attendance saved')

    records = Attendance.query.filter_by(classroom_id=teacher.classroom_id).order_by(Attendance.date.desc()).all()
    return render_template('attendance.html', students=students, records=records)

# --- Assignments ---
@app.route('/assignments', methods=['GET', 'POST'])
def assignments():
    if require_login(): return require_login()
    role = session.get('role')

    if role == 'teacher':
        teacher = Teacher.query.filter_by(user_id=session['user_id']).first()
        if request.method == 'POST':
            title = request.form.get('title')
            desc = request.form.get('description')
            due = request.form.get('due_date')
            a = Assignment(classroom_id=teacher.classroom_id, title=title, description=desc, due_date=datetime.strptime(due, '%Y-%m-%d').date() if due else None)
            db.session.add(a); db.session.commit()
            flash('Assignment created')
        assignments = Assignment.query.filter_by(classroom_id=teacher.classroom_id).all()
        submissions = Submission.query.all()
        return render_template('assignments.html', role=role, assignments=assignments, submissions=submissions)

    elif role == 'student':
        student = Student.query.filter_by(user_id=session['user_id']).first()
        assignments = Assignment.query.filter_by(classroom_id=student.classroom_id).all()
        if request.method == 'POST':
            assignment_id = int(request.form.get('assignment_id'))
            file_url = request.form.get('file_url')
            sub = Submission(assignment_id=assignment_id, student_id=student.id, file_url=file_url)
            db.session.add(sub); db.session.commit()
            flash('Assignment submitted')
        submissions = Submission.query.filter_by(student_id=student.id).all()
        return render_template('assignments.html', role=role, assignments=assignments, submissions=submissions)

    else:
        flash('Login as teacher or student')
        return redirect(url_for('dashboard'))

# --- Study materials ---
@app.route('/materials', methods=['GET', 'POST'])
def materials():
    if require_login(): return require_login()
    role = session.get('role')

    if role == 'teacher':
        teacher = Teacher.query.filter_by(user_id=session['user_id']).first()
        if request.method == 'POST':
            title = request.form.get('title')
            file_url = request.form.get('file_url')
            m = StudyMaterial(classroom_id=teacher.classroom_id, title=title, file_url=file_url)
            db.session.add(m); db.session.commit()
            flash('Material uploaded')
        materials = StudyMaterial.query.filter_by(classroom_id=teacher.classroom_id).all()
        return render_template('materials.html', role=role, materials=materials)

    elif role == 'student':
        student = Student.query.filter_by(user_id=session['user_id']).first()
        materials = StudyMaterial.query.filter_by(classroom_id=student.classroom_id).all()
        return render_template('materials.html', role=role, materials=materials)

    else:
        flash('Login as teacher or student')
        return redirect(url_for('dashboard'))

# --- Announcements ---
@app.route('/announcements', methods=['GET', 'POST'])
def announcements():
    if require_login(): return require_login()
    role = session.get('role')

    classroom_id = None
    if role == 'teacher':
        classroom_id = Teacher.query.filter_by(user_id=session['user_id']).first().classroom_id
    elif role == 'student':
        classroom_id = Student.query.filter_by(user_id=session['user_id']).first().classroom_id

    if request.method == 'POST' and role == 'teacher':
        title = request.form.get('title')
        content = request.form.get('content')
        ann = Announcement(classroom_id=classroom_id, title=title, content=content, posted_by=session.get('username'))
        db.session.add(ann); db.session.commit()
        flash('Announcement posted')

    announcements = Announcement.query.filter_by(classroom_id=classroom_id).order_by(Announcement.id.desc()).all()
    return render_template('announcements.html', role=role, announcements=announcements)

# --- Performance (simple: submissions + attendance summary) ---
@app.route('/performance')
def performance():
    if require_login(): return require_login()
    role = session.get('role')

    if role == 'teacher':
        teacher = Teacher.query.filter_by(user_id=session['user_id']).first()
        students = Student.query.filter_by(classroom_id=teacher.classroom_id).all()
        data = []
        for s in students:
            total = Attendance.query.filter_by(student_id=s.id).count()
            present = Attendance.query.filter_by(student_id=s.id, status='present').count()
            subs = Submission.query.filter_by(student_id=s.id).count()
            data.append({'student': s.name, 'attendance': f'{present}/{total}', 'submissions': subs})
        return render_template('performance.html', role=role, data=data)

    elif role == 'student':
        student = Student.query.filter_by(user_id=session['user_id']).first()
        total = Attendance.query.filter_by(student_id=student.id).count()
        present = Attendance.query.filter_by(student_id=student.id, status='present').count()
        subs = Submission.query.filter_by(student_id=student.id).count()
        data = [{'student': student.name, 'attendance': f'{present}/{total}', 'submissions': subs}]
        return render_template('performance.html', role=role, data=data)

    else:
        flash('Login as teacher or student')
        return redirect(url_for('dashboard'))

if __name__ == '__main__':
    app.run(debug=True)