"""Email-based authentication system.

This module provides simple email verification authentication,
eliminating the need for complex OAuth systems while maintaining security.
"""
import os
import secrets
from datetime import datetime, timedelta
from typing import Optional
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from pydantic import BaseModel, EmailStr
from .config import settings
from .logger import logger, log_user_action
from .database import (
    get_user_by_email,
    create_user_by_email,
    set_verification_code,
    verify_email_code,
    can_generate_music
)

# JWT token scheme for API access
security = HTTPBearer()

class Token(BaseModel):
    """JWT token response model."""
    access_token: str
    token_type: str
    expires_in: int
    user_info: dict

class TokenData(BaseModel):
    """JWT token payload data."""
    user_id: str
    email: str

class EmailVerificationRequest(BaseModel):
    """Email verification request."""
    email: EmailStr

class EmailVerificationCodeRequest(BaseModel):
    """Email verification code request."""
    email: EmailStr
    verification_code: str

class EmailAuthRequest(BaseModel):
    """Email authentication request."""
    email: EmailStr

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create a JWT access token."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt

def verify_token(token: str) -> Optional[TokenData]:
    """Verify and decode a JWT token."""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: str = payload.get("sub")
        email: str = payload.get("email")
        
        if user_id is None or email is None:
            return None
        
        return TokenData(user_id=user_id, email=email)
    except JWTError:
        return None

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> str:
    """Get current user from JWT token."""
    token = credentials.credentials
    token_data = verify_token(token)
    
    if token_data is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    return token_data.user_id

async def get_current_user_email(credentials: HTTPAuthorizationCredentials = Depends(security)) -> str:
    """Get current user email from JWT token."""
    token = credentials.credentials
    token_data = verify_token(token)
    
    if token_data is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    return token_data.email

async def request_email_verification(email: str) -> dict:
    """Request email verification by sending a verification code."""
    try:
        # Check if user exists, create if not
        user = get_user_by_email(email)
        if not user:
            user_id = create_user_by_email(email)
            logger.info(f"Created new user {user_id} for email {email}")
        else:
            user_id = user["id"]
        
        # Generate verification code
        verification_code = secrets.token_urlsafe(6).upper()[:6]  # 6-character code
        
        # Set verification code in database
        if set_verification_code(email, verification_code, expires_in_hours=24):
            logger.info(f"Verification code set for email {email}")
            
            # In a real application, you would send this code via email
            # For now, we'll just return it (this should be replaced with actual email sending)
            return {
                "message": "Verification code sent to your email",
                "verification_code": verification_code,  # Remove this in production
                "email": email,
                "expires_in_hours": 24
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to set verification code"
            )
            
    except Exception as e:
        logger.error(f"Error requesting email verification: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to request email verification"
        )

async def verify_email_with_code(email: str, verification_code: str) -> dict:
    """Verify email with verification code and return authentication response."""
    try:
        # Verify the code
        if not verify_email_code(email, verification_code):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired verification code"
            )
        
        # Get user info
        user = get_user_by_email(email)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        
        # Create JWT token
        access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={
                "sub": user["id"],
                "user_id": user["id"],
                "email": email
            },
            expires_delta=access_token_expires
        )
        
        user_info = {
            "user_id": user["id"],
            "email": email,
            "email_verified": True
        }
        
        logger.info(f"Email verified for user: {email}")
        log_user_action("email_verified", user["id"], {"email": email})
        
        return {
            "access_token": access_token,
            "token_type": "bearer",
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            "user_info": user_info
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error verifying email: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to verify email"
        )

async def authenticate_email_user(email: str) -> dict:
    """Authenticate user with email and return authentication response."""
    try:
        # Check if user exists
        user = get_user_by_email(email)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        
        # Check if email is verified
        if not user.get("email_verified"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email not verified. Please verify your email first."
            )
        
        # Check if user can generate music (24-hour cooldown)
        if not can_generate_music(email):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="You are in cooldown period. Please wait 24 hours between generations."
            )
        
        # Create JWT token
        access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={
                "sub": user["id"],
                "user_id": user["id"],
                "email": email
            },
            expires_delta=access_token_expires
        )
        
        user_info = {
            "user_id": user["id"],
            "email": email,
            "email_verified": True
        }
        
        logger.info(f"Email user authenticated: {email}")
        log_user_action("email_login", user["id"], {"email": email})
        
        return {
            "access_token": access_token,
            "token_type": "bearer",
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            "user_info": user_info
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error authenticating email user: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication service error"
        )

# Optional authentication for endpoints that can work with or without auth
async def get_optional_auth_header(request: Request) -> Optional[HTTPAuthorizationCredentials]:
    """Get optional authorization header for endpoints that can work with or without auth."""
    try:
        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            return None
        
        token = auth_header.replace("Bearer ", "")
        token_data = verify_token(token)
        
        if token_data is None:
            return None
        
        return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
    except Exception:
        return None
