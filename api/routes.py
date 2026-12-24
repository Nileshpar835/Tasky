"""
REST API endpoints for Task Manager Application
Includes JWT authentication and CRUD operations
"""
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from email_validator import EmailNotValidError, validate_email
from flask import Blueprint, current_app, jsonify, request
from flask_bcrypt import check_password_hash, generate_password_hash

from utils.db import TaskModel, UserModel

# Create Blueprint
api_bp = Blueprint('api', __name__)

VALID_PRIORITIES = {'Low', 'Medium', 'High'}
VALID_SORTS = {'newest', 'deadline', 'priority'}
VALID_VIEWS = {'all', 'today', 'upcoming', 'overdue'}
VALID_BULK_ACTIONS = {'complete', 'pending', 'delete'}
MIN_PASSWORD_LENGTH = 8
MAX_TAGS_PER_TASK = 8
MAX_TAG_LENGTH = 24


def _parse_tags(raw_tags):
    """Parse list or comma-separated string into deduplicated lowercase tags."""
    if raw_tags is None or raw_tags == '':
        return []
    if isinstance(raw_tags, list):
        candidates = [str(item) for item in raw_tags]
    elif isinstance(raw_tags, str):
        candidates = raw_tags.split(',')
    else:
        return None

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


# Helper functions
def _get_str(data, key, default=''):
    """Safely extract a string field from a JSON dict."""
    value = data.get(key, default)
    if value is None:
        return None
    if not isinstance(value, str):
        return None
    return value.strip()


def _parse_int_param(raw_value, default, minimum=1, maximum=None):
    """Safely parse and clamp an integer query parameter."""
    try:
        value = int(raw_value)
    except (TypeError, ValueError):
        return default
    value = max(minimum, value)
    if maximum is not None:
        value = min(maximum, value)
    return value


def _parse_iso_deadline(raw_value):
    """Parse an ISO date/datetime string into a timezone-aware UTC datetime."""
    if not raw_value:
        return None, None
    if not isinstance(raw_value, str):
        return None, 'Deadline must be an ISO format string'
    try:
        parsed = datetime.fromisoformat(raw_value.replace('Z', '+00:00'))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed, None
    except ValueError:
        return None, 'Invalid deadline format. Use ISO format'


def serialize_doc(doc):
    """Convert MongoDB document to a JSON-serializable dict without mutating input."""
    if doc is None:
        return None

    result = {}
    for key, value in doc.items():
        if key == 'password':
            continue
        if key in ('_id', 'user_id'):
            result[key] = str(value)
        elif isinstance(value, datetime):
            result[key] = value.isoformat()
        else:
            result[key] = value

    return result


# JWT Authentication Decorator
def token_required(f):
    """Decorator to protect API routes with JWT"""
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get('Authorization', '')
        parts = auth_header.split()

        if len(parts) != 2 or parts[0].lower() != 'bearer':
            return jsonify({'message': 'Token is missing or invalid format'}), 401

        token = parts[1]

        try:
            data = jwt.decode(
                token,
                current_app.config['JWT_SECRET_KEY'],
                algorithms=['HS256']
            )
            current_user = UserModel.find_by_id(data.get('user_id'), projection={'password': 0})

            if not current_user:
                return jsonify({'message': 'User not found'}), 401

        except jwt.ExpiredSignatureError:
            return jsonify({'message': 'Token has expired'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'message': 'Invalid token'}), 401
        except Exception:
            current_app.logger.exception('JWT token validation failed')
            return jsonify({'message': 'Token validation failed'}), 401

        return f(current_user, *args, **kwargs)

    return decorated


# ==================== Authentication Endpoints ====================

@api_bp.route('/auth/register', methods=['POST'])
def api_register():
    """API endpoint for user registration"""
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({'message': 'No valid JSON data provided'}), 400

    name = _get_str(data, 'name')
    raw_email = _get_str(data, 'email')
    password = data.get('password')

    if not name or not raw_email or not isinstance(password, str) or not password:
        return jsonify({'message': 'Name, email, and password are required'}), 400

    try:
        email = validate_email(raw_email, check_deliverability=False).normalized
    except EmailNotValidError:
        return jsonify({'message': 'Invalid email address'}), 400

    if len(password) < MIN_PASSWORD_LENGTH:
        return jsonify({
            'message': f'Password must be at least {MIN_PASSWORD_LENGTH} characters long'
        }), 400

    if UserModel.find_by_email(email):
        return jsonify({'message': 'Email already registered'}), 409

    try:
        password_hash = generate_password_hash(password).decode('utf-8')
        user_id = UserModel.create_user(name, email, password_hash)

        return jsonify({
            'message': 'User registered successfully',
            'user_id': str(user_id)
        }), 201

    except Exception:
        current_app.logger.exception('API registration failed')
        return jsonify({'message': 'Registration failed'}), 500


