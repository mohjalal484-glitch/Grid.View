import os
import secrets
import math
from pathlib import Path
from datetime import date
from werkzeug.utils import secure_filename
from PIL import Image, ImageOps, UnidentifiedImageError

from flask import Flask, abort, flash, redirect, render_template, request, send_from_directory, url_for
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import CSRFProtect, FlaskForm
from sqlalchemy import and_, inspect, or_, text
from werkzeug.security import check_password_hash, generate_password_hash
from wtforms import DateField, DecimalField, PasswordField, SelectField, StringField, TextAreaField
from wtforms.validators import DataRequired, Email, Length, NumberRange, Optional

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = "login"
csrf = CSRFProtect()


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    verification_status = db.Column(db.String(20), default="unverified", nullable=False)
    legal_name = db.Column(db.String(120))
    date_of_birth = db.Column(db.Date)
    address = db.Column(db.String(250))
    id_document_path = db.Column(db.String(500))
    selfie_path = db.Column(db.String(500))
    verification_submitted_at = db.Column(db.Date)
    created_at = db.Column(db.Date, default=date.today, nullable=False)
    gadgets = db.relationship("Gadget", backref="owner", lazy=True)

    def set_password(self, password):
        # PBKDF2 is available across supported Python builds; some Python 3.9
        # distributions omit hashlib.scrypt, Werkzeug's current default.
        self.password_hash = generate_password_hash(password, method="pbkdf2:sha256")

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Gadget(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(40), nullable=False)
    description = db.Column(db.Text, nullable=False)
    daily_rate = db.Column(db.Numeric(8, 2), nullable=False)
    location = db.Column(db.String(100), nullable=False)
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    image_url = db.Column(db.String(500))
    available = db.Column(db.Boolean, default=True, nullable=False)
    owner_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    bookings = db.relationship("Booking", backref="gadget", lazy=True)


class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    gadget_id = db.Column(db.Integer, db.ForeignKey("gadget.id"), nullable=False)
    renter_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), default="pending", nullable=False)
    pickup_code = db.Column(db.String(8), nullable=False)
    return_code = db.Column(db.String(8), nullable=False)
    created_at = db.Column(db.Date, default=date.today, nullable=False)
    renter = db.relationship("User", foreign_keys=[renter_id])

    @property
    def days(self):
        return (self.end_date - self.start_date).days + 1

    @property
    def total(self):
        return self.days * self.gadget.daily_rate


class SignupForm(FlaskForm):
    name = StringField("Full name", validators=[DataRequired(), Length(min=2, max=80)])
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=160)])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=8)])


class LoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired()])


class GadgetForm(FlaskForm):
    title = StringField("Gadget name", validators=[DataRequired(), Length(max=120)])
    category = SelectField("Category", choices=[("Camera", "Camera"), ("Computer", "Computer"), ("Audio", "Audio & mics"), ("Phone", "Phones"), ("Lighting", "Lighting"), ("Tools", "Tools & machines"), ("Other", "Other")], validators=[DataRequired()])
    description = TextAreaField("Description", validators=[DataRequired(), Length(max=2000)])
    daily_rate = DecimalField("Price per day", validators=[DataRequired(), NumberRange(min=0.5, max=1000000)], places=2)
    location = StringField("Pickup area", validators=[DataRequired(), Length(max=100)])
    image_url = StringField("Photo URL (optional)", validators=[Optional(), Length(max=500)])


class BookingForm(FlaskForm):
    start_date = DateField("From", validators=[DataRequired()], format="%Y-%m-%d")
    end_date = DateField("Through", validators=[DataRequired()], format="%Y-%m-%d")


class CodeForm(FlaskForm):
    code = StringField("Verification code", validators=[DataRequired(), Length(min=6, max=8)])


class KYCForm(FlaskForm):
    legal_name = StringField("Full legal name", validators=[DataRequired(), Length(min=2, max=120)])
    date_of_birth = DateField("Date of birth", validators=[DataRequired()], format="%Y-%m-%d")
    address = StringField("Home address", validators=[DataRequired(), Length(min=5, max=250)])


