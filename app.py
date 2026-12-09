import os, io, datetime as dt
from functools import wraps
from flask import Flask, request, redirect, session, render_template, send_file, send_from_directory, abort
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash as gh, check_password_hash as ch
from werkzeug.utils import secure_filename
from markupsafe import Markup, escape

app = Flask(__name__)
app.config.update(SECRET_KEY=os.environ.get("SECRET_KEY", "change-me"), SQLALCHEMY_DATABASE_URI="sqlite:///lms.db", MAX_CONTENT_LENGTH=10*1024*1024)
UP = os.path.join(app.root_path, "uploads"); os.makedirs(UP, exist_ok=True)
db = SQLAlchemy(app)
WA = "920000000000"  # WhatsApp helpdesk number: country code, no +
C, I, S = db.Column, db.Integer, db.String
FK = lambda t: C(I, db.ForeignKey(t + ".id"))

class User(db.Model): id=C(I,primary_key=True); name=C(S(80)); username=C(S(40),unique=True); pw=C(S(200)); role=C(S(10))
class Course(db.Model): id=C(I,primary_key=True); code=C(S(20)); name=C(S(100)); slot=C(S(40)); teacher_id=FK("user"); teacher=db.relationship("User")
class Mark(db.Model): id=C(I,primary_key=True); student_id=FK("user"); course_id=FK("course"); quiz=C(I,default=0); mid=C(I,default=0); final=C(I,default=0)
class Att(db.Model): id=C(I,primary_key=True); student_id=FK("user"); course_id=FK("course"); date=C(db.Date); present=C(db.Boolean)
class Assignment(db.Model): id=C(I,primary_key=True); course_id=FK("course"); title=C(S(120)); due=C(S(20)); course=db.relationship("Course")
class Submission(db.Model): id=C(I,primary_key=True); assignment_id=FK("assignment"); student_id=FK("user"); file=C(S(200))
class Quiz(db.Model): id=C(I,primary_key=True); course_id=FK("course"); title=C(S(120)); course=db.relationship("Course")
class Question(db.Model): id=C(I,primary_key=True); quiz_id=FK("quiz"); text=C(S(300)); a=C(S(100)); b=C(S(100)); c=C(S(100)); d=C(S(100)); ans=C(S(1))
class QuizResult(db.Model): id=C(I,primary_key=True); quiz_id=FK("quiz"); student_id=FK("user"); score=C(I); total=C(I)
class Material(db.Model): id=C(I,primary_key=True); course_id=FK("course"); title=C(S(120)); file=C(S(200)); course=db.relationship("Course")
class Message(db.Model): id=C(I,primary_key=True); sender_id=FK("user"); to_id=FK("user"); body=C(S(500)); at=C(db.DateTime)
class Notice(db.Model): id=C(I,primary_key=True); text=C(S(300)); by=C(S(80)); at=C(db.DateTime)
class Exam(db.Model): id=C(I,primary_key=True); course_id=FK("course"); date=C(S(20)); time=C(S(20)); room=C(S(40)); course=db.relationship("Course")
class Leave(db.Model): id=C(I,primary_key=True); teacher_id=FK("user"); reason=C(S(200)); status=C(S(10),default="Pending"); teacher=db.relationship("User")
class Profile(db.Model): id=C(I,primary_key=True); user_id=FK("user"); roll=C(S(20)); father=C(S(80)); cnic=C(S(20)); dob=C(S(20)); dept=C(S(60)); sem=C(I); email=C(S(80)); phone=C(S(30)); address=C(S(150)); stop=C(S(80)); route=C(S(120))
class Fee(db.Model): id=C(I,primary_key=True); student_id=FK("user"); total=C(I,default=60000); paid=C(I,default=0)

# ---------- helpers ----------
def me(): return db.session.get(User, session["uid"]) if "uid" in session else None
def need(*roles):
    def d(f):
        @wraps(f)
        def w(*a, **k):
            u = me()
            if not u: return redirect("/login")
            if roles and u.role not in roles: abort(403)
            return f(*a, **k)
        return w
    return d
NAV = {
 "student": [("/","Home"),("/profile","Profile"),("/timetable","Time Table"),("/history","Courses History"),("/grades","Semester Grades"),("/grades/detail","Semester Detail Grades"),("/clearance","Student Clearance"),("/attendance","Attendance"),("/assignments","Assignments"),("/quizzes","Quizzes"),("/materials","Materials"),("/exams","Datesheet"),("/fees","Fees"),("TR","Transcript PDF"),("/chat","Chat"),("/notices","Notices"),("/password","Email Password Reset")],
 "teacher": [("/","Dashboard"),("/courses","My Courses"),("/assignments","Assignments"),("/quizzes","Quizzes"),("/materials","Materials"),("/results","Results"),("/exams","Datesheet"),("/leave","Leave"),("/chat","Chat"),("/notices","Notices")],
 "hod": [("/","Dashboard"),("/courses","Courses"),("/results","Dept Results"),("/exams","Datesheet"),("/leave","Leave Requests"),("/chat","Chat"),("/notices","Notices")],
 "admin": [("/","Dashboard"),("/users","Users"),("/courses","Courses"),("/results","Results"),("/fees","Fees"),("/exams","Datesheet"),("/chat","Chat"),("/notices","Notices")]}
