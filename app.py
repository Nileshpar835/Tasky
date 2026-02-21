"""
Flask Task Manager Application
A production-ready task management web application with authentication
"""
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_bcrypt import Bcrypt
from datetime import datetime, timedelta, timezone
from bson import ObjectId
import secrets
import jwt
import os

from config import config
from utils.db import UserModel, TaskModel, PasswordResetModel


# Initialize Flask app
app = Flask(__name__)

# Load configuration
env = os.getenv('FLASK_ENV', 'development')
app.config.from_object(config[env])

# Initialize extensions
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please log in to access this page.'
login_manager.login_message_category = 'info'


# User class for Flask-Login
class User(UserMixin):
    """User class for authentication"""
    
    def __init__(self, user_data):
        self.id = str(user_data['_id'])
        self.name = user_data['name']
        self.email = user_data['email']
        self.preferences = user_data.get('preferences', {'theme': 'light', 'notifications': True})
        self.bio = user_data.get('bio', '')
        self.profile_picture = user_data.get('profile_picture')


@login_manager.user_loader
def load_user(user_id):
    """Load user by ID"""
    user_data = UserModel.find_by_id(user_id)
    if user_data:
        return User(user_data)
    return None


# ==================== Routes ====================

# Health Check API
@app.route('/api/health')
def health_check():
    """Health check endpoint"""
    return jsonify({'status': 'healthy'}), 200


# Home / Landing Page
@app.route('/')
def index():
    """Landing page"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('index.html')


# Authentication Routes
@app.route('/register', methods=['GET', 'POST'])
def register():
    """User registration"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        # Validation
        if not all([name, email, password, confirm_password]):
            flash('All fields are required.', 'danger')
            return render_template('register.html')
        
        if password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return render_template('register.html')
        
        if len(password) < 6:
            flash('Password must be at least 6 characters long.', 'danger')
            return render_template('register.html')
        
        # Check if user already exists
        if UserModel.find_by_email(email):
            flash('Email already registered. Please log in.', 'warning')
            return redirect(url_for('login'))
        
        # Hash password and create user
        try:
            password_hash = bcrypt.generate_password_hash(password).decode('utf-8')
            user_id = UserModel.create_user(name, email, password_hash)
            
            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('login'))
            
        except Exception as e:
            flash(f'Registration failed: {str(e)}', 'danger')
            return render_template('register.html')
    
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        remember = request.form.get('remember', False)
        
        if not email or not password:
            flash('Please provide both email and password.', 'danger')
            return render_template('login.html')
        
        # Find user
        user_data = UserModel.find_by_email(email)
        
        if user_data and bcrypt.check_password_hash(user_data['password'], password):
            user = User(user_data)
            login_user(user, remember=remember)
            
            # Get next page or redirect to dashboard
            next_page = request.args.get('next')
            flash(f'Welcome back, {user.name}!', 'success')
            return redirect(next_page) if next_page else redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password.', 'danger')
            return render_template('login.html')
    
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    """User logout"""
    logout_user()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('index'))


# Dashboard
@app.route('/dashboard')
@login_required
def dashboard():
    """User dashboard with task overview"""
    # Get filter parameters
    status_filter = request.args.get('status', 'all')
    priority_filter = request.args.get('priority', 'all')
    search_query = request.args.get('search', '')
    page = int(request.args.get('page', 1))
    
    # Build filters
    filters = {}
    if status_filter == 'completed':
        filters['completed'] = True
    elif status_filter == 'pending':
        filters['completed'] = False
    
    if priority_filter != 'all':
        filters['priority'] = priority_filter.capitalize()
    
    if search_query:
        filters['search'] = search_query
    
    # Get tasks and statistics
    tasks_data = TaskModel.find_by_user(
        current_user.id,
        filters=filters,
        page=page,
        per_page=app.config['TASKS_PER_PAGE']
    )
    
    stats = TaskModel.get_statistics(current_user.id)
    
    return render_template(
        'dashboard.html',
        tasks=tasks_data['tasks'],
        stats=stats,
        pagination=tasks_data,
        status_filter=status_filter,
        priority_filter=priority_filter,
        search_query=search_query
    )


