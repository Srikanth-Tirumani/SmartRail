from flask import Flask, render_template, request, redirect, session, flash, send_file, Response, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import func
from functools import wraps
from itsdangerous import URLSafeTimedSerializer
import datetime
import os
import csv
import io

# ===== IMPORT UTILS =====
from utils.pnr_generator import generate_pnr
from utils.fare_calculator import calculate_fare
from utils.validators import validate_password, validate_email
from utils.pdf_generator import generate_ticket_pdf
from utils.email_helper import send_booking_confirmation, send_cancellation_email, send_password_reset_email

app = Flask(__name__)
app.secret_key = "super_secret_key_smartrail_2024"
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///railway.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# ===== UPLOAD CONFIG =====
UPLOAD_FOLDER = os.path.join("static", "uploads")
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif"}

serializer = URLSafeTimedSerializer(app.secret_key)

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

db = SQLAlchemy(app)

# ===== RATE LIMITER =====
limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=[],
    storage_uri="memory://"
)

# ================= MODELS =================

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), default="user")
    phone = db.Column(db.String(15))
    profile_image = db.Column(db.String(200), default="default.png")
    member_since = db.Column(db.String(20), default=lambda: str(datetime.date.today()))
    preferred_class = db.Column(db.String(20))
    preferred_seat = db.Column(db.String(20))
    wallet_balance = db.Column(db.Float, default=0.0)
    loyalty_points = db.Column(db.Integer, default=0)


class Train(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    train_number = db.Column(db.String(10))
    train_name = db.Column(db.String(100))
    source = db.Column(db.String(100))
    destination = db.Column(db.String(100))
    departure = db.Column(db.String(20))
    arrival = db.Column(db.String(20))
    total_seats = db.Column(db.Integer)
    available_seats = db.Column(db.Integer)
    fare = db.Column(db.Float)
    running_days = db.Column(db.String(50), default="Mon,Tue,Wed,Thu,Fri,Sat,Sun")
    # Live status
    live_status = db.Column(db.String(20), default="On Time")
    delay_minutes = db.Column(db.Integer, default=0)
    # Per-class seats
    seats_general = db.Column(db.Integer, default=0)
    seats_sleeper = db.Column(db.Integer, default=0)
    seats_3ac = db.Column(db.Integer, default=0)
    seats_2ac = db.Column(db.Integer, default=0)
    seats_1ac = db.Column(db.Integer, default=0)


class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer)
    train_id = db.Column(db.Integer)
    pnr = db.Column(db.String(10))
    # Primary contact
    passenger_name = db.Column(db.String(100))
    email = db.Column(db.String(120))
    phone = db.Column(db.String(20))
    gender = db.Column(db.String(10))
    berth_preference = db.Column(db.String(20))
    class_type = db.Column(db.String(20))
    seat_number = db.Column(db.String(10))
    fare_paid = db.Column(db.Float)
    booking_date = db.Column(db.String(20))
    journey_date = db.Column(db.String(20))
    status = db.Column(db.String(20), default="PENDING")
    # New fields
    passenger_count = db.Column(db.Integer, default=1)
    payment_method = db.Column(db.String(20), default="card")
    refund_amount = db.Column(db.Float, default=0.0)
    waiting_list_number = db.Column(db.Integer, nullable=True)
    expiry_time = db.Column(db.DateTime, nullable=True)
    loyalty_points_used = db.Column(db.Integer, default=0)
    # Relationship
    passengers = db.relationship('Passenger', backref='booking', lazy=True, cascade="all, delete-orphan")


class Passenger(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey('booking.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    age = db.Column(db.Integer)
    gender = db.Column(db.String(10))
    berth_preference = db.Column(db.String(20))
    seat_number = db.Column(db.String(10))


class WalletTransaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False)
    amount = db.Column(db.Float, nullable=False)
    tx_type = db.Column(db.String(10))  # "credit" or "debit"
    description = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)


class Contact(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer)
    name = db.Column(db.String(100))
    email = db.Column(db.String(100))
    subject = db.Column(db.String(200))
    message = db.Column(db.Text)
    submitted_at = db.Column(db.String(30))
    status = db.Column(db.String(20), default="OPEN")


# ================= HELPERS =================

def get_class_seats(train, class_type):
    mapping = {
        "General": train.seats_general,
        "Sleeper": train.seats_sleeper,
        "3AC": train.seats_3ac,
        "2AC": train.seats_2ac,
        "1AC": train.seats_1ac
    }
    return mapping.get(class_type, 0)


def decrement_class_seats(train, class_type, count=1):
    if class_type == "General":
        train.seats_general = max(0, train.seats_general - count)
    elif class_type == "Sleeper":
        train.seats_sleeper = max(0, train.seats_sleeper - count)
    elif class_type == "3AC":
        train.seats_3ac = max(0, train.seats_3ac - count)
    elif class_type == "2AC":
        train.seats_2ac = max(0, train.seats_2ac - count)
    elif class_type == "1AC":
        train.seats_1ac = max(0, train.seats_1ac - count)
    train.available_seats = max(0, train.available_seats - count)


def increment_class_seats(train, class_type, count=1):
    if class_type == "General":
        train.seats_general += count
    elif class_type == "Sleeper":
        train.seats_sleeper += count
    elif class_type == "3AC":
        train.seats_3ac += count
    elif class_type == "2AC":
        train.seats_2ac += count
    elif class_type == "1AC":
        train.seats_1ac += count
    train.available_seats += count


