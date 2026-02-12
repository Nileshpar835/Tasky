# 🚀 Task Manager - Production-Ready Flask Application

A modern, full-featured task management web application built with Flask, MongoDB Atlas, and modern web technologies. Features include user authentication, task CRUD operations, real-time updates, dark mode, REST API with JWT authentication, and responsive design.

![Task Manager](https://img.shields.io/badge/Flask-3.0.0-blue)
![Python](https://img.shields.io/badge/Python-3.10+-green)
![MongoDB](https://img.shields.io/badge/MongoDB-Atlas-brightgreen)
![License](https://img.shields.io/badge/License-MIT-yellow)

## ✨ Features

### 🔐 Authentication & Security
- User registration and login
- Password hashing with bcrypt
- Session management with Flask-Login
- Password reset flow with token-based verification
- JWT authentication for REST API
- Secure environment variable management

### 📝 Task Management
- Create, read, update, and delete tasks
- Task priorities (Low, Medium, High)
- Deadline management
- Task completion tracking
- Real-time status updates with AJAX
- Search and filter functionality
- Pagination support

### 📊 Dashboard & Analytics
- Task statistics (total, completed, pending)
- Priority-based task counts
- Visual task cards with status indicators
- Empty state handling

### 🎨 Modern UI/UX
- Clean white/light theme with dark mode
- Responsive design (mobile-friendly)
- Smooth animations and transitions
- Card-based layout
- Soft shadows and rounded corners
- Bootstrap 5 integration
- Professional typography

### 🔌 REST API
- Complete RESTful API endpoints
- JWT token-based authentication
- JSON request/response format
- Comprehensive error handling
- API documentation included

### 👤 User Profile
- Profile information management
- Password change functionality
- Theme preferences
- Notification settings

### 🌙 Additional Features
- Dark mode toggle with localStorage
- AJAX-powered task updates
- Form validation
- Loading states
- Keyboard shortcuts
- Auto-hide alerts
- Smooth scrolling

## 🛠️ Tech Stack

### Backend
- **Python 3.10+**
- **Flask 3.0.0** - Web framework
- **Flask-Login** - User session management
- **Flask-Bcrypt** - Password hashing
- **PyMongo** - MongoDB driver
- **PyJWT** - JWT token handling
- **python-dotenv** - Environment management

### Frontend
- **HTML5** - Semantic markup
- **CSS3** - Modern styling with CSS variables
- **Bootstrap 5** - UI framework
- **JavaScript (Vanilla)** - Interactivity
- **Bootstrap Icons** - Icon library

### Database
- **MongoDB Atlas** - Cloud database

## 📁 Project Structure

```
Taskmanager/
│
├── app.py                      # Main Flask application
├── config.py                   # Configuration management
├── requirements.txt            # Python dependencies
├── .env.example               # Environment variables template
├── README.md                  # This file
├── MONGODB_SETUP.md          # MongoDB Atlas setup guide
├── DEPLOYMENT.md             # Deployment instructions
│
├── static/
│   ├── css/
│   │   └── style.css         # Custom styles with dark mode
│   └── js/
│       └── script.js         # JavaScript for interactivity
│
├── templates/
│   ├── base.html             # Base template
│   ├── index.html            # Landing page
│   ├── login.html            # Login page
│   ├── register.html         # Registration page
│   ├── dashboard.html        # Main dashboard
│   ├── create_task.html      # Create task form
│   ├── edit_task.html        # Edit task form
│   ├── profile.html          # User profile
│   ├── reset_password.html   # Password reset request
│   ├── reset_password_confirm.html  # Password reset confirmation
│   ├── 404.html              # 404 error page
│   └── 500.html              # 500 error page
│
├── utils/
│   ├── __init__.py
│   └── db.py                 # Database models and operations
│
└── api/
    ├── __init__.py
    └── routes.py             # REST API endpoints

```

## 🚀 Quick Start

### Prerequisites
- Python 3.10 or higher
- MongoDB Atlas account (free tier available)
- Git (optional)

### Installation

1. **Clone or download the repository**
```bash
git clone <repository-url>
cd Taskmanager
```

2. **Create a virtual environment**
```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS/Linux
python3 -m venv venv
source venv/bin/activate
```

3. **Install dependencies**
```bash
pip install -r requirements.txt
```

4. **Set up environment variables**
```bash
# Copy the example file
copy .env.example .env  # Windows
cp .env.example .env    # macOS/Linux
```

Edit the `.env` file with your configuration:
```env
MONGO_URI=your_mongodb_atlas_connection_string
SECRET_KEY=your_super_secret_key
JWT_SECRET_KEY=your_jwt_secret_key
```

5. **Set up MongoDB Atlas**

Follow the detailed guide in [MONGODB_SETUP.md](MONGODB_SETUP.md)

6. **Run the application**
```bash
python app.py
```

The application will be available at `http://localhost:5000`

## 🎮 Usage

### Web Interface

1. **Register a new account**
   - Navigate to `/register`
   - Fill in your details
   - Submit the form

2. **Login**
   - Go to `/login`
   - Enter your credentials

3. **Create tasks**
   - Click "New Task" in the navigation
   - Fill in task details (title, description, priority, deadline)
   - Submit

4. **Manage tasks**
   - View all tasks on the dashboard
   - Filter by status (all, pending, completed)
   - Filter by priority (all, high, medium, low)
   - Search tasks
   - Toggle completion status
   - Edit or delete tasks

5. **Profile management**
   - Update your profile information
   - Change password
   - Set theme preference

### REST API

#### Authentication

**Register**
```bash
POST /api/v1/auth/register
Content-Type: application/json

{
  "name": "John Doe",
  "email": "john@example.com",
  "password": "password123"
}
```

**Login**
```bash
POST /api/v1/auth/login
Content-Type: application/json

{
  "email": "john@example.com",
  "password": "password123"
}

Response:
{
  "token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "user": {...}
}
```

#### Tasks

**Get all tasks** (requires authentication)
```bash
GET /api/v1/tasks
Authorization: Bearer <your-jwt-token>

Query params:
- status: all|pending|completed
- priority: all|low|medium|high
- search: search query
- page: page number
- per_page: items per page
```

**Create task**
```bash
POST /api/v1/tasks
Authorization: Bearer <your-jwt-token>
Content-Type: application/json

{
  "title": "Complete project",
  "description": "Finish the Flask app",
  "priority": "High",
  "deadline": "2026-12-31"
}
```

**Update task**
```bash
PUT /api/v1/tasks/<task_id>
Authorization: Bearer <your-jwt-token>
Content-Type: application/json

{
  "title": "Updated title",
  "completed": true
}
```

**Delete task**
```bash
DELETE /api/v1/tasks/<task_id>
Authorization: Bearer <your-jwt-token>
```

**Toggle task completion**
```bash
PATCH /api/v1/tasks/<task_id>/toggle
Authorization: Bearer <your-jwt-token>
```

## ⚡ Features in Detail

### Dark Mode
- Toggle between light and dark themes
- Preference saved in localStorage
- Smooth color transitions
- Full theme support across all pages

### AJAX Updates
- Real-time task status updates
- No page reload required
- Optimistic UI updates
- Error handling

### Security Features
- Password hashing with bcrypt
- Secure session management
- CSRF protection
- JWT for API authentication
- Environment-based configuration

## 🔧 Configuration

### Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `MONGO_URI` | MongoDB Atlas connection string | Yes |
| `SECRET_KEY` | Flask secret key for sessions | Yes |
| `JWT_SECRET_KEY` | Secret key for JWT tokens | Yes |
| `FLASK_ENV` | Environment (development/production) | No |
| `JWT_ACCESS_TOKEN_EXPIRES` | JWT token expiry in seconds | No |

### Database Collections

**Users Collection**
```json
{
  "_id": ObjectId,
  "name": String,
  "email": String (unique),
  "password": String (hashed),
  "bio": String,
  "preferences": {
    "theme": String,
    "notifications": Boolean
  },
  "created_at": DateTime
}
```

**Tasks Collection**
```json
{
  "_id": ObjectId,
  "user_id": ObjectId,
  "title": String,
  "description": String,
  "priority": String,
  "deadline": Date,
  "completed": Boolean,
  "created_at": DateTime,
  "updated_at": DateTime
}
```

**Password Resets Collection**
```json
{
  "_id": ObjectId,
  "user_id": ObjectId,
  "token": String (unique),
  "expires_at": DateTime,
  "used": Boolean,
  "created_at": DateTime
}
```

## 📦 Deployment

See [DEPLOYMENT.md](DEPLOYMENT.md) for detailed deployment instructions for various platforms including:
- Render
- Heroku
- PythonAnywhere
- AWS
- DigitalOcean

## 🐛 Troubleshooting

### MongoDB Connection Issues
```
Error: Failed to connect to MongoDB
```
**Solution:** Verify your `MONGO_URI` is correct and your IP is whitelisted in MongoDB Atlas.

### Module Not Found
```
ModuleNotFoundError: No module named 'flask'
```
**Solution:** Make sure your virtual environment is activated and dependencies are installed.

### Port Already in Use
```
OSError: [Errno 98] Address already in use
```
**Solution:** Change the port in `app.py` or stop the process using port 5000.

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Commit your changes
4. Push to the branch
5. Open a Pull Request

## 📝 License

This project is licensed under the MIT License.

## 👨‍💻 Author

Built with ❤️ by a Senior Full-Stack Developer

## 🙏 Acknowledgments

- Flask documentation
- MongoDB Atlas
- Bootstrap team
- Bootstrap Icons
- All contributors

## 📞 Support

For issues and questions:
- Open an issue on GitHub
- Contact: your-email@example.com

## 🗺️ Roadmap

- [ ] Email notifications
- [ ] Task categories/tags
- [ ] Task sharing
- [ ] Recurring tasks
- [ ] File attachments
- [ ] Mobile app (React Native)
- [ ] Calendar integration
- [ ] Task comments
- [ ] Activity log

---

**Happy Task Managing! 🚀**
