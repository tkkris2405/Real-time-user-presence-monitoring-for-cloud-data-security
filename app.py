# ================= IMPORTS =================
import cv2
import os
import time
import numpy as np
import secrets
import smtplib
from email.mime.text import MIMEText
from supabase import create_client

from flask import Flask, render_template, request, redirect, flash, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps


# ================= SUPABASE CONFIG =================
SUPABASE_URL = "https://koioehekrqzupvqmkkwm.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImtvaW9laGVrcnF6dXB2cW1ra3dtIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzEyNDg4NjUsImV4cCI6MjA4NjgyNDg2NX0.kVdCCerRwSun3ZoMNUMMnVyh3fst6Hk_R2EEcyCXs8s"  # <-- PUT YOUR REAL ANON KEY HERE

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

# ================= OTP EMAIL FUNCTION =================

def send_otp_email(user_email, otp):

    sender_email = "tkkrishna2405@gmail.com"
    sender_password = "ohgn fpeg uria tkjm"

    subject = "Secure Cloud File OTP Verification"
    body = f"Your OTP to continue access is: {otp}"

    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = sender_email
    msg["To"] = user_email

    try:
        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()
        server.login(sender_email, sender_password)
        server.sendmail(sender_email, user_email, msg.as_string())
        server.quit()
    except Exception as e:
        print("Email error:", e)


# ================= PATH SETUP =================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FACE_DIR = os.path.join(BASE_DIR, "faces")
PRIVATE_CLOUD = os.path.join(BASE_DIR, "private_cloud")

if not os.path.exists(FACE_DIR):
    os.mkdir(FACE_DIR)

if not os.path.exists(PRIVATE_CLOUD):
    os.mkdir(PRIVATE_CLOUD)


# ================= FLASK APP =================
app = Flask(__name__)
app.secret_key = "invisible_guard_secret"

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///database.db"
db = SQLAlchemy(app)


# ================= DATABASE MODEL =================
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    email = db.Column(db.String(100), unique=True)
    password = db.Column(db.String(200))


# ================= LOGIN REQUIRED =================
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            return redirect("/login")

        if time.time() - session.get("last_activity", 0) > 300:
            session.clear()
            return redirect("/login")

        session["last_activity"] = time.time()
        return f(*args, **kwargs)
    return decorated_function


# ================= FACE REGISTRATION =================
def register_face(user_id):
    face_cascade = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    )

    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    samples = []
    labels = []

    while len(samples) < 30:
        ret, frame = cap.read()
        if not ret:
            continue

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, 1.3, 5)

        for (x, y, w, h) in faces:
            face = gray[y:y+h, x:x+w]
            face = cv2.resize(face, (200, 200))

            samples.append(face)
            labels.append(user_id)

        cv2.imshow("Register Face", frame)
        cv2.waitKey(1)

    cap.release()
    cv2.destroyAllWindows()

    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.train(samples, np.array(labels))
    recognizer.save(os.path.join(FACE_DIR, f"{user_id}.yml"))


# ================= FACE VERIFICATION =================
def verify_face_match(user_id):
    model_path = os.path.join(FACE_DIR, f"{user_id}.yml")

    if not os.path.exists(model_path):
        return False

    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.read(model_path)

    face_cascade = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    )

    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    start_time = time.time()

    while time.time() - start_time < 8:
        ret, frame = cap.read()
        if not ret:
            continue

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, 1.3, 5)

        for (x, y, w, h) in faces:
            face = gray[y:y+h, x:x+w]
            face = cv2.resize(face, (200, 200))

            label, confidence = recognizer.predict(face)

            if label == user_id and confidence < 65:
                cap.release()
                cv2.destroyAllWindows()
                return True

    cap.release()
    cv2.destroyAllWindows()
    return False


# ================= ROUTES =================

