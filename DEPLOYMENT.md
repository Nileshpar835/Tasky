# 🚀 Deployment Guide

This guide covers deploying the Task Manager application to various platforms.

## 📋 Pre-Deployment Checklist

Before deploying, ensure:

- ✅ MongoDB Atlas is set up and accessible
- ✅ All environment variables are configured
- ✅ Application works locally
- ✅ `requirements.txt` is up to date
- ✅ `.env` file is in `.gitignore`
- ✅ Static files are properly configured
- ✅ Debug mode is OFF in production

## 🎯 Render Deployment (Recommended)

Render is a modern cloud platform with free tier support.

### Step 1: Prepare Your Project

1. **Create a `.gitignore` file:**
```gitignore
# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
env/
venv/
ENV/

# Environment
.env
.env.local

# IDE
.vscode/
.idea/
*.swp
*.swo

# OS
.DS_Store
Thumbs.db
```

2. **Create a `Procfile` (optional but recommended):**
```
web: gunicorn app:app
```

3. **Update `requirements.txt`:**
```bash
pip freeze > requirements.txt
```

Add gunicorn:
```txt
gunicorn==21.2.0
```

4. **Ensure production configuration in `app.py`:**
```python
if __name__ == '__main__':
    # Use environment variables for production
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('FLASK_ENV') == 'development'
    app.run(host='0.0.0.0', port=port, debug=debug)
```

### Step 2: Push to GitHub

1. **Initialize git repository:**
```bash
git init
git add .
git commit -m "Initial commit"
```

2. **Create GitHub repository and push:**
```bash
git remote add origin https://github.com/yourusername/taskmanager.git
git branch -M main
git push -u origin main
```

### Step 3: Deploy on Render

