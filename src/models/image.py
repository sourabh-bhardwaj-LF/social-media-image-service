"""
Image data model for social media service
"""
import uuid
from datetime import datetime
from typing import List, Optional, Dict, Any


class Image:
    """Image model with metadata"""
    
    def __init__(
        self,
        title: str,
        user_id: str,
        file_size: int,
        content_type: str,
        description: Optional[str] = None,
        tags: Optional[List[str]] = None,
        image_id: Optional[str] = None,
        upload_date: Optional[datetime] = None,
        s3_key: Optional[str] = None
    ):
        self.image_id = image_id or f"img_{uuid.uuid4().hex}"
        self.title = title
        self.description = description or ""
        self.user_id = user_id
        self.tags = tags or []
        self.file_size = file_size
        self.content_type = content_type
        self.upload_date = upload_date or datetime.utcnow()
        self.s3_key = s3_key or f"images/{self.image_id}.{self._get_file_extension()}"
    
    def _get_file_extension(self) -> str:
        """Get file extension from content type"""
        content_type_map = {
            'image/jpeg': 'jpg',
            'image/jpg': 'jpg',
            'image/png': 'png',
            'image/gif': 'gif',
            'image/webp': 'webp'
        }
        return content_type_map.get(self.content_type.lower(), 'jpg')
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert image to dictionary for DynamoDB storage"""
        return {
            'image_id': self.image_id,
            'title': self.title,
            'description': self.description,
            'user_id': self.user_id,
            'tags': self.tags,
            'file_size': self.file_size,
            'content_type': self.content_type,
            'upload_date': self.upload_date.isoformat(),
            's3_key': self.s3_key
        }
    
    def to_api_response(self, s3_url: Optional[str] = None, download_url: Optional[str] = None) -> Dict[str, Any]:
        """Convert image to API response format"""
        response = {
            'image_id': self.image_id,
            'title': self.title,
            'description': self.description,
            'user_id': self.user_id,
            'tags': self.tags,
            'upload_date': self.upload_date.isoformat(),
            'file_size': self.file_size,
            'content_type': self.content_type
        }
        
        if s3_url:
            response['s3_url'] = s3_url
        
        if download_url:
            response['download_url'] = download_url
            
        return response
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Image':
        """Create Image instance from dictionary (DynamoDB item)"""
        upload_date = datetime.fromisoformat(data['upload_date'].replace('Z', '+00:00'))
        
        return cls(
            image_id=data['image_id'],
            title=data['title'],
            description=data.get('description', ''),
            user_id=data['user_id'],
            tags=data.get('tags', []),
            file_size=data['file_size'],
            content_type=data['content_type'],
            upload_date=upload_date,
            s3_key=data['s3_key']
        )
    
    @staticmethod
    def is_valid_image_type(content_type: str) -> bool:
        """Validate if the content type is supported"""
        supported_types = {
            'image/jpeg',
            'image/jpg', 
            'image/png',
            'image/gif',
            'image/webp'
        }
        return content_type.lower() in supported_types
    
    @staticmethod
    def is_valid_file_size(file_size: int, max_size_mb: int = 10) -> bool:
        """Validate file size (default max 10MB)"""
        max_size_bytes = max_size_mb * 1024 * 1024
        return 0 < file_size <= max_size_bytes