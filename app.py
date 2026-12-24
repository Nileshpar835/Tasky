"""
Flask Task Manager Application
A production-ready task management web application with authentication
"""
import csv
import io
import json
import logging
import os
import secrets
import smtplib
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from urllib.parse import urljoin, urlparse

from email_validator import EmailNotValidError, validate_email
from flask import Flask, Response, flash, jsonify, redirect, render_template, request, send_from_directory, url_for
from flask_bcrypt import Bcrypt
from flask_compress import Compress
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_login import (
    LoginManager,
    UserMixin,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from flask_wtf.csrf import CSRFError, CSRFProtect
from werkzeug.middleware.proxy_fix import ProxyFix

from config import config
from utils.ai_assistant import run_assistant_query
from utils.db import PasswordResetModel, TaskModel, UserModel

VALID_PRIORITIES = {'Low', 'Medium', 'High'}
VALID_THEMES = {'light', 'dark'}
VALID_SORTS = {'newest', 'deadline', 'priority'}
VALID_VIEWS = {'all', 'today', 'upcoming', 'overdue'}
VALID_BULK_ACTIONS = {'complete', 'pending', 'delete'}
VALID_RECURRENCES = {'none', 'daily', 'weekdays', 'weekly', 'monthly'}
MIN_PASSWORD_LENGTH = 8
MAX_TAGS_PER_TASK = 8
MAX_TAG_LENGTH = 24
MAX_SUBTASKS_PER_TASK = 20

# Initialize Flask app
app = Flask(__name__)

# Trust Render's reverse proxy headers (X-Forwarded-For/Proto/Host) so rate limiting
# and external URLs use real client IP and HTTPS scheme instead of 127.0.0.1
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

# Asset cache-busting version (set via env on deploy or short boot timestamp)
ASSET_VERSION = os.getenv('RENDER_GIT_COMMIT', str(int(time.time())))[:8]

# Load configuration
env = os.getenv('FLASK_ENV', 'development')
config_cls = config.get(env, config['default'])
app.config.from_object(config_cls)
app.config.setdefault('SEND_FILE_MAX_AGE_DEFAULT', 86400)  # Cache static assets for 24h
config_cls.init_app(app)

# Configure logging so warnings and errors show cleanly in Render logs
if not app.logger.handlers:
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s %(levelname)s %(name)s: %(message)s'
    )
app.logger.setLevel(logging.INFO)

# Initialize extensions
bcrypt = Bcrypt(app)
csrf = CSRFProtect(app)
Compress(app)
limiter = Limiter(
    key_func=get_remote_address,
    app=app,
    default_limits=['200 per day', '60 per minute'],
    storage_uri=os.getenv('RATELIMIT_STORAGE_URI', 'memory://'),
)

login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please log in to access this page.'
login_manager.login_message_category = 'info'


# ==================== Helpers ====================

def _is_safe_redirect_url(target):
    """Ensure redirect target stays on the same host with http/https scheme."""
    if not target:
        return False
    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, target))
    return (
        test_url.scheme in ('http', 'https')
        and ref_url.netloc == test_url.netloc
    )


def _normalize_email(raw_email):
    """Validate and normalize an email address, returning None if invalid."""
    if not isinstance(raw_email, str):
        return None
    try:
        return validate_email(raw_email.strip(), check_deliverability=False).normalized
    except EmailNotValidError:
        return None


def _parse_positive_int(raw_value, default=1):
    """Safely parse a positive integer query parameter."""
    try:
        return max(1, int(raw_value))
    except (TypeError, ValueError):
        return default


def _parse_tags(raw_tags):
    """Parse comma-separated string or list of tags into a deduplicated lowercase list."""
    if raw_tags is None or raw_tags == '':
        return []
    if isinstance(raw_tags, list):
        candidates = [str(item) for item in raw_tags]
    elif isinstance(raw_tags, str):
        candidates = raw_tags.split(',')
    else:
        return []

    cleaned = []
    seen = set()
    for item in candidates:
        tag = item.strip().lower()[:MAX_TAG_LENGTH]
        if tag and tag not in seen:
            seen.add(tag)
            cleaned.append(tag)
            if len(cleaned) >= MAX_TAGS_PER_TASK:
                break
    return cleaned


def _extract_task_payload(source):
    """Validate and normalize task fields from a form or JSON dict."""
    if not isinstance(source, dict):
        return None, 'Invalid request payload.'

    raw_title = source.get('title', '')
    raw_description = source.get('description', '')
    raw_priority = source.get('priority', 'Medium')
    raw_deadline = source.get('deadline', '')
    raw_tags = source.get('tags', '')
    raw_recurrence = source.get('recurrence', 'none')

    if not all(isinstance(v, str) for v in (raw_title, raw_description, raw_priority, raw_deadline)):
        return None, 'Task fields must be strings.'

    title = raw_title.strip()
    description = raw_description.strip()
    priority = raw_priority.strip() or 'Medium'
    deadline_str = raw_deadline.strip()
    tags = _parse_tags(raw_tags)
    recurrence = str(raw_recurrence).strip().lower() if raw_recurrence else 'none'
    if recurrence not in VALID_RECURRENCES:
        recurrence = 'none'

    if not title:
        return None, 'Task title is required.'

    if priority not in VALID_PRIORITIES:
        return None, 'Invalid priority. Must be Low, Medium, or High.'

    deadline = None
    if deadline_str:
        try:
            deadline = datetime.strptime(deadline_str, '%Y-%m-%d').replace(tzinfo=timezone.utc)
        except ValueError:
            return None, 'Invalid deadline format. Use YYYY-MM-DD.'

    return {
        'title': title,
        'description': description,
        'priority': priority,
        'deadline': deadline,
        'tags': tags,
        'recurrence': recurrence,
    }, None