for _r in ("teacher", "hod", "admin"): NAV[_r].append(("/password", "Change Password"))
for _r in NAV: NAV[_r].append(("/settings", "Settings"))
@app.context_processor
def ctx():
    u = me()
    ICON = {"/":"home","/courses":"book","/assignments":"file","/quizzes":"help","/materials":"folder","/results":"chart","/attendance":"check","/exams":"calendar","/fees":"wallet","/users":"users","/leave":"clock","/chat":"chat","/notices":"bell","TR":"download","/profile":"user","/timetable":"timetable","/history":"history","/grades":"chart","/grades/detail":"list","/clearance":"shield","/password":"mail","/settings":"settings"}
    return {"wa": WA, "u": u, "nav": [(f"/transcript/{u.id}" if p == "TR" else p, l, ICON.get(p, "file")) for p, l in NAV[u.role]] if u else []}
def page(title, headers=None, rows=None, form=None, html="", save=None):
    return render_template("page.html", title=title, headers=headers, rows=rows or [], form=form, html=Markup(html), save=save)
def btn(url, label, cls=""): return Markup(f'<form method="post" action="{url}" style="display:inline"><button class="b s {cls}">{escape(label)}</button></form>')
def link(url, label): return Markup(f'<a href="{url}">{escape(label)}</a>')
def upload(url): return Markup(f'<form method="post" action="{url}" enctype="multipart/form-data"><input type="file" name="f" required><button class="b s">Upload</button></form>')
def savefile(f):
    n = f"{int(dt.datetime.now().timestamp())}_{secure_filename(f.filename)}"; f.save(os.path.join(UP, n)); return n
def notify(t): db.session.add(Notice(text=t, by=me().name, at=dt.datetime.now()))
def mk(sid, cid):
    m = Mark.query.filter_by(student_id=sid, course_id=cid).first()
    if not m: m = Mark(student_id=sid, course_id=cid, quiz=0, mid=0, final=0); db.session.add(m); db.session.commit()
    return m
def grade(t): return "A" if t >= 80 else "B" if t >= 70 else "C" if t >= 60 else "D" if t >= 50 else "F"
def students(): return User.query.filter_by(role="student").all()
def attpct(sid, cid):
    r = Att.query.filter_by(student_id=sid, course_id=cid); t = r.count()
    return round(r.filter_by(present=True).count() / t * 100) if t else 0
def teachers(): return [(t.id, t.name) for t in User.query.filter_by(role="teacher")]
def own(u): return Course.query.filter_by(teacher_id=u.id).all()
def add(*o): db.session.add_all(o); db.session.commit()

# ---------- auth & dashboard ----------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        x = User.query.filter_by(username=request.form["username"]).first()
        if x and ch(x.pw, request.form["password"]): session["uid"] = x.id; return redirect("/")
        return render_template("login.html", err="Wrong username or password")
    return render_template("login.html")
@app.route("/logout")
def logout(): session.clear(); return redirect("/login")
@app.route("/")
@need()
def home():
    u = me(); r = u.role
    if r == "student":
        f = Fee.query.filter_by(student_id=u.id).first(); st = [("Courses", Course.query.count()), ("Quizzes", Quiz.query.count()), ("Fee due", f.total - f.paid if f else 0)]
    elif r == "teacher": st = [("My courses", len(own(u))), ("Students", len(students())), ("Materials", Material.query.count())]
    elif r == "hod": st = [("Teachers", User.query.filter_by(role="teacher").count()), ("Students", len(students())), ("Pending leaves", Leave.query.filter_by(status="Pending").count())]
    else: st = [("Students", len(students())), ("Teachers", User.query.filter_by(role="teacher").count()), ("Fee collected", sum(f.paid for f in Fee.query.all()))]
    pn = {"student": "Student Portal", "teacher": "Faculty Portal", "hod": "Head of Department Portal", "admin": "Administration Portal"}[r]
    h = f'<div class="welcome"><div class="gb"></div><h3>Welcome back, {escape(u.name)}</h3><p>{pn} &middot; University of Gujrat</p></div>' + '<div class="grid">' + "".join(f'<div class="card"><small>{a}</small><div class="n">{b}</div></div>' for a, b in st) + "</div>"
    h += '<div class="card"><h3>Latest notifications</h3>' + "".join(f"<p><b>{escape(n.text)}</b><br><small>{escape(n.by)} · {n.at:%d %b %H:%M}</small></p>" for n in Notice.query.order_by(Notice.id.desc()).limit(5)) + "</div>"
    return page("Dashboard", html=h)

# ---------- users / courses ----------
@app.route("/users", methods=["GET", "POST"])
@need("admin")
def users():
    if request.method == "POST":
        f = request.form; x = User(name=f["name"], username=f["username"], pw=gh(f["password"]), role=f["role"])
        if User.query.filter_by(username=f["username"]).first(): return page("Users", html="<p>Username already taken</p>")
        add(x)
        if x.role == "student": add(Fee(student_id=x.id), Profile(user_id=x.id, roll=str(8000 + x.id), father="-", cnic="-", dob="-", dept="Computer Science", sem=1, email="-", phone="-", address="-", stop="-", route="-"))
        return redirect("/users")
    rows = [[x.name, x.username, x.role, btn(f"/users/{x.id}/delete", "Delete", "r") if x.role != "admin" else ""] for x in User.query.all()]
    return page("Users", ["Name", "Username", "Role", ""], rows, dict(action="/users", fields=[("name", "Full name", "text"), ("username", "Username", "text"), ("password", "Password", "text"), ("role", "Role", "select", [(r, r) for r in ("student", "teacher", "hod")])], button="Add user"))