def allocate_seat_for_class(train, class_type):
    prefix_map = {"General": "G", "Sleeper": "SL", "3AC": "3A", "2AC": "2A", "1AC": "1A"}
    prefix = prefix_map.get(class_type, "S")
    count = Booking.query.filter_by(train_id=train.id, class_type=class_type).count()
    return f"{prefix}{count + 1}"


def auto_confirm_waitlist(train_id, class_type):
    """Confirm the lowest WL booking when a seat opens up."""
    next_wl = Booking.query.filter(
        Booking.train_id == train_id,
        Booking.class_type == class_type,
        Booking.status.like("WL%")
    ).order_by(Booking.waiting_list_number.asc()).first()

    if next_wl:
        train = Train.query.get(train_id)
        next_wl.status = "CONFIRMED"
        next_wl.seat_number = allocate_seat_for_class(train, class_type)
        next_wl.waiting_list_number = None
        # Award loyalty points
        user = User.query.get(next_wl.user_id)
        if user:
            user.loyalty_points += 10 * next_wl.passenger_count
        db.session.commit()


def calculate_refund(booking):
    """90% refund if >24h before journey, else 50%."""
    try:
        journey = datetime.datetime.strptime(booking.journey_date, "%Y-%m-%d")
        now = datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)
        diff_hours = (journey - now).total_seconds() / 3600
        if diff_hours > 24:
            return round(booking.fare_paid * 0.9, 2)
        else:
            return round(booking.fare_paid * 0.5, 2)
    except Exception:
        return round(booking.fare_paid * 0.5, 2)


# ================= DECORATORS =================

def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            session["next_url"] = request.url
            flash("Please login to continue.", "warning")
            return redirect("/login")
        return f(*args, **kwargs)
    return wrapper


def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please login first.", "warning")
            return redirect("/login")
        user = User.query.get(session["user_id"])
        if not user or user.role != "admin":
            flash("Admin Access Only!", "danger")
            return redirect("/dashboard")
        return f(*args, **kwargs)
    return wrapper


# ================= SAMPLE DATA =================

def insert_sample_trains():
    if Train.query.count() == 0:
        trains = [
            Train(train_number="12345", train_name="Deccan Express", source="Hyderabad", destination="Bangalore",
                  departure="06:00 AM", arrival="02:00 PM", total_seats=100, available_seats=100, fare=500,
                  running_days="Mon,Tue,Wed,Thu,Fri,Sat,Sun",
                  seats_general=40, seats_sleeper=30, seats_3ac=15, seats_2ac=10, seats_1ac=5),
            Train(train_number="12346", train_name="Charminar Express", source="Hyderabad", destination="Chennai",
                  departure="08:00 PM", arrival="07:00 AM", total_seats=120, available_seats=120, fare=450,
                  running_days="Mon,Wed,Fri,Sun",
                  seats_general=50, seats_sleeper=35, seats_3ac=20, seats_2ac=10, seats_1ac=5),
            Train(train_number="12347", train_name="Rajdhani Express", source="Mumbai", destination="Delhi",
                  departure="05:00 PM", arrival="09:00 AM", total_seats=150, available_seats=150, fare=900,
                  running_days="Mon,Tue,Wed,Thu,Fri,Sat,Sun",
                  seats_general=50, seats_sleeper=50, seats_3ac=25, seats_2ac=15, seats_1ac=10),
            Train(train_number="12348", train_name="Uday Express", source="Bangalore", destination="Chennai",
                  departure="07:00 AM", arrival="01:00 PM", total_seats=110, available_seats=110, fare=350,
                  running_days="Tue,Thu,Sat",
                  seats_general=40, seats_sleeper=35, seats_3ac=20, seats_2ac=10, seats_1ac=5),
            Train(train_number="12349", train_name="Godavari Express", source="Vijayawada", destination="Hyderabad",
                  departure="09:00 PM", arrival="05:00 AM", total_seats=130, available_seats=130, fare=400,
                  running_days="Mon,Tue,Wed,Thu,Fri,Sat,Sun",
                  seats_general=50, seats_sleeper=40, seats_3ac=20, seats_2ac=12, seats_1ac=8),
            Train(train_number="12350", train_name="Shatabdi Express", source="Delhi", destination="Jaipur",
                  departure="06:00 AM", arrival="10:30 AM", total_seats=200, available_seats=200, fare=600,
                  running_days="Mon,Tue,Wed,Thu,Fri,Sat",
                  seats_general=80, seats_sleeper=60, seats_3ac=30, seats_2ac=20, seats_1ac=10),
            Train(train_number="12351", train_name="Duronto Express", source="Chennai", destination="Mumbai",
                  departure="11:00 PM", arrival="03:00 PM", total_seats=140, available_seats=140, fare=850,
                  running_days="Wed,Fri,Sun",
                  seats_general=50, seats_sleeper=45, seats_3ac=25, seats_2ac=13, seats_1ac=7),
            Train(train_number="12352", train_name="Garib Rath", source="Delhi", destination="Kolkata",
                  departure="04:00 PM", arrival="10:00 AM", total_seats=180, available_seats=180, fare=550,
                  running_days="Mon,Tue,Wed,Thu,Fri,Sat,Sun",
                  seats_general=70, seats_sleeper=60, seats_3ac=25, seats_2ac=15, seats_1ac=10),
            Train(train_number="12353", train_name="Konkan Kanya", source="Pune", destination="Goa",
                  departure="07:30 AM", arrival="06:00 PM", total_seats=90, available_seats=90, fare=480,
                  running_days="Mon,Thu,Sat",
                  seats_general=35, seats_sleeper=30, seats_3ac=15, seats_2ac=7, seats_1ac=3),
            Train(train_number="12354", train_name="Mysore Express", source="Mysore", destination="Bangalore",
                  departure="06:30 AM", arrival="09:30 AM", total_seats=160, available_seats=160, fare=250,
                  running_days="Mon,Tue,Wed,Thu,Fri,Sat,Sun",
                  seats_general=60, seats_sleeper=50, seats_3ac=25, seats_2ac=15, seats_1ac=10),
        ]
        db.session.bulk_save_objects(trains)
        db.session.commit()