@app.route("/", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        user = User(
            name=request.form["name"],
            email=request.form["email"],
            password=generate_password_hash(request.form["password"])
        )
        db.session.add(user)
        db.session.commit()
        flash("Registration successful! Please login.")
        return redirect("/login")
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = User.query.filter_by(email=request.form["email"]).first()
        if user and check_password_hash(user.password, request.form["password"]):
            session["user_id"] = user.id
            session["user_name"] = user.name
            session["last_activity"] = time.time()
            return redirect("/face-verification")
        flash("Invalid credentials")
    return render_template("login.html")


@app.route("/face-verification")
@login_required
def face_verification():
    return render_template("face_verification.html")


@app.route("/capture-face")
@login_required
def capture_face():
    register_face(session["user_id"])
    return redirect("/face-verification")


@app.route("/verify-face")
@login_required
def verify_face():
    if verify_face_match(session["user_id"]):

        token = secrets.token_urlsafe(16)
        session["secure_token"] = token
        session["token_expiry"] = time.time() + 30  # 30 seconds

        secure_link = f"/secure-file?token={token}"
        return render_template("temp_link.html", link=secure_link)

    flash("Face verification failed")
    return redirect("/face-verification")


@app.route("/secure-file")
@login_required
def secure_file():

    token = request.args.get("token")
    session_token = session.get("secure_token")
    expiry = session.get("token_expiry")

    if not token or token != session_token:
        return "Unauthorized access", 403

    if not expiry or time.time() > expiry:
        return "Link expired. Please verify face again.", 403

    # Generate signed URL (30 seconds)
    response = supabase.storage.from_("private-files").create_signed_url(
    "secret.txt",
    30
    )

    if response.get("error"):
      return str(response["error"])

    signed_url = response.get("signedURL")

    return render_template("cloud_view.html", file_url=signed_url)

@app.route("/recheck-face")
@login_required
def recheck_face():

    if verify_face_match(session["user_id"]):
        return {"status": "ok"}

    else:

        # Generate OTP
        otp = str(secrets.randbelow(999999)).zfill(6)
        session["otp"] = otp

        # Get user email
        user = User.query.get(session["user_id"])

        # Send email
        send_otp_email(user.email, otp)

        return {"status": "otp"}
    
@app.route("/verify-otp", methods=["POST"])
@login_required
def verify_otp():

    entered_otp = request.form["otp"]

    if entered_otp == session.get("otp"):

        # create new token
        token = secrets.token_urlsafe(16)

        # store token
        session["secure_token"] = token
        session["token_expiry"] = time.time() + 30

        # redirect to secure file
        return redirect(f"/secure-file?token={token}")

    else:
        flash("Invalid OTP")
        return redirect("/face-verification")


   

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

@app.route("/check-files")
def check_files():
    try:
        files = supabase.storage.from_("private-files").list()
        return str(files)
    except Exception as e:
        return str(e)

# ================= SAFE API ROUTES =================

@app.route("/api/login", methods=["POST"])
def api_login():

    data = request.json
    user = User.query.filter_by(email=data["email"]).first()

    if user and check_password_hash(user.password, data["password"]):
        return {"status": "success"}
    return {"status": "fail"}


@app.route("/api/register", methods=["POST"])
def api_register():

    data = request.json

    user = User(
        name=data["name"],
        email=data["email"],
        password=generate_password_hash(data["password"])
    )

    db.session.add(user)
    db.session.commit()

    return {"status": "success"}


@app.route("/api/verify-face")
@login_required
def api_verify_face():

    if verify_face_match(session["user_id"]):
        return {"status": "success"}

    return {"status": "fail"}


@app.route("/api/send-otp")
@login_required
def api_send_otp():

    otp = str(secrets.randbelow(999999)).zfill(6)
    session["otp"] = otp

    user = User.query.get(session["user_id"])
    send_otp_email(user.email, otp)

    return {"status": "otp_sent"}


@app.route("/api/secure-file")
@login_required
def api_secure_file():

    response = supabase.storage.from_("private-files").create_signed_url(
        "secret.txt", 30
    )

    return {"file_url": response.get("signedURL")}



# ================= RUN =================
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)