@app.post("/users/<int:i>/delete")
@need("admin")
def deluser(i): db.session.delete(db.session.get(User, i)); db.session.commit(); return redirect("/users")
@app.route("/courses", methods=["GET", "POST"])
@need()
def courses():
    u = me()
    if request.method == "POST" and u.role in ("admin", "hod"):
        f = request.form; add(Course(code=f["code"], name=f["name"], slot=f["slot"], teacher_id=f["teacher_id"])); return redirect("/courses")
    rows = []
    for c in Course.query.all():
        if u.role == "teacher" and c.teacher_id != u.id: continue
        r = [c.code, c.name, c.teacher.name, c.slot]
        if u.role == "teacher": r.append(link(f"/attendance/{c.id}", "Attendance") + Markup(" | ") + link(f"/marks/{c.id}", "Marks"))
        rows.append(r)
    form = dict(action="/courses", fields=[("code", "Code", "text"), ("name", "Name", "text"), ("slot", "Timetable slot", "text"), ("teacher_id", "Teacher", "select", teachers())], button="Add course") if u.role in ("admin", "hod") else None
    return page("Courses & Timetable", ["Code", "Course", "Teacher", "Slot"] + (["Actions"] if u.role == "teacher" else []), rows, form)

# ---------- attendance & marks ----------
@app.route("/attendance")
@need("student")
def myatt():
    u = me(); return page("Attendance", ["Course", "Attendance %"], [[c.name, f"{attpct(u.id, c.id)}%"] for c in Course.query.all()])
@app.route("/attendance/<int:cid>", methods=["GET", "POST"])
@need("teacher")
def markatt(cid):
    if request.method == "POST":
        for s in students(): db.session.add(Att(student_id=s.id, course_id=cid, date=dt.date.today(), present=f"s{s.id}" in request.form))
        db.session.commit(); return redirect("/courses")
    rows = [[s.name, Markup(f'<input type="checkbox" name="s{s.id}" checked>'), f"{attpct(s.id, cid)}%"] for s in students()]
    return page("Mark attendance (today)", ["Student", "Present", "Overall"], rows, save=f"/attendance/{cid}")
@app.route("/marks/<int:cid>", methods=["GET", "POST"])
@need("teacher")
def marks(cid):
    if request.method == "POST":
        for s in students():
            m = mk(s.id, cid)
            for k in ("quiz", "mid", "final"): setattr(m, k, int(request.form.get(f"{k}{s.id}") or 0))
        db.session.commit(); return redirect("/courses")
    rows = [[s.name] + [Markup(f'<input type="number" name="{k}{s.id}" value="{getattr(mk(s.id, cid), k)}" style="width:80px">') for k in ("quiz", "mid", "final")] for s in students()]
    return page("Enter marks (Quiz /10, Mid /20, Final /70)", ["Student", "Quiz", "Mid", "Final"], rows, save=f"/marks/{cid}")
@app.route("/results")
@need()
def results():
    u = me()
    if u.role == "student":
        rows = []
        for c in Course.query.all(): m = mk(u.id, c.id); t = m.quiz + m.mid + m.final; rows.append([c.name, m.quiz, m.mid, m.final, t, grade(t)])
        return page("My Results", ["Course", "Quiz", "Mid", "Final", "Total", "Grade"], rows)
    rows = []
    for s in students():
        cs = Course.query.all(); avg = round(sum((lambda m: m.quiz + m.mid + m.final)(mk(s.id, c.id)) for c in cs) / max(len(cs), 1))
        rows.append([s.name, avg, grade(avg), link(f"/transcript/{s.id}", "PDF")])
    return page("Student Results", ["Student", "Avg score", "Grade", "Transcript"], rows)
@app.route("/transcript/<int:sid>")
@need()
def transcript(sid):
    u = me()
    if u.role == "student" and u.id != sid: abort(403)
    from reportlab.pdfgen import canvas
    s = db.session.get(User, sid); b = io.BytesIO(); p = canvas.Canvas(b); y = 800
    p.setFont("Helvetica-Bold", 16); p.drawString(50, y, "University Transcript"); y -= 30
    p.setFont("Helvetica", 11); p.drawString(50, y, f"Student: {s.name} ({s.username})"); y -= 30
    for c in Course.query.all():
        m = mk(sid, c.id); t = m.quiz + m.mid + m.final
        p.drawString(50, y, f"{c.code}  {c.name}"); p.drawString(400, y, f"{t}/100   Grade {grade(t)}"); y -= 20
    p.save(); b.seek(0); return send_file(b, mimetype="application/pdf", download_name=f"transcript_{s.username}.pdf")

# ---------- assignments & materials (file uploads) ----------
@app.route("/assignments")
@need("student", "teacher")
def assignments():
    u = me()
    if u.role == "student":
        rows = [[a.course.code, a.title, a.due, "Submitted" if Submission.query.filter_by(assignment_id=a.id, student_id=u.id).first() else upload(f"/assignments/{a.id}/submit")] for a in Assignment.query.all()]
        return page("Assignments", ["Course", "Title", "Due", "Submission"], rows)
    ids = [c.id for c in own(u)]
    rows = [[a.course.code, a.title, a.due, Submission.query.filter_by(assignment_id=a.id).count()] for a in Assignment.query.filter(Assignment.course_id.in_(ids))]
    return page("Assignments", ["Course", "Title", "Due", "Submissions"], rows, dict(action="/assignments/new", fields=[("course_id", "Course", "select", [(c.id, c.code) for c in own(u)]), ("title", "Title", "text"), ("due", "Due date", "date")], button="Create"))
@app.post("/assignments/new")
@need("teacher")
def newassign():
    f = request.form; add(Assignment(course_id=f["course_id"], title=f["title"], due=f["due"])); notify(f"New assignment: {f['title']}"); db.session.commit(); return redirect("/assignments")
