from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import sqlite3
from datetime import datetime, timedelta
import hashlib
import os

app = Flask(__name__)
app.secret_key = 'hospital_management_secret_key_2024'

# Database initialization
def init_db():
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    
    # Create tables
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS doctors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            specialization TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            contact TEXT,
            availability TEXT DEFAULT 'Available',
            status TEXT DEFAULT 'Active'
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS patients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            contact TEXT,
            age INTEGER,
            gender TEXT,
            address TEXT,
            status TEXT DEFAULT 'Active'
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER,
            doctor_id INTEGER,
            date TEXT NOT NULL,
            time TEXT NOT NULL,
            status TEXT DEFAULT 'Scheduled',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (patient_id) REFERENCES patients (id),
            FOREIGN KEY (doctor_id) REFERENCES doctors (id)
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS treatments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            appointment_id INTEGER,
            diagnosis TEXT,
            prescription TEXT,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (appointment_id) REFERENCES appointments (id)
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS departments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT
        )
    ''')
    
    # Insert sample data
    cursor.execute("SELECT COUNT(*) FROM departments")
    if cursor.fetchone()[0] == 0:
        departments = [
            ('Cardiology', 'Heart and cardiovascular system'),
            ('Neurology', 'Brain and nervous system'),
            ('Orthopedics', 'Bones and joints'),
            ('Pediatrics', 'Children healthcare'),
            ('General Medicine', 'General medical care')
        ]
        cursor.executemany("INSERT INTO departments (name, description) VALUES (?, ?)", departments)
    
    # Insert sample doctor
    cursor.execute("SELECT COUNT(*) FROM doctors")
    if cursor.fetchone()[0] == 0:
        sample_doctor = ('Dr. John Smith', 'Cardiology', 'doctor@hospital.com', 
                        hash_password('doctor123'), '1234567890')
        cursor.execute("INSERT INTO doctors (name, specialization, email, password, contact) VALUES (?, ?, ?, ?, ?)", 
                      sample_doctor)
    
    conn.commit()
    conn.close()

def hash_password(password):
    return hashlib.md5(password.encode()).hexdigest()

# Routes
@app.route('/')
def index():
    if 'admin' in session:
        return redirect(url_for('admin_dashboard'))
    elif 'user_id' in session and session['role'] == 'doctor':
        return redirect(url_for('doctor_dashboard'))
    elif 'user_id' in session and session['role'] == 'patient':
        return redirect(url_for('patient_dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        role = request.form['role']
        email = request.form['email']
        password = request.form['password']
        
        # Admin login (hardcoded)
        if role == 'admin' and email == 'admin' and password == 'admin':
            session['admin'] = True
            session['username'] = 'Admin'
            flash('Welcome Admin!')
            return redirect(url_for('admin_dashboard'))
        
        # Doctor/Patient login
        conn = sqlite3.connect('hospital.db')
        cursor = conn.cursor()
        
        if role == 'doctor':
            cursor.execute("SELECT * FROM doctors WHERE email = ? AND password = ? AND status = 'Active'", 
                         (email, hash_password(password)))
        elif role == 'patient':
            cursor.execute("SELECT * FROM patients WHERE email = ? AND password = ? AND status = 'Active'", 
                         (email, hash_password(password)))
        
        user = cursor.fetchone()
        conn.close()
        
        if user:
            session['user_id'] = user[0]
            session['username'] = user[1]
            session['role'] = role
            flash(f'Welcome {user[1]}!')
            return redirect(url_for(f'{role}_dashboard'))
        else:
            flash('Invalid credentials!')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        try:
            conn = sqlite3.connect('hospital.db')
            cursor = conn.cursor()
            
            # Check if email exists
            cursor.execute("SELECT email FROM patients WHERE email = ?", (request.form['email'],))
            if cursor.fetchone():
                flash('Email already registered!')
                return render_template('register.html')
            
            # Insert new patient
            cursor.execute('''
                INSERT INTO patients (name, email, password, contact, age, gender, address)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                request.form['name'],
                request.form['email'],
                hash_password(request.form['password']),
                request.form['contact'],
                request.form['age'],
                request.form['gender'],
                request.form['address']
            ))
            
            conn.commit()
            conn.close()
            flash('Registration successful! Please login.')
            return redirect(url_for('login'))
        except Exception as e:
            flash('Registration failed!')
    
    return render_template('register.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully!')
    return redirect(url_for('login'))