def create_app(test_config=None):
    instance_path = os.environ.get("GRIDVIEW_INSTANCE_PATH")
    app = Flask(__name__, instance_path=instance_path) if instance_path else Flask(__name__)
    secret_key = os.environ.get("GRIDVIEW_SECRET_KEY")
    if os.environ.get("GRIDVIEW_ENV", "development").lower() == "production" and not secret_key:
        raise RuntimeError("GRIDVIEW_SECRET_KEY must be set in production.")
    database_url = os.environ.get("DATABASE_URL", "sqlite:///gridview.db")
    if database_url.startswith("postgres://"):
        database_url = "postgresql+psycopg://" + database_url[len("postgres://"):]
    elif database_url.startswith("postgresql://"):
        database_url = "postgresql+psycopg://" + database_url[len("postgresql://"):]
    app.config.update(
        SECRET_KEY=secret_key or "dev-key-change-before-deploy-" + secrets.token_hex(16),
        SQLALCHEMY_DATABASE_URI=database_url,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("GRIDVIEW_COOKIE_SECURE", "false").lower() in {"1", "true", "yes", "on"},
        MAX_CONTENT_LENGTH=10 * 1024 * 1024,
        GRIDVIEW_REGION=os.environ.get("GRIDVIEW_REGION", "India"),
        GRIDVIEW_CURRENCY=os.environ.get("GRIDVIEW_CURRENCY", "INR"),
        GRIDVIEW_GPS_ENABLED=os.environ.get("GRIDVIEW_GPS_ENABLED", "true").lower() in {"1", "true", "yes", "on"},
        GRIDVIEW_GPS_RADIUS_KM=float(os.environ.get("GRIDVIEW_GPS_RADIUS_KM", "50")),
        GRIDVIEW_UPLOAD_FOLDER=os.environ.get("GRIDVIEW_UPLOAD_FOLDER", str(Path(app.instance_path) / "listing_uploads")),
        GRIDVIEW_VERIFICATION_FOLDER=os.environ.get("GRIDVIEW_VERIFICATION_FOLDER", str(Path(app.instance_path) / "private_verification")),
    )
    if test_config:
        app.config.update(test_config)
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    def save_listing_photo(upload):
        if not upload or not upload.filename:
            return None
        try:
            opened = Image.open(upload.stream)
            if opened.format not in {"JPEG", "PNG", "WEBP"}:
                raise ValueError("Use a JPG, PNG, or WebP gadget photo.")
            if opened.width * opened.height > 40_000_000:
                raise ValueError("That photo is too large to process. Choose an image under 40 megapixels.")
            image = ImageOps.exif_transpose(opened)
            image.thumbnail((1800, 1800))
            if image.mode not in ("RGB", "RGBA"):
                image = image.convert("RGB")
            folder = Path(app.config["GRIDVIEW_UPLOAD_FOLDER"])
            folder.mkdir(parents=True, exist_ok=True)
            filename = secrets.token_hex(20) + ".webp"
            image.save(folder / filename, format="WEBP", quality=84, method=5)
            return url_for("listing_photo", filename=filename)
        except (Image.DecompressionBombError, UnidentifiedImageError, OSError):
            raise ValueError("That file isn’t a readable image. Choose a JPG, PNG, or WebP photo.")

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    with app.app_context():
        db.create_all()
        # Add nullable GPS columns to existing SQLite installations without dropping data.
        gadget_columns = {column["name"] for column in inspect(db.engine).get_columns("gadget")}
        with db.engine.begin() as connection:
            if "latitude" not in gadget_columns:
                connection.execute(text("ALTER TABLE gadget ADD COLUMN latitude FLOAT"))
            if "longitude" not in gadget_columns:
                connection.execute(text("ALTER TABLE gadget ADD COLUMN longitude FLOAT"))

    @app.context_processor
    def inject_globals():
        symbols = {"INR": "₹", "USD": "$", "GBP": "£", "EUR": "€"}
        return {"categories": ["All gear", "Camera", "Computer", "Audio", "Phone", "Lighting", "Tools", "Other"], "is_admin": current_user.is_authenticated and current_user.email in [e.strip().lower() for e in os.environ.get("GRIDVIEW_ADMIN_EMAILS", "").split(",") if e.strip()], "region": app.config["GRIDVIEW_REGION"], "currency_code": app.config["GRIDVIEW_CURRENCY"], "currency_symbol": symbols.get(app.config["GRIDVIEW_CURRENCY"], app.config["GRIDVIEW_CURRENCY"] + " "), "gps_enabled": app.config["GRIDVIEW_GPS_ENABLED"], "gps_radius_km": app.config["GRIDVIEW_GPS_RADIUS_KM"]}

    @app.get("/uploads/<filename>")
    def listing_photo(filename):
        return send_from_directory(app.config["GRIDVIEW_UPLOAD_FOLDER"], filename)

    @app.get("/healthz")
    def healthz():
        db.session.execute(text("SELECT 1"))
        return {"status": "ok"}

    @app.route("/verification", methods=["GET", "POST"])
    @login_required
    def verification():
        form = KYCForm(obj=current_user)
        if form.validate_on_submit():
            id_file = request.files.get("id_document")
            selfie_file = request.files.get("selfie")
            id_allowed = bool(id_file and id_file.filename and id_file.mimetype in {"image/jpeg", "image/png", "application/pdf", "image/webp"})
            selfie_allowed = bool(selfie_file and selfie_file.filename and selfie_file.mimetype in {"image/jpeg", "image/png", "image/webp"})
            if not id_allowed or not selfie_allowed:
                flash("Upload an ID document and a clear selfie (JPG, PNG, WebP or PDF).", "error")
            elif form.date_of_birth.data >= date.today():
                flash("Enter a valid date of birth.", "error")
            else:
                # Files stay outside the static web directory and use opaque names.
                folder = Path(app.config["GRIDVIEW_VERIFICATION_FOLDER"])
                folder.mkdir(parents=True, exist_ok=True)
                saved = []
                for uploaded in (id_file, selfie_file):
                    suffix = Path(secure_filename(uploaded.filename)).suffix.lower()[:10]
                    filename = secrets.token_urlsafe(24) + suffix
                    uploaded.save(folder / filename)
                    saved.append(filename)
                for previous in (current_user.id_document_path, current_user.selfie_path):
                    if previous:
                        try:
                            (folder / previous).unlink(missing_ok=True)
                        except OSError:
                            pass
                current_user.legal_name = form.legal_name.data.strip()
                current_user.date_of_birth = form.date_of_birth.data
                current_user.address = form.address.data.strip()
                current_user.id_document_path, current_user.selfie_path = saved
                current_user.verification_status = "pending"
                current_user.verification_submitted_at = date.today()
                db.session.commit()
                flash("Verification submitted. You can rent once our team reviews your details.", "success")
                return redirect(url_for("dashboard"))
        return render_template("verification.html", form=form)

    @app.get("/admin/verifications")
    @login_required
    def review_verifications():
        if current_user.email not in [e.strip().lower() for e in os.environ.get("GRIDVIEW_ADMIN_EMAILS", "").split(",") if e.strip()]:
            abort(403)
        people = User.query.filter_by(verification_status="pending").order_by(User.id).all()
        return render_template("reviews.html", people=people)

    @app.post("/admin/verifications/<int:user_id>/<decision>")
    @login_required
    def decide_verification(user_id, decision):
        if current_user.email not in [e.strip().lower() for e in os.environ.get("GRIDVIEW_ADMIN_EMAILS", "").split(",") if e.strip()]:
            abort(403)
        person = db.get_or_404(User, user_id)
        if person.verification_status != "pending" or decision not in ("approve", "reject"):
            abort(400)
        person.verification_status = "verified" if decision == "approve" else "rejected"
        db.session.commit()
        flash(f"Verification {person.verification_status}.", "success")
        return redirect(url_for("review_verifications"))

    @app.get("/admin/verifications/<int:user_id>/file/<kind>")
    @login_required
    def verification_file(user_id, kind):
        from flask import send_file
        if current_user.email not in [e.strip().lower() for e in os.environ.get("GRIDVIEW_ADMIN_EMAILS", "").split(",") if e.strip()]:
            abort(403)
        person = db.get_or_404(User, user_id)
        filename = person.id_document_path if kind == "id" else person.selfie_path if kind == "selfie" else None
        if not filename:
            abort(404)
        return send_file(Path(app.config["GRIDVIEW_VERIFICATION_FOLDER"]) / filename, as_attachment=True)

    @app.route("/", methods=["GET", "POST"])
    def home():
        category = request.values.get("category", "All gear")
        query = Gadget.query.filter_by(available=True)
        if category != "All gear":
            query = query.filter_by(category=category)
        search = request.values.get("q", "").strip()
        if search:
            query = query.filter(or_(Gadget.title.ilike(f"%{search}%"), Gadget.description.ilike(f"%{search}%"), Gadget.location.ilike(f"%{search}%")))
        latitude, longitude = request.values.get("lat", type=float), request.values.get("lon", type=float)
        nearby = app.config["GRIDVIEW_GPS_ENABLED"] and latitude is not None and longitude is not None and -90 <= latitude <= 90 and -180 <= longitude <= 180
        gadgets = query.order_by(Gadget.id.desc()).all()
        if nearby:
            def distance_km(gadget):
                lat1, lat2 = math.radians(latitude), math.radians(gadget.latitude)
                dlat = lat2 - lat1
                dlon = math.radians(gadget.longitude - longitude)
                a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
                return 6371 * 2 * math.asin(math.sqrt(min(1, max(0, a))))
            gadgets = [gadget for gadget in gadgets if gadget.latitude is not None and gadget.longitude is not None and distance_km(gadget) <= app.config["GRIDVIEW_GPS_RADIUS_KM"]]
            gadgets.sort(key=distance_km)
        return render_template("home.html", gadgets=gadgets, category=category, search=search, nearby=nearby)

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if current_user.is_authenticated:
            return redirect(url_for("home"))
        form = SignupForm()
        if form.validate_on_submit():
            email = form.email.data.lower().strip()
            if User.query.filter_by(email=email).first():
                flash("That email is already registered.", "error")
            else:
                user = User(name=form.name.data.strip(), email=email)
                user.set_password(form.password.data)
                db.session.add(user)
                db.session.commit()
                login_user(user)
                flash("Welcome to Grid.View. Your account is ready.", "success")
                return redirect(url_for("home"))
        return render_template("auth.html", form=form, mode="register")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for("home"))
        form = LoginForm()
        if form.validate_on_submit():
            user = User.query.filter_by(email=form.email.data.lower().strip()).first()
            if user and user.check_password(form.password.data):
                login_user(user)
                return redirect(request.args.get("next") or url_for("home"))
            flash("Email or password didn’t match.", "error")
        return render_template("auth.html", form=form, mode="login")

    @app.post("/logout")
    @login_required
    def logout():
        logout_user()
        return redirect(url_for("home"))

    @app.route("/gadgets/new", methods=["GET", "POST"])
    @login_required
    def new_gadget():
        form = GadgetForm()
        if form.validate_on_submit():
            latitude, longitude = None, None
            if app.config["GRIDVIEW_GPS_ENABLED"]:
                try:
                    if request.form.get("latitude") or request.form.get("longitude"):
                        latitude, longitude = float(request.form["latitude"]), float(request.form["longitude"])
                        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
                            raise ValueError
                except (KeyError, ValueError):
                    flash("We couldn’t read that GPS location. Try sharing your location again.", "error")
                    return render_template("gadget_form.html", form=form, gadget=None, latitude=None, longitude=None, editing=False)
            try:
                uploaded_photo = save_listing_photo(request.files.get("image_file"))
            except ValueError as error:
                flash(str(error), "error")
                return render_template("gadget_form.html", form=form, gadget=None, latitude=None, longitude=None, editing=False)
            values = {key: form[key].data for key in ("title", "category", "description", "daily_rate", "location", "image_url")}
            if uploaded_photo:
                values["image_url"] = uploaded_photo
            gadget = Gadget(**values, latitude=latitude, longitude=longitude, owner_id=current_user.id)
            db.session.add(gadget)
            db.session.commit()
            flash("Your gadget is live.", "success")
            return redirect(url_for("gadget_detail", gadget_id=gadget.id))
        return render_template("gadget_form.html", form=form, gadget=None, latitude=None, longitude=None, editing=False)

    @app.route("/gadgets/<int:gadget_id>/edit", methods=["GET", "POST"])
    @login_required
    def edit_gadget(gadget_id):
        gadget = db.get_or_404(Gadget, gadget_id)
        if gadget.owner_id != current_user.id:
            abort(403)
        form = GadgetForm(obj=gadget)
        if form.validate_on_submit():
            latitude, longitude = None, None
            if app.config["GRIDVIEW_GPS_ENABLED"] and (request.form.get("latitude") or request.form.get("longitude")):
                try:
                    latitude, longitude = float(request.form["latitude"]), float(request.form["longitude"])
                    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
                        raise ValueError
                except (KeyError, ValueError):
                    flash("We couldn’t read that GPS location. Try sharing your location again.", "error")
                    return render_template("gadget_form.html", form=form, gadget=gadget, latitude=gadget.latitude, longitude=gadget.longitude, editing=True)
            try:
                uploaded_photo = save_listing_photo(request.files.get("image_file"))
            except ValueError as error:
                flash(str(error), "error")
                return render_template("gadget_form.html", form=form, gadget=gadget, latitude=gadget.latitude, longitude=gadget.longitude, editing=True)
            for key in ("title", "category", "description", "daily_rate", "location"):
                setattr(gadget, key, form[key].data)
            if uploaded_photo:
                gadget.image_url = uploaded_photo
            else:
                gadget.image_url = form.image_url.data
            gadget.latitude, gadget.longitude = latitude, longitude
            db.session.commit()
            flash("Your listing was updated.", "success")
            return redirect(url_for("gadget_detail", gadget_id=gadget.id))
        return render_template("gadget_form.html", form=form, gadget=gadget, latitude=gadget.latitude, longitude=gadget.longitude, editing=True)

    @app.route("/gadgets/<int:gadget_id>")
    def gadget_detail(gadget_id):
        gadget = db.get_or_404(Gadget, gadget_id)
        form = BookingForm()
        return render_template("gadget.html", gadget=gadget, form=form, today=date.today().isoformat())

    @app.post("/gadgets/<int:gadget_id>/book")
    @login_required
    def book_gadget(gadget_id):
        gadget = db.get_or_404(Gadget, gadget_id)
        form = BookingForm()
        if not form.validate_on_submit():
            flash("Choose valid rental dates.", "error")
        elif gadget.owner_id == current_user.id:
            flash("You can’t book your own gadget.", "error")
        elif form.start_date.data < date.today() or form.end_date.data < form.start_date.data:
            flash("Choose a date range starting today or later.", "error")
        elif not gadget.available:
            flash("This listing is currently unavailable.", "error")
        elif current_user.verification_status != "verified":
            flash("Complete buyer verification before requesting a rental.", "error")
            return redirect(url_for("verification"))
        else:
            overlap = Booking.query.filter(Booking.gadget_id == gadget.id, Booking.status.in_(["pending", "accepted", "active"]), Booking.start_date <= form.end_date.data, Booking.end_date >= form.start_date.data).first()
            if overlap:
                flash("Those dates overlap another request. Try a different range.", "error")
            else:
                booking = Booking(gadget_id=gadget.id, renter_id=current_user.id, start_date=form.start_date.data, end_date=form.end_date.data, pickup_code=f"{secrets.randbelow(1000000):06d}", return_code=f"{secrets.randbelow(1000000):06d}")
                db.session.add(booking)
                db.session.commit()
                flash("Request sent. The owner will review it.", "success")
                return redirect(url_for("dashboard"))
        return redirect(url_for("gadget_detail", gadget_id=gadget.id))

    @app.get("/dashboard")
    @login_required
    def dashboard():
        rentals = Booking.query.filter_by(renter_id=current_user.id).order_by(Booking.id.desc()).all()
        requests = Booking.query.join(Gadget).filter(Gadget.owner_id == current_user.id).order_by(Booking.id.desc()).all()
        return render_template("dashboard.html", rentals=rentals, requests=requests, gadgets=Gadget.query.filter_by(owner_id=current_user.id).order_by(Gadget.id.desc()).all(), code_form=CodeForm())

    @app.post("/bookings/<int:booking_id>/<action>")
    @login_required
    def booking_action(booking_id, action):
        booking = db.get_or_404(Booking, booking_id)
        owner = booking.gadget.owner_id == current_user.id
        renter = booking.renter_id == current_user.id
        if action == "accept" and owner and booking.status == "pending":
            booking.status = "accepted"
            flash("Request accepted. Share pickup details and verify the handoff in person.", "success")
        elif action == "decline" and owner and booking.status == "pending":
            booking.status = "declined"
        elif action in ("pickup", "return") and owner and booking.status in (("accepted",) if action == "pickup" else ("active",)):
            form = CodeForm()
            expected = booking.pickup_code if action == "pickup" else booking.return_code
            if form.validate_on_submit() and secrets.compare_digest(form.code.data.strip(), expected):
                booking.status = "active" if action == "pickup" else "returned"
                flash("Pickup verified. Rental is active." if action == "pickup" else "Return verified. Rental complete.", "success")
            else:
                flash("That code didn’t match. Ask the renter to check their rental details.", "error")
        else:
            abort(403)
        db.session.commit()
        return redirect(url_for("dashboard"))

    @app.post("/gadgets/<int:gadget_id>/availability")
    @login_required
    def toggle_availability(gadget_id):
        gadget = db.get_or_404(Gadget, gadget_id)
        if gadget.owner_id != current_user.id:
            abort(403)
        gadget.available = not gadget.available
        db.session.commit()
        flash("Listing availability updated.", "success")
        return redirect(url_for("dashboard"))

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("error.html", code=404, message="We couldn’t find that page."), 404

    return app


def main():
    app = create_app()
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")), debug=os.environ.get("FLASK_DEBUG") == "1")
