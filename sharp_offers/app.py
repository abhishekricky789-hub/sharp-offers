
import os
import re
import secrets
from datetime import datetime
from functools import wraps
from urllib.parse import urlparse

from dotenv import load_dotenv
load_dotenv()

from flask import (
    Flask, render_template, request, redirect,
    url_for, flash, session
)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename


app = Flask(__name__)

# Configuration
app.config["SECRET_KEY"] = os.getenv(
    "SECRET_KEY", "change-this-secret-before-deploying"
)

db_url = os.getenv("DATABASE_URL", "sqlite:///sharp_offers.db")

if db_url.startswith("mysql://"):
    db_url = db_url.replace("mysql://", "mysql+pymysql://", 1)

app.config["SQLALCHEMY_DATABASE_URI"] = db_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = os.path.join(
    app.root_path, "static", "uploads"
)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

db = SQLAlchemy(app)


# Offer Database Model
class Offer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, default="")
    price = db.Column(db.String(40), default="")
    offer_price = db.Column(db.String(40), default="")
    affiliate_url = db.Column(db.Text, nullable=False)
    image = db.Column(db.String(255), default="")
    category = db.Column(db.String(80), default="General")
    active = db.Column(db.Boolean, default=True)
    clicks = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# Admin Database Model
class Admin(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)


# Contact Message Database Model
class ContactMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), nullable=False)
    subject = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


def get_csrf_token():
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def validate_csrf_token():
    session_token = session.get("csrf_token")
    form_token = request.form.get("csrf_token", "")
    return bool(session_token and form_token and secrets.compare_digest(session_token, form_token))


@app.context_processor
def inject_csrf_token():
    return {"csrf_token": get_csrf_token}