# Admin Routes
@app.route('/admin/dashboard')
def admin_dashboard():
    if 'admin' not in session:
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    
    # Get statistics
    cursor.execute("SELECT COUNT(*) FROM doctors")
    doctors_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM patients")
    patients_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM appointments")
    appointments_count = cursor.fetchone()[0]
    
    # Get recent appointments
    cursor.execute('''
        SELECT a.id, p.name, d.name, a.date, a.time, a.status
        FROM appointments a
        JOIN patients p ON a.patient_id = p.id
        JOIN doctors d ON a.doctor_id = d.id
        ORDER BY a.created_at DESC LIMIT 5
    ''')
    recent_appointments = cursor.fetchall()
    
    conn.close()
    
    stats = {
        'doctors': doctors_count,
        'patients': patients_count,
        'appointments': appointments_count
    }
    
    return render_template('admin_dashboard.html', stats=stats, recent_appointments=recent_appointments)

@app.route('/admin/doctors')
def admin_doctors():
    if 'admin' not in session:
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM doctors ORDER BY name")
    doctors = cursor.fetchall()
    conn.close()
    
    return render_template('admin_doctors.html', doctors=doctors)

@app.route('/admin/doctors/add', methods=['GET', 'POST'])
def admin_add_doctor():
    if 'admin' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        try:
            conn = sqlite3.connect('hospital.db')
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO doctors (name, specialization, email, password, contact)
                VALUES (?, ?, ?, ?, ?)
            ''', (
                request.form['name'],
                request.form['specialization'],
                request.form['email'],
                hash_password(request.form['password']),
                request.form['contact']
            ))
            
            conn.commit()
            conn.close()
            flash('Doctor added successfully!')
            return redirect(url_for('admin_doctors'))
        except Exception as e:
            flash('Failed to add doctor!')
    
    return render_template('admin_add_doctor.html')

@app.route('/admin/patients')
def admin_patients():
    if 'admin' not in session:
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM patients ORDER BY name")
    patients = cursor.fetchall()
    conn.close()
    
    return render_template('admin_patients.html', patients=patients)

@app.route('/admin/appointments')
def admin_appointments():
    if 'admin' not in session:
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    cursor.execute('''
        SELECT a.id, p.name, d.name, a.date, a.time, a.status
        FROM appointments a
        JOIN patients p ON a.patient_id = p.id
        JOIN doctors d ON a.doctor_id = d.id
        ORDER BY a.date DESC, a.time DESC
    ''')
    appointments = cursor.fetchall()
    conn.close()
    
    return render_template('admin_appointments.html', appointments=appointments)

# Doctor Routes
@app.route('/doctor/dashboard')
def doctor_dashboard():
    if 'user_id' not in session or session['role'] != 'doctor':
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    
    # Get doctor info
    cursor.execute("SELECT * FROM doctors WHERE id = ?", (session['user_id'],))
    doctor = cursor.fetchone()
    
    # Get statistics
    today = datetime.now().strftime('%Y-%m-%d')
    cursor.execute("SELECT COUNT(*) FROM appointments WHERE doctor_id = ? AND date = ?", 
                  (session['user_id'], today))
    today_appointments_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM appointments WHERE doctor_id = ?", (session['user_id'],))
    total_appointments = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(DISTINCT patient_id) FROM appointments WHERE doctor_id = ?", (session['user_id'],))
    total_patients = cursor.fetchone()[0]
    
    # Get today's appointments
    cursor.execute('''
        SELECT a.id, p.name, d.name, a.date, a.time, a.status
        FROM appointments a
        JOIN patients p ON a.patient_id = p.id
        JOIN doctors d ON a.doctor_id = d.id
        WHERE a.doctor_id = ? AND a.date = ?
        ORDER BY a.time
    ''', (session['user_id'], today))
    today_appointments = cursor.fetchall()
    
    conn.close()
    
    stats = {
        'today_appointments': today_appointments_count,
        'total_appointments': total_appointments,
        'total_patients': total_patients
    }
    
    doctor_info = {
        'id': doctor[0],
        'name': doctor[1],
        'specialization': doctor[2]
    }
    
    return render_template('doctor_dashboard.html', doctor=doctor_info, stats=stats, today_appointments=today_appointments)

@app.route('/doctor/appointments')
def doctor_appointments():
    if 'user_id' not in session or session['role'] != 'doctor':
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    cursor.execute('''
        SELECT a.id, p.name, a.date, a.time, a.status, p.contact
        FROM appointments a
        JOIN patients p ON a.patient_id = p.id
        WHERE a.doctor_id = ?
        ORDER BY a.date DESC, a.time
    ''', (session['user_id'],))
    appointments = cursor.fetchall()
    conn.close()
    
    return render_template('doctor_appointments.html', appointments=appointments)

@app.route('/doctor/appointment/<int:appointment_id>', methods=['GET', 'POST'])
def doctor_appointment_detail(appointment_id):
    if 'user_id' not in session or session['role'] != 'doctor':
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    
    if request.method == 'POST':
        # Update appointment status
        if 'status' in request.form:
            cursor.execute("UPDATE appointments SET status = ? WHERE id = ? AND doctor_id = ?",
                         (request.form['status'], appointment_id, session['user_id']))
        
        # Add or update treatment
        if 'diagnosis' in request.form:
            # Check if treatment already exists
            cursor.execute("SELECT id FROM treatments WHERE appointment_id = ?", (appointment_id,))
            existing_treatment = cursor.fetchone()
            
            if existing_treatment:
                # Update existing treatment
                cursor.execute('''
                    UPDATE treatments SET diagnosis = ?, prescription = ?, notes = ?, created_at = CURRENT_TIMESTAMP
                    WHERE appointment_id = ?
                ''', (request.form['diagnosis'], request.form['prescription'], 
                      request.form['notes'], appointment_id))
            else:
                # Insert new treatment
                cursor.execute('''
                    INSERT INTO treatments (appointment_id, diagnosis, prescription, notes)
                    VALUES (?, ?, ?, ?)
                ''', (appointment_id, request.form['diagnosis'], 
                      request.form['prescription'], request.form['notes']))
        
        conn.commit()
        flash('Appointment updated successfully!')
    
    # Get appointment details
    cursor.execute('''
        SELECT a.*, p.name, p.email, p.contact, p.age, p.gender, p.address
        FROM appointments a
        JOIN patients p ON a.patient_id = p.id
        WHERE a.id = ? AND a.doctor_id = ?
    ''', (appointment_id, session['user_id']))
    appointment = cursor.fetchone()
    
    if not appointment:
        flash('Appointment not found!')
        return redirect(url_for('doctor_appointments'))
    
    # Get current treatment details
    cursor.execute("SELECT * FROM treatments WHERE appointment_id = ?", (appointment_id,))
    treatment = cursor.fetchone()
    
    # Get patient's appointment history with this doctor
    cursor.execute('''
        SELECT a.id, a.date, a.time, a.status, t.diagnosis, t.prescription, t.notes, t.created_at
        FROM appointments a
        LEFT JOIN treatments t ON a.id = t.appointment_id
        WHERE a.patient_id = ? AND a.doctor_id = ? AND a.id != ?
        ORDER BY a.date DESC, a.time DESC
    ''', (appointment[1], session['user_id'], appointment_id))
    patient_history = cursor.fetchall()
    
    # Get all patient's treatments from any doctor
    cursor.execute('''
        SELECT a.date, d.name as doctor_name, t.diagnosis, t.prescription, t.notes, t.created_at
        FROM treatments t
        JOIN appointments a ON t.appointment_id = a.id
        JOIN doctors d ON a.doctor_id = d.id
        WHERE a.patient_id = ?
        ORDER BY t.created_at DESC
        LIMIT 10
    ''', (appointment[1],))
    all_treatments = cursor.fetchall()
    
    conn.close()
    
    return render_template('doctor_appointment_detail.html', 
                         appointment=appointment, 
                         treatment=treatment,
                         patient_history=patient_history,
                         all_treatments=all_treatments)

@app.route('/doctor/patient-history/<int:patient_id>')
def doctor_patient_history(patient_id):
    if 'user_id' not in session or session['role'] != 'doctor':
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    
    # Get patient info
    cursor.execute("SELECT * FROM patients WHERE id = ?", (patient_id,))
    patient = cursor.fetchone()
    
    # Get all appointments with this doctor
    cursor.execute('''
        SELECT a.id, a.date, a.time, a.status, t.diagnosis, t.prescription, t.notes, t.created_at
        FROM appointments a
        LEFT JOIN treatments t ON a.id = t.appointment_id
        WHERE a.patient_id = ? AND a.doctor_id = ?
        ORDER BY a.date DESC, a.time DESC
    ''', (patient_id, session['user_id']))
    appointments_history = cursor.fetchall()
    
    conn.close()
    
    return render_template('doctor_patient_history.html', 
                         patient=patient, 
                         appointments_history=appointments_history)

@app.route('/doctor/availability', methods=['GET', 'POST'])
def doctor_availability():
    if 'user_id' not in session or session['role'] != 'doctor':
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    
    if request.method == 'POST':
        # Update availability for the week
        days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
        availability_data = {}
        
        for day in days:
            if f'{day}_available' in request.form:
                start_time = request.form.get(f'{day}_start', '')
                end_time = request.form.get(f'{day}_end', '')
                availability_data[day] = f"{start_time}-{end_time}"
            else:
                availability_data[day] = 'unavailable'
        
        # Store availability as JSON string
        import json
        availability_json = json.dumps(availability_data)
        
        cursor.execute("UPDATE doctors SET availability = ? WHERE id = ?", 
                      (availability_json, session['user_id']))
        conn.commit()
        flash('Availability updated successfully!')
    
    # Get current availability
    cursor.execute("SELECT availability FROM doctors WHERE id = ?", (session['user_id'],))
    result = cursor.fetchone()
    
    current_availability = {}
    if result and result[0] and result[0] != 'Available':
        import json
        try:
            current_availability = json.loads(result[0])
        except:
            current_availability = {}
    
    conn.close()
    
    return render_template('doctor_availability.html', availability=current_availability)

@app.route('/get-doctor-availability/<int:doctor_id>')
def get_doctor_availability(doctor_id):
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    
    cursor.execute("SELECT availability FROM doctors WHERE id = ?", (doctor_id,))
    result = cursor.fetchone()
    
    availability = {}
    if result and result[0] and result[0] != 'Available':
        import json
        try:
            availability = json.loads(result[0])
        except:
            availability = {}
    
    conn.close()
    return jsonify(availability)

@app.route('/get-available-slots/<int:doctor_id>/<date>')
def get_available_slots(doctor_id, date):
    from datetime import datetime
    
    # Get day of week
    date_obj = datetime.strptime(date, '%Y-%m-%d')
    day_name = date_obj.strftime('%A').lower()
    
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    
    # Get doctor availability
    cursor.execute("SELECT availability FROM doctors WHERE id = ?", (doctor_id,))
    result = cursor.fetchone()
    
    if not result or not result[0] or result[0] == 'Available':
        # Default availability
        available_slots = ['09:00', '10:00', '11:00', '14:00', '15:00', '16:00']
    else:
        import json
        try:
            availability = json.loads(result[0])
            day_availability = availability.get(day_name, 'unavailable')
            
            if day_availability == 'unavailable':
                available_slots = []
            else:
                # Parse time range
                start_time, end_time = day_availability.split('-')
                start_hour = int(start_time.split(':')[0])
                end_hour = int(end_time.split(':')[0])
                
                available_slots = []
                for hour in range(start_hour, end_hour):
                    if hour != 12 and hour != 13:  # Skip lunch time
                        available_slots.append(f"{hour:02d}:00")
        except:
            available_slots = ['09:00', '10:00', '11:00', '14:00', '15:00', '16:00']
    
    # Get booked appointments for this date
    cursor.execute('''
        SELECT time FROM appointments 
        WHERE doctor_id = ? AND date = ? AND status != 'Cancelled'
    ''', (doctor_id, date))
    booked_slots = [row[0] for row in cursor.fetchall()]
    
    # Remove booked slots
    available_slots = [slot for slot in available_slots if slot not in booked_slots]
    
    conn.close()
    return jsonify(available_slots)

@app.route('/search-doctors')
def search_doctors():
    query = request.args.get('query', '').lower()
    specialization = request.args.get('specialization', '')
    
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    
    sql = "SELECT id, name, specialization, availability FROM doctors WHERE status = 'Active'"
    params = []
    
    if query:
        sql += " AND (LOWER(name) LIKE ? OR LOWER(specialization) LIKE ?)"
        params.extend([f'%{query}%', f'%{query}%'])
    
    if specialization:
        sql += " AND specialization = ?"
        params.append(specialization)
    
    cursor.execute(sql, params)
    doctors = cursor.fetchall()
    conn.close()
    
    return jsonify([{
        'id': doctor[0],
        'name': doctor[1],
        'specialization': doctor[2],
        'availability': doctor[3]
    } for doctor in doctors])

@app.route('/admin/search', methods=['GET', 'POST'])
def admin_search():
    if 'admin' not in session:
        return redirect(url_for('login'))
    
    results = {'doctors': [], 'patients': [], 'appointments': []}
    query = ''
    
    if request.method == 'POST' or request.args.get('q'):
        query = request.form.get('query', '') or request.args.get('q', '')
        search_type = request.form.get('search_type', 'all') or request.args.get('type', 'all')
        
        conn = sqlite3.connect('hospital.db')
        cursor = conn.cursor()
        
        if search_type in ['all', 'doctors']:
            cursor.execute('''
                SELECT id, name, specialization, email, contact, status 
                FROM doctors 
                WHERE LOWER(name) LIKE ? OR LOWER(specialization) LIKE ? OR LOWER(email) LIKE ?
            ''', (f'%{query.lower()}%', f'%{query.lower()}%', f'%{query.lower()}%'))
            results['doctors'] = cursor.fetchall()
        
        if search_type in ['all', 'patients']:
            cursor.execute('''
                SELECT id, name, email, contact, age, gender, status 
                FROM patients 
                WHERE LOWER(name) LIKE ? OR LOWER(email) LIKE ? OR contact LIKE ?
            ''', (f'%{query.lower()}%', f'%{query.lower()}%', f'%{query}%'))
            results['patients'] = cursor.fetchall()
        
        if search_type in ['all', 'appointments']:
            cursor.execute('''
                SELECT a.id, p.name as patient_name, d.name as doctor_name, a.date, a.time, a.status
                FROM appointments a
                JOIN patients p ON a.patient_id = p.id
                JOIN doctors d ON a.doctor_id = d.id
                WHERE LOWER(p.name) LIKE ? OR LOWER(d.name) LIKE ? OR a.date LIKE ?
            ''', (f'%{query.lower()}%', f'%{query.lower()}%', f'%{query}%'))
            results['appointments'] = cursor.fetchall()
        
        conn.close()
    
    return render_template('admin_search.html', results=results, query=query)

# Patient Routes
@app.route('/patient/dashboard')
def patient_dashboard():
    if 'user_id' not in session or session['role'] != 'patient':
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    
    # Get patient info
    cursor.execute("SELECT * FROM patients WHERE id = ?", (session['user_id'],))
    patient = cursor.fetchone()
    
    # Get statistics
    cursor.execute("SELECT COUNT(*) FROM appointments WHERE patient_id = ? AND date >= date('now')", 
                  (session['user_id'],))
    upcoming_appointments_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM appointments WHERE patient_id = ?", (session['user_id'],))
    total_appointments = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM doctors WHERE status = 'Active'")
    doctors_count = cursor.fetchone()[0]
    
    # Get upcoming appointments
    cursor.execute('''
        SELECT a.id, p.name, d.name, a.date, a.time, a.status
        FROM appointments a
        JOIN patients p ON a.patient_id = p.id
        JOIN doctors d ON a.doctor_id = d.id
        WHERE a.patient_id = ? AND a.date >= date('now')
        ORDER BY a.date, a.time
        LIMIT 5
    ''', (session['user_id'],))
    upcoming_appointments = cursor.fetchall()
    
    conn.close()
    
    stats = {
        'upcoming_appointments': upcoming_appointments_count,
        'total_appointments': total_appointments,
        'doctors_count': doctors_count
    }
    
    patient_info = {
        'id': patient[0],
        'name': patient[1]
    }
    
    return render_template('patient_dashboard.html', patient=patient_info, stats=stats, upcoming_appointments=upcoming_appointments)

@app.route('/patient/book-appointment', methods=['GET', 'POST'])
def book_appointment():
    if 'user_id' not in session or session['role'] != 'patient':
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        conn = sqlite3.connect('hospital.db')
        cursor = conn.cursor()
        
        # Check for existing appointment
        cursor.execute('''
            SELECT id FROM appointments 
            WHERE doctor_id = ? AND date = ? AND time = ? AND status != 'Cancelled'
        ''', (request.form['doctor_id'], request.form['date'], request.form['time']))
        
        if cursor.fetchone():
            flash('This time slot is already booked!')
            conn.close()
        else:
            # Create appointment
            cursor.execute('''
                INSERT INTO appointments (patient_id, doctor_id, date, time)
                VALUES (?, ?, ?, ?)
            ''', (session['user_id'], request.form['doctor_id'], 
                  request.form['date'], request.form['time']))
            
            conn.commit()
            conn.close()
            flash('Appointment booked successfully!')
            return redirect(url_for('patient_dashboard'))
    
    # Get available doctors
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, specialization FROM doctors WHERE status = 'Active'")
    doctors = cursor.fetchall()
    conn.close()
    
    min_date = datetime.now().strftime('%Y-%m-%d')
    
    return render_template('book_appointment.html', doctors=doctors, min_date=min_date)

@app.route('/patient/appointments')
def patient_appointments():
    if 'user_id' not in session or session['role'] != 'patient':
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    cursor.execute('''
        SELECT a.id, d.name, a.date, a.time, a.status, d.specialization
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.id
        WHERE a.patient_id = ?
        ORDER BY a.date DESC, a.time
    ''', (session['user_id'],))
    appointments = cursor.fetchall()
    conn.close()
    
    return render_template('patient_appointments.html', appointments=appointments)

@app.route('/patient/doctors')
def patient_doctors():
    if 'user_id' not in session or session['role'] != 'patient':
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, specialization, availability FROM doctors WHERE status = 'Active'")
    doctors = cursor.fetchall()
    
    cursor.execute("SELECT * FROM departments")
    departments = cursor.fetchall()
    conn.close()
    
    return render_template('patient_doctors.html', doctors=doctors, departments=departments)

@app.route('/patient/appointment/<int:appointment_id>')
def patient_appointment_detail(appointment_id):
    if 'user_id' not in session or session['role'] != 'patient':
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    
    # Get appointment details with doctor info
    cursor.execute('''
        SELECT a.id, a.patient_id, d.name, d.specialization, d.contact, a.date, a.time, a.status
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.id
        WHERE a.id = ? AND a.patient_id = ?
    ''', (appointment_id, session['user_id']))
    appointment = cursor.fetchone()
    
    if not appointment:
        flash('Appointment not found!')
        return redirect(url_for('patient_appointments'))
    
    # Get treatment details
    cursor.execute("SELECT * FROM treatments WHERE appointment_id = ?", (appointment_id,))
    treatment = cursor.fetchone()
    
    conn.close()
    
    return render_template('patient_appointment_detail.html', appointment=appointment, treatment=treatment)

@app.route('/patient/profile', methods=['GET', 'POST'])
def patient_profile():
    if 'user_id' not in session or session['role'] != 'patient':
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    
    if request.method == 'POST':
        try:
            cursor.execute('''
                UPDATE patients SET name = ?, email = ?, contact = ?, age = ?, gender = ?, address = ?
                WHERE id = ?
            ''', (
                request.form['name'],
                request.form['email'],
                request.form['contact'],
                request.form['age'],
                request.form['gender'],
                request.form['address'],
                session['user_id']
            ))
            conn.commit()
            session['username'] = request.form['name']  # Update session name
            flash('Profile updated successfully!')
        except Exception as e:
            flash('Failed to update profile!')
    
    # Get patient details
    cursor.execute("SELECT * FROM patients WHERE id = ?", (session['user_id'],))
    patient = cursor.fetchone()
    conn.close()
    
    return render_template('patient_profile.html', patient=patient)

@app.route('/cancel-appointment/<int:appointment_id>')
def cancel_appointment(appointment_id):
    if 'user_id' not in session or session['role'] != 'patient':
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        UPDATE appointments SET status = 'Cancelled' 
        WHERE id = ? AND patient_id = ? AND status = 'Scheduled'
    ''', (appointment_id, session['user_id']))
    
    if cursor.rowcount > 0:
        conn.commit()
        flash('Appointment cancelled successfully!')
    else:
        flash('Unable to cancel appointment!')
    
    conn.close()
    return redirect(url_for('patient_appointments'))