def _serialize_web_task(task):
    """Serialize a task document for zero-reload AJAX responses."""
    deadline = task.get('deadline')
    return {
        'id': str(task['_id']),
        'title': task['title'],
        'description': task.get('description', ''),
        'priority': task['priority'],
        'deadline': deadline.strftime('%Y-%m-%d') if deadline else '',
        'deadline_label': deadline.strftime('%b %d, %Y') if deadline else '',
        'tags': task.get('tags') or [],
        'recurrence': task.get('recurrence', 'none'),
        'pinned': bool(task.get('pinned', False)),
        'subtasks': task.get('subtasks') or [],
        'completed': bool(task.get('completed', False)),
    }


def _next_recurrence_deadline(deadline, recurrence):
    """Compute the next due date for a recurring task."""
    base = deadline or datetime.now(timezone.utc)
    if base.tzinfo is None:
        base = base.replace(tzinfo=timezone.utc)
    base = datetime(base.year, base.month, base.day, tzinfo=timezone.utc)
    if recurrence == 'daily':
        return base + timedelta(days=1)
    if recurrence == 'weekdays':
        nxt = base + timedelta(days=1)
        while nxt.weekday() >= 5:
            nxt += timedelta(days=1)
        return nxt
    if recurrence == 'weekly':
        return base + timedelta(days=7)
    if recurrence == 'monthly':
        year = base.year + (1 if base.month == 12 else 0)
        month = 1 if base.month == 12 else base.month + 1
        # Clamp day to valid end of month
        for day in (base.day, 30, 29, 28):
            try:
                return datetime(year, month, day, tzinfo=timezone.utc)
            except ValueError:
                continue
    return None


def _csv_safe(value):
    """Prevent spreadsheet formula injection in exported CSV cells."""
    text = str(value if value is not None else '')
    if text and text[0] in ('=', '+', '-', '@', '\t', '\r'):
        return "'" + text
    return text


