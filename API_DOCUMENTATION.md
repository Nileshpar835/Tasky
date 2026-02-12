# API Documentation - Task Manager

Base URL: `http://localhost:5000/api/v1`

## Authentication

All protected endpoints require a JWT token in the Authorization header:
```
Authorization: Bearer <your-jwt-token>
```

## Endpoints

### Authentication

#### Register User
```http
POST /api/v1/auth/register
Content-Type: application/json

{
  "name": "John Doe",
  "email": "john@example.com",
  "password": "password123"
}
```

**Response (201):**
```json
{
  "message": "User registered successfully",
  "user_id": "507f1f77bcf86cd799439011"
}
```

#### Login
```http
POST /api/v1/auth/login
Content-Type: application/json

{
  "email": "john@example.com",
  "password": "password123"
}
```

**Response (200):**
```json
{
  "message": "Login successful",
  "token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "user": {
    "id": "507f1f77bcf86cd799439011",
    "name": "John Doe",
    "email": "john@example.com"
  }
}
```

#### Get Current User
```http
GET /api/v1/auth/me
Authorization: Bearer <token>
```

**Response (200):**
```json
{
  "message": "User retrieved successfully",
  "user": {
    "_id": "507f1f77bcf86cd799439011",
    "name": "John Doe",
    "email": "john@example.com",
    "preferences": {
      "theme": "light",
      "notifications": true
    }
  }
}
```

### Tasks

#### Get All Tasks
```http
GET /api/v1/tasks?status=all&priority=all&search=&page=1&per_page=10
Authorization: Bearer <token>
```

**Query Parameters:**
- `status`: all | pending | completed
- `priority`: all | low | medium | high
- `search`: search query
- `page`: page number (default: 1)
- `per_page`: items per page (default: 10)

**Response (200):**
```json
{
  "message": "Tasks retrieved successfully",
  "tasks": [...],
  "pagination": {
    "page": 1,
    "per_page": 10,
    "total": 25,
    "total_pages": 3
  }
}
```

#### Get Single Task
```http
GET /api/v1/tasks/<task_id>
Authorization: Bearer <token>
```

**Response (200):**
```json
{
  "message": "Task retrieved successfully",
  "task": {
    "_id": "507f1f77bcf86cd799439012",
    "user_id": "507f1f77bcf86cd799439011",
    "title": "Complete project",
    "description": "Finish the Flask app",
    "priority": "High",
    "deadline": "2026-12-31T00:00:00",
    "completed": false,
    "created_at": "2026-02-11T10:00:00",
    "updated_at": "2026-02-11T10:00:00"
  }
}
```

#### Create Task
```http
POST /api/v1/tasks
Authorization: Bearer <token>
Content-Type: application/json

{
  "title": "Complete project",
  "description": "Finish the Flask app",
  "priority": "High",
  "deadline": "2026-12-31"
}
```

**Response (201):**
```json
{
  "message": "Task created successfully",
  "task": {...}
}
```

#### Update Task
```http
PUT /api/v1/tasks/<task_id>
Authorization: Bearer <token>
Content-Type: application/json

{
  "title": "Updated title",
  "completed": true
}
```

**Response (200):**
```json
{
  "message": "Task updated successfully",
  "task": {...}
}
```

#### Delete Task
```http
DELETE /api/v1/tasks/<task_id>
Authorization: Bearer <token>
```

**Response (200):**
```json
{
  "message": "Task deleted successfully"
}
```

#### Toggle Task Completion
```http
PATCH /api/v1/tasks/<task_id>/toggle
Authorization: Bearer <token>
```

**Response (200):**
```json
{
  "message": "Task status toggled successfully",
  "task": {...}
}
```

#### Get Statistics
```http
GET /api/v1/tasks/statistics
Authorization: Bearer <token>
```

**Response (200):**
```json
{
  "message": "Statistics retrieved successfully",
  "statistics": {
    "total": 25,
    "completed": 10,
    "pending": 15,
    "high_priority": 5,
    "medium_priority": 8,
    "low_priority": 2
  }
}
```

### Health Check
```http
GET /api/v1/health
```

**Response (200):**
```json
{
  "status": "healthy",
  "timestamp": "2026-02-11T10:00:00",
  "version": "1.0.0"
}
```

## Error Responses

All endpoints may return error responses:

**400 Bad Request:**
```json
{
  "message": "Invalid request data"
}
```

**401 Unauthorized:**
```json
{
  "message": "Token is missing"
}
```

**403 Forbidden:**
```json
{
  "message": "Unauthorized"
}
```

**404 Not Found:**
```json
{
  "message": "Task not found"
}
```

**500 Internal Server Error:**
```json
{
  "message": "Internal server error"
}
```
