"""
Quick validation helpers - extracted some common patterns to avoid repetition.

Started with inline validation but it was getting messy, so pulled out the 
common stuff here. Not over-engineered, just practical.
"""

import re
from datetime import datetime
from typing import List, Optional

class ValidationError(Exception):
    """Basic validation error - keeping it simple"""
    pass


def validate_image_id(image_id: str) -> None:
    """Check if image_id looks right - should be img_xxxxx format"""
    if not image_id or not image_id.strip():
        raise ValidationError("Image ID is required")
    
    # Basic format check - could be more strict but this works
    if not image_id.startswith('img_') or len(image_id) < 8:
        raise ValidationError("Invalid image ID format")


def validate_user_id(user_id: str) -> None:
    """Basic user ID validation"""
    if not user_id or not user_id.strip():
        raise ValidationError("User ID is required")
    
    # Keep it simple - alphanumeric plus dash/underscore
    if not re.match(r'^[a-zA-Z0-9_-]+$', user_id) or len(user_id) > 50:
        raise ValidationError("Invalid user ID")


def validate_image_metadata(title: str, description: Optional[str] = None, tags: Optional[List[str]] = None):
    """Validate the image metadata fields"""
    
    if not title or not title.strip():
        raise ValidationError("Title is required")
    
    if len(title) > 200:  # Arbitrary but reasonable limit
        raise ValidationError("Title too long")
    
    if description and len(description) > 1000:
        raise ValidationError("Description too long")
    
    if tags:
        if len(tags) > 10:  # Don't go crazy with tags
            raise ValidationError("Too many tags")
        
        for tag in tags:
            if not tag.strip() or len(tag) > 30:
                raise ValidationError(f"Invalid tag: {tag}")


def validate_file_upload(file_data: bytes, content_type: str, max_mb: int = 10) -> None:
    """Check if the uploaded file looks good"""
    
    if not file_data:
        raise ValidationError("No file data")
    
    # Size check
    size_mb = len(file_data) / (1024 * 1024)
    if size_mb > max_mb:
        raise ValidationError(f"File too large ({size_mb:.1f}MB max {max_mb}MB)")
    
    # Content type check - keeping it simple
    allowed_types = ['image/jpeg', 'image/jpg', 'image/png', 'image/gif']
    if content_type.lower() not in allowed_types:
        raise ValidationError(f"Invalid file type: {content_type}")
    
    # Basic file signature check - just the common ones
    if content_type.lower() in ['image/jpeg', 'image/jpg']:
        if not file_data.startswith(b'\xff\xd8'):
            raise ValidationError("File doesn't match JPEG signature")
    elif content_type.lower() == 'image/png':
        if not file_data.startswith(b'\x89PNG'):
            raise ValidationError("File doesn't match PNG signature")


def parse_date_filter(date_str: str) -> str:
    """Parse and validate date filter (YYYY-MM-DD format)"""
    if not date_str:
        return None
        
    try:
        # Just check if it parses correctly
        datetime.strptime(date_str, '%Y-%m-%d')
        return date_str
    except ValueError:
        raise ValidationError(f"Invalid date format: {date_str}")


def parse_tags_param(tags_str: str) -> List[str]:
    """Parse comma-separated tags from query param"""
    if not tags_str:
        return []
    
    # Split and clean up
    tags = [tag.strip() for tag in tags_str.split(',') if tag.strip()]
    return tags


def parse_limit(limit_str: str, default: int = 10, max_limit: int = 100) -> int:
    """Parse and validate limit parameter"""
    if not limit_str:
        return default
    
    try:
        limit = int(limit_str)
        if limit < 1:
            return default
        if limit > max_limit:
            return max_limit
        return limit
    except ValueError:
        return default