# Admin Login Protection
def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("admin_id"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


def valid_http_url(value):
    parsed = urlparse(value or "")
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


# Homepage
@app.route("/")
def home():
    q = request.args.get("q", "").strip()

    query = Offer.query.filter_by(active=True)

    if q:
        query = query.filter(Offer.title.ilike(f"%{q}%"))

    offers = query.order_by(Offer.created_at.desc()).all()

    return render_template("index.html", offers=offers, q=q)


# Affiliate Link Click Tracking
@app.route("/go/<int:offer_id>")
def go(offer_id):
    offer = Offer.query.filter_by(
        id=offer_id, active=True
    ).first_or_404()

    offer.clicks += 1
    db.session.commit()

    return redirect(offer.affiliate_url)


# Public Informational Pages
@app.route("/about-us")
def about_us():
    return render_template(
        "about.html",
        title="About Us | Sharp Offers",
        meta_description="Learn how Sharp Offers helps shoppers discover daily deals, discounts, and curated shopping offers."
    )


@app.route("/contact-us", methods=["GET", "POST"])
def contact_us():
    errors = []
    form_data = {"name": "", "email": "", "subject": "", "message": ""}

    if request.method == "POST":
        if not validate_csrf_token():
            errors.append("Security check failed. Please refresh the page and try again.")
        else:
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip()
            subject = request.form.get("subject", "").strip()
            message = request.form.get("message", "").strip()
            form_data = {
                "name": name,
                "email": email,
                "subject": subject,
                "message": message,
            }

            if not name or len(name) > 120:
                errors.append("Please enter your name (1-120 characters).")
            if not email or len(email) > 160 or not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
                errors.append("Please enter a valid email address.")
            if not subject or len(subject) > 200:
                errors.append("Please enter a subject (1-200 characters).")
            if not message or len(message) < 10 or len(message) > 3000:
                errors.append("Please enter a message (10-3000 characters).")

            if not errors:
                entry = ContactMessage(
                    name=name,
                    email=email,
                    subject=subject,
                    message=message,
                )
                db.session.add(entry)
                db.session.commit()
                flash("Thank you! Your message has been received.")
                return redirect(url_for("contact_us"))

    return render_template(
        "contact.html",
        title="Contact Us | Sharp Offers",
        meta_description="Contact Sharp Offers using our secure online contact form for questions, feedback, or deal inquiries.",
        errors=errors,
        form_data=form_data,
    )


@app.route("/privacy-policy")
def privacy_policy():
    return render_template(
        "privacy.html",
        title="Privacy Policy | Sharp Offers",
        meta_description="Read the Sharp Offers Privacy Policy covering data collection, cookies, third-party links, and user privacy."
    )


@app.route("/affiliate-disclosure")
def affiliate_disclosure():
    return render_template(
        "affiliate_disclosure.html",
        title="Affiliate Disclosure | Sharp Offers",
        meta_description="Read the Sharp Offers Affiliate Disclosure explaining how qualifying affiliate links may earn a commission at no extra cost."
    )


# Owner Login
@app.route("/admin/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        admin = Admin.query.filter_by(username=username).first()

        if admin and check_password_hash(
            admin.password_hash, password
        ):
            session.clear()
            session["admin_id"] = admin.id
            return redirect(url_for("dashboard"))

        flash(
            "Invalid username or password. / ಬಳಕೆದಾರ ಹೆಸರು ಅಥವಾ ಪಾಸ್‌ವರ್ಡ್ ತಪ್ಪಾಗಿದೆ."
        )

    return render_template("login.html")


# Logout
@app.route("/admin/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


# Admin Dashboard
@app.route("/admin")
@admin_required
def dashboard():

    offers = Offer.query.order_by(
        Offer.created_at.desc()
    ).all()

    return render_template(
        "dashboard.html",
        offers=offers,
        total_clicks=sum(o.clicks for o in offers),
        active_count=sum(o.active for o in offers)
    )


# Add / Edit Offer
@app.route("/admin/offers/new", methods=["GET", "POST"])
@app.route(
    "/admin/offers/<int:offer_id>/edit",
    methods=["GET", "POST"]
)
@admin_required
def offer_form(offer_id=None):

    offer = (
        Offer.query.get_or_404(offer_id)
        if offer_id else Offer()
    )

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        affiliate_url = request.form.get(
            "affiliate_url", ""
        ).strip()

        if not title or not valid_http_url(affiliate_url):
            flash("Enter a product title and a valid affiliate URL.")
            return render_template("offer_form.html", offer=offer)

        offer.title = title
        offer.description = request.form.get(
            "description", ""
        ).strip()

        offer.price = request.form.get("price", "").strip()
        offer.offer_price = request.form.get(
            "offer_price", ""
        ).strip()

        offer.affiliate_url = affiliate_url

        offer.category = request.form.get(
            "category", "General"
        ).strip() or "General"

        offer.active = request.form.get("active") == "on"

        photo = request.files.get("image")

        if photo and photo.filename:

            if not allowed_file(photo.filename):
                flash("Image must be PNG, JPG, JPEG or WEBP.")
                return render_template("offer_form.html", offer=offer)

            filename = (
                secrets.token_hex(12)
                + "_"
                + secure_filename(photo.filename)
            )

            photo.save(
                os.path.join(
                    app.config["UPLOAD_FOLDER"], filename
                )
            )

            offer.image = filename

        if not offer.id:
            db.session.add(offer)

        db.session.commit()

        flash("Offer saved successfully. / ಆಫರ್ ಉಳಿಸಲಾಗಿದೆ.")

        return redirect(url_for("dashboard"))

    return render_template("offer_form.html", offer=offer)


# Delete Offer
@app.route(
    "/admin/offers/<int:offer_id>/delete",
    methods=["POST"]
)
@admin_required
def delete_offer(offer_id):

    offer = Offer.query.get_or_404(offer_id)

    db.session.delete(offer)
    db.session.commit()

    flash("Offer deleted.")

    return redirect(url_for("dashboard"))


# Create / Update Owner Account
with app.app_context():

    db.create_all()

    username = os.getenv(
        "ADMIN_USERNAME", "owner"
    ).strip()

    password = os.getenv("ADMIN_PASSWORD")

    if not password:
        raise RuntimeError(
            "Please configure ADMIN_PASSWORD in Render Environment."
        )

    admin = Admin.query.filter_by(
        username=username
    ).first()

    if admin:
        admin.password_hash = generate_password_hash(password)

    else:
        admin = Admin(
            username=username,
            password_hash=generate_password_hash(password)
        )
        db.session.add(admin)

    db.session.commit()


if __name__ == "__main__":

    app.run(
        debug=os.getenv("FLASK_DEBUG", "0") == "1"
    )