@app.route('/change-password', methods=['POST'])
def change_password():
    if 'user_id' not in session or session['role'] != 'patient':
        return redirect(url_for('login'))
    
    current_password = request.form['current_password']
    new_password = request.form['new_password']
    confirm_password = request.form['confirm_password']
    
    if new_password != confirm_password:
        flash('New passwords do not match!')
        return redirect(url_for('patient_profile'))
    
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    
    # Verify current password
    cursor.execute("SELECT password FROM patients WHERE id = ?", (session['user_id'],))
    stored_password = cursor.fetchone()[0]
    
    if hash_password(current_password) != stored_password:
        flash('Current password is incorrect!')
    else:
        cursor.execute("UPDATE patients SET password = ? WHERE id = ?", 
                      (hash_password(new_password), session['user_id']))
        conn.commit()
        flash('Password changed successfully!')
    
    conn.close()
    return redirect(url_for('patient_profile'))

@app.route('/admin/doctor/delete/<int:doctor_id>')
def delete_doctor(doctor_id):
    if 'admin' not in session:
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    
    # Check if doctor has appointments
    cursor.execute("SELECT COUNT(*) FROM appointments WHERE doctor_id = ? AND status = 'Scheduled'", (doctor_id,))
    scheduled_appointments = cursor.fetchone()[0]
    
    if scheduled_appointments > 0:
        flash('Cannot delete doctor with scheduled appointments!')
    else:
        cursor.execute("UPDATE doctors SET status = 'Inactive' WHERE id = ?", (doctor_id,))
        conn.commit()
        flash('Doctor deactivated successfully!')
    
    conn.close()
    return redirect(url_for('admin_doctors'))