# ================= HOME & AUTH ROUTES =================

@app.route("/")
def home():
    train_count = Train.query.count()
    user_count = User.query.count()
    booking_count = Booking.query.filter_by(status="CONFIRMED").count()
    return render_template("index.html", train_count=train_count,
                           user_count=user_count, booking_count=booking_count)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        if not validate_email(request.form["email"]):
            flash("Invalid Email Format!", "danger")
            return redirect("/register")
        existing = User.query.filter_by(email=request.form["email"]).first()
        if existing:
            flash("Email already registered! Please login.", "danger")
            return redirect("/register")
        password = request.form["password"]
        confirm_password = request.form.get("confirm_password", "")
        if password != confirm_password:
            flash("Passwords do not match!", "danger")
            return redirect("/register")
        valid, message = validate_password(password)
        if not valid:
            flash(message, "danger")
            return redirect("/register")
        hashed = generate_password_hash(password)
        user = User(username=request.form["username"], email=request.form["email"], password=hashed)
        db.session.add(user)
        db.session.commit()
        flash("Registration Successful! Please login.", "success")
        return redirect("/login")
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def login():
    if request.method == "POST":
        user = User.query.filter_by(email=request.form["email"]).first()
        if user and check_password_hash(user.password, request.form["password"]):
            session["user_id"] = user.id
            session["role"] = user.role
            session["username"] = user.username
            session["profile_image"] = user.profile_image
            flash("Login Successful!", "success")
            next_url = session.pop("next_url", None)
            return redirect(next_url if next_url else "/dashboard")
        flash("Invalid Credentials!", "danger")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


# ================= DASHBOARD =================

@app.route("/dashboard")
@login_required
def dashboard():
    user = User.query.get(session["user_id"])
    bookings = Booking.query.filter_by(user_id=session["user_id"]).all()
    total_bookings = len(bookings)
    cancelled = len([b for b in bookings if b.status == "CANCELLED"])
    upcoming = len([b for b in bookings if b.status == "CONFIRMED"])
    total_spent = sum(b.fare_paid for b in bookings if b.status == "CONFIRMED")
    recent_bookings = Booking.query.filter_by(user_id=session["user_id"]).order_by(Booking.id.desc()).limit(5).all()
    recent_with_trains = []
    for b in recent_bookings:
        train = Train.query.get(b.train_id)
        recent_with_trains.append({
            "booking": b,
            "train_name": train.train_name if train else "Unknown",
            "route": f"{train.source} → {train.destination}" if train else "N/A"
        })
    return render_template("dashboard.html",
                           user=user,
                           total_bookings=total_bookings, cancelled=cancelled,
                           upcoming=upcoming, total_spent=total_spent,
                           recent_bookings=recent_with_trains)


# ================= SEARCH =================

@app.route("/search", methods=["GET", "POST"])
def search():
    trains = []
    source = destination = ""
    class_type = request.args.get("class_type", "")
    sort_by = request.args.get("sort_by", "")
    min_fare = request.args.get("min_fare", "")
    max_fare = request.args.get("max_fare", "")

    if request.method == "POST":
        source = request.form["source"].strip()
        destination = request.form["destination"].strip()
        class_type = request.form.get("class_type", "")
        sort_by = request.form.get("sort_by", "")
        min_fare = request.form.get("min_fare", "")
        max_fare = request.form.get("max_fare", "")

        query = Train.query.filter(
            func.lower(Train.source) == source.lower(),
            func.lower(Train.destination) == destination.lower()
        )

        # Fare range filter
        if min_fare:
            query = query.filter(Train.fare >= float(min_fare))
        if max_fare:
            query = query.filter(Train.fare <= float(max_fare))

        trains = query.all()

        # Class filter - only trains with seats in that class
        if class_type:
            filtered = []
            for t in trains:
                if get_class_seats(t, class_type) > 0:
                    filtered.append(t)
            trains = filtered

        # Sort
        if sort_by == "price_asc":
            trains.sort(key=lambda t: calculate_fare(t.fare, class_type or "General"))
        elif sort_by == "price_desc":
            trains.sort(key=lambda t: calculate_fare(t.fare, class_type or "General"), reverse=True)
        elif sort_by == "fastest":
            trains.sort(key=lambda t: t.departure)

        if not trains:
            flash("No trains found for this route!", "warning")

    return render_template("search.html", trains=trains, source=source, destination=destination,
                           class_type=class_type, sort_by=sort_by, min_fare=min_fare, max_fare=max_fare,
                           get_class_seats=get_class_seats)


# ================= BOOKING =================

