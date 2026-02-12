# 🍃 MongoDB Atlas Setup Guide

This guide will walk you through setting up MongoDB Atlas for the Task Manager application.

## 📋 Prerequisites

- A valid email address
- Internet connection

## 🚀 Step-by-Step Setup

### Step 1: Create MongoDB Atlas Account

1. Go to [MongoDB Atlas](https://www.mongodb.com/cloud/atlas)
2. Click **"Try Free"** or **"Sign Up"**
3. Sign up using:
   - Google account
   - GitHub account
   - Email and password
4. Verify your email if using email signup

### Step 2: Create a New Cluster

1. After logging in, you'll see the MongoDB Atlas dashboard
2. Click **"Build a Database"** or **"Create"**
3. Choose the **FREE** tier (M0 Sandbox)
   - Perfect for development and small applications
   - 512 MB storage
   - Shared RAM
   - No credit card required

4. **Choose Cloud Provider & Region:**
   - Provider: AWS, Google Cloud, or Azure (any is fine)
   - Region: Choose the closest to your location for better performance
   - Click **"Create Cluster"**

5. Wait 1-3 minutes for cluster creation

### Step 3: Create Database User

1. Click **"Database Access"** in the left sidebar
2. Click **"Add New Database User"**
3. Choose **"Password"** authentication method
4. Set credentials:
   ```
   Username: taskmanager_user
   Password: <Generate a secure password>
   ```
   **⚠️ Save these credentials securely!**

5. **Database User Privileges:**
   - Select **"Read and write to any database"**
   - Or custom role: `readWriteAnyDatabase`

6. Click **"Add User"**

### Step 4: Configure Network Access

1. Click **"Network Access"** in the left sidebar
2. Click **"Add IP Address"**
3. Choose one of the following:

   **Option A: Allow Access from Anywhere (Development)**
   ```
   Click "Allow Access from Anywhere"
   IP: 0.0.0.0/0
   ```
   ⚠️ **Not recommended for production!**

   **Option B: Add Your Current IP (Recommended)**
   ```
   Click "Add Current IP Address"
   ```
   This automatically adds your current IP

   **Option C: Add Specific IP**
   ```
   Enter IP address manually
   Example: 123.456.789.0
   ```

4. Add a description (e.g., "Development Machine")
5. Click **"Confirm"**

### Step 5: Get Connection String

1. Click **"Database"** (or "Clusters") in the left sidebar
2. Click **"Connect"** button on your cluster
3. Choose **"Connect your application"**
4. Select:
   - Driver: **Python**
   - Version: **3.12 or later**

5. Copy the connection string:
   ```
   mongodb+srv://<username>:<password>@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority
   ```

6. Replace placeholders:
   ```
   <username> → your database username
   <password> → your database password
   ```

   **Example:**
   ```
   mongodb+srv://taskmanager_user:MySecurePass123@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority
   ```

### Step 6: Add Database Name

Add the database name to your connection string:

**Before:**
```
mongodb+srv://taskmanager_user:password@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority
```

**After:**
```
mongodb+srv://taskmanager_user:password@cluster0.xxxxx.mongodb.net/taskmanager?retryWrites=true&w=majority
```

Notice the `/taskmanager` added before the `?`

### Step 7: Configure Environment Variables

1. Open your `.env` file in the project
2. Update the `MONGO_URI`:
   ```env
   MONGO_URI=mongodb+srv://taskmanager_user:password@cluster0.xxxxx.mongodb.net/taskmanager?retryWrites=true&w=majority
   ```

3. Save the file

### Step 8: Test Connection

1. Make sure your virtual environment is activated
2. Run the application:
   ```bash
   python app.py
   ```

3. Look for this message:
   ```
   ✓ Successfully connected to MongoDB!
   ✓ Database indexes created successfully!
   ```

4. If you see these messages, you're good to go! 🎉

## 🔍 Verify Database Creation

1. Go to MongoDB Atlas Dashboard
2. Click **"Browse Collections"** on your cluster
3. You should see:
   - Database: `taskmanager`
   - Collections: `users`, `tasks`, `password_resets`

The collections are created automatically when you first add data.

## 📊 Monitor Your Database

### View Data
1. Click **"Browse Collections"**
2. Navigate through databases and collections
3. View, edit, or delete documents

### Monitor Performance
1. Click **"Metrics"** tab
2. View:
   - Operations per second
   - Connections
   - Network usage
   - Storage usage

### Set Up Alerts (Optional)
1. Click **"Alerts"**
2. Configure alerts for:
   - High CPU usage
   - Storage limits
   - Connection issues

## 🔐 Security Best Practices

### 1. Strong Passwords
Use strong, unique passwords for database users:
```
Good: 7h#sI$aStr0ngP@ssw0rd!
Bad: password123
```

### 2. IP Whitelist
- Don't use `0.0.0.0/0` in production
- Whitelist specific IPs or IP ranges
- Update regularly

### 3. Database User Permissions
- Create separate users for different purposes
- Use least privilege principle
- Read-only users for reporting

### 4. Environment Variables
- Never commit `.env` file
- Use different credentials for dev/prod
- Rotate credentials regularly

### 5. Connection String Security
```env
# ✓ Good - in .env file
MONGO_URI=mongodb+srv://...

# ✗ Bad - hardcoded in code
MONGO_URI = "mongodb+srv://user:pass@..."
```

## 🌐 Production Deployment

### For Render/Heroku

1. Add your deployment platform's IP addresses
2. Or use a NAT Gateway IP
3. Update connection string in environment variables

### For Cloud Platforms (AWS, Azure, GCP)

1. Use VPC Peering for better security
2. Configure private endpoints
3. Use managed secrets services

## 🆘 Troubleshooting

### Issue: "Failed to connect to MongoDB"

**Possible Causes:**
1. Incorrect connection string
2. Wrong username/password
3. IP not whitelisted
4. Cluster is paused/deleted

**Solutions:**
```bash
# Check connection string format
# Should include: username, password, cluster url, database name

# Verify IP whitelist
# Go to Network Access → Add Current IP

# Check cluster status
# Go to Database → Verify cluster is active
```

### Issue: "Authentication failed"

**Solution:**
1. Verify username and password
2. Check special characters in password
3. URL encode special characters:
   ```
   @ → %40
   # → %23
   $ → %24
   ```

### Issue: "Connection timeout"

**Solution:**
1. Check internet connection
2. Verify firewall settings
3. Check if MongoDB Atlas is down (status.mongodb.com)

### Issue: "SSL/TLS Handshake Failed"

**Solution:**
```bash
# Install certifi package
pip install certifi

# Or install dnspython
pip install dnspython
```

## 📚 Additional Resources

- [MongoDB Atlas Documentation](https://docs.atlas.mongodb.com/)
- [PyMongo Documentation](https://pymongo.readthedocs.io/)
- [MongoDB University](https://university.mongodb.com/) - Free courses
- [Connection String Format](https://docs.mongodb.com/manual/reference/connection-string/)

## 💡 Tips & Tricks

### Use MongoDB Compass (GUI Tool)
1. Download [MongoDB Compass](https://www.mongodb.com/products/compass)
2. Connect using your connection string
3. Visual interface for data management

### Backup Your Data
1. Go to **"Backup"** tab
2. Enable automated backups
3. Configure retention policy

### Monitor Storage
- Free tier: 512 MB
- Monitor usage regularly
- Clean up old/test data

### Sample Data
Atlas provides sample datasets:
1. Click **"..."** on your cluster
2. Select **"Load Sample Dataset"**
3. Explore sample databases

## 🎓 Next Steps

After setup:
1. ✅ Test your connection
2. ✅ Create your first user
3. ✅ Add some tasks
4. ✅ Explore the dashboard
5. ✅ Test the API endpoints

---

**Need Help?**
- MongoDB Support: support.mongodb.com
- Community Forums: community.mongodb.com
- Stack Overflow: Tag with `mongodb`

**Happy Coding! 🚀**