@app.route('/admin/patient/block/<int:patient_id>')
def block_patient(patient_id):
    if 'admin' not in session:
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    
    cursor.execute("UPDATE patients SET status = 'Blocked' WHERE id = ?", (patient_id,))
    conn.commit()
    conn.close()
    
    flash('Patient blocked successfully!')
    return redirect(url_for('admin_patients'))

@app.route('/admin/appointment/cancel/<int:appointment_id>')
def admin_cancel_appointment(appointment_id):
    if 'admin' not in session:
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    
    cursor.execute("UPDATE appointments SET status = 'Cancelled' WHERE id = ?", (appointment_id,))
    conn.commit()
    conn.close()
    
    flash('Appointment cancelled successfully!')
    return redirect(url_for('admin_appointments'))

@app.route('/doctor/patients')
def doctor_patients():
    if 'user_id' not in session or session['role'] != 'doctor':
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    
    # Get patients who have appointments with this doctor
    cursor.execute('''
        SELECT DISTINCT p.id, p.name, p.email, p.contact, p.age, p.gender,
               COUNT(a.id) as total_appointments,
               MAX(a.date) as last_visit
        FROM patients p
        JOIN appointments a ON p.id = a.patient_id
        WHERE a.doctor_id = ?
        GROUP BY p.id, p.name, p.email, p.contact, p.age, p.gender
        ORDER BY last_visit DESC
    ''', (session['user_id'],))
    patients = cursor.fetchall()
    conn.close()
    
    return render_template('doctor_patients.html', patients=patients)

