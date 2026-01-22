import os
import io
import datetime
from datetime import date, timedelta
from dotenv import load_dotenv
from flask import Flask, render_template, request, url_for, redirect, flash, jsonify, send_file, abort
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import UniqueConstraint, CheckConstraint, func
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from fpdf import FPDF
from fpdf.enums import XPos, YPos
from flask_migrate import Migrate
from functools import wraps

# Matplotlib for PDF Graphing
import matplotlib
matplotlib.use('Agg') 
import matplotlib.pyplot as plt

load_dotenv()

app = Flask(__name__)

# --- Configuration ---
db_pass = os.getenv('DB_PASSWORD')
app.config['SQLALCHEMY_DATABASE_URI'] = f'postgresql://postgres:{db_pass}@localhost:5432/momentum2_db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY')

db = SQLAlchemy(app)
migrate = Migrate(app, db)

login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

# --- Database Models ---

habit_tags = db.Table('habit_tags',
    db.Column('habit_id', db.Integer, db.ForeignKey('habits.habits_id', ondelete='CASCADE'), primary_key=True),
    db.Column('tag_id', db.Integer, db.ForeignKey('tags.id', ondelete='CASCADE'), primary_key=True)
)

class Role(db.Model):
    __tablename__ = 'roles'
    roles_id = db.Column(db.Integer, primary_key=True)
    roles_name = db.Column(db.String(50), unique=True, nullable=False)
    users = db.relationship('User', backref='role', lazy=True)

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    users_id = db.Column(db.Integer, primary_key=True)
    users_username = db.Column(db.String(100), unique=True, nullable=False)
    users_email = db.Column(db.String(150), unique=True, nullable=False)
    users_password_hash = db.Column(db.String(255), nullable=False)
    users_role_id = db.Column(db.Integer, db.ForeignKey('roles.roles_id'), nullable=True)
    users_created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    
    habits = db.relationship('Habit', backref='owner', cascade='all, delete-orphan', lazy=True)
    reflections = db.relationship('Reflection', backref='user', cascade='all, delete-orphan', lazy=True)
    recommendations = db.relationship('Recommendation', backref='user', cascade='all, delete-orphan', lazy=True)
    reports = db.relationship('Report', backref='user', cascade='all, delete-orphan', lazy=True)
    achievements = db.relationship('UserAchievement', backref='user', cascade='all, delete-orphan', lazy=True)
    
    def get_id(self): return str(self.users_id)

class Habit(db.Model):
    __tablename__ = 'habits'
    habits_id = db.Column(db.Integer, primary_key=True)
    habits_user_id = db.Column(db.Integer, db.ForeignKey('users.users_id', ondelete='CASCADE'), nullable=False)
    habits_name = db.Column(db.String(150), nullable=False)
    habits_category = db.Column(db.String(50), default="General")
    habits_priority = db.Column(db.String(20), default='Medium')
    habits_color = db.Column(db.String(20), default='#10b981') 
    habits_is_active = db.Column(db.Boolean, default=True)
    habits_created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    
    logs = db.relationship('HabitLog', backref='habit', cascade='all, delete-orphan')
    tags = db.relationship('Tag', secondary=habit_tags, backref=db.backref('habits_assoc', lazy='dynamic'))

class HabitLog(db.Model):
    __tablename__ = 'habit_logs'
    logs_id = db.Column(db.Integer, primary_key=True)
    logs_habit_id = db.Column(db.Integer, db.ForeignKey('habits.habits_id', ondelete='CASCADE'), nullable=False)
    logs_date = db.Column(db.Date, nullable=False)
    logs_status = db.Column(db.String(20), default='completed')
    logs_created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    __table_args__ = (UniqueConstraint('logs_habit_id', 'logs_date', name='uix_log_date'),)

class Tag(db.Model):
    __tablename__ = 'tags'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)

class Milestone(db.Model):
    __tablename__ = 'milestones'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(250))
    requirement_count = db.Column(db.Integer, default=10)
    achievements = db.relationship('UserAchievement', backref='milestone', cascade='all, delete-orphan')

