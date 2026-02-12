"""
REST API endpoints for Task Manager Application
Includes JWT authentication and CRUD operations
"""
from flask import Blueprint, request, jsonify, current_app
from flask_bcrypt import Bcrypt
from functools import wraps
from datetime import datetime, timedelta
import jwt
from bson import ObjectId

from utils.db import UserModel, TaskModel

# Create Blueprint
api_bp = Blueprint('api', __name__)
bcrypt = Bcrypt()


# JWT Authentication Decorator
def token_required(f):
    """Decorator to protect API routes with JWT"""
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        
        # Get token from header
        if 'Authorization' in request.headers:
            auth_header = request.headers['Authorization']
            try:
                token = auth_header.split(' ')[1]  # Bearer <token>
            except IndexError:
                return jsonify({'message': 'Invalid token format'}), 401
        
        if not token:
            return jsonify({'message': 'Token is missing'}), 401
        
        try:
            # Decode token
            data = jwt.decode(
                token,
                current_app.config['JWT_SECRET_KEY'],
                algorithms=['HS256']
            )
            
            # Get user
            current_user = UserModel.find_by_id(data['user_id'])
            
            if not current_user:
                return jsonify({'message': 'User not found'}), 401
            
        except jwt.ExpiredSignatureError:
            return jsonify({'message': 'Token has expired'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'message': 'Invalid token'}), 401
        except Exception as e:
            return jsonify({'message': f'Token validation failed: {str(e)}'}), 401
        
        return f(current_user, *args, **kwargs)
    
    return decorated


# Helper function to serialize MongoDB documents
def serialize_doc(doc):
    """Convert MongoDB document to JSON-serializable dict"""
    if doc is None:
        return None
    
    doc['_id'] = str(doc['_id'])
    
    if 'user_id' in doc:
        doc['user_id'] = str(doc['user_id'])
    
    # Convert datetime objects to ISO format
    for key, value in doc.items():
        if isinstance(value, datetime):
            doc[key] = value.isoformat()
    
    return doc


# ==================== Authentication Endpoints ====================

@api_bp.route('/auth/register', methods=['POST'])
def api_register():
    """API endpoint for user registration"""
    data = request.get_json()
    
    if not data:
        return jsonify({'message': 'No data provided'}), 400
    
    name = data.get('name', '').strip()
    email = data.get('email', '').strip()
    password = data.get('password', '')
    
    # Validation
    if not all([name, email, password]):
        return jsonify({'message': 'Name, email, and password are required'}), 400
    
    if len(password) < 6:
        return jsonify({'message': 'Password must be at least 6 characters long'}), 400
    
    # Check if user exists
    if UserModel.find_by_email(email):
        return jsonify({'message': 'Email already registered'}), 409
    
    try:
        # Create user
        password_hash = bcrypt.generate_password_hash(password).decode('utf-8')
        user_id = UserModel.create_user(name, email, password_hash)
        
        return jsonify({
            'message': 'User registered successfully',
            'user_id': str(user_id)
        }), 201
        
    except Exception as e:
        return jsonify({'message': f'Registration failed: {str(e)}'}), 500


@api_bp.route('/auth/login', methods=['POST'])
def api_login():
    """API endpoint for user login with JWT"""
    data = request.get_json()
    
    if not data:
        return jsonify({'message': 'No data provided'}), 400
    
    email = data.get('email', '').strip()
    password = data.get('password', '')
    
    if not email or not password:
        return jsonify({'message': 'Email and password are required'}), 400
    
    # Find user
    user_data = UserModel.find_by_email(email)
    
    if not user_data or not bcrypt.check_password_hash(user_data['password'], password):
        return jsonify({'message': 'Invalid email or password'}), 401
    
    try:
        # Generate JWT token
        token_payload = {
            'user_id': str(user_data['_id']),
            'exp': datetime.utcnow() + timedelta(seconds=current_app.config['JWT_ACCESS_TOKEN_EXPIRES'])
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
        
    except Exception as e:
        return jsonify({'message': f'Login failed: {str(e)}'}), 500


@api_bp.route('/auth/me', methods=['GET'])
@token_required
def api_get_current_user(current_user):
    """Get current authenticated user"""
    user = serialize_doc(current_user)
    
    # Remove sensitive data
    if 'password' in user:
        del user['password']
    
    return jsonify({
        'message': 'User retrieved successfully',
        'user': user
    }), 200


# ==================== Task Endpoints ====================

@api_bp.route('/tasks', methods=['GET'])
@token_required
def api_get_tasks(current_user):
    """Get all tasks for authenticated user with filters"""
    # Get query parameters
    status = request.args.get('status', 'all')
    priority = request.args.get('priority', 'all')
    search = request.args.get('search', '')
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 10))
    
    # Build filters
    filters = {}
    if status == 'completed':
        filters['completed'] = True
    elif status == 'pending':
        filters['completed'] = False
    
    if priority != 'all':
        filters['priority'] = priority.capitalize()
    
    if search:
        filters['search'] = search
    
    try:
        # Get tasks
        tasks_data = TaskModel.find_by_user(
            current_user['_id'],
            filters=filters,
            page=page,
            per_page=per_page
        )
        
        # Serialize tasks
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
        
    except Exception as e:
        return jsonify({'message': f'Failed to retrieve tasks: {str(e)}'}), 500