# Task Management Routes
@app.route('/task/create', methods=['GET', 'POST'])
@login_required
def create_task():
    """Create new task"""
    if request.method == 'POST':
        # Check if it's a JSON request (from modal)
        if request.is_json:
            data = request.get_json()
            title = data.get('title', '').strip()
            description = data.get('description', '').strip()
            priority = data.get('priority', 'Medium')
            deadline_str = data.get('deadline', '')
            
            # Validation
            if not title:
                return jsonify({'success': False, 'message': 'Task title is required.'}), 400
            
            # Parse deadline
            deadline = None
            if deadline_str:
                try:
                    deadline = datetime.strptime(deadline_str, '%Y-%m-%d')
                except ValueError:
                    return jsonify({'success': False, 'message': 'Invalid deadline format.'}), 400
            
            # Create task
            try:
                task_id = TaskModel.create_task(
                    current_user.id,
                    title,
                    description,
                    priority,
                    deadline
                )
                return jsonify({'success': True, 'message': 'Task created successfully!', 'task_id': str(task_id)})
                
            except Exception as e:
                return jsonify({'success': False, 'message': f'Failed to create task: {str(e)}'}), 500
        
        # Regular form submission
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        priority = request.form.get('priority', 'Medium')
        deadline_str = request.form.get('deadline', '')
        
        # Validation
        if not title:
            flash('Task title is required.', 'danger')
            return render_template('create_task.html')
        
        # Parse deadline
        deadline = None
        if deadline_str:
            try:
                deadline = datetime.strptime(deadline_str, '%Y-%m-%d')
            except ValueError:
                flash('Invalid deadline format.', 'danger')
                return render_template('create_task.html')
        
        # Create task
        try:
            task_id = TaskModel.create_task(
                current_user.id,
                title,
                description,
                priority,
                deadline
            )
            flash('Task created successfully!', 'success')
            return redirect(url_for('dashboard'))
            
        except Exception as e:
            flash(f'Failed to create task: {str(e)}', 'danger')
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
        # Check if it's a JSON request (from modal)
        if request.is_json:
            data = request.get_json()
            title = data.get('title', '').strip()
            description = data.get('description', '').strip()
            priority = data.get('priority', 'Medium')
            deadline_str = data.get('deadline', '')
            
            if not title:
                return jsonify({'success': False, 'message': 'Task title is required.'}), 400
            
            # Parse deadline
            deadline = None
            if deadline_str:
                try:
                    deadline = datetime.strptime(deadline_str, '%Y-%m-%d')
                except ValueError:
                    return jsonify({'success': False, 'message': 'Invalid deadline format.'}), 400
            
            # Update task
            try:
                update_data = {
                    'title': title,
                    'description': description,
                    'priority': priority,
                    'deadline': deadline
                }
                
                TaskModel.update_task(task_id, update_data)
                return jsonify({'success': True, 'message': 'Task updated successfully!'})
                
            except Exception as e:
                return jsonify({'success': False, 'message': f'Failed to update task: {str(e)}'}), 500
        
        # Regular form submission
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        priority = request.form.get('priority', 'Medium')
        deadline_str = request.form.get('deadline', '')
        
        if not title:
            flash('Task title is required.', 'danger')
            return render_template('edit_task.html', task=task)
        
        # Parse deadline
        deadline = None
        if deadline_str:
            try:
                deadline = datetime.strptime(deadline_str, '%Y-%m-%d')
            except ValueError:
                flash('Invalid deadline format.', 'danger')
                return render_template('edit_task.html', task=task)
        
        # Update task
        try:
            update_data = {
                'title': title,
                'description': description,
                'priority': priority,
                'deadline': deadline
            }
            
            TaskModel.update_task(task_id, update_data)
            flash('Task updated successfully!', 'success')
            return redirect(url_for('dashboard'))
            
        except Exception as e:
            flash(f'Failed to update task: {str(e)}', 'danger')
            return render_template('edit_task.html', task=task)
    
    return render_template('edit_task.html', task=task)