class UserAchievement(db.Model):
    __tablename__ = 'user_achievements'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.users_id', ondelete='CASCADE'))
    milestone_id = db.Column(db.Integer, db.ForeignKey('milestones.id', ondelete='CASCADE'))
    date_earned = db.Column(db.DateTime, default=datetime.datetime.utcnow)

class Reflection(db.Model):
    __tablename__ = 'reflections'
    reflections_id = db.Column(db.Integer, primary_key=True)
    reflections_user_id = db.Column(db.Integer, db.ForeignKey('users.users_id', ondelete='CASCADE'), nullable=False)
    reflections_date = db.Column(db.Date, default=date.today)
    reflections_mood_score = db.Column(db.Integer)
    reflections_energy_level = db.Column(db.Integer)
    reflections_notes = db.Column(db.Text)
    reflections_created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    __table_args__ = (
        CheckConstraint('reflections_mood_score BETWEEN 1 AND 10'), 
        CheckConstraint('reflections_energy_level BETWEEN 1 AND 10'),
    )

class Recommendation(db.Model):
    __tablename__ = 'recommendations'
    recs_id = db.Column(db.Integer, primary_key=True)
    recs_user_id = db.Column(db.Integer, db.ForeignKey('users.users_id', ondelete='CASCADE'), nullable=False)
    recs_trigger_reason = db.Column(db.String(255))
    recs_suggestion = db.Column(db.Text, nullable=False)
    recs_is_read = db.Column(db.Boolean, default=False)
    recs_created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

class Report(db.Model):
    __tablename__ = 'reports'
    reports_id = db.Column(db.Integer, primary_key=True)
    reports_user_id = db.Column(db.Integer, db.ForeignKey('users.users_id', ondelete='CASCADE'), nullable=False)
    reports_type = db.Column(db.String(50)) 
    reports_start_date = db.Column(db.Date)
    reports_end_date = db.Column(db.Date)
    reports_completion_rate = db.Column(db.Float)
    reports_generated_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

# --- Helper Logic ---

def get_streak(habit, today):
    has = {l.logs_date for l in habit.logs}
    s, d = 0, today
    if d not in has: d -= timedelta(days=1)
    while d in has:
        s += 1
        d -= timedelta(days=1)
    return s

def check_milestones(user):
    total_logs = HabitLog.query.join(Habit).filter(Habit.habits_user_id == user.users_id).count()
    all_milestones = Milestone.query.all()
    for m in all_milestones:
        exists = UserAchievement.query.filter_by(user_id=user.users_id, milestone_id=m.id).first()
        if not exists and total_logs >= m.requirement_count:
            db.session.add(UserAchievement(user_id=user.users_id, milestone_id=m.id))
            flash(f"🏆 Achievement Unlocked: {m.name}!", "success")
    db.session.commit()

def update_recommendations(user):
    today = date.today()
    recent_ref = Reflection.query.filter_by(reflections_user_id=user.users_id, reflections_date=today).first()
    if recent_ref and recent_ref.reflections_mood_score < 4:
        msg = "Low mood detected. Try focusing on a small win today!"
        if not Recommendation.query.filter_by(recs_user_id=user.users_id, recs_suggestion=msg).first():
            db.session.add(Recommendation(recs_user_id=user.users_id, recs_suggestion=msg, recs_trigger_reason='Low Mood'))
            db.session.commit()

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.role or current_user.role.roles_name != 'admin':
            flash("Access denied: Admins only.", "error")
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

# --- Routes ---