@api_bp.route('/auth/login', methods=['POST'])
def api_login():
    """API endpoint for user login with JWT"""
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({'message': 'No valid JSON data provided'}), 400

    email = _get_str(data, 'email')
    password = data.get('password')

    if not email or not isinstance(password, str) or not password:
        return jsonify({'message': 'Email and password are required'}), 400

    user_data = UserModel.find_by_email(email)

    if not user_data or not check_password_hash(user_data['password'], password):
        return jsonify({'message': 'Invalid email or password'}), 401

    try:
        token_payload = {
            'user_id': str(user_data['_id']),
            'exp': datetime.now(timezone.utc) + timedelta(
                seconds=current_app.config['JWT_ACCESS_TOKEN_EXPIRES']
            )
        }

        token = jwt.encode(
            token_payload,
            current_app.config['JWT_SECRET_KEY'],
            algorithm='HS256'
        )

        return jsonify({
            'message': 'Login successful',
            'token': token,
            'user': {
                'id': str(user_data['_id']),
                'name': user_data['name'],
                'email': user_data['email']
            }
        }), 200

    except Exception:
        current_app.logger.exception('API login failed')
        return jsonify({'message': 'Login failed'}), 500


@api_bp.route('/auth/me', methods=['GET'])
@token_required
def api_get_current_user(current_user):
    """Get current authenticated user"""
    return jsonify({
        'message': 'User retrieved successfully',
        'user': serialize_doc(current_user)
    }), 200


# ==================== Task Endpoints ====================

@api_bp.route('/tasks', methods=['GET'])
@token_required
def api_get_tasks(current_user):
    """Get all tasks for authenticated user with filters"""
    status = request.args.get('status', 'all')
    priority = request.args.get('priority', 'all')
    view = request.args.get('view', 'all')
    tag = request.args.get('tag', '').strip().lower()
    sort_by = request.args.get('sort', 'newest')
    search = request.args.get('search', '').strip()
    page = _parse_int_param(request.args.get('page', 1), default=1, minimum=1)
    per_page = _parse_int_param(request.args.get('per_page', 12), default=12, minimum=1, maximum=100)

    filters = {}
    if status == 'completed':
        filters['completed'] = True
    elif status == 'pending':
        filters['completed'] = False

    normalized_priority = priority.capitalize()
    if normalized_priority in VALID_PRIORITIES:
        filters['priority'] = normalized_priority

    if view in VALID_VIEWS and view != 'all':
        filters['view'] = view

    if tag:
        filters['tag'] = tag

    if search:
        filters['search'] = search

    if sort_by not in VALID_SORTS:
        sort_by = 'newest'

    try:
        tasks_data = TaskModel.find_by_user(
            current_user['_id'],
            filters=filters,
            page=page,
            per_page=per_page,
            sort_by=sort_by
        )

        tasks = [serialize_doc(task) for task in tasks_data['tasks']]

        return jsonify({
            'message': 'Tasks retrieved successfully',
            'tasks': tasks,
            'pagination': {
                'page': tasks_data['page'],
                'per_page': tasks_data['per_page'],
                'total': tasks_data['total'],
                'total_pages': tasks_data['total_pages']
            }
        }), 200

    except Exception:
        current_app.logger.exception('API failed to retrieve tasks')
        return jsonify({'message': 'Failed to retrieve tasks'}), 500


@api_bp.route('/tasks/<task_id>', methods=['GET'])
@token_required
def api_get_task(current_user, task_id):
    """Get single task by ID"""
    try:
        task = TaskModel.find_by_id(task_id)

        if not task:
            return jsonify({'message': 'Task not found'}), 404

        if str(task['user_id']) != str(current_user['_id']):
            return jsonify({'message': 'Unauthorized'}), 403

        return jsonify({
            'message': 'Task retrieved successfully',
            'task': serialize_doc(task)
        }), 200

    except Exception:
        current_app.logger.exception('API failed to retrieve task %s', task_id)
        return jsonify({'message': 'Failed to retrieve task'}), 500


@api_bp.route('/tasks', methods=['POST'])
@token_required
def api_create_task(current_user):
    """Create new task"""
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({'message': 'No valid JSON data provided'}), 400

    title = _get_str(data, 'title')
    description = _get_str(data, 'description', '')
    priority = _get_str(data, 'priority', 'Medium')

    if not title:
        return jsonify({'message': 'Task title is required'}), 400

    if description is None:
        return jsonify({'message': 'Description must be a string'}), 400

    if priority not in VALID_PRIORITIES:
        return jsonify({'message': 'Invalid priority. Must be Low, Medium, or High'}), 400

    deadline, deadline_error = _parse_iso_deadline(data.get('deadline'))
    if deadline_error:
        return jsonify({'message': deadline_error}), 400

    tags = _parse_tags(data.get('tags', []))
    if tags is None:
        return jsonify({'message': 'Tags must be a list or comma-separated string'}), 400

    try:
        task = TaskModel.create_task(
            current_user['_id'],
            title,
            description,
            priority,
            deadline,
            tags=tags,
            return_doc=True
        )

        return jsonify({
            'message': 'Task created successfully',
            'task': serialize_doc(task)
        }), 201

    except Exception:
        current_app.logger.exception('API failed to create task')
        return jsonify({'message': 'Failed to create task'}), 500