@app.post("/assignments/<int:i>/submit")
@need("student")
def submit(i): add(Submission(assignment_id=i, student_id=me().id, file=savefile(request.files["f"]))); return redirect("/assignments")
@app.route("/materials", methods=["GET", "POST"])
@need()
def materials():
    u = me()
    if request.method == "POST" and u.role == "teacher":
        f = request.form; add(Material(course_id=f["course_id"], title=f["title"], file=savefile(request.files["file"]))); notify(f"New material: {f['title']}"); db.session.commit(); return redirect("/materials")
    rows = [[m.course.code, m.title, link(f"/files/{m.file}", "Download")] for m in Material.query.all()]
    form = dict(action="/materials", file=True, fields=[("course_id", "Course", "select", [(c.id, c.code) for c in own(u)]), ("title", "Title", "text"), ("file", "File", "file")], button="Upload") if u.role == "teacher" else None
    return page("Course Materials", ["Course", "Title", "File"], rows, form)
@app.route("/files/<path:n>")
@need()
def files(n): return send_from_directory(UP, n)

# ---------- quizzes ----------
@app.route("/quizzes", methods=["GET", "POST"])
@need("student", "teacher")
def quizzes():
    u = me()
    if u.role == "teacher":
        if request.method == "POST": f = request.form; add(Quiz(course_id=f["course_id"], title=f["title"])); return redirect("/quizzes")
        rows = [[q.course.code, q.title, Question.query.filter_by(quiz_id=q.id).count(), link(f"/quiz/{q.id}/questions", "Add questions")] for q in Quiz.query.all() if q.course.teacher_id == u.id]
        return page("Quizzes", ["Course", "Title", "Questions", ""], rows, dict(action="/quizzes", fields=[("course_id", "Course", "select", [(c.id, c.code) for c in own(u)]), ("title", "Quiz title", "text")], button="Create quiz"))
    rows = []
    for q in Quiz.query.all():
        r = QuizResult.query.filter_by(quiz_id=q.id, student_id=u.id).first()
        rows.append([q.course.code, q.title, f"Score {r.score}/{r.total}" if r else link(f"/quiz/{q.id}", "Attempt")])
    return page("Quizzes", ["Course", "Title", "Status"], rows)
@app.route("/quiz/<int:i>/questions", methods=["GET", "POST"])
@need("teacher")
def addq(i):
    if request.method == "POST": f = request.form; add(Question(quiz_id=i, text=f["text"], a=f["a"], b=f["b"], c=f["c"], d=f["d"], ans=f["ans"])); return redirect(f"/quiz/{i}/questions")
    rows = [[q.text, q.ans.upper()] for q in Question.query.filter_by(quiz_id=i)]
    return page("Add question", ["Question", "Answer"], rows, dict(action=f"/quiz/{i}/questions", fields=[("text", "Question", "text"), ("a", "Option A", "text"), ("b", "Option B", "text"), ("c", "Option C", "text"), ("d", "Option D", "text"), ("ans", "Correct", "select", [(x, x.upper()) for x in "abcd"])], button="Add"))
@app.route("/quiz/<int:i>", methods=["GET", "POST"])
@need("student")
def attempt(i):
    u = me(); qs = Question.query.filter_by(quiz_id=i).all(); qz = db.session.get(Quiz, i)
    if QuizResult.query.filter_by(quiz_id=i, student_id=u.id).first(): return redirect("/quizzes")
    if request.method == "POST":
        sc = sum(request.form.get(f"q{q.id}") == q.ans for q in qs); add(QuizResult(quiz_id=i, student_id=u.id, score=sc, total=len(qs)))
        mk(u.id, qz.course_id).quiz = round(sc / max(len(qs), 1) * 10); db.session.commit(); return redirect("/quizzes")
    h = f'<form class="card" method="post">' + "".join(f"<p><b>{n}. {escape(q.text)}</b><br>" + "".join(f'<label><input type="radio" name="q{q.id}" value="{o}" required> {escape(getattr(q, o))}</label>' for o in "abcd") + "</p>" for n, q in enumerate(qs, 1)) + '<button class="b">Submit quiz</button></form>'
    return page(qz.title, html=h)

# ---------- chat, notices, exams, leave, fees ----------
@app.route("/chat", methods=["GET", "POST"])
@need()
def chat():
    u = me(); to = request.values.get("to", type=int)
    if request.method == "POST" and to and request.form.get("body"):
        add(Message(sender_id=u.id, to_id=to, body=request.form["body"], at=dt.datetime.now())); return redirect(f"/chat?to={to}")
    h = '<div class="card">' + " · ".join(f'<a href="/chat?to={x.id}">{escape(x.name)} ({x.role})</a>' for x in User.query.filter(User.id != u.id)) + "</div>"
    if to:
        ms = Message.query.filter(((Message.sender_id == u.id) & (Message.to_id == to)) | ((Message.sender_id == to) & (Message.to_id == u.id))).order_by(Message.id).all()
        h += '<div class="card">' + "".join(f"<p><b>{escape(db.session.get(User, m.sender_id).name)}</b>: {escape(m.body)} <small>{m.at:%d %b %H:%M}</small></p>" for m in ms) + f'<form method="post" action="/chat?to={to}"><input name="body" placeholder="Message" required style="width:70%"><button class="b">Send</button></form></div>'
    return page("Chat", html=h)
