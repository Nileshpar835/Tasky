"""
Database connection and utility functions for MongoDB Atlas
"""
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, OperationFailure
from bson import ObjectId
from datetime import datetime
import os


class Database:
    """MongoDB Database connection and operations"""
    
    _instance = None
    _client = None
    _db = None
    
    def __new__(cls):
        """Singleton pattern to ensure single database connection"""
        if cls._instance is None:
            cls._instance = super(Database, cls).__new__(cls)
        return cls._instance
    
    def __init__(self):
        """Initialize database connection"""
        if self._client is None:
            self.connect()
    
    def connect(self):
        """Establish MongoDB connection"""
        try:
            mongo_uri = os.getenv('MONGO_URI', 'mongodb://localhost:27017/')
            self._client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
            
            # Test connection
            self._client.admin.command('ping')
            
            # Get database name from URI or use default
            self._db = self._client.get_database('taskmanager')
            
            print("✓ Successfully connected to MongoDB!")
            self._create_indexes()
            
        except ConnectionFailure as e:
            print(f"✗ Failed to connect to MongoDB: {e}")
            raise
        except Exception as e:
            print(f"✗ Error connecting to database: {e}")
            raise
    
    def _create_indexes(self):
        """Create indexes for better performance"""
        try:
            # Create unique index on email field
            self._db.users.create_index('email', unique=True)
            
            # Create index on user_id for tasks
            self._db.tasks.create_index('user_id')
            
            # Create compound index for task queries
            self._db.tasks.create_index([('user_id', 1), ('completed', 1)])
            
            # Create index for password reset tokens
            self._db.password_resets.create_index('token', unique=True)
            self._db.password_resets.create_index('expires_at', expireAfterSeconds=0)
            
            print("✓ Database indexes created successfully!")
            
        except OperationFailure as e:
            print(f"Warning: Could not create indexes: {e}")
    
    def get_db(self):
        """Get database instance"""
        if self._db is None:
            self.connect()
        return self._db
    
    def close(self):
        """Close database connection"""
        if self._client:
            self._client.close()
            print("✓ Database connection closed")


# Database instance
db_instance = Database()
db = db_instance.get_db()


# User Operations
class UserModel:
    """User model operations"""
    
    @staticmethod
    def create_user(name, email, password_hash):
        """Create a new user"""
        user_data = {
            'name': name,
            'email': email.lower(),
            'password': password_hash,
            'created_at': datetime.utcnow(),
            'profile_picture': None,
            'bio': '',
            'preferences': {
                'theme': 'light',
                'notifications': True
            }
        }
        
        result = db.users.insert_one(user_data)
        return result.inserted_id
    
    @staticmethod
    def find_by_email(email):
        """Find user by email"""
        return db.users.find_one({'email': email.lower()})
    
    @staticmethod
    def find_by_id(user_id):
        """Find user by ID"""
        if isinstance(user_id, str):
            user_id = ObjectId(user_id)
        return db.users.find_one({'_id': user_id})
    
    @staticmethod
    def update_user(user_id, update_data):
        """Update user information"""
        if isinstance(user_id, str):
            user_id = ObjectId(user_id)
        
        return db.users.update_one(
            {'_id': user_id},
            {'$set': update_data}
        )
    
    @staticmethod
    def update_password(user_id, new_password_hash):
        """Update user password"""
        if isinstance(user_id, str):
            user_id = ObjectId(user_id)
        
        return db.users.update_one(
            {'_id': user_id},
            {'$set': {'password': new_password_hash}}
        )


