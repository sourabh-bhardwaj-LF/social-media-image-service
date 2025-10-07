"""
Input validation utilities for the social media service
"""
import re
import base64
from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class ValidationError(Exception):
    """Custom validation error"""
    pass


class RequestValidator:
    """Request validation utilities"""
    
    @staticmethod
    def validate_required_fields(data: Dict[str, Any], required_fields: List[str]) -> None:
        """
        Validate that all required fields are present
        
        Args:
            data: Request data dictionary
            required_fields: List of required field names
            
        Raises:
            ValidationError: If any required field is missing
        """
        missing_fields = []
        for field in required_fields:
            if field not in data or data[field] is None or data[field] == "":
                missing_fields.append(field)
        
        if missing_fields:
            raise ValidationError(f"Missing required fields: {', '.join(missing_fields)}")
    
    @staticmethod
    def validate_image_file(file_data: bytes, content_type: str, max_size_mb: int = 10) -> None:
        """
        Validate image file data
        
        Args:
            file_data: Binary image data
            content_type: MIME type of the image
            max_size_mb: Maximum file size in MB
            
        Raises:
            ValidationError: If validation fails
        """
        # Check if file data exists
        if not file_data:
            raise ValidationError("No image data provided")
        
        # Validate file size
        file_size = len(file_data)
        max_size_bytes = max_size_mb * 1024 * 1024
        
        if file_size > max_size_bytes:
            raise ValidationError(f"File size {file_size} bytes exceeds maximum of {max_size_mb}MB")
        
        if file_size == 0:
            raise ValidationError("Empty file provided")
        
        # Validate content type
        supported_types = {
            'image/jpeg', 'image/jpg', 'image/png', 
            'image/gif', 'image/webp'
        }
        
        if content_type.lower() not in supported_types:
            raise ValidationError(f"Unsupported image format: {content_type}. Supported formats: JPEG, PNG, GIF, WebP")
        
        # Basic file signature validation
        RequestValidator._validate_file_signature(file_data, content_type)
    
    @staticmethod
    def _validate_file_signature(file_data: bytes, content_type: str) -> None:
        """
        Validate file signature matches content type
        
        Args:
            file_data: Binary file data
            content_type: Expected content type
            
        Raises:
            ValidationError: If file signature doesn't match content type
        """
        if len(file_data) < 8:
            raise ValidationError("File too small to validate")
        
        # File signature validation
        signatures = {
            'image/jpeg': [b'\xFF\xD8\xFF'],
            'image/jpg': [b'\xFF\xD8\xFF'],
            'image/png': [b'\x89\x50\x4E\x47\x0D\x0A\x1A\x0A'],
            'image/gif': [b'GIF87a', b'GIF89a'],
            'image/webp': [b'RIFF', b'WEBP']
        }
        
        content_type_lower = content_type.lower()
        if content_type_lower in signatures:
            valid_signatures = signatures[content_type_lower]
            
            # Special case for WebP (needs to check both RIFF and WEBP)
            if content_type_lower == 'image/webp':
                if not (file_data.startswith(b'RIFF') and b'WEBP' in file_data[:12]):
                    raise ValidationError("Invalid WebP file signature")
            else:
                # Check if file starts with any valid signature for this type
                if not any(file_data.startswith(sig) for sig in valid_signatures):
                    raise ValidationError(f"File signature doesn't match content type {content_type}")
    
    @staticmethod
    def validate_user_id(user_id: str) -> None:
        """
        Validate user ID format
        
        Args:
            user_id: User identifier
            
        Raises:
            ValidationError: If user ID is invalid
        """
        if not user_id or not user_id.strip():
            raise ValidationError("User ID cannot be empty")
        
        if len(user_id) > 50:
            raise ValidationError("User ID too long (max 50 characters)")
        
        # Allow alphanumeric, hyphens, underscores
        if not re.match(r'^[a-zA-Z0-9_-]+$', user_id):
            raise ValidationError("User ID can only contain letters, numbers, hyphens, and underscores")
    
    @staticmethod
    def validate_image_metadata(title: str, description: Optional[str], tags: Optional[List[str]]) -> None:
        """
        Validate image metadata
        
        Args:
            title: Image title
            description: Image description (optional)
            tags: List of tags (optional)
            
        Raises:
            ValidationError: If metadata is invalid
        """
        # Validate title
        if not title or not title.strip():
            raise ValidationError("Title cannot be empty")
        
        if len(title) > 200:
            raise ValidationError("Title too long (max 200 characters)")
        
        # Validate description
        if description and len(description) > 1000:
            raise ValidationError("Description too long (max 1000 characters)")
        
        # Validate tags
        if tags:
            if len(tags) > 20:
                raise ValidationError("Too many tags (max 20)")
            
            for tag in tags:
                if not tag or not tag.strip():
                    raise ValidationError("Empty tags are not allowed")
                
                if len(tag) > 30:
                    raise ValidationError(f"Tag '{tag}' too long (max 30 characters)")
                
                if not re.match(r'^[a-zA-Z0-9_-]+$', tag):
                    raise ValidationError(f"Tag '{tag}' contains invalid characters")
    
    @staticmethod
    def validate_date_range(date_from: Optional[str], date_to: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
        """
        Validate and normalize date range
        
        Args:
            date_from: Start date (YYYY-MM-DD format)
            date_to: End date (YYYY-MM-DD format)
            
        Returns:
            Tuple of normalized dates
            
        Raises:
            ValidationError: If dates are invalid
        """
        def validate_date_format(date_str: str, field_name: str) -> str:
            if not re.match(r'^\d{4}-\d{2}-\d{2}$', date_str):
                raise ValidationError(f"{field_name} must be in YYYY-MM-DD format")
            
            try:
                # Validate that the date is actually valid
                datetime.strptime(date_str, '%Y-%m-%d')
                return date_str
            except ValueError:
                raise ValidationError(f"Invalid date format for {field_name}: {date_str}")
        
        normalized_from = None
        normalized_to = None
        
        if date_from:
            normalized_from = validate_date_format(date_from, "date_from")
        
        if date_to:
            normalized_to = validate_date_format(date_to, "date_to")
        
        # Validate date range logic
        if normalized_from and normalized_to:
            if normalized_from > normalized_to:
                raise ValidationError("date_from cannot be later than date_to")
        
        return normalized_from, normalized_to
    
    @staticmethod
    def validate_pagination_params(limit: Optional[str], last_key: Optional[str]) -> Tuple[int, Optional[Dict[str, Any]]]:
        """
        Validate and normalize pagination parameters
        
        Args:
            limit: Maximum number of results
            last_key: Pagination token
            
        Returns:
            Tuple of (limit_int, last_key_dict)
            
        Raises:
            ValidationError: If parameters are invalid
        """
        # Validate limit
        limit_int = 10  # default
        if limit:
            try:
                limit_int = int(limit)
                if limit_int < 1:
                    raise ValidationError("Limit must be greater than 0")
                if limit_int > 100:
                    raise ValidationError("Limit cannot exceed 100")
            except ValueError:
                raise ValidationError("Limit must be a valid integer")
        
        # Validate last_key
        last_key_dict = None
        if last_key:
            try:
                # In a real implementation, you might want to decode/decrypt the pagination token
                # For now, we'll assume it's a simple base64 encoded JSON
                import json
                decoded = base64.b64decode(last_key.encode()).decode()
                last_key_dict = json.loads(decoded)
            except Exception:
                raise ValidationError("Invalid pagination token")
        
        return limit_int, last_key_dict
    
    @staticmethod
    def parse_tags(tags_str: Optional[str]) -> Optional[List[str]]:
        """
        Parse comma-separated tags string
        
        Args:
            tags_str: Comma-separated tags string
            
        Returns:
            List of tags or None
        """
        if not tags_str:
            return None
        
        tags = [tag.strip() for tag in tags_str.split(',') if tag.strip()]
        return tags if tags else None
    
    @staticmethod
    def validate_image_id(image_id: str) -> None:
        """
        Validate image ID format
        
        Args:
            image_id: Image identifier
            
        Raises:
            ValidationError: If image ID is invalid
        """
        if not image_id or not image_id.strip():
            raise ValidationError("Image ID cannot be empty")
        
        # Expect format: img_[hexadecimal]
        if not re.match(r'^img_[a-fA-F0-9]+$', image_id):
            raise ValidationError("Invalid image ID format")
        
        if len(image_id) > 50:
            raise ValidationError("Image ID too long")