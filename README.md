# �� AI Music Generator

A comprehensive AI-powered music generation platform with **email verification authentication**, 24-hour cooldown between generations, rate limiting, file management, and health monitoring.

## 🚀 **Key Features**

### **🔐 Authentication & Security**
- **Email Verification** - Simple, secure authentication without passwords
- **JWT Tokens** - Stateless session management
- **24-Hour Cooldown** - One music generation per day per email
- **No Password Storage** - Secure email-based verification

### **🎼 AI Music Generation**
- **Multiple AI Providers** - Suno AI, MusicGen, MusicLM
- **Intelligent Fallbacks** - Automatic provider switching
- **Enhanced Metadata** - BPM, style, language support
- **High-Quality Output** - Professional-grade audio files

### **⚡ Performance & Reliability**
- **Rate Limiting** - Redis-based with in-memory fallback
- **File Cleanup** - Automatic old file management
- **Health Monitoring** - Real-time system status
- **Edge Case Handling** - Comprehensive error management

## 🛠 **Technology Stack**

- **Backend**: FastAPI + Python 3.11
- **Frontend**: Next.js + React
- **Database**: SQLite (lightweight, no setup required)
- **Cache**: Redis (rate limiting)
- **Authentication**: Email verification + JWT
- **Containerization**: Docker + Docker Compose

## 🚀 **Quick Start**

### **Prerequisites**
- Docker Desktop installed and running

### **1. Environment Configuration**
Create a `.env` file in the root directory:
```bash
# AI Models (optional)
SUNO_API_KEY=your-suno-api-key

# Authentication
SECRET_KEY=your_secret_key_change_in_production_use_long_random_string
```

### **2. Launch Application**
```bash
# Start all services
docker compose up -d

# Check status
docker compose ps

# View logs
docker compose logs -f
```

### **3. Access Application**
- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000
- **Health Check**: http://localhost:8000/health

## 🔐 **Authentication Flow**

1. **User enters email address**
2. **System sends verification code to email**
3. **User enters verification code**
4. **Email is verified and user gets JWT token**
5. **User can generate one music track**
6. **24-hour cooldown begins after generation**
7. **After 24 hours, user can generate again**

## 📱 **Usage**

### **First Time Setup**
1. Enter your email address
2. Click "Verify Email" to receive verification code
3. Enter the 6-digit verification code
4. Your email is now verified and you can generate music

### **Returning Users**
1. Enter your verified email address
2. Click "Login" to get a new authentication token
3. Generate music if 24-hour cooldown has expired

### **Generate Music**
1. Enter music description (prompt)
2. Set duration (1-300 seconds)
3. Optional: BPM, style, language
4. Click "Generate Music"
5. Download generated track

### **Cooldown System**
- Each email can generate **only one music track per 24 hours**
- Cooldown timer starts after successful generation
- Real-time countdown shows when next generation is available
- Same email can generate again after 24-hour window

## 🔧 **API Endpoints**

### **Authentication**
- `POST /auth/verify-email` - Request email verification
- `POST /auth/verify-code` - Verify email with code
- `POST /auth/login` - Login with verified email
- `GET /auth/me` - Get current user info
- `GET /auth/user-status/{email}` - Get user status and cooldown

### **Music Generation**
- `POST /generate` - Generate music (authenticated)

### **Track Management**
- `GET /tracks/{track_id}` - Download track
- `GET /tracks/{track_id}/info` - Get track information

### **System Monitoring**
- `GET /health` - Basic health check
- `GET /health/detailed` - Comprehensive health
- `GET /status` - System status
- `GET /providers` - AI provider info

## 🌟 **Why Email Verification?**

### **✅ Advantages**
- **Simple**: No complex OAuth setup required
- **Secure**: JWT tokens with expiration
- **User-Friendly**: Easy to remember and use
- **Scalable**: Works with any email provider
- **Privacy**: No third-party authentication required

### **🔒 Security Features**
- **Verification Codes**: 6-digit codes with 24-hour expiration
- **JWT Tokens**: Secure, time-limited authentication
- **Rate Limiting**: Prevents abuse and ensures fair usage
- **Cooldown System**: Natural rate limiting per user

## 📊 **Database Schema**

### **Users Table**
- `id`: Unique user identifier
- `email`: User's email address (unique)
- `email_verified`: Boolean verification status
- `verification_code`: Temporary verification code
- `verification_expires`: Code expiration timestamp
- `last_generation`: Last music generation timestamp
- `created_at`: Account creation timestamp
- `is_active`: Account status

### **Tracks Table**
- `id`: Unique track identifier
- `user_id`: Reference to user
- `file_path`: Path to generated audio file
- `prompt`: User's music description
- `duration`: Track duration in seconds
- `bpm`: Beats per minute (optional)
- `style`: Musical style (optional)
- `language`: Language specification (optional)
- `provider`: AI provider used
- `created_at`: Generation timestamp

## 🚀 **Deployment**

### **Production Considerations**
1. **Email Service**: Implement actual email sending (SMTP, SendGrid, etc.)
2. **Database**: Consider PostgreSQL for production use
3. **Redis**: Use managed Redis service for rate limiting
4. **Security**: Use strong SECRET_KEY and HTTPS
5. **Monitoring**: Add logging and monitoring services

### **Environment Variables**
```bash
# Required
SECRET_KEY=your-very-long-random-secret-key
SUNO_API_KEY=your-suno-api-key

# Optional
APP_PORT=8000
LOG_LEVEL=INFO
RATE_LIMIT_PER_MINUTE=10
RATE_LIMIT_PER_HOUR=100
```

## 🤝 **Contributing**

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## 📄 **License**

This project is licensed under the MIT License - see the LICENSE file for details.

## 🆘 **Support**

If you encounter any issues:
1. Check the logs: `docker compose logs -f`
2. Verify environment variables
3. Check database connectivity
4. Ensure all services are running

---

**Note**: This is a development version. For production use, implement proper email sending services and consider additional security measures.