@app.route('/doctor/profile', methods=['GET', 'POST'])
def doctor_profile():
    if 'user_id' not in session or session['role'] != 'doctor':
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    
    if request.method == 'POST':
        try:
            cursor.execute('''
                UPDATE doctors SET name = ?, specialization = ?, email = ?, contact = ?
                WHERE id = ?
            ''', (
                request.form['name'],
                request.form['specialization'],
                request.form['email'],
                request.form['contact'],
                session['user_id']
            ))
            conn.commit()
            session['username'] = request.form['name']  # Update session name
            flash('Profile updated successfully!')
        except Exception as e:
            flash('Failed to update profile!')
    
    # Get doctor details
    cursor.execute("SELECT * FROM doctors WHERE id = ?", (session['user_id'],))
    doctor = cursor.fetchone()
    
    # Get statistics
    cursor.execute("SELECT COUNT(*) FROM appointments WHERE doctor_id = ?", (session['user_id'],))
    total_appointments = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(DISTINCT patient_id) FROM appointments WHERE doctor_id = ?", (session['user_id'],))
    total_patients = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM appointments WHERE doctor_id = ? AND status = 'Completed'", (session['user_id'],))
    completed_appointments = cursor.fetchone()[0]
    
    conn.close()
    
    return render_template('doctor_profile.html', 
                         doctor=doctor,
                         total_appointments=total_appointments,
                         total_patients=total_patients,
                         completed_appointments=completed_appointments)

@app.route('/doctor/change-password', methods=['POST'])
def doctor_change_password():
    if 'user_id' not in session or session['role'] != 'doctor':
        return redirect(url_for('login'))
    
    current_password = request.form['current_password']
    new_password = request.form['new_password']
    confirm_password = request.form['confirm_password']
    
    if new_password != confirm_password:
        flash('New passwords do not match!')
        return redirect(url_for('doctor_profile'))
    
    conn = sqlite3.connect('hospital.db')
    cursor = conn.cursor()
    
    # Verify current password
    cursor.execute("SELECT password FROM doctors WHERE id = ?", (session['user_id'],))
    stored_password = cursor.fetchone()[0]
    
    if hash_password(current_password) != stored_password:
        flash('Current password is incorrect!')
    else:
        cursor.execute("UPDATE doctors SET password = ? WHERE id = ?", 
                      (hash_password(new_password), session['user_id']))
        conn.commit()
        flash('Password changed successfully!')
    
    conn.close()
    return redirect(url_for('doctor_profile'))

if __name__ == '__main__':
    init_db()
    app.run(debug=True)