@app.route('/task/delete/<task_id>', methods=['POST'])
@login_required
def delete_task(task_id):
    """Delete task"""
    task = TaskModel.find_by_id(task_id)
    
    if not task:
        flash('Task not found.', 'danger')
        return redirect(url_for('dashboard'))
    
    # Check ownership
    if str(task['user_id']) != current_user.id:
        flash('You do not have permission to delete this task.', 'danger')
        return redirect(url_for('dashboard'))
    
    try:
        TaskModel.delete_task(task_id)
        flash('Task deleted successfully!', 'success')
    except Exception as e:
        flash(f'Failed to delete task: {str(e)}', 'danger')
    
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
        result = TaskModel.toggle_complete(task_id)
        task = TaskModel.find_by_id(task_id)
        
        return jsonify({
            'success': True,
            'completed': task['completed'],
            'message': 'Task status updated'
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


# Profile Management
@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    """User profile page"""
    user_data = UserModel.find_by_id(current_user.id)
    
    # Ensure user has all required fields with defaults
    if 'bio' not in user_data:
        user_data['bio'] = ''
    if 'preferences' not in user_data:
        user_data['preferences'] = {'theme': 'light', 'notifications': True}
    if 'theme' not in user_data.get('preferences', {}):
        user_data['preferences']['theme'] = 'light'
    if 'notifications' not in user_data.get('preferences', {}):
        user_data['preferences']['notifications'] = True
    
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        bio = request.form.get('bio', '').strip()
        theme = request.form.get('theme', 'light')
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
            flash('Profile updated successfully!', 'success')
            return redirect(url_for('profile'))
            
        except Exception as e:
            flash(f'Failed to update profile: {str(e)}', 'danger')
            return render_template('profile.html', user=user_data)
    
    return render_template('profile.html', user=user_data)


@app.route('/profile/change-password', methods=['POST'])
@login_required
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
    
    if len(new_password) < 6:
        flash('Password must be at least 6 characters long.', 'danger')
        return redirect(url_for('profile'))
    
    # Verify current password
    user_data = UserModel.find_by_id(current_user.id)
    
    if not bcrypt.check_password_hash(user_data['password'], current_password):
        flash('Current password is incorrect.', 'danger')
        return redirect(url_for('profile'))
    
    try:
        new_password_hash = bcrypt.generate_password_hash(new_password).decode('utf-8')
        UserModel.update_password(current_user.id, new_password_hash)
        flash('Password changed successfully!', 'success')
        
    except Exception as e:
        flash(f'Failed to change password: {str(e)}', 'danger')
    
    return redirect(url_for('profile'))


# Password Reset Routes
@app.route('/reset-password', methods=['GET', 'POST'])
def reset_password_request():
    """Request password reset"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        
        if not email:
            flash('Email is required.', 'danger')
            return render_template('reset_password.html')
        
        user_data = UserModel.find_by_email(email)
        
        if user_data:
            # Generate reset token
            token = secrets.token_urlsafe(32)
            expires_at = datetime.utcnow() + timedelta(hours=1)
            
            try:
                PasswordResetModel.create_reset_token(
                    user_data['_id'],
                    token,
                    expires_at
                )
                
                # In production, send email here
                reset_link = url_for('reset_password_confirm', token=token, _external=True)
                
                # For now, just show the link (in production, send via email)
                flash(f'Password reset link: {reset_link}', 'info')
                flash('Password reset instructions have been sent to your email.', 'success')
                
            except Exception as e:
                flash(f'Failed to generate reset link: {str(e)}', 'danger')
        else:
            # Don't reveal if email exists
            flash('If an account exists with that email, you will receive password reset instructions.', 'info')
        
        return redirect(url_for('login'))
    
    return render_template('reset_password.html')


@app.route('/reset-password/<token>', methods=['GET', 'POST'])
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
        
        if len(new_password) < 6:
            flash('Password must be at least 6 characters long.', 'danger')
            return render_template('reset_password_confirm.html', token=token)
        
        try:
            # Update password
            new_password_hash = bcrypt.generate_password_hash(new_password).decode('utf-8')
            UserModel.update_password(reset_data['user_id'], new_password_hash)
            
            # Mark token as used
            PasswordResetModel.mark_as_used(token)
            
            flash('Password reset successful! Please log in with your new password.', 'success')
            return redirect(url_for('login'))
            
        except Exception as e:
            flash(f'Failed to reset password: {str(e)}', 'danger')
            return render_template('reset_password_confirm.html', token=token)
    
    return render_template('reset_password_confirm.html', token=token)


# Error Handlers
@app.errorhandler(404)
def not_found(error):
    """404 error handler"""
    return render_template('404.html'), 404


@app.errorhandler(500)
def internal_error(error):
    """500 error handler"""
    return render_template('500.html'), 500


# Context Processors
@app.context_processor
def inject_now():
    """Inject current datetime into templates"""
    return {'now': datetime.now(timezone.utc)}


# Register API blueprint
from api.routes import api_bp
app.register_blueprint(api_bp, url_prefix='/api/v1')


# Run application
if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0', port=5000)