@app.route("/notices", methods=["GET", "POST"])
@need()
def notices():
    u = me()
    if request.method == "POST" and u.role != "student": notify(request.form["text"]); db.session.commit(); return redirect("/notices")
    rows = [[n.text, n.by, f"{n.at:%d %b %Y %H:%M}"] for n in Notice.query.order_by(Notice.id.desc())]
    return page("Notices & Notifications", ["Notice", "By", "Time"], rows, dict(action="/notices", fields=[("text", "Announcement", "text")], button="Post") if u.role != "student" else None)
@app.route("/exams", methods=["GET", "POST"])
@need()
def exams():
    u = me()
    if request.method == "POST" and u.role in ("admin", "hod"):
        f = request.form; add(Exam(course_id=f["course_id"], date=f["date"], time=f["time"], room=f["room"])); notify(f"Datesheet updated: exam on {f['date']}"); db.session.commit(); return redirect("/exams")
    rows = [[e.date, e.time, e.course.code + " " + e.course.name, e.room] for e in Exam.query.order_by(Exam.date)]
    form = dict(action="/exams", fields=[("course_id", "Course", "select", [(c.id, c.code) for c in Course.query.all()]), ("date", "Date", "date"), ("time", "Time", "time"), ("room", "Room", "text")], button="Add exam") if u.role in ("admin", "hod") else None
    return page("Exam Datesheet", ["Date", "Time", "Course", "Room"], rows, form)
@app.route("/leave", methods=["GET", "POST"])
@need("teacher", "hod")
def leave():
    u = me()
    if u.role == "teacher":
        if request.method == "POST": add(Leave(teacher_id=u.id, reason=request.form["reason"], status="Pending")); return redirect("/leave")
        return page("Leave", ["Reason", "Status"], [[l.reason, l.status] for l in Leave.query.filter_by(teacher_id=u.id)], dict(action="/leave", fields=[("reason", "Reason", "text")], button="Request leave"))
    rows = [[l.teacher.name, l.reason, l.status, (btn(f"/leave/{l.id}/Approved", "Approve") + Markup(" ") + btn(f"/leave/{l.id}/Rejected", "Reject", "r")) if l.status == "Pending" else ""] for l in Leave.query.all()]
    return page("Leave Requests", ["Teacher", "Reason", "Status", ""], rows)
@app.post("/leave/<int:i>/<s>")
@need("hod")
def leavest(i, s): l = db.session.get(Leave, i); l.status = "Approved" if s == "Approved" else "Rejected"; db.session.commit(); return redirect("/leave")
@app.route("/fees")
@need("student", "admin")
def fees():
    u = me()
    if u.role == "student":
        f = Fee.query.filter_by(student_id=u.id).first(); return page("My Fee", ["Total", "Paid", "Due"], [[f.total, f.paid, f.total - f.paid]])
    rows = [[s.name, f.total, f.paid, f.total - f.paid, btn(f"/fees/{f.id}/pay", "Mark paid") if f.total > f.paid else "Paid"] for s in students() for f in Fee.query.filter_by(student_id=s.id)]
    return page("Fees", ["Student", "Total", "Paid", "Due", ""], rows)
@app.post("/fees/<int:i>/pay")
@need("admin")
def pay(i): f = db.session.get(Fee, i); f.paid = f.total; db.session.commit(); return redirect("/fees")

# ---------- student portal pages ----------
ROUTES = [("Daska via Sambrial", "6:10 AM", "BYU-811"), ("Wazirabad Road", "6:30 AM", "BYU-402"), ("Kharian Cantt", "6:45 AM", "BYU-215")]
IC = {"bus": "M5 4h14a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1z M4 11h16 M7 20v-3 M17 20v-3 M8 14h.01 M16 14h.01", "user": "M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2 M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z", "grad": "M22 10 12 5 2 10l10 5z M6 12v5c3 2 9 2 12 0v-5", "tick": "M20 6 9 17l-5-5"}
GP = {"A": 4, "B": 3, "C": 2, "D": 1, "F": 0}
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
def tot(m): return m.quiz + m.mid + m.final
def prof(uid):
    p = Profile.query.filter_by(user_id=uid).first()
    if not p: p = Profile(user_id=uid, roll=str(8000 + uid), father="-", cnic="-", dob="-", dept="Computer Science", sem=1, email="-", phone="-", address="-", stop="-", route="-"); add(p)
    return p
def sgpa(sid):
    pts = [GP[grade(tot(mk(sid, c.id)))] for c in Course.query.all()]
    return round(sum(pts) / len(pts), 2) if pts else 0
