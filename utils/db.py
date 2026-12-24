"""
Database connection and utility functions for MongoDB Atlas
"""
import os
import re
import threading
from datetime import datetime, timedelta, timezone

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


def _today_utc_bounds():
    """Return (start_of_today, start_of_tomorrow, start_of_day_plus_8) in UTC."""
    now = _utc_now()
    today_start = datetime(now.year, now.month, now.day, tzinfo=timezone.utc)
    tomorrow_start = today_start + timedelta(days=1)
    week_end = today_start + timedelta(days=8)
    return today_start, tomorrow_start, week_end


class Database:
    """MongoDB Database connection and operations"""

    _instance = None
    _client = None
    _db = None
    _connect_lock = threading.Lock()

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
            # Run index verification in background so cold-start requests aren't blocked
            threading.Thread(target=self._create_indexes, daemon=True).start()

        except ConnectionFailure as e:
            print(f"Failed to connect to MongoDB: {e}")
            raise
        except Exception as e:
            print(f"Error connecting to database: {e}")
            raise

    def _create_indexes(self):
        """Create indexes covering common filter, sort, tag, and deadline queries."""
        try:
            # Unique index on email field
            self._db.users.create_index('email', unique=True)

            # Compound indexes for task listing, filtering, sorting, and stats
            self._db.tasks.create_index([('user_id', 1), ('created_at', -1)])
            self._db.tasks.create_index([('user_id', 1), ('completed', 1), ('created_at', -1)])
            self._db.tasks.create_index([('user_id', 1), ('priority', 1), ('created_at', -1)])
            self._db.tasks.create_index([('user_id', 1), ('deadline', 1)])
            self._db.tasks.create_index([('user_id', 1), ('tags', 1)])
            self._db.tasks.create_index([('title', 'text'), ('description', 'text')])

            # Password reset token indexes (with TTL expiry)
            self._db.password_resets.create_index('token', unique=True)
            self._db.password_resets.create_index('expires_at', expireAfterSeconds=0)
            self._db.password_resets.create_index([('user_id', 1), ('used', 1)])

            print("Database indexes created successfully!")

        except OperationFailure as e:
            print(f"Warning: Could not create indexes: {e}")

    def get_db(self):
        """Get database instance (thread-safe double-checked lazy connect)."""
        if self._db is None:
            with self._connect_lock:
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

    @staticmethod
    def find_users_with_notifications():
        """Return users who have notifications enabled."""
        return list(
            get_db().users.find(
                {'preferences.notifications': {'$ne': False}},
                {'name': 1, 'email': 1},
            )
        )


