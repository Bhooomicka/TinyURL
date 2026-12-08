import os
import hmac
import string
import random
import validators
import qrcode
import io
import base64
import logging
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from datetime import datetime, timedelta

# --- Secrets (read from environment variables, never hardcoded) ---
SECRET_KEY = os.environ.get('SECRET_KEY')
API_KEY = os.environ.get('API_KEY')
if not SECRET_KEY or not API_KEY:
    raise RuntimeError(
        "Set the SECRET_KEY and API_KEY environment variables before starting the app "
        "(see README)."
    )

# --- App and Database Configuration ---
app = Flask(__name__)
app.config['SECRET_KEY'] = SECRET_KEY  # For flashing messages
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///urls.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# --- Logging Setup ---
logging.basicConfig(level=logging.INFO)

# --- Rate Limiting Setup ---
limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=["10 per minute"]  # Adjust as needed
)

# --- Simple API Key Authentication ---
def require_api_key():
    key = request.headers.get("x-api-key", "")
    # Constant-time comparison, so response timing doesn't leak how much of the key matched
    if not hmac.compare_digest(key.encode(), API_KEY.encode()):
        return jsonify({"error": "Unauthorized"}), 401

# --- Database Model ---
class Url(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    long_url = db.Column(db.String(500), nullable=False)
    short_url = db.Column(db.String(6), unique=True, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=True)  # Expiry timestamp

# --- Helper Function ---
def generate_short_url():
    """Generates a unique 6-character short URL."""
    characters = string.ascii_letters + string.digits
    while True:
        short_url = ''.join(random.choice(characters) for i in range(6))
        # Check if the generated URL already exists in the database
        if not Url.query.filter_by(short_url=short_url).first():
            return short_url

def full_short_link(short_url):
    """Builds the full link from the address the client used to reach the app
    (works locally, on your network and behind Docker's port mapping)."""
    return f"{request.host_url}{short_url}"

# --- Routes ---
@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        long_url = request.form['long_url']

        # 1. Link Validation
        if not validators.url(long_url):
            flash('The URL you entered is not valid. Please try again.')
            return render_template('index.html')

        found_url = Url.query.filter_by(long_url=long_url).first()
        if found_url and (not found_url.expires_at or found_url.expires_at > datetime.utcnow()):
            return redirect(url_for('show_result', short_url=found_url.short_url))

        short_url = generate_short_url()
        new_url = Url(long_url=long_url, short_url=short_url)
        db.session.add(new_url)
        db.session.commit()
        
        return redirect(url_for('show_result', short_url=short_url))

    return render_template('index.html')

@app.route('/<short_url>')
def redirect_to_long_url(short_url):
    """Redirects the short URL to the original long URL if not expired."""
    url_entry = Url.query.filter_by(short_url=short_url).first_or_404()
    if url_entry.expires_at and url_entry.expires_at < datetime.utcnow():
        return "This short URL has expired.", 410
    return redirect(url_entry.long_url)

@app.route('/result/<short_url>')
def show_result(short_url):
    """Shows the result page with the shortened URL and QR code."""
    url_entry = Url.query.filter_by(short_url=short_url).first_or_404()
    if url_entry.expires_at and url_entry.expires_at < datetime.utcnow():
        return "This short URL has expired.", 410

    full_short_url = full_short_link(url_entry.short_url)

    img = qrcode.make(full_short_url)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    qr_code_data = base64.b64encode(buf.getvalue()).decode('utf-8')

    expires_at = url_entry.expires_at.isoformat() if url_entry.expires_at else None

    return render_template('result.html', short_url=full_short_url, qr_code=qr_code_data, expires_at=expires_at)

@app.route('/api/shorten', methods=['POST'])
@limiter.limit("5 per minute")
def api_shorten():
    auth = require_api_key()
    if auth:
        return auth

    logging.info(f"Shorten request from {request.remote_addr}")

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'Request body must be a JSON object'}), 400
    long_url = data.get('long_url')
    expiry_minutes = data.get('expiry_minutes')

    if not long_url or not validators.url(long_url):
        return jsonify({'error': 'Invalid URL'}), 400

    found_url = Url.query.filter_by(long_url=long_url).first()
    expires_at = None
    if expiry_minutes:
        try:
            expires_at = datetime.utcnow() + timedelta(minutes=int(expiry_minutes))
        except Exception:
            return jsonify({'error': 'Invalid expiry_minutes'}), 400

    if found_url and (not found_url.expires_at or found_url.expires_at > datetime.utcnow()):
        short_url = found_url.short_url
        expires_at = found_url.expires_at
    else:
        short_url = generate_short_url()
        new_url = Url(long_url=long_url, short_url=short_url, expires_at=expires_at)
        db.session.add(new_url)
        db.session.commit()

    return jsonify({
        'short_url': full_short_link(short_url),
        'expires_at': expires_at.isoformat() if expires_at else None
    })

@app.route('/api/expand/<short_url>', methods=['GET'])
@limiter.limit("10 per minute")
def api_expand(short_url):
    auth = require_api_key()
    if auth:
        return auth

    logging.info(f"Expand request from {request.remote_addr}")

    url_entry = Url.query.filter_by(short_url=short_url).first()
    if not url_entry:
        return jsonify({'error': 'Short URL not found'}), 404
    if url_entry.expires_at and url_entry.expires_at < datetime.utcnow():
        return jsonify({'error': 'Short URL has expired'}), 410
    return jsonify({
        'long_url': url_entry.long_url,
        'expires_at': url_entry.expires_at.isoformat() if url_entry.expires_at else None
    })

# --- Main Block ---
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    # Safe defaults: debug off, only reachable from this machine.
    # Docker sets HOST=0.0.0.0 so the container port can be published.
    app.run(
        host=os.environ.get('HOST', '127.0.0.1'),
        port=int(os.environ.get('PORT', 5001)),
        debug=os.environ.get('FLASK_DEBUG') == '1',
    )