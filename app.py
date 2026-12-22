import os, io, csv, sqlite3
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, Response
from werkzeug.security import generate_password_hash, check_password_hash
from model import train_model, predict_cost, DATA_PATH

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key-before-deployment")
DB_PATH = os.path.join(os.path.dirname(__file__), "data", "app.db")

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL, password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user', created_at TEXT NOT NULL)""")
        con.execute("""CREATE TABLE IF NOT EXISTS activity(
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
            event TEXT NOT NULL, details TEXT, created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id))""")
        con.execute("""CREATE TABLE IF NOT EXISTS predictions(
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
            age INTEGER, sex TEXT, bmi REAL, children INTEGER,
            smoker TEXT, region TEXT, estimate REAL, created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id))""")
        admin = con.execute("SELECT id FROM users WHERE email=?", ("admin@insightcare.local",)).fetchone()
        if not admin:
            con.execute("INSERT INTO users(name,email,password,role,created_at) VALUES(?,?,?,?,?)",
                ("Admin", "admin@insightcare.local", generate_password_hash("Admin@123"), "admin", datetime.now().isoformat(timespec="seconds")))

def log_event(user_id, event, details=""):
    with db() as con:
        con.execute("INSERT INTO activity(user_id,event,details,created_at) VALUES(?,?,?,?)",
                    (user_id, event, details, datetime.now().isoformat(timespec="seconds")))

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please sign in to continue.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped

def admin_required(fn):
    @wraps(fn)
    @login_required
    def wrapped(*args, **kwargs):
        if session.get("role") != "admin":
            flash("Admin access is required.", "danger")
            return redirect(url_for("dashboard"))
        return fn(*args, **kwargs)
    return wrapped