def fld(k, v): return f'<div class="fld">{k}: <b>{escape(v)}</b></div>'
@app.route("/profile")
@need("student")
def profile():
    u = me(); p = prof(u.id)
    tr = '<h3 class="ctitle">Transport Information</h3><div class="fgrid">' + fld("Name", u.name) + fld("Father Name", p.father) + fld("CNIC", p.cnic) + fld("Date of Birth", p.dob) + fld("Pickup Stop", p.stop) + fld("Route", p.route) + '</div><h3 style="margin-top:28px">Routes List</h3><div class="tw"><table><thead><tr><th>Route</th><th>Time</th><th>Bus</th></tr></thead><tbody>' + "".join(f"<tr><td>{a}</td><td>{b}</td><td>{c}</td></tr>" for a, b, c in ROUTES) + "</tbody></table></div>"
    pr = '<h3 class="ctitle">Student Profile</h3><div class="fgrid">' + fld("Roll No", p.roll) + fld("Name", u.name) + fld("Department", p.dept) + fld("Semester", str(p.sem)) + fld("Email", p.email) + fld("Phone", p.phone) + fld("Address", p.address) + '</div>'
    ac = '<h3 class="ctitle">Academics</h3><div class="tw"><table><thead><tr><th>Code</th><th>Course</th><th>Credits</th><th>Grade</th></tr></thead><tbody>' + "".join(f"<tr><td>{c.code}</td><td>{escape(c.name)}</td><td>3</td><td>{grade(tot(mk(u.id, c.id)))}</td></tr>" for c in Course.query.all()) + f'</tbody></table></div><p class="ctitle" style="font-size:1.2rem">SGPA: <b style="color:var(--primary)">{sgpa(u.id)}</b></p>'
    fn = f'<h3 class="ctitle">Finish</h3><p style="text-align:center">Your profile is complete. Download a PDF copy of your profile and transport details.</p><p style="text-align:center"><a class="b" href="/profile.pdf">Generate PDF</a></p>'
    steps = [("TRANSPORT", "bus", tr), ("PROFILE", "user", pr), ("ACADEMICS", "grad", ac), ("FINISH", "tick", fn)]
    h = '<div class="stepper" role="tablist" aria-label="Profile steps">' + "".join(f'<button class="st" role="tab" data-s="{i}" aria-selected="{"true" if i == 0 else "false"}"><span class="c"><svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="{IC[ic]}"/></svg></span><em>{n}</em></button>' for i, (n, ic, _) in enumerate(steps)) + '</div>'
    h += '<div class="bar2"><a class="b" href="/profile.pdf">Generate PDF</a></div>'
    h += "".join(f'<section class="card pn" role="tabpanel" {"hidden" if i else ""}>{c}</section>' for i, (_, _, c) in enumerate(steps))
    h += "<script>document.querySelectorAll('.st').forEach(function(b){b.onclick=function(){document.querySelectorAll('.st').forEach(function(x){x.setAttribute('aria-selected',x==b)});document.querySelectorAll('.pn').forEach(function(p,i){p.hidden=i!=+b.dataset.s})}})</script>"
    return page("Profile", html=h)
@app.route("/profile.pdf")
@need("student")
def profilepdf():
    from reportlab.pdfgen import canvas
    u = me(); p = prof(u.id); b = io.BytesIO(); c = canvas.Canvas(b); y = 800
    c.setFont("Helvetica-Bold", 16); c.drawString(50, y, "University of Gujrat - Student Profile"); y -= 34; c.setFont("Helvetica", 11)
    for k, v in [("Name", u.name), ("Roll No", p.roll), ("Father Name", p.father), ("CNIC", p.cnic), ("Date of Birth", p.dob), ("Department", p.dept), ("Semester", p.sem), ("Pickup Stop", p.stop), ("Route", p.route), ("SGPA", sgpa(u.id))]:
        c.drawString(50, y, f"{k}: {v}"); y -= 20
    c.save(); b.seek(0); return send_file(b, mimetype="application/pdf", download_name="profile.pdf")
@app.route("/timetable")
@need("student")
def timetable():
    cs = sorted(Course.query.all(), key=lambda c: DAYS.index(c.slot.split()[0]) if c.slot.split() and c.slot.split()[0] in DAYS else 9)
    return page("Time Table", ["Day / Time", "Code", "Course", "Teacher"], [[c.slot, c.code, c.name, c.teacher.name] for c in cs])
@app.route("/history")
@need("student")
def history():
    u = me(); return page("Courses History", ["Code", "Course", "Teacher", "Credits", "Grade"], [[c.code, c.name, c.teacher.name, 3, grade(tot(mk(u.id, c.id)))] for c in Course.query.all()])
@app.route("/grades")
@need("student")
def grades():
    u = me(); rows = []
    for c in Course.query.all(): t = tot(mk(u.id, c.id)); g = grade(t); rows.append([c.code, c.name, t, g, GP[g]])
    return page("Semester Grades", ["Code", "Course", "Total /100", "Grade", "Points"], rows, html=f'<div class="card"><b>SGPA: <span style="color:var(--primary)">{sgpa(u.id)}</span></b></div>')
@app.route("/grades/detail")
@need("student")
def gradedetail():
    u = me(); rows = []
    for c in Course.query.all(): m = mk(u.id, c.id); rows.append([c.code, c.name, m.quiz, m.mid, m.final, tot(m), grade(tot(m))])
    return page("Semester Detail Grades", ["Code", "Course", "Quiz /10", "Mid /20", "Final /70", "Total", "Grade"], rows)
@app.route("/clearance")
@need("student")
def clearance():
    f = Fee.query.filter_by(student_id=me().id).first(); due = f.total - f.paid if f else 0
    st = lambda ok, t: Markup(f'<span class="badge" style="background:{"var(--ok)" if ok else "var(--danger)"};color:#fff">{t}</span>')
    return page("Student Clearance", ["Department", "Status"], [["Accounts / Fee", st(due == 0, "Cleared" if due == 0 else f"Pending Rs {due}")], ["Library", st(True, "Cleared")], ["Department", st(True, "Cleared")], ["Transport", st(True, "Cleared")]])
@app.route("/password", methods=["GET", "POST"])
@need()
def password():
    u = me(); msg = ""
    if request.method == "POST":
        f = request.form
        if not ch(u.pw, f["old"]): msg = '<p class="err" role="alert">Current password is wrong</p>'
        elif len(f["new"]) < 4 or f["new"] != f["new2"]: msg = '<p class="err" role="alert">New passwords must match (minimum 4 characters)</p>'
        else: u.pw = gh(f["new"]); db.session.commit(); msg = '<p style="color:var(--ok);font-weight:600" role="status">Password changed successfully</p>'
    return page("Password Reset", html=msg, form=dict(action="/password", fields=[("old", "Current password", "password"), ("new", "New password", "password"), ("new2", "Confirm new password", "password")], button="Update password"))