1. **Sign up/Login:**
   - Go to [render.com](https://render.com)
   - Sign up or login (GitHub signup recommended)

2. **Create New Web Service:**
   - Click **"New +"** → **"Web Service"**
   - Connect your GitHub repository

3. **Configure Service:**
   ```
   Name: taskmanager
   Region: Choose closest to you
   Branch: main
   Runtime: Python 3
   Build Command: pip install -r requirements.txt
   Start Command: gunicorn app:app
   ```

4. **Set Environment Variables:**
   Click **"Environment"** and add:
   ```
   MONGO_URI = your_mongodb_atlas_connection_string
   SECRET_KEY = your_secret_key_here
   JWT_SECRET_KEY = your_jwt_secret_key_here
   FLASK_ENV = production
   ```

5. **Choose Plan:**
   - Select **"Free"** tier
   - Click **"Create Web Service"**

6. **Wait for Deployment:**
   - Initial deployment takes 5-10 minutes
   - Watch the logs for any errors
   - Once complete, you'll get a URL like: `https://taskmanager.onrender.com`

7. **Update MongoDB Atlas:**
   - Add Render's IP to MongoDB Atlas Network Access
   - Or allow access from anywhere (0.0.0.0/0)

### Step 4: Test Your Deployment

Visit your Render URL and test:
- ✅ Home page loads
- ✅ Registration works
- ✅ Login works
- ✅ Dashboard displays
- ✅ Tasks can be created

## 🌐 Heroku Deployment

### Prerequisites
- Heroku account
- Heroku CLI installed

### Steps

1. **Install Heroku CLI:**
```bash
# Windows (using Chocolatey)
choco install heroku-cli

# macOS
brew tap heroku/brew && brew install heroku

# Or download from heroku.com/cli
```

2. **Login to Heroku:**
```bash
heroku login
```

3. **Create Heroku app:**
```bash
heroku create taskmanager-app
```

4. **Add buildpack:**
```bash
heroku buildpacks:set heroku/python
```

5. **Set environment variables:**
```bash
heroku config:set MONGO_URI="your_mongodb_connection_string"
heroku config:set SECRET_KEY="your_secret_key"
heroku config:set JWT_SECRET_KEY="your_jwt_secret_key"
heroku config:set FLASK_ENV="production"
```

6. **Create Procfile:**
```
web: gunicorn app:app
```

7. **Deploy:**
```bash
git add .
git commit -m "Deploy to Heroku"
git push heroku main
```

8. **Open app:**
```bash
heroku open
```

9. **View logs:**
```bash
heroku logs --tail
```

## 🐍 PythonAnywhere Deployment

### Steps

1. **Sign up:**
   - Go to [pythonanywhere.com](https://www.pythonanywhere.com)
   - Create free account

2. **Upload code:**
   - Use Git or upload files via web interface
   ```bash
   git clone https://github.com/yourusername/taskmanager.git
   ```

3. **Create virtual environment:**
```bash
mkvirtualenv taskmanager --python=python3.10
pip install -r requirements.txt
```

4. **Configure Web App:**
   - Go to **"Web"** tab
   - Click **"Add a new web app"**
   - Choose **"Manual configuration"**
   - Python version: 3.10

5. **WSGI Configuration:**

Edit `/var/www/yourusername_pythonanywhere_com_wsgi.py`:
```python
import sys
import os

# Add project directory
project_home = '/home/yourusername/taskmanager'
if project_home not in sys.path:
    sys.path.insert(0, project_home)

# Set environment variables
os.environ['MONGO_URI'] = 'your_connection_string'
os.environ['SECRET_KEY'] = 'your_secret_key'
os.environ['JWT_SECRET_KEY'] = 'your_jwt_secret'
os.environ['FLASK_ENV'] = 'production'

from app import app as application
```

6. **Set Virtual Environment:**
   - In Web tab, set virtual environment path:
   ```
   /home/yourusername/.virtualenvs/taskmanager
   ```

7. **Static Files:**
   - URL: `/static/`
   - Directory: `/home/yourusername/taskmanager/static/`

8. **Reload web app**

## ☁️ AWS EC2 Deployment

### Prerequisites
- AWS account
- SSH key pair

### Steps

1. **Launch EC2 Instance:**
   - Choose Ubuntu Server 22.04 LTS
   - Instance type: t2.micro (free tier)
   - Configure security group:
     - SSH (22) - Your IP
     - HTTP (80) - Anywhere
     - HTTPS (443) - Anywhere
     - Custom TCP (5000) - Anywhere (for testing)

2. **Connect to instance:**
```bash
ssh -i your-key.pem ubuntu@ec2-ip-address
```

3. **Install dependencies:**
```bash
sudo apt update
sudo apt install python3-pip python3-venv nginx -y
```

4. **Clone repository:**
```bash
git clone https://github.com/yourusername/taskmanager.git
cd taskmanager
```

5. **Set up virtual environment:**
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install gunicorn
```

6. **Set environment variables:**
```bash
nano .env
# Add your variables
```

7. **Test application:**
```bash
gunicorn --bind 0.0.0.0:5000 app:app
```

8. **Create systemd service:**
```bash
sudo nano /etc/systemd/system/taskmanager.service
```

```ini
[Unit]
Description=Task Manager Flask App
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/taskmanager
Environment="PATH=/home/ubuntu/taskmanager/venv/bin"
EnvironmentFile=/home/ubuntu/taskmanager/.env
ExecStart=/home/ubuntu/taskmanager/venv/bin/gunicorn --workers 3 --bind 0.0.0.0:5000 app:app

[Install]
WantedBy=multi-user.target
```

9. **Start service:**
```bash
sudo systemctl start taskmanager
sudo systemctl enable taskmanager
sudo systemctl status taskmanager
```

10. **Configure Nginx:**
```bash
sudo nano /etc/nginx/sites-available/taskmanager
```

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }

    location /static {
        alias /home/ubuntu/taskmanager/static;
    }
}
```

11. **Enable site:**
```bash
sudo ln -s /etc/nginx/sites-available/taskmanager /etc/nginx/sites-enabled
sudo nginx -t
sudo systemctl restart nginx
```

## 🌊 DigitalOcean Deployment

Similar to AWS EC2, but with DigitalOcean Droplets:

1. Create a Droplet (Ubuntu 22.04)
2. Follow AWS EC2 steps 2-11
3. Configure domain in DigitalOcean DNS

## 🔒 Production Security Checklist

### Environment Variables
- ✅ Never commit `.env` file
- ✅ Use strong, unique SECRET_KEY
- ✅ Rotate keys regularly
- ✅ Use environment-specific configs

### Flask Configuration
```python
# config.py
class ProductionConfig(Config):
    DEBUG = False
    TESTING = False
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
```

### MongoDB Security
- ✅ Whitelist only necessary IPs
- ✅ Use strong database passwords
- ✅ Enable MongoDB authentication
- ✅ Use SSL/TLS connections

### Web Server
- ✅ Use HTTPS (SSL certificate)
- ✅ Enable CORS properly
- ✅ Set secure headers
- ✅ Rate limiting
- ✅ Regular updates

### Application Security
- ✅ Input validation
- ✅ SQL injection prevention (use PyMongo properly)
- ✅ XSS prevention
- ✅ CSRF protection
- ✅ Password hashing

## 📊 Monitoring & Logging

### Application Logging
```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)
```

### Error Tracking
Consider using:
- Sentry (sentry.io)
- Rollbar
- New Relic

### Uptime Monitoring
- UptimeRobot (free)
- Pingdom
- StatusCake

## 🔄 CI/CD Pipeline

### GitHub Actions Example

Create `.github/workflows/deploy.yml`:
```yaml
name: Deploy to Render

on:
  push:
    branches: [ main ]

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
    - uses: actions/checkout@v2
    
    - name: Deploy to Render
      env:
        RENDER_DEPLOY_HOOK: ${{ secrets.RENDER_DEPLOY_HOOK }}
      run: |
        curl -X POST $RENDER_DEPLOY_HOOK
```

## 🆘 Troubleshooting Deployment Issues

### Issue: Application not starting

**Check:**
```bash
# View logs
heroku logs --tail  # Heroku
render logs         # Render

# Check if all dependencies installed
pip list

# Verify environment variables
echo $MONGO_URI
```

### Issue: Database connection failed

**Solutions:**
1. Verify MongoDB Atlas IP whitelist
2. Check connection string format
3. Test connection locally first
4. Ensure MongoDB Atlas cluster is active

### Issue: Static files not loading

**Solutions:**
```python
# Ensure correct static folder configuration
app = Flask(__name__, static_folder='static')

# Or use CDN for production
# Link Bootstrap, JS libraries from CDN
```

### Issue: 502 Bad Gateway

**Check:**
1. Application is running
2. Port configuration is correct
3. Firewall rules
4. Nginx/proxy configuration

## 📱 Post-Deployment

After successful deployment:

1. **Test all features:**
   - Registration/Login
   - Task CRUD operations
   - API endpoints
   - Dark mode toggle

2. **Set up monitoring:**
   - Application health checks
   - Error tracking
   - Performance monitoring

3. **Configure domain (optional):**
   - Purchase domain
   - Configure DNS
   - Set up SSL certificate

4. **Backup strategy:**
   - MongoDB Atlas automated backups
   - Application backups
   - Version control

## 🎉 You're Live!

Congratulations! Your Task Manager application is now deployed and accessible to the world.

### Next Steps:
- Share your application URL
- Gather user feedback
- Monitor performance
- Plan new features
- Scale as needed

---

**Need Help?**
- Render: render.com/docs
- Heroku: devcenter.heroku.com
- AWS: docs.aws.amazon.com
- DigitalOcean: digitalocean.com/docs

**Happy Deploying! 🚀**
