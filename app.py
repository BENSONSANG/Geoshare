
import os
import secrets
from datetime import datetime, timezone
from functools import wraps

from flask import (
    Flask, render_template, request,
    redirect, url_for, session, jsonify,
    abort
)
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")

#The production configuration
app.config.update(
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=1800
)

client = MongoClient(os.getenv("MONGO_URI"))
db = client[os.getenv("DATABASE_NAME", "geoshare")]

links = db.links
locations = db.locations

BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:5000")


def admin_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("login"))
        return func(*args, **kwargs)
    return wrapper


@app.route("/")
def home():
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")

        if (
            secrets.compare_digest(
                username, os.getenv("ADMIN_USERNAME", "")
            )
            and secrets.compare_digest(
                password, os.getenv("ADMIN_PASSWORD", "")
            )
        ):
            session["admin"] = True
            return redirect(url_for("dashboard"))

        return render_template(
            "login.html", error="Invalid login details"
        )

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))



@app.route("/dashboard")
@admin_required
def dashboard():
    all_links = list(links.find().sort("created_at", -1))

    all_locations = list(
        locations.find().sort("shared_at", -1)
    )

    # Convert MongoDB records into JSON-compatible data
    map_locations = []

    for item in all_locations:
        map_locations.append({
            "label": item["label"],
            "latitude": item["latitude"],
            "longitude": item["longitude"],
            "accuracy": item["accuracy"],
            "shared_at": item["shared_at"].isoformat()
        })

    return render_template(
        "dashboard.html",
        links=all_links,
        locations=map_locations
    )

@app.route("/create-link", methods=["POST"])
@admin_required
def create_link():
    label = request.form.get("label", "").strip()

    if not label or len(label) > 100:
        abort(400)

    token = secrets.token_urlsafe(32)

    links.insert_one({
        "token": token,
        "label": label,
        "created_at": datetime.now(timezone.utc),
        "active": True
    })

    return redirect(url_for("dashboard"))


@app.route("/share/<token>")
def share_location(token):
    link = links.find_one({
        "token": token,
        "active": True
    })

    if not link:
        abort(404)

    return render_template(
        "index.html",
        token=token,
        label=link["label"]
    )


@app.route("/api/location/<token>", methods=["POST"])
def save_location(token):
    link = links.find_one({
        "token": token,
        "active": True
    })

    if not link:
        return jsonify({"error": "Invalid or expired link"}), 404

    data = request.get_json(silent=True) or {}

    if data.get("consent") is not True:
        return jsonify({"error": "Consent is required"}), 400

    try:
        latitude = float(data["latitude"])
        longitude = float(data["longitude"])
        accuracy = float(data["accuracy"])

        if (
            not -90 <= latitude <= 90
            or not -180 <= longitude <= 180
            or not 0 <= accuracy <= 100000
        ):
            raise ValueError()

    except (KeyError, TypeError, ValueError):
        return jsonify({"error": "Invalid coordinates"}), 400

    locations.insert_one({
        "token": token,
        "label": link["label"],
        "latitude": latitude,
        "longitude": longitude,
        "accuracy": accuracy,
        "consent": True,
        "shared_at": datetime.now(timezone.utc)
    })

    return jsonify({
        "success": True,
        "message": "Location shared successfully"
    })


@app.route("/deactivate/<token>", methods=["POST"])
@admin_required
def deactivate_link(token):
    links.update_one(
        {"token": token},
        {"$set": {"active": False}}
    )
    return redirect(url_for("dashboard"))
@app.route("/health")
def health():
    return jsonify({"status": "healthy"})

if __name__ == "__main__":
    app.run(debug=True)