@api_bp.route('/tasks/<task_id>', methods=['PUT'])
@token_required
def api_update_task(current_user, task_id):
    """Update existing task"""
    task = TaskModel.find_by_id(task_id)

    if not task:
        return jsonify({'message': 'Task not found'}), 404

    if str(task['user_id']) != str(current_user['_id']):
        return jsonify({'message': 'Unauthorized'}), 403

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({'message': 'No valid JSON data provided'}), 400

    update_data = {}

    if 'title' in data:
        title = _get_str(data, 'title')
        if not title:
            return jsonify({'message': 'Task title must be a non-empty string'}), 400
        update_data['title'] = title

    if 'description' in data:
        description = _get_str(data, 'description')
        if description is None:
            return jsonify({'message': 'Description must be a string'}), 400
        update_data['description'] = description

    if 'priority' in data:
        priority = _get_str(data, 'priority')
        if priority not in VALID_PRIORITIES:
            return jsonify({'message': 'Invalid priority. Must be Low, Medium, or High'}), 400
        update_data['priority'] = priority

    if 'deadline' in data:
        deadline, deadline_error = _parse_iso_deadline(data.get('deadline'))
        if deadline_error:
            return jsonify({'message': deadline_error}), 400
        update_data['deadline'] = deadline

    if 'completed' in data:
        if not isinstance(data['completed'], bool):
            return jsonify({'message': 'completed must be a boolean'}), 400
        update_data['completed'] = data['completed']

    if 'tags' in data:
        tags = _parse_tags(data.get('tags'))
        if tags is None:
            return jsonify({'message': 'Tags must be a list or comma-separated string'}), 400
        update_data['tags'] = tags

    if not update_data:
        return jsonify({'message': 'No valid fields to update'}), 400

    try:
        updated_task = TaskModel.update_task(task_id, update_data, return_doc=True)

        return jsonify({
            'message': 'Task updated successfully',
            'task': serialize_doc(updated_task)
        }), 200

    except Exception:
        current_app.logger.exception('API failed to update task %s', task_id)
        return jsonify({'message': 'Failed to update task'}), 500


@api_bp.route('/tasks/<task_id>', methods=['DELETE'])
@token_required
def api_delete_task(current_user, task_id):
    """Delete task"""
    task = TaskModel.find_by_id(task_id)

    if not task:
        return jsonify({'message': 'Task not found'}), 404

    if str(task['user_id']) != str(current_user['_id']):
        return jsonify({'message': 'Unauthorized'}), 403

    try:
        TaskModel.delete_task(task_id)

        return jsonify({
            'message': 'Task deleted successfully'
        }), 200

    except Exception:
        current_app.logger.exception('API failed to delete task %s', task_id)
        return jsonify({'message': 'Failed to delete task'}), 500


@api_bp.route('/tasks/<task_id>/toggle', methods=['PATCH'])
@token_required
def api_toggle_task(current_user, task_id):
    """Toggle task completion status"""
    task = TaskModel.find_by_id(task_id)

    if not task:
        return jsonify({'message': 'Task not found'}), 404

    if str(task['user_id']) != str(current_user['_id']):
        return jsonify({'message': 'Unauthorized'}), 403

    try:
        updated_task = TaskModel.toggle_complete(
            task_id,
            current_completed=task.get('completed', False),
            return_doc=True
        )

        return jsonify({
            'message': 'Task status toggled successfully',
            'task': serialize_doc(updated_task)
        }), 200

    except Exception:
        current_app.logger.exception('API failed to toggle task %s', task_id)
        return jsonify({'message': 'Failed to toggle task'}), 500


@api_bp.route('/tasks/bulk', methods=['POST'])
@token_required
def api_bulk_tasks(current_user):
    """Apply bulk complete/pending/delete to authenticated user's tasks."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'message': 'No valid JSON data provided'}), 400

    task_ids = data.get('task_ids')
    action = data.get('action')

    if not isinstance(task_ids, list) or not task_ids:
        return jsonify({'message': 'task_ids must be a non-empty list'}), 400

    if action not in VALID_BULK_ACTIONS:
        return jsonify({'message': 'Invalid action. Must be complete, pending, or delete'}), 400

    try:
        affected = TaskModel.bulk_action(current_user['_id'], task_ids[:100], action)
        return jsonify({
            'message': f'Updated {affected} task(s)',
            'affected': affected
        }), 200
    except Exception:
        current_app.logger.exception('API bulk task action failed')
        return jsonify({'message': 'Bulk action failed'}), 500


@api_bp.route('/tasks/statistics', methods=['GET'])
@token_required
def api_get_statistics(current_user):
    """Get task statistics for authenticated user"""
    try:
        stats = TaskModel.get_statistics(current_user['_id'])

        return jsonify({
            'message': 'Statistics retrieved successfully',
            'statistics': stats
        }), 200

    except Exception:
        current_app.logger.exception('API failed to retrieve statistics')
        return jsonify({'message': 'Failed to retrieve statistics'}), 500


# ==================== Health Check ====================

@api_bp.route('/health', methods=['GET'])
def api_health():
    """API health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'version': '1.0.0'
    }), 200