@api_bp.route('/tasks/<task_id>', methods=['GET'])
@token_required
def api_get_task(current_user, task_id):
    """Get single task by ID"""
    try:
        task = TaskModel.find_by_id(task_id)
        
        if not task:
            return jsonify({'message': 'Task not found'}), 404
        
        # Check ownership
        if str(task['user_id']) != str(current_user['_id']):
            return jsonify({'message': 'Unauthorized'}), 403
        
        task = serialize_doc(task)
        
        return jsonify({
            'message': 'Task retrieved successfully',
            'task': task
        }), 200
        
    except Exception as e:
        return jsonify({'message': f'Failed to retrieve task: {str(e)}'}), 500


@api_bp.route('/tasks', methods=['POST'])
@token_required
def api_create_task(current_user):
    """Create new task"""
    data = request.get_json()
    
    if not data:
        return jsonify({'message': 'No data provided'}), 400
    
    title = data.get('title', '').strip()
    description = data.get('description', '').strip()
    priority = data.get('priority', 'Medium')
    deadline_str = data.get('deadline', '')
    
    # Validation
    if not title:
        return jsonify({'message': 'Task title is required'}), 400
    
    if priority not in ['Low', 'Medium', 'High']:
        return jsonify({'message': 'Invalid priority. Must be Low, Medium, or High'}), 400
    
    # Parse deadline
    deadline = None
    if deadline_str:
        try:
            deadline = datetime.fromisoformat(deadline_str.replace('Z', '+00:00'))
        except ValueError:
            return jsonify({'message': 'Invalid deadline format. Use ISO format'}), 400
    
    try:
        # Create task
        task_id = TaskModel.create_task(
            current_user['_id'],
            title,
            description,
            priority,
            deadline
        )
        
        # Get created task
        task = TaskModel.find_by_id(task_id)
        task = serialize_doc(task)
        
        return jsonify({
            'message': 'Task created successfully',
            'task': task
        }), 201
        
    except Exception as e:
        return jsonify({'message': f'Failed to create task: {str(e)}'}), 500


@api_bp.route('/tasks/<task_id>', methods=['PUT'])
@token_required
def api_update_task(current_user, task_id):
    """Update existing task"""
    task = TaskModel.find_by_id(task_id)
    
    if not task:
        return jsonify({'message': 'Task not found'}), 404
    
    # Check ownership
    if str(task['user_id']) != str(current_user['_id']):
        return jsonify({'message': 'Unauthorized'}), 403
    
    data = request.get_json()
    
    if not data:
        return jsonify({'message': 'No data provided'}), 400
    
    # Prepare update data
    update_data = {}
    
    if 'title' in data:
        title = data['title'].strip()
        if not title:
            return jsonify({'message': 'Task title cannot be empty'}), 400
        update_data['title'] = title
    
    if 'description' in data:
        update_data['description'] = data['description'].strip()
    
    if 'priority' in data:
        priority = data['priority']
        if priority not in ['Low', 'Medium', 'High']:
            return jsonify({'message': 'Invalid priority'}), 400
        update_data['priority'] = priority
    
    if 'deadline' in data:
        deadline_str = data['deadline']
        if deadline_str:
            try:
                update_data['deadline'] = datetime.fromisoformat(deadline_str.replace('Z', '+00:00'))
            except ValueError:
                return jsonify({'message': 'Invalid deadline format'}), 400
        else:
            update_data['deadline'] = None
    
    if 'completed' in data:
        update_data['completed'] = bool(data['completed'])
    
    if not update_data:
        return jsonify({'message': 'No valid fields to update'}), 400
    
    try:
        TaskModel.update_task(task_id, update_data)
        
        # Get updated task
        task = TaskModel.find_by_id(task_id)
        task = serialize_doc(task)
        
        return jsonify({
            'message': 'Task updated successfully',
            'task': task
        }), 200
        
    except Exception as e:
        return jsonify({'message': f'Failed to update task: {str(e)}'}), 500


@api_bp.route('/tasks/<task_id>', methods=['DELETE'])
@token_required
def api_delete_task(current_user, task_id):
    """Delete task"""
    task = TaskModel.find_by_id(task_id)
    
    if not task:
        return jsonify({'message': 'Task not found'}), 404
    
    # Check ownership
    if str(task['user_id']) != str(current_user['_id']):
        return jsonify({'message': 'Unauthorized'}), 403
    
    try:
        TaskModel.delete_task(task_id)
        
        return jsonify({
            'message': 'Task deleted successfully'
        }), 200
        
    except Exception as e:
        return jsonify({'message': f'Failed to delete task: {str(e)}'}), 500


@api_bp.route('/tasks/<task_id>/toggle', methods=['PATCH'])
@token_required
def api_toggle_task(current_user, task_id):
    """Toggle task completion status"""
    task = TaskModel.find_by_id(task_id)
    
    if not task:
        return jsonify({'message': 'Task not found'}), 404
    
    # Check ownership
    if str(task['user_id']) != str(current_user['_id']):
        return jsonify({'message': 'Unauthorized'}), 403
    
    try:
        TaskModel.toggle_complete(task_id)
        
        # Get updated task
        task = TaskModel.find_by_id(task_id)
        task = serialize_doc(task)
        
        return jsonify({
            'message': 'Task status toggled successfully',
            'task': task
        }), 200
        
    except Exception as e:
        return jsonify({'message': f'Failed to toggle task: {str(e)}'}), 500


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
        
    except Exception as e:
        return jsonify({'message': f'Failed to retrieve statistics: {str(e)}'}), 500


# ==================== Health Check ====================

@api_bp.route('/health', methods=['GET'])
def api_health():
    """API health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat(),
        'version': '1.0.0'
    }), 200