@app.context_processor
def inject_user():
    return {"current_user": session.get("name"), "current_role": session.get("role")}

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name","").strip()
        email = request.form.get("email","").strip().lower()
        password = request.form.get("password","")
        if not name or not email or len(password) < 8:
            flash("Enter your name and email, and use a password with at least 8 characters.", "warning")
        else:
            try:
                with db() as con:
                    con.execute("INSERT INTO users(name,email,password,role,created_at) VALUES(?,?,?,?,?)",
                        (name,email,generate_password_hash(password),"user",datetime.now().isoformat(timespec="seconds")))
                flash("Account created. You can sign in now.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("That email is already registered.", "danger")
    return render_template("register.html")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        email=request.form.get("email","").strip().lower()
        password=request.form.get("password","")
        with db() as con:
            user=con.execute("SELECT * FROM users WHERE email=?",(email,)).fetchone()
        if user and check_password_hash(user["password"],password):
            session.clear()
            session.update(user_id=user["id"],name=user["name"],role=user["role"])
            log_event(user["id"],"Signed in")
            return redirect(url_for("admin_dashboard" if user["role"]=="admin" else "dashboard"))
        flash("Email or password wasn't recognised.", "danger")
    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    log_event(session["user_id"],"Signed out")
    session.clear()
    return redirect(url_for("index"))

@app.route("/dashboard")
@login_required
def dashboard():
    with db() as con:
        recent=con.execute("SELECT * FROM predictions WHERE user_id=? ORDER BY id DESC LIMIT 5",(session["user_id"],)).fetchall()
        count=con.execute("SELECT COUNT(*) n FROM predictions WHERE user_id=?",(session["user_id"],)).fetchone()["n"]
    return render_template("dashboard.html", recent=recent, count=count)

@app.route("/predict", methods=["GET","POST"])
@login_required
def predict():
    result=None
    if request.method=="POST":
        try:
            age=int(request.form["age"]); bmi=float(request.form["bmi"])
            children=int(request.form["children"])
            sex=request.form["sex"]; smoker=request.form["smoker"]; region=request.form["region"]
            if not 18 <= age <= 100 or not 12 <= bmi <= 60 or not 0 <= children <= 10:
                raise ValueError("Please check the values and try again.")
            if sex not in ("female","male") or smoker not in ("yes","no") or region not in ("northeast","northwest","southeast","southwest"):
                raise ValueError("Please choose valid options.")
            result=predict_cost(age,sex,bmi,children,smoker,region)
            with db() as con:
                con.execute("""INSERT INTO predictions(user_id,age,sex,bmi,children,smoker,region,estimate,created_at)
                    VALUES(?,?,?,?,?,?,?,?,?)""",(session["user_id"],age,sex,bmi,children,smoker,region,result,datetime.now().isoformat(timespec="seconds")))
            log_event(session["user_id"],"Generated estimate",f"Estimated annual cost: ${result:,.0f}")
            flash("Your estimate is ready.", "success")
        except (ValueError,KeyError) as e:
            flash(str(e) or "Please enter valid details.", "danger")
    return render_template("predict.html", result=result)

@app.route("/history")
@login_required
def history():
    with db() as con:
        rows=con.execute("SELECT * FROM predictions WHERE user_id=? ORDER BY id DESC",(session["user_id"],)).fetchall()
    return render_template("history.html", rows=rows)

@app.route("/admin")
@admin_required
def admin_dashboard():
    with db() as con:
        users=con.execute("SELECT COUNT(*) n FROM users WHERE role='user'").fetchone()["n"]
        predictions=con.execute("SELECT COUNT(*) n FROM predictions").fetchone()["n"]
        avg=con.execute("SELECT AVG(estimate) n FROM predictions").fetchone()["n"] or 0
        latest=con.execute("""SELECT p.*,u.name,u.email FROM predictions p LEFT JOIN users u ON p.user_id=u.id
                              ORDER BY p.id DESC LIMIT 8""").fetchall()
        activities=con.execute("""SELECT a.*,u.name FROM activity a LEFT JOIN users u ON a.user_id=u.id
                                  ORDER BY a.id DESC LIMIT 12""").fetchall()
        distribution=con.execute("SELECT smoker,COUNT(*) n FROM predictions GROUP BY smoker").fetchall()
    return render_template("admin.html",users=users,predictions=predictions,avg=avg,latest=latest,activities=activities,distribution=distribution)

@app.route("/admin/dataset", methods=["GET","POST"])
@admin_required
def dataset():
    message=None
    if request.method=="POST":
        uploaded=request.files.get("dataset")
        if not uploaded or not uploaded.filename.lower().endswith(".csv"):
            flash("Choose a CSV file.", "warning")
        else:
            try:
                raw=uploaded.stream.read().decode("utf-8-sig")
                reader=csv.DictReader(io.StringIO(raw))
                required={"age","sex","bmi","children","smoker","region","charges"}
                if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
                    raise ValueError("CSV must contain: age, sex, bmi, children, smoker, region, charges.")
                rows=list(reader)
                if len(rows)<20: raise ValueError("Please upload at least 20 data rows.")
                clean=[]
                for r in rows:
                    age=int(r["age"]); bmi=float(r["bmi"]); children=int(r["children"]); charges=float(r["charges"])
                    if not (18<=age<=100 and 12<=bmi<=60 and 0<=children<=10 and charges>=0): raise ValueError("A row contains values outside the accepted range.")
                    clean.append([age,r["sex"].lower(),bmi,children,r["smoker"].lower(),r["region"].lower(),charges])
                with open(DATA_PATH,"w",newline="",encoding="utf-8") as f:
                    w=csv.writer(f); w.writerow(["age","sex","bmi","children","smoker","region","charges"]); w.writerows(clean)
                train_model()
                log_event(session["user_id"],"Replaced training dataset",f"{len(clean)} rows")
                flash(f"Dataset updated and model retrained with {len(clean)} rows.", "success")
            except Exception as e:
                flash(f"Upload failed: {e}", "danger")
    with open(DATA_PATH,encoding="utf-8") as f: rows=sum(1 for _ in f)-1
    return render_template("dataset.html", rows=rows)

@app.route("/admin/reports")
@admin_required
def reports():
    with db() as con:
        by_region=con.execute("SELECT region,COUNT(*) n,AVG(estimate) avg FROM predictions GROUP BY region ORDER BY region").fetchall()
        by_month=con.execute("""SELECT substr(created_at,1,7) month,COUNT(*) n,AVG(estimate) avg
                                FROM predictions GROUP BY substr(created_at,1,7) ORDER BY month""").fetchall()
        top=con.execute("""SELECT u.name,u.email,COUNT(p.id) n FROM users u LEFT JOIN predictions p ON u.id=p.user_id
                           WHERE u.role='user' GROUP BY u.id ORDER BY n DESC LIMIT 5""").fetchall()
    return render_template("reports.html",by_region=by_region,by_month=by_month,top=top)

@app.route("/admin/export")
@admin_required
def export():
    with db() as con:
        rows=con.execute("""SELECT p.id,u.name,u.email,p.age,p.sex,p.bmi,p.children,p.smoker,p.region,p.estimate,p.created_at
                            FROM predictions p LEFT JOIN users u ON p.user_id=u.id ORDER BY p.id""").fetchall()
    out=io.StringIO(); writer=csv.writer(out)
    writer.writerow(["id","user","email","age","sex","bmi","children","smoker","region","estimate","created_at"])
    for r in rows: writer.writerow(list(r))
    return Response(out.getvalue(),mimetype="text/csv",headers={"Content-Disposition":"attachment; filename=prediction-report.csv"})

if __name__=="__main__":
    init_db()
    if not os.path.exists(DATA_PATH): train_model()
    app.run(debug=True)