@app.route("/book/<int:id>", methods=["GET", "POST"])
def book(id):
    if "user_id" not in session:
        flash("Please login to book tickets!", "warning")
        return redirect("/login")

    train = Train.query.get_or_404(id)
    user = User.query.get(session["user_id"])

    if request.method == "POST":
        # Guard: user must exist (session could be stale)
        if not user:
            flash("Session expired. Please log in again.", "warning")
            return redirect("/login")

        class_type = request.form.get("class_type", "").strip()
        allowed_classes = ["General", "Sleeper", "3AC", "2AC", "1AC"]
        if class_type not in allowed_classes:
            flash("Please select a valid seat class (General / Sleeper / 3AC / 2AC / 1AC).", "danger")
            return redirect(request.url)

        phone = request.form.get("phone", "").strip()
        if not phone.isdigit() or len(phone) != 10:
            flash("Phone number must be exactly 10 digits!", "danger")
            return redirect(request.url)

        email = request.form.get("email", "").strip()
        if not email:
            flash("Please provide a valid email address.", "danger")
            return redirect(request.url)

        journey_date = request.form.get("journey_date", "").strip()
        if not journey_date:
            flash("Please select a journey date.", "danger")
            return redirect(request.url)

        # Get passenger count
        passenger_count = int(request.form.get("passenger_count", 1))
        passenger_count = max(1, min(6, passenger_count))

        # Parse passengers from form
        passengers_data = []
        for i in range(passenger_count):
            p_name = request.form.get(f"p_name_{i}", "").strip()
            p_age = request.form.get(f"p_age_{i}", "25")
            p_gender = request.form.get(f"p_gender_{i}", "Male")
            p_berth = request.form.get(f"p_berth_{i}", "No Preference")
            if p_name:
                passengers_data.append({
                    "name": p_name, "age": int(p_age) if p_age.isdigit() else 25,
                    "gender": p_gender, "berth": p_berth
                })

        if not passengers_data:
            passengers_data = [{
                "name": request.form.get("name", "Passenger"),
                "age": 25, "gender": request.form.get("gender", "Male"),
                "berth": request.form.get("berth_preference", "No Preference")
            }]
            passenger_count = 1

        # Loyalty points redemption
        redeem_points = int(request.form.get("redeem_points", 0))
        redeem_points = min(redeem_points, user.loyalty_points if user else 0)
        point_discount = round(redeem_points / 10, 2)  # 10 points = ₹1

        # Calculate fare
        base_per_person = calculate_fare(train.fare, class_type)
        total_fare = round(base_per_person * passenger_count - point_discount, 2)
        total_fare = max(0, total_fare)

        # Check class seats availability
        available = get_class_seats(train, class_type)
        waiting_list_number = None

        if available >= passenger_count:
            booking_status = "PENDING"
        else:
            # Count existing waiting list for this train+class
            wl_count = Booking.query.filter(
                Booking.train_id == id,
                Booking.class_type == class_type,
                Booking.status.like("WL%")
            ).count()
            waiting_list_number = wl_count + 1
            booking_status = f"WL{waiting_list_number}"

        # Create booking
        pnr = generate_pnr()
        expiry = datetime.datetime.utcnow() + datetime.timedelta(minutes=5)

        booking = Booking(
            user_id=session["user_id"],
            train_id=id,
            pnr=pnr,
            passenger_name=passengers_data[0]["name"],
            email=email,
            phone=phone,
            gender=passengers_data[0]["gender"],
            berth_preference=passengers_data[0]["berth"],
            class_type=class_type,
            seat_number="" if waiting_list_number else allocate_seat_for_class(train, class_type),
            fare_paid=total_fare,
            booking_date=str(datetime.date.today()),
            journey_date=journey_date,
            status=booking_status,
            passenger_count=passenger_count,
            payment_method="pending",
            waiting_list_number=waiting_list_number,
            expiry_time=expiry,
            loyalty_points_used=redeem_points
        )
        db.session.add(booking)
        db.session.flush()

        # Create Passenger records
        for i, pd in enumerate(passengers_data):
            seat = "" if waiting_list_number else allocate_seat_for_class(train, class_type)
            passenger = Passenger(
                booking_id=booking.id,
                name=pd["name"], age=pd["age"],
                gender=pd["gender"], berth_preference=pd["berth"],
                seat_number=f"{seat}_{i+1}" if i > 0 else seat
            )
            db.session.add(passenger)

        # Deduct seats only if confirmed
        if not waiting_list_number:
            decrement_class_seats(train, class_type, passenger_count)

        # Deduct loyalty points
        if redeem_points > 0 and user:
            user.loyalty_points -= redeem_points

        db.session.commit()
        return redirect(f"/payment/{booking.id}")

    return render_template("booking.html", train=train, user=user,
                           get_class_seats=get_class_seats,
                           calculate_fare=calculate_fare,
                           now_date=str(datetime.date.today()))


# ================= PAYMENT =================

