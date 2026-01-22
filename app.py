from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
import os
import pickle
from datetime import datetime

app = Flask(__name__)
app.secret_key = "supersecretkey"

DB_FILE = 'patients.db'
ML_MODELS_PATH = 'ml_models'  # models optional

def get_db_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

# Ensure tables exist and default admin user
def ensure_db():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS patients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            age INTEGER NOT NULL,
            gender TEXT NOT NULL,
            city TEXT,
            reason TEXT,
            admitted INTEGER DEFAULT 0,
            room TEXT,
            admit_date TEXT
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS bills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            created_at TEXT,
            FOREIGN KEY(patient_id) REFERENCES patients(id)
        )
    ''')
    # default admin
    c.execute("INSERT OR IGNORE INTO users (username,password) VALUES (?,?)", ('admin','admin'))
    conn.commit()
    conn.close()

ensure_db()

# ---------------- AUTH ----------------
@app.route('/')
def home():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username','').strip()
        password = request.form.get('password','').strip()
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE username=? AND password=?', (username, password)).fetchone()
        conn.close()
        if user:
            # simple session-less flow: redirect to dashboard
            return redirect(url_for('dashboard'))
        else:
            flash("Invalid username or password")
            return redirect(url_for('login'))
    return render_template('login.html')

@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username','').strip()
        password = request.form.get('password','').strip()
        if not username or not password:
            flash("Provide username and password")
            return redirect(url_for('register'))
        try:
            conn = get_db_connection()
            conn.execute('INSERT INTO users (username,password) VALUES (?,?)', (username, password))
            conn.commit()
            conn.close()
            flash("Registered successfully. Please login.")
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash("Username already exists")
            return redirect(url_for('register'))
    return render_template('register.html')

@app.route('/logout')
def logout():
    flash("Logged out")
    return redirect(url_for('login'))

# ---------------- DASHBOARD ----------------
@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html')

# ---------------- PATIENTS ----------------
@app.route('/add_patient', methods=['GET','POST'])
def add_patient():
    if request.method == 'POST':
        name = request.form.get('name','').strip()
        age = int(request.form.get('age','0') or 0)
        gender = request.form.get('gender','').strip()
        city = request.form.get('city','').strip()
        reason = request.form.get('reason','').strip()
        admitted = int(request.form.get('admitted', 0))
        room = request.form.get('room','').strip()
        admit_date = request.form.get('admit_date','').strip()
        conn = get_db_connection()
        conn.execute('''
            INSERT INTO patients (name, age, gender, city, reason, admitted, room, admit_date)
            VALUES (?,?,?,?,?,?,?,?)
        ''', (name, age, gender, city, reason, admitted, room, admit_date))
        conn.commit()
        conn.close()
        flash("Patient added")
        return redirect(url_for('view_patients'))
    return render_template('add_patient.html')

@app.route('/view_patients')
def view_patients():
    conn = get_db_connection()
    patients = conn.execute('SELECT * FROM patients').fetchall()
    conn.close()
    return render_template('view_patients.html', patients=patients)

@app.route('/modify_patient/<int:id>', methods=['GET','POST'])
def modify_patient(id):
    conn = get_db_connection()
    patient = conn.execute('SELECT * FROM patients WHERE id=?', (id,)).fetchone()
    if not patient:
        conn.close()
        flash("Patient not found")
        return redirect(url_for('view_patients'))

    if request.method == 'POST':
        name = request.form.get('name','').strip()
        age = int(request.form.get('age','0') or 0)
        gender = request.form.get('gender','').strip()
        city = request.form.get('city','').strip()
        reason = request.form.get('reason','').strip()
        admitted = int(request.form.get('admitted', 0))
        room = request.form.get('room','').strip()
        admit_date = request.form.get('admit_date','').strip()
        conn.execute('''
            UPDATE patients SET name=?, age=?, gender=?, city=?, reason=?, admitted=?, room=?, admit_date=? WHERE id=?
        ''', (name, age, gender, city, reason, admitted, room, admit_date, id))
        conn.commit()
        conn.close()
        flash("Patient updated")
        return redirect(url_for('view_patients'))

    conn.close()
    return render_template('modify_patient.html', patient=patient)

@app.route('/delete_patient/<int:id>')
def delete_patient(id):
    conn = get_db_connection()
    conn.execute('DELETE FROM patients WHERE id=?', (id,))
    conn.commit()
    conn.close()
    flash("Patient deleted")
    return redirect(url_for('view_patients'))

# ---------------- BILLING ----------------
# page where user can create a custom bill (select patient, enter amount)
@app.route('/generate_bill', methods=['GET','POST'])
def generate_bill_page():
    conn = get_db_connection()
    patients = conn.execute('SELECT id, name FROM patients').fetchall()
    conn.close()
    if request.method == 'POST':
        patient_id = int(request.form.get('patient_id', 0))
        amount = float(request.form.get('amount', 0))
        created_at = datetime.now().isoformat()
        conn = get_db_connection()
        conn.execute('INSERT INTO bills (patient_id, amount, created_at) VALUES (?,?,?)', (patient_id, amount, created_at))
        conn.commit()
        conn.close()
        flash("Bill created")
        return redirect(url_for('view_bills'))
    return render_template('generate_bill.html', patients=patients)

@app.route('/view_bills')
def view_bills():
    conn = get_db_connection()
    bills = conn.execute('''
        SELECT b.id, b.patient_id, p.name, b.amount, b.created_at
        FROM bills b JOIN patients p ON b.patient_id = p.id
        ORDER BY b.id DESC
    ''').fetchall()
    conn.close()
    return render_template('view_bills.html', bills=bills)

# ---------------- DISEASE PREDICTION ----------------
# Every disease has exactly 5 features to send to model (to avoid mismatch)
SYMPTOMS = {
    'migraine': ['headache','nausea','light_sensitivity','sound_sensitivity','aura'],
    'stroke':   ['face_droop','arm_weakness','speech_difficulty','vision_loss','loss_of_balance'],
    'parkinson':['tremor','stiffness','slow_movement','impaired_balance','voice_change']
}

@app.route('/disease/<disease_name>', methods=['GET','POST'])
def disease(disease_name):
    disease_name = disease_name.lower()
    if disease_name not in SYMPTOMS:
        flash("Unknown disease")
        return redirect(url_for('dashboard'))

    symptoms = SYMPTOMS[disease_name]
    result = None
    model_message = None

    if request.method == 'POST':
        # collect binary symptom inputs (0/1) safely
        try:
            data = [int(request.form.get(sym, 0)) for sym in symptoms]
        except ValueError:
            flash("Symptom values must be 0 or 1")
            return render_template(f"{disease_name}.html", symptoms=symptoms, result=None, model_message=None)

        model_path = os.path.join(ML_MODELS_PATH, f"{disease_name}_model.pkl")
        if os.path.exists(model_path):
            try:
                with open(model_path, 'rb') as f:
                    model = pickle.load(f)
                # ensure model input dimension matches (best-effort)
                # model expects same number of features; predict will raise error if not
                result = model.predict([data])[0]
            except Exception as e:
                model_message = f"Model error: {str(e)}"
        else:
            model_message = "Model not found"

    return render_template(f"{disease_name}.html", symptoms=symptoms, result=result, model_message=model_message)

# ---------------- RUN ----------------
if __name__ == '__main__':
    app.run(debug=True)
