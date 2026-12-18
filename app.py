import os, json, io, csv
from datetime import datetime, date, time, timedelta
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, send_file
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-secret-before-deploying")
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///attendance.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

class Setting(db.Model):
    key = db.Column(db.String(80), primary_key=True)
    value = db.Column(db.String(255), nullable=False)

class Employee(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(30), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default="employee", nullable=False)
    daily_salary = db.Column(db.Integer, default=250000)
    face_descriptor = db.Column(db.Text)
    active = db.Column(db.Boolean, default=True)

class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey("employee.id"), nullable=False)
    work_date = db.Column(db.Date, nullable=False, default=date.today)
    check_in = db.Column(db.DateTime)
    check_out = db.Column(db.DateTime)
    status = db.Column(db.String(30), default="Đúng giờ")
    note = db.Column(db.String(255), default="")
    employee = db.relationship("Employee", backref="attendance_records")
    __table_args__ = (db.UniqueConstraint("employee_id", "work_date", name="one_record_per_day"),)

def setting(key, default):
    item = db.session.get(Setting, key)
    return item.value if item else default

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("employee_id"):
            return redirect(url_for("login"))
        if session.get("role") != "admin":
            flash("Bạn không có quyền truy cập chức năng này.", "error")
            return redirect(url_for("dashboard"))
        return fn(*args, **kwargs)
    return wrapper

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("employee_id"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def current_employee():
    return db.session.get(Employee, session.get("employee_id"))

def today_record(employee_id):
    return Attendance.query.filter_by(employee_id=employee_id, work_date=date.today()).first()

@app.context_processor
def inject_globals():
    return {"current_user": current_employee(), "today": date.today()}

@app.route("/")
def home():
    return redirect(url_for("dashboard") if session.get("employee_id") else url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = Employee.query.filter_by(username=username, active=True).first()
        if user and check_password_hash(user.password_hash, password):
            session.clear()
            session["employee_id"] = user.id
            session["role"] = user.role
            return redirect(url_for("dashboard"))
        flash("Tên đăng nhập hoặc mật khẩu không đúng.", "error")
    return render_template("login.html")

@app.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():
    user = current_employee()
    if request.method == "POST":
        old = request.form.get("old_password", "")
        new = request.form.get("new_password", "")
        confirm = request.form.get("confirm_password", "")
        if not check_password_hash(user.password_hash, old):
            flash("Mật khẩu hiện tại không đúng.", "error")
        elif len(new) < 8:
            flash("Mật khẩu mới phải có ít nhất 8 ký tự.", "error")
        elif new != confirm:
            flash("Xác nhận mật khẩu không khớp.", "error")
        else:
            user.password_hash = generate_password_hash(new)
            db.session.commit()
            flash("Đã đổi mật khẩu thành công.", "success")
            return redirect(url_for("dashboard"))
    return render_template("change_password.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    user = current_employee()
    record = today_record(user.id)
    if user.role == "admin":
        employees = Employee.query.filter_by(active=True).order_by(Employee.name).all()
        records = Attendance.query.filter_by(work_date=date.today()).all()
        stats = {
            "employees": len(employees),
            "present": sum(1 for r in records if r.check_in),
            "late": sum(1 for r in records if r.status == "Đi muộn"),
            "checked_out": sum(1 for r in records if r.check_out)
        }
        return render_template("admin.html", stats=stats, employees=employees, records=records, record=record)
    return render_template("employee.html", record=record)

@app.route("/api/face", methods=["POST"])
@login_required
def save_face():
    user = current_employee()
    data = request.get_json(silent=True) or {}
    descriptor = data.get("descriptor")
    if not isinstance(descriptor, list) or len(descriptor) < 100:
        return jsonify(ok=False, message="Dữ liệu khuôn mặt không hợp lệ."), 400
    user.face_descriptor = json.dumps(descriptor)
    db.session.commit()
    return jsonify(ok=True, message="Đã đăng ký khuôn mặt.")

@app.route("/api/attendance", methods=["POST"])
@login_required
def attendance_action():
    user = current_employee()
    data = request.get_json(silent=True) or {}
    descriptor = data.get("descriptor")
    if not user.face_descriptor:
        return jsonify(ok=False, message="Bạn chưa đăng ký khuôn mặt. Hãy đăng ký trước."), 400
    try:
        known = json.loads(user.face_descriptor)
        if not isinstance(descriptor, list) or len(descriptor) != len(known):
            raise ValueError()
        distance = sum((float(a)-float(b))**2 for a,b in zip(known, descriptor)) ** 0.5
    except Exception:
        return jsonify(ok=False, message="Không đọc được dữ liệu nhận diện."), 400
    if distance > float(setting("face_threshold", "0.48")):
        return jsonify(ok=False, message="Khuôn mặt không khớp. Vui lòng thử lại."), 403

    now = datetime.now()
    rec = today_record(user.id)
    if not rec:
        cutoff = datetime.combine(date.today(), time.fromisoformat(setting("shift_start", "08:00")))
        grace = int(setting("grace_minutes", "5"))
        status = "Đi muộn" if now > cutoff + timedelta(minutes=grace) else "Đúng giờ"
        rec = Attendance(employee_id=user.id, work_date=date.today(), check_in=now, status=status)
        db.session.add(rec)
        action = "check_in"
    elif rec.check_in and not rec.check_out:
        rec.check_out = now
        action = "check_out"
    else:
        return jsonify(ok=False, message="Hôm nay bạn đã chấm công vào và ra đầy đủ."), 409
    db.session.commit()
    return jsonify(ok=True, action=action, message="Chấm công thành công lúc " + now.strftime("%H:%M:%S"))

@app.route("/admin/employees", methods=["GET", "POST"])
@admin_required
def employees():
    if request.method == "POST":
        code = request.form.get("code", "").strip()
        name = request.form.get("name", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        salary = request.form.get("salary", "250000")
        if not all([code, name, username, password]):
            flash("Vui lòng nhập đủ thông tin.", "error")
        elif Employee.query.filter((Employee.code == code) | (Employee.username == username)).first():
            flash("Mã nhân viên hoặc tài khoản đã tồn tại.", "error")
        else:
            db.session.add(Employee(code=code, name=name, username=username,
                password_hash=generate_password_hash(password), daily_salary=max(0, int(salary))))
            db.session.commit()
            flash("Đã tạo nhân viên.", "success")
        return redirect(url_for("employees"))
    items = Employee.query.order_by(Employee.active.desc(), Employee.name).all()
    return render_template("employees.html", employees=items)

@app.route("/admin/employee/<int:employee_id>/toggle", methods=["POST"])
@admin_required
def toggle_employee(employee_id):
    user = db.session.get(Employee, employee_id)
    if user and user.id != session["employee_id"]:
        user.active = not user.active
        db.session.commit()
    return redirect(url_for("employees"))

@app.route("/admin/settings", methods=["GET", "POST"])
@admin_required
def settings():
    keys = {"shift_start":"08:00", "shift_end":"17:00", "grace_minutes":"5", "overtime_rate":"1.5"}
    if request.method == "POST":
        for key, default in keys.items():
            value = request.form.get(key, default).strip()
            if key in ("shift_start", "shift_end"):
                try: time.fromisoformat(value)
                except ValueError: value = default
            elif key in ("grace_minutes", "overtime_rate"):
                try: float(value)
                except ValueError: value = default
            item = db.session.get(Setting, key) or Setting(key=key, value=value)
            item.value = value
            db.session.add(item)
        db.session.commit()
        flash("Đã lưu cài đặt.", "success")
        return redirect(url_for("settings"))
    values = {k: setting(k, v) for k,v in keys.items()}
    return render_template("settings.html", values=values)

@app.route("/admin/report")
@admin_required
def report():
    start = request.args.get("start", date.today().replace(day=1).isoformat())
    end = request.args.get("end", date.today().isoformat())
    try:
        start_date, end_date = date.fromisoformat(start), date.fromisoformat(end)
    except ValueError:
        start_date, end_date = date.today().replace(day=1), date.today()
    records = Attendance.query.filter(Attendance.work_date >= start_date, Attendance.work_date <= end_date).order_by(Attendance.work_date.desc()).all()
    return render_template("report.html", records=records, start=start_date.isoformat(), end=end_date.isoformat())

@app.route("/admin/export")
@admin_required
def export():
    start = request.args.get("start", date.today().replace(day=1).isoformat())
    end = request.args.get("end", date.today().isoformat())
    records = Attendance.query.filter(Attendance.work_date >= date.fromisoformat(start), Attendance.work_date <= date.fromisoformat(end)).order_by(Attendance.work_date, Attendance.employee_id).all()
    wb = Workbook()
    ws = wb.active
    ws.title = "Cham cong"
    ws.append(["Mã NV", "Nhân viên", "Ngày", "Giờ vào", "Giờ ra", "Trạng thái", "Công", "Lương ngày"])
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="14243B")
    for r in records:
        worked = 1 if r.check_in else 0
        ws.append([r.employee.code, r.employee.name, r.work_date.strftime("%d/%m/%Y"),
            r.check_in.strftime("%H:%M:%S") if r.check_in else "",
            r.check_out.strftime("%H:%M:%S") if r.check_out else "",
            r.status, worked, r.employee.daily_salary * worked])
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = min(max(max(len(str(c.value or "")) for c in col)+2, 12), 28)
    output = io.BytesIO()
    wb.save(output); output.seek(0)
    return send_file(output, as_attachment=True, download_name=f"bang-cong-{start}-{end}.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

with app.app_context():
    db.create_all()
    if not Employee.query.filter_by(username="admin").first():
        db.session.add(Employee(code="ADMIN", name="Quản trị viên", username="admin",
            password_hash=generate_password_hash(os.environ.get("ADMIN_PASSWORD", "Admin@12345")),
            role="admin", daily_salary=0))
    for k,v in {"shift_start":"08:00","shift_end":"17:00","grace_minutes":"5","overtime_rate":"1.5","face_threshold":"0.48"}.items():
        if not db.session.get(Setting, k):
            db.session.add(Setting(key=k, value=v))
    db.session.commit()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