@app.route("/payment/<int:booking_id>", methods=["GET", "POST"])
@login_required
def payment(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    train = Train.query.get(booking.train_id)
    user = User.query.get(session["user_id"])

    # Check expiry
    if booking.expiry_time and datetime.datetime.utcnow() > booking.expiry_time and booking.status == "PENDING":
        if not booking.status.startswith("WL"):
            increment_class_seats(train, booking.class_type, booking.passenger_count)
        booking.status = "EXPIRED"
        db.session.commit()
        flash("Booking expired! Seats released. Please book again.", "danger")
        return redirect("/search")

    if request.method == "POST":
        payment_method = request.form.get("payment_method", "card")
        booking.payment_method = payment_method

        if payment_method == "wallet":
            if user.wallet_balance < booking.fare_paid:
                flash("Insufficient wallet balance!", "danger")
                return redirect(request.url)
            user.wallet_balance -= booking.fare_paid
            wt = WalletTransaction(
                user_id=user.id, amount=booking.fare_paid,
                tx_type="debit", description=f"Ticket payment PNR {booking.pnr}"
            )
            db.session.add(wt)

        booking.status = "CONFIRMED"
        booking.expiry_time = None

        # Award loyalty points
        user.loyalty_points += 10 * booking.passenger_count

        db.session.commit()

        try:
            send_booking_confirmation(booking, train)
        except Exception:
            pass

        flash("Payment Successful! Booking Confirmed. 🎉", "success")
        return redirect("/history")

    return render_template("payment.html", booking=booking, train=train, user=user)


# ================= EXPIRY CHECK (AJAX) =================

@app.route("/api/expiry_check/<int:booking_id>")
def expiry_check(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    if not booking.expiry_time:
        return jsonify({"expired": False, "seconds_left": 300})
    now = datetime.datetime.utcnow()
    seconds_left = (booking.expiry_time - now).total_seconds()
    expired = seconds_left <= 0
    if expired and booking.status == "PENDING":
        train = Train.query.get(booking.train_id)
        if train and not booking.status.startswith("WL"):
            increment_class_seats(train, booking.class_type, booking.passenger_count)
        booking.status = "EXPIRED"
        db.session.commit()
    return jsonify({"expired": expired, "seconds_left": max(0, int(seconds_left))})


# ================= HISTORY =================

@app.route("/history")
@login_required
def history():
    filter_status = request.args.get("status", "")
    filter_date = request.args.get("date", "")
    filter_pnr = request.args.get("pnr", "").strip()

    query = Booking.query.filter_by(user_id=session["user_id"])

    if filter_status:
        if filter_status == "WL":
            query = query.filter(Booking.status.like("WL%"))
        else:
            query = query.filter_by(status=filter_status)
    if filter_date:
        query = query.filter_by(journey_date=filter_date)
    if filter_pnr:
        query = query.filter(func.lower(Booking.pnr) == filter_pnr.lower())

    bookings = query.order_by(Booking.id.desc()).all()

    bookings_with_trains = []
    for b in bookings:
        train = Train.query.get(b.train_id)
        bookings_with_trains.append({
            "booking": b,
            "train_name": train.train_name if train else "Unknown",
            "train": train
        })

    return render_template("history.html", bookings=bookings,
                           bookings_with_trains=bookings_with_trains,
                           filter_status=filter_status, filter_date=filter_date,
                           filter_pnr=filter_pnr)


# ================= CANCEL =================

@app.route("/cancel/<int:id>")
@login_required
def cancel(id):
    booking = Booking.query.get_or_404(id)
    train = Train.query.get(booking.train_id)
    user = User.query.get(session["user_id"])

    if booking.status in ("CANCELLED", "EXPIRED"):
        flash("Booking already cancelled!", "warning")
        return redirect("/history")

    was_confirmed = booking.status == "CONFIRMED"
    was_wl = booking.status.startswith("WL")

    # Calculate refund only for confirmed paid bookings
    refund = 0.0
    if was_confirmed and booking.payment_method != "pending":
        refund = calculate_refund(booking)
        booking.refund_amount = refund
        # Credit wallet
        user.wallet_balance += refund
        wt = WalletTransaction(
            user_id=user.id, amount=refund,
            tx_type="credit", description=f"Refund for PNR {booking.pnr}"
        )
        db.session.add(wt)
        # Restore loyalty points used
        if booking.loyalty_points_used:
            user.loyalty_points += booking.loyalty_points_used
        # Deduct earned loyalty points
        earned = 10 * booking.passenger_count
        user.loyalty_points = max(0, user.loyalty_points - earned)

    booking.status = "CANCELLED"

    # Release seat and auto-confirm waitlist
    if was_confirmed and train:
        increment_class_seats(train, booking.class_type, booking.passenger_count)
        auto_confirm_waitlist(booking.train_id, booking.class_type)

    db.session.commit()

    try:
        if train:
            send_cancellation_email(booking, train)
    except Exception:
        pass

    if refund > 0:
        flash(f"Ticket Cancelled. ₹{refund:.2f} refunded to your wallet!", "warning")
    else:
        flash("Ticket Cancelled Successfully!", "warning")
    return redirect("/history")


# ================= PNR =================

@app.route("/pnr", methods=["GET", "POST"])
def pnr():
    booking = None
    train = None
    passengers = []
    if request.method == "POST":
        pnr_number = request.form["pnr"].strip()
        booking = Booking.query.filter(func.lower(Booking.pnr) == pnr_number.lower()).first()
        if not booking:
            flash("Invalid PNR Number!", "danger")
        else:
            train = Train.query.get(booking.train_id)
            passengers = Passenger.query.filter_by(booking_id=booking.id).all()
    return render_template("pnr.html", booking=booking, train=train, passengers=passengers)


# ================= DOWNLOAD TICKET =================

@app.route("/download/<int:id>")
@login_required
def download_ticket(id):
    booking = Booking.query.get_or_404(id)
    train = Train.query.get(booking.train_id)
    filepath = generate_ticket_pdf(booking, train)
    return send_file(filepath, as_attachment=True)


# ================= LIVE STATUS =================

@app.route("/live_status")
def live_status():
    trains = Train.query.order_by(Train.source).all()
    return render_template("live_status.html", trains=trains)


@app.route("/admin/set_status/<int:id>", methods=["POST"])
@admin_required
def set_train_status(id):
    train = Train.query.get_or_404(id)
    train.live_status = request.form.get("live_status", "On Time")
    train.delay_minutes = int(request.form.get("delay_minutes", 0))
    db.session.commit()
    flash(f"Status updated for {train.train_name}!", "success")
    return redirect("/admin")


# ================= WALLET =================

@app.route("/wallet", methods=["GET", "POST"])
@login_required
def wallet():
    user = User.query.get(session["user_id"])

    if request.method == "POST":
        amount = float(request.form.get("amount", 0))
        if amount <= 0 or amount > 10000:
            flash("Enter a valid amount (₹1 – ₹10,000)!", "danger")
            return redirect("/wallet")
        user.wallet_balance += amount
        wt = WalletTransaction(
            user_id=user.id, amount=amount,
            tx_type="credit", description="Wallet top-up"
        )
        db.session.add(wt)
        db.session.commit()
        flash(f"₹{amount:.2f} added to your wallet!", "success")
        return redirect("/wallet")

    transactions = WalletTransaction.query.filter_by(user_id=user.id)\
        .order_by(WalletTransaction.id.desc()).limit(20).all()
    return render_template("wallet.html", user=user, transactions=transactions)


# ================= PROFILE =================

@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    user = User.query.get(session["user_id"])

    if request.method == "POST":
        username = request.form.get("username")
        email = request.form.get("email")
        phone = request.form.get("phone")
        preferred_class = request.form.get("preferred_class")
        preferred_seat = request.form.get("preferred_seat")

        if not username or not email:
            flash("Name and Email are required!", "danger")
            return redirect("/profile")
        if phone:
            if not phone.isdigit() or len(phone) != 10:
                flash("Phone must be exactly 10 digits!", "danger")
                return redirect("/profile")

        file = request.files.get("profile_image")
        if file and file.filename != "" and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            unique_filename = f"{user.id}_{int(datetime.datetime.now().timestamp())}_{filename}"
            filepath = os.path.join(app.config["UPLOAD_FOLDER"], unique_filename)
            file.save(filepath)
            if user.profile_image != "default.png":
                old_path = os.path.join(app.config["UPLOAD_FOLDER"], user.profile_image)
                if os.path.exists(old_path):
                    os.remove(old_path)
            user.profile_image = unique_filename
            session["profile_image"] = unique_filename

        existing_user = User.query.filter(User.email == email, User.id != user.id).first()
        if existing_user:
            flash("Email already in use!", "danger")
            return redirect("/profile")

        user.username = username
        user.email = email
        user.phone = phone
        user.preferred_class = preferred_class
        user.preferred_seat = preferred_seat
        db.session.commit()
        flash("Profile Updated Successfully!", "success")
        return redirect("/profile")

    bookings = Booking.query.filter_by(user_id=user.id).all()
    total_bookings = len(bookings)
    cancelled = len([b for b in bookings if b.status == "CANCELLED"])
    upcoming = len([b for b in bookings if b.status == "CONFIRMED"])
    total_spent = sum(b.fare_paid for b in bookings if b.status == "CONFIRMED")

    return render_template("profile.html", user=user,
                           total_bookings=total_bookings, cancelled=cancelled,
                           upcoming=upcoming, total_spent=total_spent)


# ================= ADMIN ROUTES =================

@app.route("/admin", methods=["GET", "POST"])
@admin_required
def admin():
    if request.method == "POST":
        total_seats = int(request.form.get("seats", 100))
        g = int(request.form.get("seats_general", 0))
        sl = int(request.form.get("seats_sleeper", 0))
        ac3 = int(request.form.get("seats_3ac", 0))
        ac2 = int(request.form.get("seats_2ac", 0))
        ac1 = int(request.form.get("seats_1ac", 0))
        train = Train(
            train_number=request.form.get("train_number", ""),
            train_name=request.form["name"],
            source=request.form["source"],
            destination=request.form["destination"],
            departure=request.form["departure"],
            arrival=request.form["arrival"],
            total_seats=total_seats,
            available_seats=total_seats,
            fare=float(request.form["fare"]),
            running_days=request.form.get("running_days", "Mon,Tue,Wed,Thu,Fri,Sat,Sun"),
            seats_general=g, seats_sleeper=sl, seats_3ac=ac3, seats_2ac=ac2, seats_1ac=ac1
        )
        db.session.add(train)
        db.session.commit()
        flash("Train Added Successfully!", "success")

    date_filter = request.args.get("date", "")
    trains = Train.query.all()
    users = User.query.all()
    bookings = Booking.query.filter_by(journey_date=date_filter).all() if date_filter else Booking.query.all()
    total_revenue = sum(b.fare_paid for b in Booking.query.filter_by(status="CONFIRMED").all())
    contacts = Contact.query.order_by(Contact.id.desc()).limit(10).all()

    return render_template("admin.html", trains=trains, bookings=bookings,
                           total_users=len(users), total_trains=len(trains),
                           total_bookings=Booking.query.count(),
                           total_revenue=total_revenue,
                           date_filter=date_filter, contacts=contacts)


@app.route("/edit_train/<int:id>", methods=["GET", "POST"])
@admin_required
def edit_train(id):
    train = Train.query.get_or_404(id)
    if request.method == "POST":
        train.train_number = request.form.get("train_number", train.train_number)
        train.train_name = request.form["name"]
        train.source = request.form["source"]
        train.destination = request.form["destination"]
        train.departure = request.form["departure"]
        train.arrival = request.form["arrival"]
        train.total_seats = int(request.form["seats"])
        train.fare = float(request.form["fare"])
        train.running_days = request.form.get("running_days", train.running_days)
        train.seats_general = int(request.form.get("seats_general", 0))
        train.seats_sleeper = int(request.form.get("seats_sleeper", 0))
        train.seats_3ac = int(request.form.get("seats_3ac", 0))
        train.seats_2ac = int(request.form.get("seats_2ac", 0))
        train.seats_1ac = int(request.form.get("seats_1ac", 0))
        db.session.commit()
        flash("Train Updated Successfully!", "success")
        return redirect("/admin")
    return render_template("edit_train.html", train=train)


@app.route("/delete_train/<int:id>")
@admin_required
def delete_train(id):
    train = Train.query.get_or_404(id)
    db.session.delete(train)
    db.session.commit()
    flash("Train Deleted Successfully!", "warning")
    return redirect("/admin")


@app.route("/admin/users")
@admin_required
def admin_users():
    users = User.query.all()
    user_stats = []
    for u in users:
        bookings = Booking.query.filter_by(user_id=u.id).all()
        total = len(bookings)
        spent = sum(b.fare_paid for b in bookings if b.status == "CONFIRMED")
        user_stats.append({"user": u, "total_bookings": total, "total_spent": spent})
    return render_template("admin_users.html", user_stats=user_stats)


@app.route("/admin/delete_user/<int:id>")
@admin_required
def admin_delete_user(id):
    user = User.query.get_or_404(id)
    if user.role == "admin":
        flash("Cannot delete admin user!", "danger")
        return redirect("/admin/users")
    Booking.query.filter_by(user_id=id).delete()
    db.session.delete(user)
    db.session.commit()
    flash("User deleted successfully!", "warning")
    return redirect("/admin/users")


@app.route("/admin/export_bookings")
@admin_required
def export_bookings():
    bookings = Booking.query.all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["PNR", "Passenger", "Email", "Phone", "Train ID",
                     "Class", "Seat", "Fare", "Journey Date", "Booking Date", "Status", "Refund"])
    for b in bookings:
        writer.writerow([b.pnr, b.passenger_name, b.email, b.phone, b.train_id,
                         b.class_type, b.seat_number, b.fare_paid, b.journey_date,
                         b.booking_date, b.status, b.refund_amount])
    output.seek(0)
    return Response(output.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment;filename=bookings_{datetime.date.today()}.csv"})


# ================= ADMIN ANALYTICS =================

@app.route("/admin/analytics")
@admin_required
def admin_analytics():
    confirmed_bookings = Booking.query.filter_by(status="CONFIRMED").all()
    cancelled_bookings = Booking.query.filter_by(status="CANCELLED").all()
    total_bookings = Booking.query.count()

    # Monthly revenue (last 6 months)
    monthly_revenue = {}
    for b in confirmed_bookings:
        try:
            month = b.booking_date[:7]  # "YYYY-MM"
            monthly_revenue[month] = monthly_revenue.get(month, 0) + b.fare_paid
        except Exception:
            pass
    sorted_months = sorted(monthly_revenue.keys())[-6:]
    revenue_labels = sorted_months
    revenue_data = [round(monthly_revenue.get(m, 0), 2) for m in sorted_months]

    # Popular routes
    routes = {}
    for b in Booking.query.filter(Booking.status.in_(["CONFIRMED", "CANCELLED"])).all():
        train = Train.query.get(b.train_id)
        if train:
            route = f"{train.source}→{train.destination}"
            routes[route] = routes.get(route, 0) + 1
    top_routes = sorted(routes.items(), key=lambda x: x[1], reverse=True)[:5]
    route_labels = [r[0] for r in top_routes]
    route_data = [r[1] for r in top_routes]

    # Peak booking hours
    hour_counts = {}
    for b in Booking.query.all():
        if b.expiry_time:
            hr = (b.expiry_time - datetime.timedelta(minutes=5)).hour
            hour_counts[hr] = hour_counts.get(hr, 0) + 1
    hour_labels = [f"{h}:00" for h in range(24)]
    hour_data = [hour_counts.get(h, 0) for h in range(24)]

    # Cancellation percentage
    cancel_pct = round((len(cancelled_bookings) / total_bookings * 100), 1) if total_bookings else 0
    confirm_pct = round(100 - cancel_pct, 1)

    total_revenue = sum(b.fare_paid for b in confirmed_bookings)

    return render_template("admin_analytics.html",
                           revenue_labels=revenue_labels, revenue_data=revenue_data,
                           route_labels=route_labels, route_data=route_data,
                           hour_labels=hour_labels, hour_data=hour_data,
                           cancel_pct=cancel_pct, confirm_pct=confirm_pct,
                           total_revenue=total_revenue,
                           total_bookings=total_bookings,
                           confirmed_count=len(confirmed_bookings),
                           cancelled_count=len(cancelled_bookings))


# ================= PASSWORD =================

@app.route("/change_password", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "POST":
        user = User.query.get(session["user_id"])
        current = request.form["current_password"]
        new = request.form["new_password"]
        confirm = request.form["confirm_password"]
        if not check_password_hash(user.password, current):
            flash("Current password is incorrect!", "danger")
            return redirect("/change_password")
        if new != confirm:
            flash("New passwords do not match!", "danger")
            return redirect("/change_password")
        valid, message = validate_password(new)
        if not valid:
            flash(message, "danger")
            return redirect("/change_password")
        user.password = generate_password_hash(new)
        db.session.commit()
        flash("Password changed successfully!", "success")
        return redirect("/profile")
    return render_template("change_password.html")


@app.route("/forgot_password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form["email"].strip()
        user = User.query.filter_by(email=email).first()
        if user:
            token = serializer.dumps(email, salt="password-reset")
            reset_link = f"http://127.0.0.1:5000/reset_password/{token}"
            send_password_reset_email(email, reset_link)
            flash("Password reset link has been sent! (Check console for demo)", "success")
        else:
            flash("No account found with that email.", "danger")
        return redirect("/forgot_password")
    return render_template("forgot_password.html")


@app.route("/reset_password/<token>", methods=["GET", "POST"])
def reset_password(token):
    try:
        email = serializer.loads(token, salt="password-reset", max_age=1800)
    except Exception:
        flash("Reset link is invalid or expired!", "danger")
        return redirect("/forgot_password")
    if request.method == "POST":
        password = request.form["password"]
        confirm = request.form["confirm_password"]
        if password != confirm:
            flash("Passwords do not match!", "danger")
            return redirect(request.url)
        valid, message = validate_password(password)
        if not valid:
            flash(message, "danger")
            return redirect(request.url)
        user = User.query.filter_by(email=email).first()
        if user:
            user.password = generate_password_hash(password)
            db.session.commit()
            flash("Password reset successful! Please login.", "success")
            return redirect("/login")
    return render_template("reset_password.html", token=token)


# ================= STATIC PAGES =================

@app.route("/about")
def about():
    return render_template("about.html",
                           train_count=Train.query.count(),
                           user_count=User.query.count(),
                           booking_count=Booking.query.filter_by(status="CONFIRMED").count())


@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip()
        subject = request.form["subject"].strip()
        message = request.form["message"].strip()
        if not name or not email or not subject or not message:
            flash("All fields are required!", "danger")
            return redirect("/contact")
        contact_entry = Contact(
            user_id=session.get("user_id"), name=name, email=email,
            subject=subject, message=message,
            submitted_at=str(datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
        )
        db.session.add(contact_entry)
        db.session.commit()
        flash("Thank you for your feedback! We'll get back to you soon.", "success")
        return redirect("/contact")
    return render_template("contact.html")


@app.route("/schedule")
def schedule():
    trains = Train.query.order_by(Train.source).all()
    return render_template("schedule.html", trains=trains)


# ================= REST API =================

@app.route("/api/trains", methods=["GET"])
def api_trains():
    trains = Train.query.all()
    return jsonify([{
        "id": t.id, "number": t.train_number, "name": t.train_name,
        "source": t.source, "destination": t.destination,
        "departure": t.departure, "arrival": t.arrival,
        "available_seats": t.available_seats, "fare": t.fare,
        "status": t.live_status
    } for t in trains])


@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "message": "JSON body required"}), 400
    user = User.query.filter_by(email=data.get("email", "")).first()
    if user and check_password_hash(user.password, data.get("password", "")):
        return jsonify({
            "success": True,
            "user_id": user.id,
            "username": user.username,
            "email": user.email,
            "role": user.role,
            "wallet_balance": user.wallet_balance,
            "loyalty_points": user.loyalty_points
        })
    return jsonify({"success": False, "message": "Invalid credentials"}), 401


@app.route("/api/history", methods=["GET"])
def api_history():
    user_id = request.args.get("user_id")
    if not user_id:
        return jsonify({"success": False, "message": "user_id required"}), 400
    bookings = Booking.query.filter_by(user_id=user_id).order_by(Booking.id.desc()).all()
    result = []
    for b in bookings:
        train = Train.query.get(b.train_id)
        result.append({
            "pnr": b.pnr, "status": b.status,
            "train": train.train_name if train else "Unknown",
            "route": f"{train.source} → {train.destination}" if train else "",
            "class_type": b.class_type, "fare_paid": b.fare_paid,
            "journey_date": b.journey_date, "booking_date": b.booking_date,
            "passenger_count": b.passenger_count,
            "refund_amount": b.refund_amount
        })
    return jsonify({"success": True, "bookings": result})


@app.route("/api/book", methods=["POST"])
def api_book():
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "message": "JSON body required"}), 400
    user_id = data.get("user_id")
    train_id = data.get("train_id")
    class_type = data.get("class_type", "General")
    journey_date = data.get("journey_date")
    passenger_name = data.get("passenger_name", "Passenger")

    user = User.query.get(user_id)
    train = Train.query.get(train_id)
    if not user or not train:
        return jsonify({"success": False, "message": "Invalid user or train"}), 404

    available = get_class_seats(train, class_type)
    wl_number = None
    if available <= 0:
        wl_count = Booking.query.filter(
            Booking.train_id == train_id,
            Booking.class_type == class_type,
            Booking.status.like("WL%")
        ).count()
        wl_number = wl_count + 1
        status = f"WL{wl_number}"
    else:
        status = "CONFIRMED"
        decrement_class_seats(train, class_type)

    fare = calculate_fare(train.fare, class_type)
    pnr = generate_pnr()

    booking = Booking(
        user_id=user_id, train_id=train_id, pnr=pnr,
        passenger_name=passenger_name, email=user.email, phone="",
        gender="", berth_preference="", class_type=class_type,
        seat_number=allocate_seat_for_class(train, class_type) if not wl_number else "",
        fare_paid=fare, booking_date=str(datetime.date.today()),
        journey_date=journey_date or str(datetime.date.today()),
        status=status, waiting_list_number=wl_number, passenger_count=1
    )
    db.session.add(booking)
    db.session.commit()

    return jsonify({"success": True, "pnr": pnr, "status": status, "fare": fare})


# ================= RUN =================

if __name__ == "__main__":
    with app.app_context():
        db.drop_all()
        db.create_all()
        insert_sample_trains()
    app.run(debug=True)