def _send_email(recipient_email, subject, body):
    """Send an email via Resend HTTPS API (preferred on Render) or SMTP fallback."""
    resend_api_key = app.config.get('RESEND_API_KEY')
    if resend_api_key:
        payload = json.dumps({
            'from': app.config.get('EMAIL_FROM', 'Tasky <onboarding@resend.dev>'),
            'to': [recipient_email],
            'subject': subject,
            'text': body,
        }).encode('utf-8')
        req = urllib.request.Request(
            'https://api.resend.com/emails',
            data=payload,
            headers={
                'Authorization': f'Bearer {resend_api_key}',
                'Content-Type': 'application/json',
            },
            method='POST',
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            return 200 <= resp.status < 300

    mail_username = app.config.get('MAIL_USERNAME')
    mail_password = app.config.get('MAIL_PASSWORD')
    if not mail_username or not mail_password:
        app.logger.warning(
            'Email requested (%s) but neither RESEND_API_KEY nor SMTP credentials are configured.',
            subject,
        )
        return False

    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = mail_username
    msg['To'] = recipient_email
    msg.set_content(body)

    with smtplib.SMTP(app.config['MAIL_SERVER'], app.config['MAIL_PORT'], timeout=10) as server:
        if app.config.get('MAIL_USE_TLS', True):
            server.starttls()
        server.login(mail_username, mail_password)
        server.send_message(msg)
    return True


def _email_is_configured():
    return bool(app.config.get('RESEND_API_KEY') or (app.config.get('MAIL_USERNAME') and app.config.get('MAIL_PASSWORD')))


def _send_password_reset_email(recipient_email, reset_link):
    """Send password reset email."""
    subject = 'Tasky - Password Reset Request'
    body = (
        'You requested a password reset for your Tasky account.\n\n'
        f'Reset your password using this link (expires in 1 hour):\n{reset_link}\n\n'
        'If you did not request this, you can safely ignore this email.'
    )
    return _send_email(recipient_email, subject, body)


def _format_reminder_email(name, summary):
    """Format a plain-text due/overdue task reminder email."""
    lines = [f"Hi {name},", "", "Here is your Tasky task reminder:"]
    overdue = summary.get('overdue') or []
    due_today = summary.get('due_today') or []
    if overdue:
        lines.append("")
        lines.append(f"Overdue ({len(overdue)}):")
        for t in overdue:
            dl = t['deadline'].strftime('%Y-%m-%d') if t.get('deadline') else ''
            lines.append(f"  - [{t.get('priority', 'Medium')}] {t.get('title', '')} (due {dl})")
    if due_today:
        lines.append("")
        lines.append(f"Due Today ({len(due_today)}):")
        for t in due_today:
            lines.append(f"  - [{t.get('priority', 'Medium')}] {t.get('title', '')}")
    if not overdue and not due_today:
        lines.extend(["", "You have no overdue or due-today tasks right now. Great job!"])
    lines.extend(["", "Open Tasky to manage your tasks."])
    return "\n".join(lines)


# User class for Flask-Login
class User(UserMixin):
    """User class for authentication"""

    def __init__(self, user_data):
        self.id = str(user_data['_id'])
        self.name = user_data['name']
        self.email = user_data['email']
        prefs = user_data.get('preferences') or {}
        self.preferences = {
            'theme': prefs.get('theme', 'light'),
            'notifications': prefs.get('notifications', True),
        }
        self.bio = user_data.get('bio', '')
        self.profile_picture = user_data.get('profile_picture')
        self.created_at = user_data.get('created_at')


# Lightweight bounded TTL cache for Flask-Login user_loader (avoids 1 Atlas RTT per request)
_USER_CACHE_TTL = 30.0  # seconds
_USER_CACHE_MAX = 512
_user_cache = {}
_user_cache_lock = threading.Lock()
_query_pool = ThreadPoolExecutor(max_workers=4)


def _get_cached_user(user_id):
    with _user_cache_lock:
        entry = _user_cache.get(user_id)
        if entry and entry[1] > time.monotonic():
            return entry[0]
        if entry:
            _user_cache.pop(user_id, None)
    return None


def _set_cached_user(user_id, user_data):
    with _user_cache_lock:
        now = time.monotonic()
        if len(_user_cache) >= _USER_CACHE_MAX:
            # Drop expired entries first, then oldest quarter instead of flushing all
            expired = [k for k, v in _user_cache.items() if v[1] <= now]
            for k in expired:
                _user_cache.pop(k, None)
            if len(_user_cache) >= _USER_CACHE_MAX:
                oldest = sorted(_user_cache.items(), key=lambda item: item[1][1])
                for k, _ in oldest[: max(1, _USER_CACHE_MAX // 4)]:
                    _user_cache.pop(k, None)
        _user_cache[user_id] = (user_data, now + _USER_CACHE_TTL)


def _invalidate_cached_user(user_id):
    with _user_cache_lock:
        _user_cache.pop(str(user_id), None)


@login_manager.user_loader
def load_user(user_id):
    """Load user by ID with short in-memory TTL caching and no password hash."""
    cached = _get_cached_user(user_id)
    if cached is not None:
        return User(cached)

    user_data = UserModel.find_by_id(user_id, projection={'password': 0})
    if user_data:
        _set_cached_user(user_id, user_data)
        return User(user_data)
    return None


@app.after_request
def add_security_headers(response):
    """Attach lightweight security and static cache headers to every response."""
    response.headers.setdefault('X-Content-Type-Options', 'nosniff')
    response.headers.setdefault('X-Frame-Options', 'SAMEORIGIN')
    response.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
    if request.path.startswith('/static/icons/'):
        response.headers['Cache-Control'] = 'public, max-age=604800, immutable'
    return response


# ==================== Routes ====================

# Health Check API
@app.route('/api/health')
def health_check():
    """Health check endpoint"""
    return jsonify({'status': 'healthy'}), 200


# PWA Service Worker (must be served from root scope)
@app.route('/sw.js')
def service_worker():
    """Serve service worker from root scope with no-cache header."""
    response = send_from_directory(app.static_folder, 'sw.js', mimetype='application/javascript')
    response.headers['Cache-Control'] = 'no-cache'
    return response


# Home / Landing Page
@app.route('/')
def index():
    """Landing page"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('index.html')


# Authentication Routes
@app.route('/register', methods=['GET', 'POST'])
@limiter.limit('10 per minute', methods=['POST'])
def register():
    """User registration"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = _normalize_email(request.form.get('email', ''))
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        # Validation
        if not all([name, request.form.get('email', '').strip(), password, confirm_password]):
            flash('All fields are required.', 'danger')
            return render_template('register.html')

        if not email:
            flash('Please enter a valid email address.', 'danger')
            return render_template('register.html')

        if password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return render_template('register.html')

        if len(password) < MIN_PASSWORD_LENGTH:
            flash(f'Password must be at least {MIN_PASSWORD_LENGTH} characters long.', 'danger')
            return render_template('register.html')

        # Check if user already exists
        if UserModel.find_by_email(email):
            flash('Email already registered. Please log in.', 'warning')
            return redirect(url_for('login'))

        # Hash password and create user
        try:
            password_hash = bcrypt.generate_password_hash(password).decode('utf-8')
            UserModel.create_user(name, email, password_hash)

            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('login'))

        except Exception:
            app.logger.exception('User registration failed')
            flash('Registration failed. Please try again later.', 'danger')
            return render_template('register.html')

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
@limiter.limit('15 per minute', methods=['POST'])
def login():
    """User login"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        remember = bool(request.form.get('remember'))

        if not email or not password:
            flash('Please provide both email and password.', 'danger')
            return render_template('login.html')

        # Find user
        user_data = UserModel.find_by_email(email)

        if user_data and bcrypt.check_password_hash(user_data['password'], password):
            user = User(user_data)
            login_user(user, remember=remember)

            # Only redirect to local/safe next URLs
            next_page = request.args.get('next')
            flash(f'Welcome back, {user.name}!', 'success')
            if _is_safe_redirect_url(next_page):
                return redirect(next_page)
            return redirect(url_for('dashboard'))

        flash('Invalid email or password.', 'danger')
        return render_template('login.html')

    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    """User logout"""
    _invalidate_cached_user(current_user.id)
    logout_user()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('index'))


# Dashboard
@app.route('/dashboard')
@login_required
def dashboard():
    """User dashboard with task overview, smart views, tags, and sorting"""
    # Get filter parameters
    status_filter = request.args.get('status', 'all')
    priority_filter = request.args.get('priority', 'all')
    view_filter = request.args.get('view', 'all')
    tag_filter = request.args.get('tag', '').strip().lower()
    sort_by = request.args.get('sort', 'newest')
    search_query = request.args.get('search', '').strip()
    page = _parse_positive_int(request.args.get('page', 1))

    if view_filter not in VALID_VIEWS:
        view_filter = 'all'
    if sort_by not in VALID_SORTS:
        sort_by = 'newest'

    # Build filters
    filters = {}
    if status_filter == 'completed':
        filters['completed'] = True
    elif status_filter == 'pending':
        filters['completed'] = False
    else:
        status_filter = 'all'

    normalized_priority = priority_filter.capitalize()
    if normalized_priority in VALID_PRIORITIES:
        filters['priority'] = normalized_priority
        priority_filter = priority_filter.lower()
    else:
        priority_filter = 'all'

    if view_filter != 'all':
        filters['view'] = view_filter

    if tag_filter:
        filters['tag'] = tag_filter

    if search_query:
        filters['search'] = search_query

    # Run task list + statistics aggregations in parallel to cut Atlas latency ~in half
    tasks_future = _query_pool.submit(
        TaskModel.find_by_user,
        current_user.id,
        filters=filters,
        page=page,
        per_page=app.config['TASKS_PER_PAGE'],
        sort_by=sort_by,
    )
    stats_future = _query_pool.submit(TaskModel.get_statistics, current_user.id)

    tasks_data = tasks_future.result()
    stats = stats_future.result()

    return render_template(
        'dashboard.html',
        tasks=tasks_data['tasks'],
        stats=stats,
        pagination=tasks_data,
        status_filter=status_filter,
        priority_filter=priority_filter,
        view_filter=view_filter,
        tag_filter=tag_filter,
        sort_by=sort_by,
        search_query=search_query
    )


@app.route('/tasks/export')
@login_required
def export_tasks_csv():
    """Stream all of the current user's tasks as a CSV download (low memory)."""
    def generate():
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(['Title', 'Description', 'Priority', 'Status', 'Deadline', 'Tags', 'Created At'])
        yield buffer.getvalue()
        buffer.seek(0)
        buffer.truncate(0)

        for task in TaskModel.export_by_user(current_user.id):
            deadline = task.get('deadline')
            created_at = task.get('created_at')
            writer.writerow([
                _csv_safe(task.get('title', '')),
                _csv_safe(task.get('description', '')),
                _csv_safe(task.get('priority', 'Medium')),
                'Completed' if task.get('completed') else 'Pending',
                deadline.strftime('%Y-%m-%d') if deadline else '',
                _csv_safe(', '.join(task.get('tags') or [])),
                created_at.strftime('%Y-%m-%d %H:%M') if created_at else '',
            ])
            yield buffer.getvalue()
            buffer.seek(0)
            buffer.truncate(0)

    return Response(
        generate(),
        mimetype='text/csv; charset=utf-8',
        headers={'Content-Disposition': 'attachment; filename="tasky-tasks.csv"'},
    )


@app.route('/task/bulk', methods=['POST'])
@login_required
def bulk_task_action():
    """Perform bulk complete, pending, or delete on selected tasks owned by current_user."""
    data = request.get_json(silent=True) or {}
    task_ids = data.get('task_ids')
    action = data.get('action')

    if not isinstance(task_ids, list) or not task_ids:
        return jsonify({'success': False, 'message': 'No tasks selected.'}), 400

    if action not in VALID_BULK_ACTIONS:
        return jsonify({'success': False, 'message': 'Invalid bulk action.'}), 400

    try:
        affected = TaskModel.bulk_action(current_user.id, task_ids[:100], action)
        return jsonify({
            'success': True,
            'affected': affected,
            'message': f'Updated {affected} task(s).'
        })
    except Exception:
        app.logger.exception('Bulk task action failed')
        return jsonify({'success': False, 'message': 'Bulk action failed.'}), 500


# Task Management Routes
@app.route('/task/create', methods=['GET', 'POST'])
@login_required
def create_task():
    """Create new task"""
    if request.method == 'POST':
        is_json = request.is_json
        source = request.get_json(silent=True) if is_json else request.form.to_dict()
        payload, error = _extract_task_payload(source)

        if error:
            if is_json:
                return jsonify({'success': False, 'message': error}), 400
            flash(error, 'danger')
            return render_template('create_task.html')

        try:
            task = TaskModel.create_task(
                current_user.id,
                payload['title'],
                payload['description'],
                payload['priority'],
                payload['deadline'],
                tags=payload['tags'],
                recurrence=payload['recurrence'],
                return_doc=True,
            )
            if is_json:
                return jsonify({
                    'success': True,
                    'message': 'Task created successfully!',
                    'task_id': str(task['_id']),
                    'task': _serialize_web_task(task),
                })
            flash('Task created successfully!', 'success')
            return redirect(url_for('dashboard'))

        except Exception:
            app.logger.exception('Failed to create task')
            if is_json:
                return jsonify({'success': False, 'message': 'Failed to create task.'}), 500
            flash('Failed to create task. Please try again.', 'danger')
            return render_template('create_task.html')

    return render_template('create_task.html')


@app.route('/task/edit/<task_id>', methods=['GET', 'POST'])
@login_required
def edit_task(task_id):
    """Edit existing task"""
    task = TaskModel.find_by_id(task_id)

    if not task:
        if request.is_json:
            return jsonify({'success': False, 'message': 'Task not found.'}), 404
        flash('Task not found.', 'danger')
        return redirect(url_for('dashboard'))

    # Check ownership
    if str(task['user_id']) != current_user.id:
        if request.is_json:
            return jsonify({'success': False, 'message': 'Unauthorized.'}), 403
        flash('You do not have permission to edit this task.', 'danger')
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        is_json = request.is_json
        source = request.get_json(silent=True) if is_json else request.form.to_dict()
        payload, error = _extract_task_payload(source)

        if error:
            if is_json:
                return jsonify({'success': False, 'message': error}), 400
            flash(error, 'danger')
            return render_template('edit_task.html', task=task)

        try:
            updated = TaskModel.update_task(task_id, payload, return_doc=True)
            if is_json:
                return jsonify({
                    'success': True,
                    'message': 'Task updated successfully!',
                    'task': _serialize_web_task(updated),
                })
            flash('Task updated successfully!', 'success')
            return redirect(url_for('dashboard'))

        except Exception:
            app.logger.exception('Failed to update task %s', task_id)
            if is_json:
                return jsonify({'success': False, 'message': 'Failed to update task.'}), 500
            flash('Failed to update task. Please try again.', 'danger')
            return render_template('edit_task.html', task=task)

    return render_template('edit_task.html', task=task)


@app.route('/task/delete/<task_id>', methods=['POST'])
@login_required
def delete_task(task_id):
    """Delete task (supports both AJAX JSON and traditional form POST)"""
    wants_json = request.is_json or request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    task = TaskModel.find_by_id(task_id)

    if not task:
        if wants_json:
            return jsonify({'success': False, 'message': 'Task not found.'}), 404
        flash('Task not found.', 'danger')
        return redirect(url_for('dashboard'))

    # Check ownership
    if str(task['user_id']) != current_user.id:
        if wants_json:
            return jsonify({'success': False, 'message': 'Unauthorized.'}), 403
        flash('You do not have permission to delete this task.', 'danger')
        return redirect(url_for('dashboard'))

    try:
        TaskModel.delete_task(task_id)
        if wants_json:
            return jsonify({
                'success': True,
                'message': 'Task deleted successfully!',
                'was_completed': bool(task.get('completed', False)),
            })
        flash('Task deleted successfully!', 'success')
    except Exception:
        app.logger.exception('Failed to delete task %s', task_id)
        if wants_json:
            return jsonify({'success': False, 'message': 'Failed to delete task.'}), 500
        flash('Failed to delete task. Please try again.', 'danger')

    return redirect(url_for('dashboard'))


@app.route('/task/toggle/<task_id>', methods=['POST'])
@login_required
def toggle_task(task_id):
    """Toggle task completion status"""
    task = TaskModel.find_by_id(task_id)

    if not task:
        return jsonify({'success': False, 'message': 'Task not found'}), 404

    # Check ownership
    if str(task['user_id']) != current_user.id:
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403

    try:
        was_completed = bool(task.get('completed', False))
        updated_task = TaskModel.toggle_complete(
            task_id,
            current_completed=was_completed,
            return_doc=True
        )

        # If completing a recurring task, automatically schedule the next occurrence
        next_task_payload = None
        recurrence = task.get('recurrence', 'none')
        if not was_completed and updated_task.get('completed') and recurrence in VALID_RECURRENCES - {'none'}:
            next_deadline = _next_recurrence_deadline(task.get('deadline'), recurrence)
            next_doc = TaskModel.create_task(
                current_user.id,
                task['title'],
                task.get('description', ''),
                task.get('priority', 'Medium'),
                next_deadline,
                tags=task.get('tags') or [],
                recurrence=recurrence,
                return_doc=True,
            )
            next_task_payload = _serialize_web_task(next_doc)

        return jsonify({
            'success': True,
            'completed': updated_task['completed'],
            'next_task': next_task_payload,
            'message': 'Task status updated'
        })
    except Exception:
        app.logger.exception('Failed to toggle task %s', task_id)
        return jsonify({'success': False, 'message': 'Failed to update task status.'}), 500


@app.route('/task/pin/<task_id>', methods=['POST'])
@login_required
def toggle_pin_task(task_id):
    """Toggle pinned/starred state for a task."""
    task = TaskModel.find_by_id(task_id)
    if not task:
        return jsonify({'success': False, 'message': 'Task not found.'}), 404
    if str(task['user_id']) != current_user.id:
        return jsonify({'success': False, 'message': 'Unauthorized.'}), 403
    try:
        updated = TaskModel.toggle_pin(task_id, current_pinned=task.get('pinned', False))
        return jsonify({'success': True, 'pinned': bool(updated.get('pinned', False))})
    except Exception:
        app.logger.exception('Failed to toggle pin on task %s', task_id)
        return jsonify({'success': False, 'message': 'Failed to update pin.'}), 500


@app.route('/task/<task_id>/subtasks', methods=['POST'])
@login_required
def add_subtask(task_id):
    """Add a subtask checklist item to a task."""
    task = TaskModel.find_by_id(task_id)
    if not task:
        return jsonify({'success': False, 'message': 'Task not found.'}), 404
    if str(task['user_id']) != current_user.id:
        return jsonify({'success': False, 'message': 'Unauthorized.'}), 403
    if len(task.get('subtasks') or []) >= MAX_SUBTASKS_PER_TASK:
        return jsonify({'success': False, 'message': f'Maximum {MAX_SUBTASKS_PER_TASK} subtasks.'}), 400

    data = request.get_json(silent=True) or {}
    title = str(data.get('title', '')).strip()[:120]
    if not title:
        return jsonify({'success': False, 'message': 'Subtask title is required.'}), 400

    sub_id = secrets.token_hex(6)
    updated = TaskModel.add_subtask(task_id, sub_id, title)
    return jsonify({'success': True, 'subtasks': updated.get('subtasks') or []})


@app.route('/task/<task_id>/subtasks/<sub_id>/toggle', methods=['POST'])
@login_required
def toggle_subtask(task_id, sub_id):
    """Toggle a subtask's done status."""
    task = TaskModel.find_by_id(task_id)
    if not task:
        return jsonify({'success': False, 'message': 'Task not found.'}), 404
    if str(task['user_id']) != current_user.id:
        return jsonify({'success': False, 'message': 'Unauthorized.'}), 403

    sub = next((s for s in (task.get('subtasks') or []) if s.get('id') == sub_id), None)
    if not sub:
        return jsonify({'success': False, 'message': 'Subtask not found.'}), 404

    updated = TaskModel.toggle_subtask(task_id, sub_id, not sub.get('done', False))
    return jsonify({'success': True, 'subtasks': updated.get('subtasks') or []})


@app.route('/task/<task_id>/subtasks/<sub_id>', methods=['DELETE'])
@login_required
def delete_subtask(task_id, sub_id):
    """Remove a subtask from a task."""
    task = TaskModel.find_by_id(task_id)
    if not task:
        return jsonify({'success': False, 'message': 'Task not found.'}), 404
    if str(task['user_id']) != current_user.id:
        return jsonify({'success': False, 'message': 'Unauthorized.'}), 403

    updated = TaskModel.delete_subtask(task_id, sub_id)
    return jsonify({'success': True, 'subtasks': updated.get('subtasks') or []})


@app.route('/task/<task_id>/calendar.ics')
@login_required
def download_task_ics(task_id):
    """Download an RFC 5545 .ics calendar file for a task deadline."""
    task = TaskModel.find_by_id(task_id)
    if not task or str(task['user_id']) != current_user.id:
        flash('Task not found.', 'danger')
        return redirect(url_for('dashboard'))

    deadline = task.get('deadline') or datetime.now(timezone.utc)
    dt_str = deadline.strftime('%Y%m%d')
    dt_end = (deadline + timedelta(days=1)).strftime('%Y%m%d')
    summary = task.get('title', 'Task').replace('\r', ' ').replace('\n', ' ')
    desc = task.get('description', '').replace('\r', ' ').replace('\n', '\\n')
    uid = f"{task['_id']}@tasky"
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')

    ics = (
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Tasky//Task Manager//EN\r\n"
        "BEGIN:VEVENT\r\n"
        f"UID:{uid}\r\n"
        f"DTSTAMP:{stamp}\r\n"
        f"DTSTART;VALUE=DATE:{dt_str}\r\n"
        f"DTEND;VALUE=DATE:{dt_end}\r\n"
        f"SUMMARY:{summary}\r\n"
        f"DESCRIPTION:{desc}\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )
    return Response(
        ics,
        mimetype='text/calendar; charset=utf-8',
        headers={'Content-Disposition': f'attachment; filename="task-{task["_id"]}.ics"'},
    )


@app.route('/assistant', methods=['POST'])
@login_required
@limiter.limit('20 per minute')
def ai_assistant():
    """Natural-language Gemini function-calling assistant endpoint."""
    data = request.get_json(silent=True) or {}
    message = data.get('message', '')
    result, status_code = run_assistant_query(
        current_user.id,
        message,
        api_key=app.config.get('GEMINI_API_KEY', ''),
        model=app.config.get('GEMINI_MODEL', 'gemini-2.5-flash'),
    )
    return jsonify(result), status_code


@app.route('/notifications/due')
@login_required
def notifications_due():
    """Return due-today and overdue tasks for browser notifications."""
    enabled = bool(current_user.preferences.get('notifications', True))
    if not enabled:
        return jsonify({'enabled': False, 'due_today': [], 'overdue': []})
    summary = TaskModel.find_due_summary(current_user.id, limit=10)
    return jsonify({
        'enabled': True,
        'due_today': [
            {'id': str(t['_id']), 'title': t.get('title', ''), 'priority': t.get('priority', 'Medium')}
            for t in summary['due_today']
        ],
        'overdue': [
            {
                'id': str(t['_id']),
                'title': t.get('title', ''),
                'priority': t.get('priority', 'Medium'),
                'deadline': t['deadline'].strftime('%Y-%m-%d') if t.get('deadline') else '',
            }
            for t in summary['overdue']
        ],
    })


@app.route('/notifications/test-email', methods=['POST'])
@login_required
@limiter.limit('5 per minute')
def notifications_test_email():
    """Send a test reminder email to the logged-in user."""
    if not _email_is_configured():
        return jsonify({
            'success': False,
            'message': 'Email is not configured on the server yet. Add RESEND_API_KEY in Render Environment settings.'
        }), 503
    try:
        summary = TaskModel.find_due_summary(current_user.id, limit=10)
        body = _format_reminder_email(current_user.name, summary)
        ok = _send_email(current_user.email, 'Tasky - Test Reminder Notification', body)
        if not ok:
            return jsonify({'success': False, 'message': 'Email provider rejected the request.'}), 502
        return jsonify({'success': True, 'message': f'Test reminder sent to {current_user.email}!'})
    except Exception:
        app.logger.exception('Test reminder email failed')
        return jsonify({'success': False, 'message': 'Failed to send test email. Check RESEND_API_KEY / EMAIL_FROM.'}), 500


@app.route('/notifications/send-reminders', methods=['POST'])
@csrf.exempt
@limiter.limit('5 per hour')
def notifications_send_reminders():
    """Trigger daily reminder emails for all opted-in users via X-Cron-Secret."""
    expected = app.config.get('CRON_SECRET', '')
    provided = request.headers.get('X-Cron-Secret', '')
    if not expected or not secrets.compare_digest(expected, provided):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401
    if not _email_is_configured():
        return jsonify({'success': False, 'message': 'Email not configured'}), 503

    sent = 0
    for user in UserModel.find_users_with_notifications():
        summary = TaskModel.find_due_summary(user['_id'], limit=15)
        if not summary['due_today'] and not summary['overdue']:
            continue
        try:
            body = _format_reminder_email(user.get('name', 'there'), summary)
            if _send_email(user['email'], 'Tasky - Daily Task Reminder', body):
                sent += 1
        except Exception:
            app.logger.exception('Reminder email failed for user %s', user.get('_id'))

    return jsonify({'success': True, 'sent': sent})


@app.route('/analytics')
@login_required
def analytics():
    """Productivity insights & weekly trend page."""
    insights = TaskModel.get_analytics(current_user.id)
    return render_template('analytics.html', insights=insights)


@app.route('/tasks/export.json')
@login_required
def export_tasks_json():
    """Download a JSON backup of all user tasks."""
    tasks = []
    for t in TaskModel.export_by_user(current_user.id):
        deadline = t.get('deadline')
        created_at = t.get('created_at')
        tasks.append({
            'title': t.get('title', ''),
            'description': t.get('description', ''),
            'priority': t.get('priority', 'Medium'),
            'completed': bool(t.get('completed', False)),
            'deadline': deadline.strftime('%Y-%m-%d') if deadline else None,
            'tags': t.get('tags') or [],
            'created_at': created_at.isoformat() if created_at else None,
        })
    return Response(
        json.dumps({'version': 1, 'tasks': tasks}, indent=2),
        mimetype='application/json',
        headers={'Content-Disposition': 'attachment; filename="tasky-backup.json"'},
    )


@app.route('/tasks/import', methods=['POST'])
@login_required
def import_tasks_json():
    """Import tasks from an uploaded JSON backup (max 200 tasks)."""
    upload = request.files.get('file')
    if not upload:
        flash('Please choose a JSON backup file.', 'danger')
        return redirect(url_for('analytics'))
    try:
        raw = json.loads(upload.read(512 * 1024).decode('utf-8'))
    except Exception:
        flash('Invalid JSON backup file.', 'danger')
        return redirect(url_for('analytics'))

    items = raw.get('tasks') if isinstance(raw, dict) else (raw if isinstance(raw, list) else None)
    if not isinstance(items, list):
        flash('Backup file must contain a list of tasks.', 'danger')
        return redirect(url_for('analytics'))

    docs = []
    for entry in items[:200]:
        if not isinstance(entry, dict):
            continue
        title = str(entry.get('title', '')).strip()[:200]
        if not title:
            continue
        priority = entry.get('priority', 'Medium')
        if priority not in VALID_PRIORITIES:
            priority = 'Medium'
        deadline = None
        if entry.get('deadline'):
            try:
                deadline = datetime.strptime(str(entry['deadline'])[:10], '%Y-%m-%d').replace(tzinfo=timezone.utc)
            except ValueError:
                deadline = None
        docs.append({
            'title': title,
            'description': str(entry.get('description', '')).strip(),
            'priority': priority,
            'deadline': deadline,
            'tags': _parse_tags(entry.get('tags', [])),
            'completed': bool(entry.get('completed', False)),
        })

    if not docs:
        flash('No valid tasks found in the backup file.', 'warning')
        return redirect(url_for('analytics'))

    inserted = TaskModel.bulk_insert_tasks(current_user.id, docs)
    flash(f'Imported {inserted} task(s) successfully!', 'success')
    return redirect(url_for('dashboard'))


# Profile Management
@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    """User profile page (reuses current_user loaded by Flask-Login to avoid duplicate DB hit)"""
    user_data = {
        '_id': current_user.id,
        'name': current_user.name,
        'email': current_user.email,
        'bio': current_user.bio,
        'created_at': current_user.created_at,
        'preferences': dict(current_user.preferences),
    }

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        bio = request.form.get('bio', '').strip()
        theme = request.form.get('theme', 'light')
        if theme not in VALID_THEMES:
            theme = 'light'
        notifications = 'notifications' in request.form

        if not name:
            flash('Name is required.', 'danger')
            return render_template('profile.html', user=user_data)

        try:
            update_data = {
                'name': name,
                'bio': bio,
                'preferences': {
                    'theme': theme,
                    'notifications': notifications
                }
            }

            UserModel.update_user(current_user.id, update_data)
            _invalidate_cached_user(current_user.id)
            flash('Profile updated successfully!', 'success')
            return redirect(url_for('profile'))

        except Exception:
            app.logger.exception('Failed to update profile for user %s', current_user.id)
            flash('Failed to update profile. Please try again.', 'danger')
            return render_template('profile.html', user=user_data)

    return render_template('profile.html', user=user_data)


@app.route('/profile/theme', methods=['POST'])
@login_required
def update_theme():
    """Persist light/dark theme toggle from the navbar without reloading."""
    data = request.get_json(silent=True) or {}
    theme = data.get('theme', '')
    if theme not in VALID_THEMES:
        return jsonify({'success': False, 'message': 'Invalid theme.'}), 400
    try:
        UserModel.update_user(current_user.id, {'preferences.theme': theme})
        _invalidate_cached_user(current_user.id)
        return jsonify({'success': True, 'theme': theme})
    except Exception:
        app.logger.exception('Failed to save theme preference')
        return jsonify({'success': False, 'message': 'Failed to save theme.'}), 500


@app.route('/profile/change-password', methods=['POST'])
@login_required
@limiter.limit('10 per minute')
def change_password():
    """Change user password"""
    current_password = request.form.get('current_password', '')
    new_password = request.form.get('new_password', '')
    confirm_password = request.form.get('confirm_password', '')

    if not all([current_password, new_password, confirm_password]):
        flash('All password fields are required.', 'danger')
        return redirect(url_for('profile'))

    if new_password != confirm_password:
        flash('New passwords do not match.', 'danger')
        return redirect(url_for('profile'))

    if len(new_password) < MIN_PASSWORD_LENGTH:
        flash(f'Password must be at least {MIN_PASSWORD_LENGTH} characters long.', 'danger')
        return redirect(url_for('profile'))

    # Verify current password
    user_data = UserModel.find_by_id(current_user.id)
    if not user_data or not bcrypt.check_password_hash(user_data['password'], current_password):
        flash('Current password is incorrect.', 'danger')
        return redirect(url_for('profile'))

    try:
        new_password_hash = bcrypt.generate_password_hash(new_password).decode('utf-8')
        UserModel.update_password(current_user.id, new_password_hash)
        PasswordResetModel.invalidate_user_tokens(current_user.id)
        flash('Password changed successfully!', 'success')

    except Exception:
        app.logger.exception('Failed to change password for user %s', current_user.id)
        flash('Failed to change password. Please try again.', 'danger')

    return redirect(url_for('profile'))


# Password Reset Routes
@app.route('/reset-password', methods=['GET', 'POST'])
@limiter.limit('5 per minute', methods=['POST'])
def reset_password_request():
    """Request password reset"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        email = _normalize_email(request.form.get('email', ''))

        if not email:
            flash('Please enter a valid email address.', 'danger')
            return render_template('reset_password.html')

        user_data = UserModel.find_by_email(email)

        if user_data:
            token = secrets.token_urlsafe(32)
            expires_at = datetime.now(timezone.utc) + timedelta(hours=1)

            try:
                PasswordResetModel.invalidate_user_tokens(user_data['_id'])
                PasswordResetModel.create_reset_token(
                    user_data['_id'],
                    token,
                    expires_at
                )
                reset_link = url_for('reset_password_confirm', token=token, _external=True)
                # Send email asynchronously so HTTP response never stalls on mail servers
                def _send_reset_safe(target_email, link):
                    try:
                        _send_password_reset_email(target_email, link)
                    except Exception:
                        app.logger.exception('Async password reset email failed')

                _query_pool.submit(_send_reset_safe, email, reset_link)
            except Exception:
                app.logger.exception('Failed to process password reset request')

        # Always show the same message so account existence is not leaked
        flash(
            'If an account exists with that email, you will receive password reset instructions.',
            'info'
        )
        return redirect(url_for('login'))

    return render_template('reset_password.html')


@app.route('/reset-password/<token>', methods=['GET', 'POST'])
@limiter.limit('10 per minute', methods=['POST'])
def reset_password_confirm(token):
    """Confirm password reset with token"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    reset_data = PasswordResetModel.find_by_token(token)

    if not reset_data:
        flash('Invalid or expired reset link.', 'danger')
        return redirect(url_for('login'))

    if request.method == 'POST':
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')

        if not new_password or not confirm_password:
            flash('Both password fields are required.', 'danger')
            return render_template('reset_password_confirm.html', token=token)

        if new_password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return render_template('reset_password_confirm.html', token=token)

        if len(new_password) < MIN_PASSWORD_LENGTH:
            flash(f'Password must be at least {MIN_PASSWORD_LENGTH} characters long.', 'danger')
            return render_template('reset_password_confirm.html', token=token)

        try:
            new_password_hash = bcrypt.generate_password_hash(new_password).decode('utf-8')
            UserModel.update_password(reset_data['user_id'], new_password_hash)
            PasswordResetModel.mark_as_used(token)

            flash('Password reset successful! Please log in with your new password.', 'success')
            return redirect(url_for('login'))

        except Exception:
            app.logger.exception('Failed to confirm password reset')
            flash('Failed to reset password. Please try again.', 'danger')
            return render_template('reset_password_confirm.html', token=token)

    return render_template('reset_password_confirm.html', token=token)


# Error Handlers
@app.errorhandler(CSRFError)
def handle_csrf_error(error):
    """Handle missing or invalid CSRF tokens"""
    if request.is_json:
        return jsonify({'success': False, 'message': 'Invalid or missing CSRF token.'}), 400
    flash('Your session expired. Please try again.', 'danger')
    referrer = request.referrer
    if _is_safe_redirect_url(referrer):
        return redirect(referrer)
    return redirect(url_for('index'))


@app.errorhandler(429)
def handle_rate_limit(error):
    """Handle rate limit exceeded errors"""
    if request.is_json or request.path.startswith('/api/'):
        return jsonify({'message': 'Too many requests. Please slow down.'}), 429
    flash('Too many requests. Please wait a moment and try again.', 'warning')
    return redirect(url_for('index'))


@app.errorhandler(404)
def not_found(error):
    """404 error handler"""
    if request.path.startswith('/api/'):
        return jsonify({'message': 'Resource not found'}), 404
    return render_template('404.html'), 404


@app.errorhandler(500)
def internal_error(error):
    """500 error handler"""
    if request.path.startswith('/api/'):
        return jsonify({'message': 'Internal server error'}), 500
    return render_template('500.html'), 500


# Context Processors
@app.context_processor
def inject_now():
    """Inject current datetime and asset version into templates"""
    return {
        'now': datetime.now(timezone.utc),
        'asset_version': ASSET_VERSION,
    }


# Register API blueprint (exempt from cookie CSRF; uses Bearer JWT)
from api.routes import api_bp
csrf.exempt(api_bp)
app.register_blueprint(api_bp, url_prefix='/api/v1')


# Run application
if __name__ == '__main__':
    port = int(os.getenv('PORT', 5000))
    is_render = bool(os.getenv('RENDER'))
    debug = app.config['DEBUG'] and not is_render
    app.run(debug=debug, host='0.0.0.0', port=port)