@app.route('/')
@login_required
def index():
    today = date.today()
    update_recommendations(current_user)
    check_milestones(current_user)
    habits = Habit.query.filter_by(habits_user_id=current_user.users_id, habits_is_active=True).all()
    total_habits = len(habits)
    completed_today = HabitLog.query.join(Habit).filter(Habit.habits_user_id == current_user.users_id, HabitLog.logs_date == today).count()
    completion_pct = int((completed_today / total_habits * 100)) if total_habits > 0 else 0
    days = [today - timedelta(days=i) for i in reversed(range(7))]
    heatmap_start = today - timedelta(days=30)
    check_map = {(l.logs_habit_id, l.logs_date) for l in HabitLog.query.join(Habit).filter(Habit.habits_user_id == current_user.users_id, HabitLog.logs_date >= heatmap_start).all()}
    streaks = {h.habits_id: get_streak(h, today) for h in habits}
    recs = Recommendation.query.filter_by(recs_user_id=current_user.users_id, recs_is_read=False).all()
    achievements = UserAchievement.query.filter_by(user_id=current_user.users_id).all()
    return render_template('index.html', habits=habits, days=days, check_map=check_map, today=today, streaks=streaks, recommendations=recs, achievements=achievements, stats={'total': total_habits, 'done': completed_today, 'pct': completion_pct})

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(users_username=request.form.get('username')).first()
        if user and check_password_hash(user.users_password_hash, request.form.get('password')):
            login_user(user)
            return redirect(url_for('index'))
        flash("Invalid login credentials", "error")
    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        hashed_pw = generate_password_hash(request.form.get('password'))
        role = Role.query.filter_by(roles_name='user').first()
        new_user = User(users_username=request.form.get('username'), users_email=request.form.get('email'), users_password_hash=hashed_pw, users_role_id=role.roles_id if role else None)
        db.session.add(new_user)
        db.session.commit()
        flash("Registration successful!", "success")
        return redirect(url_for('login'))
    return render_template('signup.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        current_user.users_username = request.form.get('username')
        new_password = request.form.get('new_password')
        if new_password:
            current_user.users_password_hash = generate_password_hash(new_password)
        db.session.commit()
        flash("Profile updated!", "success")
        return redirect(url_for('profile'))
    return render_template('profile.html')

@app.route('/delete_account', methods=['POST'])
@login_required
def delete_account():
    user = User.query.get(current_user.users_id)
    logout_user()
    db.session.delete(user)
    db.session.commit()
    flash("Account deleted successfully.", "info")
    return redirect(url_for('signup'))

@app.route('/analytics')
@login_required
def analytics():
    # 1. Fetch habits using the correct column names (habits_user_id and users_id)
    user_habits = Habit.query.filter_by(habits_user_id=current_user.users_id).all()
    
    habit_labels = [h.habits_name for h in user_habits]
    habit_counts = [len(h.logs) for h in user_habits]
    
    # 2. Calculate Weekly Stats
    today = date.today()
    last_week = today - timedelta(days=7)
    
    # Total reps this week
    total_weekly_logs = HabitLog.query.join(Habit).filter(
        Habit.habits_user_id == current_user.users_id,
        HabitLog.logs_date >= last_week
    ).count()

    # Find Top Habit (most logs)
    top_habit = None
    if user_habits:
        top_habit = max(user_habits, key=lambda h: len(h.logs))

    # 3. Trend Chart Logic
    trend_labels = []
    trend_values = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        trend_labels.append(d.strftime('%a'))
        count = HabitLog.query.join(Habit).filter(
            Habit.habits_user_id == current_user.users_id, 
            HabitLog.logs_date == d
        ).count()
        trend_values.append(count)

    # 4. Energy Average
    avg_energy = db.session.query(func.avg(Reflection.reflections_energy_level)).filter_by(
        reflections_user_id=current_user.users_id
    ).scalar() or 0
    
    return render_template('analytics.html', 
                           habits=user_habits, 
                           habit_labels=habit_labels, 
                           habit_counts=habit_counts,
                           trend_labels=trend_labels,
                           trend_values=trend_values,
                           total_weekly_logs=total_weekly_logs,
                           top_habit=top_habit,
                           avg_energy=round(float(avg_energy), 1))

@app.route('/history')
@login_required
def history():
    reflections = Reflection.query.filter_by(reflections_user_id=current_user.users_id).order_by(Reflection.reflections_date.desc()).all()
    return render_template('history.html', reflections=reflections)

@app.route('/report')
@login_required
def report_dashboard():
    # 1. Base Stats
    total_logs = db.session.query(func.count(func.distinct(HabitLog.logs_date)))\
    .join(Habit)\
    .filter(Habit.habits_user_id == current_user.users_id)\
    .scalar() or 0
    achievements = UserAchievement.query.filter_by(user_id=current_user.users_id).all()
    today = date.today()
    
    # 2. Performance Matrix Logic (Fixes the missing habits in the table)
    habits = Habit.query.filter_by(habits_user_id=current_user.users_id).all()
    habit_performance = []
    total_possible_completions = 0

    for h in habits:
        # Calculate days since creation (capped at 30 for the monthly matrix)
        days_active = (today - h.habits_created_at.date()).days + 1
        check_period = 30
        
        completions = HabitLog.query.filter(HabitLog.logs_habit_id == h.habits_id).count()
        score = int((completions / check_period) * 100) if check_period > 0 else 0
        
        # This dictionary matches the variables usually used in analytics templates
        habit_performance.append({
            'name': h.habits_name,
            'completions': completions,
            'score': min(score, 100),
            'priority': h.habits_priority,
            'category': h.habits_category
        })
        total_possible_completions += check_period

    # 3. Trends for Charts
    dates_labels, habits_data, energy_data = [], [], []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        dates_labels.append(d.strftime('%b %d'))
        log_count = HabitLog.query.join(Habit).filter(Habit.habits_user_id == current_user.users_id, HabitLog.logs_date == d).count()
        habits_data.append(log_count)
        
        daily_energy = db.session.query(func.avg(Reflection.reflections_energy_level)).filter(Reflection.reflections_user_id == current_user.users_id, Reflection.reflections_date == d).scalar()
        energy_data.append(float(daily_energy) if daily_energy else 0)

    # 4. Final Calculations
    avg_energy = db.session.query(func.avg(Reflection.reflections_energy_level)).filter_by(reflections_user_id=current_user.users_id).scalar() or 0
    # Pro-rated consistency (Actual logs / Days habits have existed)
    overall_consistency = int((total_logs / total_possible_completions) * 100) if total_possible_completions > 0 else 0

    return render_template('report.html', 
                           stats={
                               'total_logs': total_logs,
                               'milestone_count': len(achievements),
                               'avg_energy': round(float(avg_energy), 1),
                               'consistency': overall_consistency
                           },
                           habit_performance=habit_performance, # Passed specifically for the table
                           habits=habits, 
                           recommendations=Recommendation.query.filter_by(recs_user_id=current_user.users_id).order_by(Recommendation.recs_created_at.desc()).limit(5).all(),
                           dates_labels=dates_labels,
                           habits_data=habits_data,
                           energy_data=energy_data,
                           today=today)

@app.route('/toggle', methods=["POST"])
@login_required
def toggle():
    hid = int(request.form['habit_id'])
    d = date.fromisoformat(request.form['date'])
    ex = HabitLog.query.filter_by(logs_habit_id=hid, logs_date=d).first()
    if ex: 
        db.session.delete(ex)
    else: 
        db.session.add(HabitLog(logs_habit_id=hid, logs_date=d))
    db.session.commit()
    return jsonify({"ok": True})

@app.route('/habits')
@login_required
def habits():
    habits_list = Habit.query.filter_by(habits_user_id=current_user.users_id).all()
    all_tags = Tag.query.all()
    return render_template('habits.html', habits=habits_list, tags=all_tags, today=date.today())

@app.route('/habits/create', methods=["POST"])
@login_required
def create_habit():
    h = Habit(
        habits_name=request.form.get('name'), 
        habits_category=request.form.get('category', 'General'),
        habits_priority=request.form.get('priority', 'Medium'),
        habits_color=request.form.get('color', '#10b981'),
        habits_user_id=current_user.users_id
    )
    tag_ids = request.form.getlist('tags')
    for tid in tag_ids:
        t = Tag.query.get(int(tid))
        if t: h.tags.append(t)
    db.session.add(h)
    db.session.commit()
    flash("Habit created!", "success")
    return redirect(url_for('habits'))

@app.route('/habits/edit/<int:habit_id>', methods=["POST"])
@login_required
def edit_habit(habit_id):
    habit = Habit.query.get_or_404(habit_id)
    if habit.habits_user_id != current_user.users_id: abort(403)
    habit.habits_name = request.form.get('name')
    habit.habits_category = request.form.get('category')
    habit.habits_priority = request.form.get('priority')
    habit.habits_color = request.form.get('color')
    db.session.commit()
    flash("Habit updated!", "success")
    return redirect(url_for('habits'))

@app.route('/habits/delete/<int:habit_id>', methods=['POST'])
@login_required
def delete_habit(habit_id):
    habit = Habit.query.get_or_404(habit_id)
    if habit.habits_user_id != current_user.users_id: abort(403)
    db.session.delete(habit)
    db.session.commit()
    flash("Habit deleted!", "info")
    return redirect(url_for('habits'))

@app.route('/reflection', methods=["GET", "POST"])
@login_required
def reflection():
    if request.method == "POST":
        ref = Reflection(
            reflections_user_id=current_user.users_id, 
            reflections_mood_score=int(request.form.get('mood')), 
            reflections_energy_level=int(request.form.get('energy')), 
            reflections_notes=request.form.get('notes')
        )
        db.session.add(ref)
        db.session.commit()
        flash("Reflection saved!", "success")
        return redirect(url_for('index'))
    return render_template('reflection.html', today=date.today())

@app.route('/admin')
@login_required
@admin_required
def admin_dashboard():
    # Fetch all users and total habit count for the admin stats
    users = User.query.all()
    total_habits = Habit.query.count()
    total_logs = HabitLog.query.count()
    return render_template('admin.html', 
                           users=users, 
                           total_habits=total_habits, 
                           total_logs=total_logs)

@app.route('/admin/delete_user/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def admin_delete_user(user_id):
    if user_id == current_user.users_id:
        flash("You cannot delete your own admin account.", "error")
        return redirect(url_for('admin_dashboard'))
    
    user = User.query.get_or_404(user_id)
    db.session.delete(user)
    db.session.commit()
    flash(f"User {user.users_username} has been deleted.", "info")
    return redirect(url_for('admin_dashboard'))

@app.route('/download_report')
@login_required
def download_report():
    today_dt = date.today()
    pdf = FPDF()
    pdf.add_page()
    pdf.set_fill_color(15, 23, 42)
    pdf.rect(0, 0, 210, 50, 'F')
    pdf.set_font("Helvetica", 'B', 26)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 25, "Momentum Lifestyle Report", align='C', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(25)
    pdf.set_font("Helvetica", 'B', 14)
    pdf.set_text_color(30, 41, 59)
    total_logs = HabitLog.query.join(Habit).filter(Habit.habits_user_id == current_user.users_id).count()
    pdf.cell(0, 10, f"Lifetime Progress: {total_logs} Completions", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    output_buffer = io.BytesIO()
    pdf_out = pdf.output()
    if isinstance(pdf_out, str): output_buffer.write(pdf_out.encode('latin-1'))
    else: output_buffer.write(pdf_out)
    output_buffer.seek(0)
    return send_file(output_buffer, mimetype='application/pdf', as_attachment=True, download_name=f"Report_{today_dt}.pdf")

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        if not Role.query.filter_by(roles_name='admin').first():
            db.session.add_all([Role(roles_name='admin'), Role(roles_name='user')])
        if not Milestone.query.first():
            db.session.add_all([
                Milestone(name="Starter", description="Completed 5 total logs", requirement_count=5),
                Milestone(name="Consistent", description="Completed 20 total logs", requirement_count=20),
                Milestone(name="Master", description="Completed 100 total logs", requirement_count=100)
            ])
        if not Tag.query.first():
            db.session.add_all([Tag(name="Health"), Tag(name="Work"), Tag(name="Personal")])
        db.session.commit()
    app.run(debug=True)