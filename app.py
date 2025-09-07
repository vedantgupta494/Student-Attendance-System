from flask import Flask, render_template, request, redirect, session, url_for, flash, Response
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import datetime, io, csv, os

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'devsecret123')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///attendance.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    role = db.Column(db.String(10), nullable=False)
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(10), nullable=False)

with app.app_context():
    db.create_all()
    # Create sample users (only if DB empty)
    if User.query.count() == 0:
        f = User(username='faculty1', role='faculty'); f.set_password('1234')
        s1 = User(username='student1', role='student'); s1.set_password('1234')
        s2 = User(username='student2', role='student'); s2.set_password('1234')
        db.session.add_all([f, s1, s2])
        db.session.commit()

@app.route('/', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            session['user_id'] = user.id
            session['username'] = user.username
            session['role'] = user.role
            return redirect(url_for('faculty' if user.role=='faculty' else 'student'))
        else:
            flash('Invalid credentials', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

@app.route('/faculty', methods=['GET','POST'])
@login_required
def faculty():
    if session.get('role') != 'faculty':
        return "Access denied", 403
    students = User.query.filter_by(role='student').order_by(User.username).all()
    if request.method == 'POST':
        date_str = request.form.get('date')
        try:
            date = datetime.datetime.strptime(date_str, '%Y-%m-%d').date()
        except:
            date = datetime.date.today()
        for s in students:
            present = request.form.get(f'present_{s.id}')
            status = 'Present' if present else 'Absent'
            rec = Attendance.query.filter_by(student_id=s.id, date=date).first()
            if rec:
                rec.status = status
            else:
                rec = Attendance(student_id=s.id, date=date, status=status)
                db.session.add(rec)
        db.session.commit()
        flash(f'Attendance saved for {date.isoformat()}', 'success')
        return redirect(url_for('faculty'))
    today = datetime.date.today().isoformat()
    return render_template('faculty.html', students=students, today=today)

@app.route('/faculty/export')
@login_required
def export():
    if session.get('role') != 'faculty':
        return "Access denied", 403
    date_str = request.args.get('date')
    q = db.session.query(User.username, Attendance.date, Attendance.status).join(Attendance, User.id==Attendance.student_id)
    filename = 'attendance_all.csv'
    if date_str:
        try:
            date = datetime.datetime.strptime(date_str, '%Y-%m-%d').date()
            q = q.filter(Attendance.date == date)
            filename = f'attendance_{date.isoformat()}.csv'
        except:
            pass
    rows = q.order_by(Attendance.date.desc(), User.username).all()
    si = io.StringIO()
    cw = csv.writer(si)
    cw.writerow(['username','date','status'])
    for username, date, status in rows:
        cw.writerow([username, date.isoformat(), status])
    return Response(si.getvalue(), mimetype='text/csv', headers={'Content-Disposition': f'attachment;filename={filename}'})

@app.route('/student')
@login_required
def student():
    if session.get('role') != 'student':
        return "Access denied", 403
    student_id = session.get('user_id')
    records = Attendance.query.filter_by(student_id=student_id).order_by(Attendance.date.desc()).all()
    total = len(records)
    present = sum(1 for r in records if r.status == 'Present')
    percent = round((present/total*100), 2) if total > 0 else 0
    return render_template('student.html', records=records, percent=percent)

if __name__ == '__main__':
    app.run(debug=True)

