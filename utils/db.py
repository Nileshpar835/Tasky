"""
Database connection and utility functions for MongoDB Atlas
"""
import os
import re
from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId
from dotenv import load_dotenv
from pymongo import MongoClient, ReturnDocument
from pymongo.errors import ConnectionFailure, OperationFailure

# Ensure environment variables are loaded even when this module is imported standalone
load_dotenv()


def _parse_object_id(value):
    """Safely convert a string or ObjectId to ObjectId, returning None if invalid."""
    if isinstance(value, ObjectId):
        return value
    if not value:
        return None
    try:
        return ObjectId(value)
    except (InvalidId, TypeError):
        return None


def _utc_now():
    """Return current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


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

    def connect(self):
        """Establish MongoDB connection with pooling tuned for Atlas."""
        try:
            mongo_uri = os.getenv('MONGO_URI', 'mongodb://localhost:27017/taskmanager')
            self._client = MongoClient(
                mongo_uri,
                serverSelectionTimeoutMS=5000,
                connectTimeoutMS=5000,
                socketTimeoutMS=10000,
                maxPoolSize=20,
                minPoolSize=1,
                maxIdleTimeMS=45000,
                retryWrites=True,
            )

            # Use database specified in URI, falling back to 'taskmanager'
            self._db = self._client.get_default_database(default='taskmanager')

            # Verify connectivity once on initial connect
            self._client.admin.command('ping')

            print("Successfully connected to MongoDB!")
            self._create_indexes()

        except ConnectionFailure as e:
            print(f"Failed to connect to MongoDB: {e}")
            raise
        except Exception as e:
            print(f"Error connecting to database: {e}")
            raise

    def _create_indexes(self):
        """Create indexes covering common filter + sort queries."""
        try:
            # Unique index on email field
            self._db.users.create_index('email', unique=True)

            # Compound indexes for task listing, filtering, sorting, and stats
            self._db.tasks.create_index([('user_id', 1), ('created_at', -1)])
            self._db.tasks.create_index([('user_id', 1), ('completed', 1), ('created_at', -1)])
            self._db.tasks.create_index([('user_id', 1), ('priority', 1), ('created_at', -1)])

            # Password reset token indexes (with TTL expiry)
            self._db.password_resets.create_index('token', unique=True)
            self._db.password_resets.create_index('expires_at', expireAfterSeconds=0)
            self._db.password_resets.create_index([('user_id', 1), ('used', 1)])

            print("Database indexes created successfully!")

        except OperationFailure as e:
            print(f"Warning: Could not create indexes: {e}")

    def get_db(self):
        """Get database instance (connects lazily if needed)"""
        if self._db is None:
            self.connect()
        return self._db

    def close(self):
        """Close database connection"""
        if self._client:
            self._client.close()
            self._client = None
            self._db = None
            print("Database connection closed")


# Database singleton (connects lazily on first query)
db_instance = Database()


def get_db():
    """Return active MongoDB database instance."""
    return db_instance.get_db()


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
            'created_at': _utc_now(),
            'profile_picture': None,
            'bio': '',
            'preferences': {
                'theme': 'light',
                'notifications': True
            }
        }

        result = get_db().users.insert_one(user_data)
        return result.inserted_id

    @staticmethod
    def find_by_email(email):
        """Find user by email"""
        if not email or not isinstance(email, str):
            return None
        return get_db().users.find_one({'email': email.lower()})

    @staticmethod
    def find_by_id(user_id, projection=None):
        """Find user by ID with optional projection."""
        oid = _parse_object_id(user_id)
        if oid is None:
            return None
        return get_db().users.find_one({'_id': oid}, projection)

    @staticmethod
    def update_user(user_id, update_data):
        """Update user information"""
        oid = _parse_object_id(user_id)
        if oid is None:
            return None

        return get_db().users.update_one(
            {'_id': oid},
            {'$set': update_data}
        )

    @staticmethod
    def update_password(user_id, new_password_hash):
        """Update user password"""
        oid = _parse_object_id(user_id)
        if oid is None:
            return None

        return get_db().users.update_one(
            {'_id': oid},
            {'$set': {'password': new_password_hash}}
        )


# Task Operations
class TaskModel:
    """Task model operations"""

    @staticmethod
    def create_task(user_id, title, description, priority, deadline, return_doc=False):
        """Create a new task. Set return_doc=True to avoid a follow-up find_by_id."""
        oid = _parse_object_id(user_id)
        if oid is None:
            raise ValueError('Invalid user ID')

        now = _utc_now()
        task_data = {
            'user_id': oid,
            'title': title,
            'description': description,
            'priority': priority,
            'deadline': deadline,
            'completed': False,
            'created_at': now,
            'updated_at': now
        }

        result = get_db().tasks.insert_one(task_data)
        if return_doc:
            task_data['_id'] = result.inserted_id
            return task_data
        return result.inserted_id

    @staticmethod
    def find_by_id(task_id):
        """Find task by ID"""
        oid = _parse_object_id(task_id)
        if oid is None:
            return None
        return get_db().tasks.find_one({'_id': oid})

    @staticmethod
    def find_by_user(user_id, filters=None, page=1, per_page=10):
        """Find tasks for a user with filters and pagination in a single aggregation round-trip."""
        try:
            page = max(1, int(page))
        except (TypeError, ValueError):
            page = 1

        try:
            per_page = max(1, min(100, int(per_page)))
        except (TypeError, ValueError):
            per_page = 10

        oid = _parse_object_id(user_id)
        if oid is None:
            return {
                'tasks': [],
                'total': 0,
                'page': page,
                'per_page': per_page,
                'total_pages': 0
            }

        query = {'user_id': oid}

        if filters:
            if 'completed' in filters:
                query['completed'] = filters['completed']
            if 'priority' in filters:
                query['priority'] = filters['priority']
            if filters.get('search'):
                escaped_search = re.escape(str(filters['search']))
                query['$or'] = [
                    {'title': {'$regex': escaped_search, '$options': 'i'}},
                    {'description': {'$regex': escaped_search, '$options': 'i'}}
                ]

        skip = (page - 1) * per_page

        pipeline = [
            {'$match': query},
            {'$sort': {'created_at': -1}},
            {
                '$facet': {
                    'tasks': [{'$skip': skip}, {'$limit': per_page}],
                    'total_count': [{'$count': 'count'}]
                }
            }
        ]

        result = next(get_db().tasks.aggregate(pipeline), {})
        tasks = result.get('tasks', [])
        count_docs = result.get('total_count', [])
        total_count = count_docs[0]['count'] if count_docs else 0

        return {
            'tasks': tasks,
            'total': total_count,
            'page': page,
            'per_page': per_page,
            'total_pages': (total_count + per_page - 1) // per_page
        }

    @staticmethod
    def update_task(task_id, update_data, return_doc=False):
        """Update task. Set return_doc=True to return the updated document in 1 round-trip."""
        oid = _parse_object_id(task_id)
        if oid is None:
            return None

        payload = dict(update_data)
        payload['updated_at'] = _utc_now()

        if return_doc:
            return get_db().tasks.find_one_and_update(
                {'_id': oid},
                {'$set': payload},
                return_document=ReturnDocument.AFTER
            )

        return get_db().tasks.update_one(
            {'_id': oid},
            {'$set': payload}
        )

    @staticmethod
    def delete_task(task_id):
        """Delete task"""
        oid = _parse_object_id(task_id)
        if oid is None:
            return None

        return get_db().tasks.delete_one({'_id': oid})

    @staticmethod
    def toggle_complete(task_id, current_completed=None, return_doc=False):
        """Toggle task completion status in a single atomic update when current_completed is known."""
        oid = _parse_object_id(task_id)
        if oid is None:
            return None

        collection = get_db().tasks
        if current_completed is not None:
            new_status = not bool(current_completed)
            if return_doc:
                return collection.find_one_and_update(
                    {'_id': oid},
                    {'$set': {'completed': new_status, 'updated_at': _utc_now()}},
                    return_document=ReturnDocument.AFTER
                )
            return collection.update_one(
                {'_id': oid},
                {'$set': {'completed': new_status, 'updated_at': _utc_now()}}
            )

        # Atomic pipeline toggle (1 round-trip even without knowing current status)
        if return_doc:
            return collection.find_one_and_update(
                {'_id': oid},
                [{'$set': {
                    'completed': {'$not': {'$ifNull': ['$completed', False]}},
                    'updated_at': _utc_now()
                }}],
                return_document=ReturnDocument.AFTER
            )

        return collection.update_one(
            {'_id': oid},
            [{'$set': {
                'completed': {'$not': {'$ifNull': ['$completed', False]}},
                'updated_at': _utc_now()
            }}]
        )

    @staticmethod
    def get_statistics(user_id):
        """Get all task statistics in a SINGLE MongoDB aggregation (replaces 6 count queries)."""
        empty_stats = {
            'total': 0,
            'completed': 0,
            'pending': 0,
            'high_priority': 0,
            'medium_priority': 0,
            'low_priority': 0
        }

        oid = _parse_object_id(user_id)
        if oid is None:
            return empty_stats

        pipeline = [
            {'$match': {'user_id': oid}},
            {
                '$group': {
                    '_id': None,
                    'total': {'$sum': 1},
                    'completed': {'$sum': {'$cond': [{'$eq': ['$completed', True]}, 1, 0]}},
                    'pending': {'$sum': {'$cond': [{'$eq': ['$completed', False]}, 1, 0]}},
                    'high_priority': {
                        '$sum': {
                            '$cond': [
                                {'$and': [{'$eq': ['$priority', 'High']}, {'$eq': ['$completed', False]}]},
                                1,
                                0
                            ]
                        }
                    },
                    'medium_priority': {
                        '$sum': {
                            '$cond': [
                                {'$and': [{'$eq': ['$priority', 'Medium']}, {'$eq': ['$completed', False]}]},
                                1,
                                0
                            ]
                        }
                    },
                    'low_priority': {
                        '$sum': {
                            '$cond': [
                                {'$and': [{'$eq': ['$priority', 'Low']}, {'$eq': ['$completed', False]}]},
                                1,
                                0
                            ]
                        }
                    },
                }
            }
        ]

        doc = next(get_db().tasks.aggregate(pipeline), None)
        if not doc:
            return empty_stats

        return {
            'total': doc.get('total', 0),
            'completed': doc.get('completed', 0),
            'pending': doc.get('pending', 0),
            'high_priority': doc.get('high_priority', 0),
            'medium_priority': doc.get('medium_priority', 0),
            'low_priority': doc.get('low_priority', 0),
        }


# Password Reset Operations
class PasswordResetModel:
    """Password reset token operations"""

    @staticmethod
    def create_reset_token(user_id, token, expires_at):
        """Create a password reset token"""
        oid = _parse_object_id(user_id)
        if oid is None:
            raise ValueError('Invalid user ID')

        reset_data = {
            'user_id': oid,
            'token': token,
            'expires_at': expires_at,
            'used': False,
            'created_at': _utc_now()
        }

        result = get_db().password_resets.insert_one(reset_data)
        return result.inserted_id

    @staticmethod
    def find_by_token(token):
        """Find reset token"""
        if not token or not isinstance(token, str):
            return None
        return get_db().password_resets.find_one({
            'token': token,
            'used': False,
            'expires_at': {'$gt': _utc_now()}
        })

    @staticmethod
    def mark_as_used(token):
        """Mark token as used"""
        return get_db().password_resets.update_one(
            {'token': token},
            {'$set': {'used': True}}
        )

    @staticmethod
    def invalidate_user_tokens(user_id):
        """Mark all existing reset tokens for a user as used"""
        oid = _parse_object_id(user_id)
        if oid is None:
            return None
        return get_db().password_resets.update_many(
            {'user_id': oid, 'used': False},
            {'$set': {'used': True}}
        )