# ---------- seed ----------
def seed():
    if User.query.count(): return
    import random
    R = random.Random(7); today = dt.date.today(); now = dt.datetime.now(); td = dt.timedelta; PW = gh("123")
    rows = [("Ali Khan", "student", "student"), ("Sara Malik", "sara", "student"), ("Usman Raza", "usman", "student"), ("Ayesha Noor", "ayesha", "student"), ("Hamza Tariq", "hamza", "student"), ("Zainab Iqbal", "zainab", "student"), ("Bilal Ahmad", "bilal", "student"), ("Hira Shah", "hira", "student"),
            ("Dr. Ahmed", "teacher", "teacher"), ("Ms. Fatima", "fatima", "teacher"), ("Mr. Imran Butt", "imran", "teacher"), ("Dr. Saima Aslam", "saima", "teacher"), ("Dr. Naveed", "hod", "hod"), ("System Admin", "admin", "admin")]
    U = [User(name=n, username=u, pw=PW, role=r) for n, u, r in rows]; add(*U)
    by = {x.username: x for x in U}; st = [x for x in U if x.role == "student"]; T = [x for x in U if x.role == "teacher"]
    cs = [("CS101", "Programming Fundamentals", 0, "Mon 9:00"), ("CS201", "Data Structures", 0, "Tue 11:00"), ("CS301", "Database Systems", 1, "Wed 10:00"), ("MT101", "Calculus", 1, "Thu 9:00"), ("CS310", "Operating Systems", 2, "Fri 10:00"), ("CS330", "Computer Networks", 2, "Mon 12:00"), ("EN101", "English Composition", 3, "Tue 9:00"), ("PH101", "Applied Physics", 3, "Wed 12:00")]
    CO = [Course(code=c, name=n, teacher_id=T[t].id, slot=s) for c, n, t, s in cs]; add(*CO); cid = {c.code: c.id for c in CO}
    Q = [.9, .8, .7, .95, .55, .75, .6, .85]; AP = [.95, .9, .85, .97, .6, .88, .7, .92]; PAID = [60000, 60000, 40000, 60000, 20000, 0, 30000, 60000]
    fathers = ["Khalid Khan", "Tahir Malik", "Rashid Raza", "Noor Muhammad", "Tariq Mehmood", "Iqbal Hussain", "Ahmad Ali", "Shah Nawaz"]
    areas = ["Gujrat City", "Kharian", "Jalalpur Jattan", "Lalamusa", "Sarai Alamgir", "Daska", "Wazirabad", "Kotla Arab Ali Khan"]
    for i, s in enumerate(st):
        r = ROUTES[i % 3]
        db.session.add_all([Fee(student_id=s.id, total=60000, paid=PAID[i]),
            Profile(user_id=s.id, roll=str(8601 + i), father=fathers[i], cnic=f"34201-{R.randint(1000000, 9999999)}-{R.randint(1, 9)}", dob=f"200{R.randint(3, 6)}-{R.randint(1, 12):02d}-{R.randint(1, 28):02d}", dept="Computer Science" if i < 6 else "Software Engineering", sem=4, email=f"{s.username}@uog.edu.pk", phone=f"03{R.randint(0, 4)}{R.randint(0, 9)}-{R.randint(1000000, 9999999)}", address=f"{areas[i]}, Punjab", stop="UoG Bus Stop " + r[0].split()[0], route=f"Starting {r[1]} with route {r[0]} [{r[2]}]")])
        for c in CO:
            f = lambda m: min(m, max(0, round(m * (Q[i] + R.uniform(-.18, .12)))))
            db.session.add(Mark(student_id=s.id, course_id=c.id, quiz=f(10), mid=f(20), final=f(70)))
            for d in range(12): db.session.add(Att(student_id=s.id, course_id=c.id, date=today - td(days=d * 3 + 1), present=R.random() < AP[i]))
    db.session.commit()
    ass = [("CS101", "Loops and Functions Lab", 5), ("CS101", "Mini Calculator Project", -4), ("CS201", "Linked List Implementation", 3), ("CS301", "ER Diagram for Library", 8), ("CS301", "SQL Queries Worksheet", -2), ("MT101", "Limits Problem Set", 6), ("CS310", "Process Scheduling Report", 10), ("CS330", "Subnetting Exercise", 4), ("EN101", "Argumentative Essay", 7), ("PH101", "Lab Report: Pendulum", -6)]
    for c, t, d in ass:
        a = Assignment(course_id=cid[c], title=t, due=(today + td(days=d)).isoformat()); add(a)
        for s in st:
            if s.username != "student" and R.random() < (.85 if d < 0 else .4): db.session.add(Submission(assignment_id=a.id, student_id=s.id, file=f"demo_{a.id}_{s.username}.pdf"))
    qb = {"CS101": [("Which keyword defines a function in Python?", "func", "def", "define", "lambda", "b"), ("What is the output of len('UoG')?", "2", "3", "4", "Error", "b"), ("Which loop runs while a condition is true?", "for", "while", "do", "repeat", "b"), ("Which symbol starts a comment in Python?", "//", "#", "/*", "--", "b"), ("Which type is 3.14?", "int", "str", "float", "bool", "c")],
          "CS201": [("Which structure is LIFO?", "Queue", "Stack", "Tree", "Graph", "b"), ("Binary search time complexity?", "O(n)", "O(log n)", "O(n^2)", "O(1)", "b"), ("Which structure uses nodes with pointers?", "Array", "Linked list", "String", "Tuple", "b"), ("Which structure is FIFO?", "Stack", "Queue", "Heap", "Set", "b"), ("Worst case of bubble sort?", "O(n)", "O(log n)", "O(n^2)", "O(1)", "c")],
          "CS301": [("Which SQL command retrieves data?", "INSERT", "SELECT", "UPDATE", "DROP", "b"), ("A primary key must be?", "Duplicate", "Unique", "Null", "Text", "b"), ("Which normal form removes partial dependency?", "1NF", "2NF", "3NF", "BCNF", "b"), ("Which join returns matching rows only?", "LEFT", "INNER", "FULL", "CROSS", "b"), ("ER stands for?", "Entity Relationship", "Easy Record", "Entity Record", "Event Relation", "a")],
          "MT101": [("Derivative of x^2?", "x", "2x", "x^2", "2", "b"), ("Limit of 1/x as x goes to infinity?", "Infinity", "1", "0", "Undefined", "c"), ("Integral of 2x dx?", "x^2 + C", "2x^2", "x + C", "2", "a"), ("Derivative of a constant?", "1", "0", "x", "Undefined", "b"), ("d/dx of sin x?", "cos x", "-cos x", "sin x", "-sin x", "a")]}
    for qi, (c, qs) in enumerate(qb.items()):
        qz = Quiz(course_id=cid[c], title=f"{c} Quiz 1"); add(qz)
        add(*[Question(quiz_id=qz.id, text=q[0], a=q[1], b=q[2], c=q[3], d=q[4], ans=q[5]) for q in qs])
        for i, s in enumerate(st):
            if (i == 0 and qi == 0) or (i != 0 and (i + qi) % 3 != 0): db.session.add(QuizResult(quiz_id=qz.id, student_id=s.id, score=min(5, max(1, round(5 * (Q[i] + R.uniform(-.2, .15))))), total=5))
    for c in CO:
        for k, t in enumerate(["Lecture 1 - Introduction", "Lecture 2 - Core Concepts"]):
            fn = f"demo_{c.code}_L{k + 1}.txt"; open(os.path.join(UP, fn), "w").write(f"{c.name}\n{t}\n\nDemo course material for presentation.\n"); db.session.add(Material(course_id=c.id, title=f"{c.code} {t}", file=fn))
    for dn, c, t, day in [(0, "CS101", "09:00", "2027-01-05"), (1, "CS201", "14:00", "2027-01-06"), (2, "CS301", "09:00", "2027-01-08"), (3, "MT101", "14:00", "2027-01-11"), (4, "CS310", "09:00", "2027-01-13"), (5, "CS330", "14:00", "2027-01-14"), (6, "EN101", "09:00", "2027-01-18"), (7, "PH101", "14:00", "2027-01-20")]:
        db.session.add(Exam(course_id=cid[c], date=day, time=t, room=["Hall A", "Hall B", "Lab 2", "Room 12"][dn % 4]))
    for text, who, m in [("Final exam datesheet has been published", "Dr. Naveed", 60), ("University will remain closed on 25 December", "System Admin", 300), ("Bus route timings updated for the winter schedule", "System Admin", 1500), ("Fee submission last date is 20 December", "System Admin", 2800), ("CS201 quiz 1 is now available", "Dr. Ahmed", 90), ("Welcome to the University of Gujrat LMS", "System Admin", 5000)]:
        db.session.add(Notice(text=text, by=who, at=now - td(minutes=m)))
    for a, b, text, m in [("student", "teacher", "Sir, can the Linked List assignment deadline be extended?", 200), ("teacher", "student", "Yes, you have two more days. Submit by Friday.", 180), ("student", "fatima", "Madam, where can I find the ER diagram notes?", 120), ("fatima", "student", "Check the Materials page for CS301.", 100), ("sara", "teacher", "Thank you for the quiz feedback, sir.", 60), ("hod", "teacher", "Please submit the mid-term results by Monday.", 45), ("teacher", "hod", "Sure sir, marks will be uploaded tomorrow.", 30)]:
        db.session.add(Message(sender_id=by[a].id, to_id=by[b].id, body=text, at=now - td(minutes=m)))
    for t, reason, s in [("teacher", "Attending a conference in Lahore", "Pending"), ("fatima", "Medical appointment", "Approved"), ("imran", "Family function", "Pending"), ("saima", "Personal work", "Rejected")]:
        db.session.add(Leave(teacher_id=by[t].id, reason=reason, status=s))
    db.session.commit()
@app.route("/settings")
@need()
def settings():
    h = '<div class="card"><h3>Appearance</h3><p>Choose how the portal looks on this device. Your choice is remembered.</p><p><button class="b" onclick="setTheme(\'light\')">Light theme</button> <button class="b" onclick="setTheme(\'dark\')">Dark theme</button></p></div>'
    if me().role == "admin": h += '<div class="card"><h3>Demo data</h3><p>Reset the whole database back to the original demo data. All changes will be lost.</p><form method="post" action="/settings/reset" onsubmit="return confirm(\'Reset ALL data to the demo data?\')"><button class="b r">Reset demo data</button></form></div>'
    return page("Settings", html=h)
@app.post("/settings/reset")
@need("admin")
def reset(): db.drop_all(); db.create_all(); seed(); session.clear(); return redirect("/login")
with app.app_context(): db.create_all(); seed()
if __name__ == "__main__": app.run(debug=True)