# Task Operations
class TaskModel:
    """Task model operations"""

    @staticmethod
    def create_task(user_id, title, description, priority, deadline, tags=None, recurrence='none', return_doc=False):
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
            'tags': list(tags) if tags else [],
            'recurrence': recurrence if recurrence in ('none', 'daily', 'weekdays', 'weekly', 'monthly') else 'none',
            'pinned': False,
            'subtasks': [],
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
    def find_by_user(user_id, filters=None, page=1, per_page=12, sort_by='newest'):
        """Find tasks for a user with filters, smart views, sorting, and pagination in 1 round-trip."""
        try:
            page = max(1, int(page))
        except (TypeError, ValueError):
            page = 1

        try:
            per_page = max(1, min(100, int(per_page)))
        except (TypeError, ValueError):
            per_page = 12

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
        today_start, tomorrow_start, week_end = _today_utc_bounds()

        if filters:
            if 'completed' in filters:
                query['completed'] = filters['completed']
            if 'priority' in filters:
                query['priority'] = filters['priority']
            if filters.get('tag'):
                query['tags'] = filters['tag']
            if filters.get('view') == 'today':
                query['deadline'] = {'$gte': today_start, '$lt': tomorrow_start}
            elif filters.get('view') == 'upcoming':
                query['completed'] = False
                query['deadline'] = {'$gte': today_start, '$lt': week_end}
            elif filters.get('view') == 'overdue':
                query['completed'] = False
                query['deadline'] = {'$lt': today_start}
            if filters.get('search'):
                escaped_search = re.escape(str(filters['search'])[:100])
                query['$or'] = [
                    {'title': {'$regex': escaped_search, '$options': 'i'}},
                    {'description': {'$regex': escaped_search, '$options': 'i'}},
                    {'tags': {'$regex': escaped_search, '$options': 'i'}}
                ]

        skip = (page - 1) * per_page

        pipeline = [{'$match': query}]

        if sort_by == 'deadline':
            pipeline.extend([
                {
                    '$addFields': {
                        '_has_deadline': {'$cond': [{'$ifNull': ['$deadline', False]}, 0, 1]}
                    }
                },
                {'$sort': {'pinned': -1, '_has_deadline': 1, 'deadline': 1, 'created_at': -1}},
                {'$project': {'_has_deadline': 0}},
            ])
        elif sort_by == 'priority':
            pipeline.extend([
                {
                    '$addFields': {
                        '_priority_rank': {
                            '$switch': {
                                'branches': [
                                    {'case': {'$eq': ['$priority', 'High']}, 'then': 0},
                                    {'case': {'$eq': ['$priority', 'Medium']}, 'then': 1},
                                    {'case': {'$eq': ['$priority', 'Low']}, 'then': 2},
                                ],
                                'default': 3
                            }
                        }
                    }
                },
                {'$sort': {'pinned': -1, '_priority_rank': 1, 'created_at': -1}},
                {'$project': {'_priority_rank': 0}},
            ])
        else:
            pipeline.append({'$sort': {'pinned': -1, 'created_at': -1}})

        pipeline.append({
            '$facet': {
                'tasks': [
                    {'$skip': skip},
                    {'$limit': per_page},
                    {'$project': {'user_id': 0, 'updated_at': 0}},
                ],
                'total_count': [{'$count': 'count'}]
            }
        })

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
    def find_due_summary(user_id, limit=15):
        """Return pending tasks due today or overdue for notifications."""
        oid = _parse_object_id(user_id)
        if oid is None:
            return {'due_today': [], 'overdue': []}
        today_start, tomorrow_start, _ = _today_utc_bounds()
        proj = {'title': 1, 'priority': 1, 'deadline': 1}
        col = get_db().tasks
        due_today = list(
            col.find(
                {'user_id': oid, 'completed': False, 'deadline': {'$gte': today_start, '$lt': tomorrow_start}},
                proj,
            ).limit(limit)
        )
        overdue = list(
            col.find(
                {'user_id': oid, 'completed': False, 'deadline': {'$lt': today_start}},
                proj,
            ).sort('deadline', 1).limit(limit)
        )
        return {'due_today': due_today, 'overdue': overdue}

    @staticmethod
    def export_by_user(user_id):
        """Stream user tasks with minimal projection for memory-efficient CSV export."""
        oid = _parse_object_id(user_id)
        if oid is None:
            return iter(())
        projection = {
            '_id': 0,
            'title': 1,
            'description': 1,
            'priority': 1,
            'completed': 1,
            'deadline': 1,
            'tags': 1,
            'recurrence': 1,
            'pinned': 1,
            'subtasks': 1,
            'created_at': 1,
        }
        return (
            get_db().tasks.find({'user_id': oid}, projection)
            .sort('created_at', -1)
            .batch_size(200)
        )

    @staticmethod
    def bulk_action(user_id, task_ids, action):
        """Apply bulk complete/pending/delete scoped strictly to user_id."""
        oid = _parse_object_id(user_id)
        if oid is None or not task_ids:
            return 0

        valid_ids = [tid for tid in (_parse_object_id(x) for x in task_ids) if tid is not None]
        if not valid_ids:
            return 0

        selector = {'user_id': oid, '_id': {'$in': valid_ids}}
        collection = get_db().tasks

        if action == 'complete':
            res = collection.update_many(selector, {'$set': {'completed': True, 'updated_at': _utc_now()}})
            return res.modified_count
        if action == 'pending':
            res = collection.update_many(selector, {'$set': {'completed': False, 'updated_at': _utc_now()}})
            return res.modified_count
        if action == 'delete':
            res = collection.delete_many(selector)
            return res.deleted_count
        return 0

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
        """Toggle task completion status in a single atomic update."""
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
    def toggle_pin(task_id, current_pinned=None):
        """Atomically toggle pinned state on a task and return updated document."""
        oid = _parse_object_id(task_id)
        if oid is None:
            return None
        new_val = (not bool(current_pinned)) if current_pinned is not None else None
        collection = get_db().tasks
        if new_val is not None:
            return collection.find_one_and_update(
                {'_id': oid},
                {'$set': {'pinned': new_val, 'updated_at': _utc_now()}},
                return_document=ReturnDocument.AFTER,
            )
        return collection.find_one_and_update(
            {'_id': oid},
            [{'$set': {'pinned': {'$not': {'$ifNull': ['$pinned', False]}}, 'updated_at': _utc_now()}}],
            return_document=ReturnDocument.AFTER,
        )

    @staticmethod
    def add_subtask(task_id, sub_id, title):
        """Append a subtask item (max 20) to a task."""
        oid = _parse_object_id(task_id)
        if oid is None:
            return None
        return get_db().tasks.find_one_and_update(
            {'_id': oid},
            {
                '$push': {'subtasks': {'$each': [{'id': sub_id, 'title': title, 'done': False}], '$slice': -20}},
                '$set': {'updated_at': _utc_now()},
            },
            return_document=ReturnDocument.AFTER,
        )

    @staticmethod
    def toggle_subtask(task_id, sub_id, new_done):
        """Toggle completion status of a specific subtask."""
        oid = _parse_object_id(task_id)
        if oid is None:
            return None
        return get_db().tasks.find_one_and_update(
            {'_id': oid, 'subtasks.id': sub_id},
            {'$set': {'subtasks.$.done': bool(new_done), 'updated_at': _utc_now()}},
            return_document=ReturnDocument.AFTER,
        )

    @staticmethod
    def delete_subtask(task_id, sub_id):
        """Remove a subtask by ID."""
        oid = _parse_object_id(task_id)
        if oid is None:
            return None
        return get_db().tasks.find_one_and_update(
            {'_id': oid},
            {'$pull': {'subtasks': {'id': sub_id}}, '$set': {'updated_at': _utc_now()}},
            return_document=ReturnDocument.AFTER,
        )

    @staticmethod
    def bulk_insert_tasks(user_id, docs):
        """Insert imported task documents for a user (capped batch)."""
        oid = _parse_object_id(user_id)
        if oid is None or not docs:
            return 0
        now = _utc_now()
        prepared = []
        for item in docs:
            prepared.append({
                'user_id': oid,
                'title': item['title'],
                'description': item.get('description', ''),
                'priority': item.get('priority', 'Medium'),
                'deadline': item.get('deadline'),
                'tags': item.get('tags', []),
                'recurrence': item.get('recurrence', 'none'),
                'pinned': bool(item.get('pinned', False)),
                'subtasks': item.get('subtasks', []),
                'completed': bool(item.get('completed', False)),
                'created_at': now,
                'updated_at': now,
            })
        res = get_db().tasks.insert_many(prepared)
        return len(res.inserted_ids)

    @staticmethod
    def get_analytics(user_id):
        """Compute full productivity insights in a single MongoDB aggregation."""
        oid = _parse_object_id(user_id)
        today_start, _, _ = _today_utc_bounds()
        week_start = today_start - timedelta(days=6)
        empty = {
            'total': 0, 'completed': 0, 'pending': 0, 'overdue': 0,
            'pinned': 0, 'completion_rate': 0,
            'by_priority': {'High': 0, 'Medium': 0, 'Low': 0},
            'top_tags': [],
            'daily_completed': [
                {'date': (week_start + timedelta(days=i)).strftime('%a'), 'count': 0}
                for i in range(7)
            ],
        }
        if oid is None:
            return empty

        pipeline = [
            {'$match': {'user_id': oid}},
            {
                '$facet': {
                    'summary': [{
                        '$group': {
                            '_id': None,
                            'total': {'$sum': 1},
                            'completed': {'$sum': {'$cond': [{'$eq': ['$completed', True]}, 1, 0]}},
                            'pending': {'$sum': {'$cond': [{'$eq': ['$completed', False]}, 1, 0]}},
                            'pinned': {'$sum': {'$cond': [{'$eq': ['$pinned', True]}, 1, 0]}},
                            'overdue': {
                                '$sum': {'$cond': [{'$and': [
                                    {'$eq': ['$completed', False]},
                                    {'$ne': ['$deadline', None]},
                                    {'$lt': ['$deadline', today_start]},
                                ]}, 1, 0]}
                            },
                            'high': {'$sum': {'$cond': [{'$eq': ['$priority', 'High']}, 1, 0]}},
                            'medium': {'$sum': {'$cond': [{'$eq': ['$priority', 'Medium']}, 1, 0]}},
                            'low': {'$sum': {'$cond': [{'$eq': ['$priority', 'Low']}, 1, 0]}},
                        }
                    }],
                    'top_tags': [
                        {'$unwind': '$tags'},
                        {'$group': {'_id': '$tags', 'count': {'$sum': 1}}},
                        {'$sort': {'count': -1, '_id': 1}},
                        {'$limit': 8},
                    ],
                    'daily': [
                        {'$match': {'completed': True, 'updated_at': {'$gte': week_start}}},
                        {'$group': {
                            '_id': {'$dateToString': {'format': '%Y-%m-%d', 'date': '$updated_at'}},
                            'count': {'$sum': 1},
                        }},
                    ],
                }
            }
        ]

        res = next(get_db().tasks.aggregate(pipeline), {})
        s = (res.get('summary') or [{}])[0]
        total = s.get('total', 0)
        completed = s.get('completed', 0)
        daily_map = {d['_id']: d['count'] for d in res.get('daily', [])}
        daily_completed = []
        for i in range(7):
            day = week_start + timedelta(days=i)
            key = day.strftime('%Y-%m-%d')
            daily_completed.append({'date': day.strftime('%a'), 'count': daily_map.get(key, 0)})

        return {
            'total': total,
            'completed': completed,
            'pending': s.get('pending', 0),
            'overdue': s.get('overdue', 0),
            'pinned': s.get('pinned', 0),
            'completion_rate': round((completed / total) * 100) if total else 0,
            'by_priority': {
                'High': s.get('high', 0),
                'Medium': s.get('medium', 0),
                'Low': s.get('low', 0),
            },
            'top_tags': [{'tag': d['_id'], 'count': d['count']} for d in res.get('top_tags', [])],
            'daily_completed': daily_completed,
        }

    @staticmethod
    def get_statistics(user_id):
        """Get all task statistics + overdue count + distinct tags in a SINGLE aggregation."""
        empty_stats = {
            'total': 0,
            'completed': 0,
            'pending': 0,
            'overdue': 0,
            'high_priority': 0,
            'medium_priority': 0,
            'low_priority': 0,
            'tags': [],
        }

        oid = _parse_object_id(user_id)
        if oid is None:
            return empty_stats

        today_start, _, _ = _today_utc_bounds()

        pipeline = [
            {'$match': {'user_id': oid}},
            {
                '$facet': {
                    'counts': [
                        {
                            '$group': {
                                '_id': None,
                                'total': {'$sum': 1},
                                'completed': {'$sum': {'$cond': [{'$eq': ['$completed', True]}, 1, 0]}},
                                'pending': {'$sum': {'$cond': [{'$eq': ['$completed', False]}, 1, 0]}},
                                'overdue': {
                                    '$sum': {
                                        '$cond': [
                                            {
                                                '$and': [
                                                    {'$eq': ['$completed', False]},
                                                    {'$ne': ['$deadline', None]},
                                                    {'$lt': ['$deadline', today_start]},
                                                ]
                                            },
                                            1,
                                            0
                                        ]
                                    }
                                },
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
                    ],
                    'tags': [
                        {'$unwind': '$tags'},
                        {'$group': {'_id': '$tags'}},
                        {'$sort': {'_id': 1}},
                        {'$limit': 25},
                    ],
                }
            }
        ]

        result = next(get_db().tasks.aggregate(pipeline), {})
        counts_list = result.get('counts', [])
        counts = counts_list[0] if counts_list else {}
        tags = [doc['_id'] for doc in result.get('tags', []) if doc.get('_id')]

        return {
            'total': counts.get('total', 0),
            'completed': counts.get('completed', 0),
            'pending': counts.get('pending', 0),
            'overdue': counts.get('overdue', 0),
            'high_priority': counts.get('high_priority', 0),
            'medium_priority': counts.get('medium_priority', 0),
            'low_priority': counts.get('low_priority', 0),
            'tags': tags,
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