# Task Operations
class TaskModel:
    """Task model operations"""
    
    @staticmethod
    def create_task(user_id, title, description, priority, deadline):
        """Create a new task"""
        if isinstance(user_id, str):
            user_id = ObjectId(user_id)
        
        task_data = {
            'user_id': user_id,
            'title': title,
            'description': description,
            'priority': priority,
            'deadline': deadline,
            'completed': False,
            'created_at': datetime.utcnow(),
            'updated_at': datetime.utcnow()
        }
        
        result = db.tasks.insert_one(task_data)
        return result.inserted_id
    
    @staticmethod
    def find_by_id(task_id):
        """Find task by ID"""
        if isinstance(task_id, str):
            task_id = ObjectId(task_id)
        return db.tasks.find_one({'_id': task_id})
    
    @staticmethod
    def find_by_user(user_id, filters=None, page=1, per_page=10):
        """Find all tasks for a user with optional filters"""
        if isinstance(user_id, str):
            user_id = ObjectId(user_id)
        
        query = {'user_id': user_id}
        
        # Apply filters
        if filters:
            if 'completed' in filters:
                query['completed'] = filters['completed']
            if 'priority' in filters:
                query['priority'] = filters['priority']
            if 'search' in filters and filters['search']:
                query['$or'] = [
                    {'title': {'$regex': filters['search'], '$options': 'i'}},
                    {'description': {'$regex': filters['search'], '$options': 'i'}}
                ]
        
        # Calculate skip value for pagination
        skip = (page - 1) * per_page
        
        # Get total count
        total_count = db.tasks.count_documents(query)
        
        # Get tasks with pagination
        tasks = list(db.tasks.find(query)
                    .sort('created_at', -1)
                    .skip(skip)
                    .limit(per_page))
        
        return {
            'tasks': tasks,
            'total': total_count,
            'page': page,
            'per_page': per_page,
            'total_pages': (total_count + per_page - 1) // per_page
        }
    
    @staticmethod
    def update_task(task_id, update_data):
        """Update task"""
        if isinstance(task_id, str):
            task_id = ObjectId(task_id)
        
        update_data['updated_at'] = datetime.utcnow()
        
        return db.tasks.update_one(
            {'_id': task_id},
            {'$set': update_data}
        )
    
    @staticmethod
    def delete_task(task_id):
        """Delete task"""
        if isinstance(task_id, str):
            task_id = ObjectId(task_id)
        
        return db.tasks.delete_one({'_id': task_id})
    
    @staticmethod
    def toggle_complete(task_id):
        """Toggle task completion status"""
        if isinstance(task_id, str):
            task_id = ObjectId(task_id)
        
        task = db.tasks.find_one({'_id': task_id})
        if task:
            new_status = not task.get('completed', False)
            return db.tasks.update_one(
                {'_id': task_id},
                {'$set': {
                    'completed': new_status,
                    'updated_at': datetime.utcnow()
                }}
            )
        return None
    
    @staticmethod
    def get_statistics(user_id):
        """Get task statistics for a user"""
        if isinstance(user_id, str):
            user_id = ObjectId(user_id)
        
        total = db.tasks.count_documents({'user_id': user_id})
        completed = db.tasks.count_documents({'user_id': user_id, 'completed': True})
        pending = db.tasks.count_documents({'user_id': user_id, 'completed': False})
        
        # Priority counts
        high_priority = db.tasks.count_documents({'user_id': user_id, 'priority': 'High', 'completed': False})
        medium_priority = db.tasks.count_documents({'user_id': user_id, 'priority': 'Medium', 'completed': False})
        low_priority = db.tasks.count_documents({'user_id': user_id, 'priority': 'Low', 'completed': False})
        
        return {
            'total': total,
            'completed': completed,
            'pending': pending,
            'high_priority': high_priority,
            'medium_priority': medium_priority,
            'low_priority': low_priority
        }


# Password Reset Operations
class PasswordResetModel:
    """Password reset token operations"""
    
    @staticmethod
    def create_reset_token(user_id, token, expires_at):
        """Create a password reset token"""
        if isinstance(user_id, str):
            user_id = ObjectId(user_id)
        
        reset_data = {
            'user_id': user_id,
            'token': token,
            'expires_at': expires_at,
            'used': False,
            'created_at': datetime.utcnow()
        }
        
        result = db.password_resets.insert_one(reset_data)
        return result.inserted_id
    
    @staticmethod
    def find_by_token(token):
        """Find reset token"""
        return db.password_resets.find_one({
            'token': token,
            'used': False,
            'expires_at': {'$gt': datetime.utcnow()}
        })
    
    @staticmethod
    def mark_as_used(token):
        """Mark token as used"""
        return db.password_resets.update_one(
            {'token': token},
            {'$set': {'used': True}}
        )
