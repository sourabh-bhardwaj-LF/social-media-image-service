"""
S3 client utility for image storage operations
"""
import os
import boto3
from botocore.exceptions import ClientError, NoCredentialsError
from typing import Optional, Dict, Any
import logging

logger = logging.getLogger(__name__)


class S3Client:
    """S3 client wrapper for image operations"""
    
    def __init__(self):
        self.bucket_name = os.environ.get('S3_BUCKET_NAME', 'social-media-images')
        self.endpoint_url = os.environ.get('AWS_ENDPOINT_URL', 'http://localhost:4566')
        
        # Initialize S3 client
        self.s3_client = boto3.client(
            's3',
            endpoint_url=self.endpoint_url if 'localhost' in self.endpoint_url else None,
            aws_access_key_id=os.environ.get('AWS_ACCESS_KEY_ID', 'test'),
            aws_secret_access_key=os.environ.get('AWS_SECRET_ACCESS_KEY', 'test'),
            region_name=os.environ.get('AWS_DEFAULT_REGION', 'us-east-1')
        )
    
    def upload_image(self, image_data: bytes, s3_key: str, content_type: str) -> Optional[str]:
        """
        Upload image to S3
        
        Args:
            image_data: Binary image data
            s3_key: S3 object key
            content_type: MIME type of the image
            
        Returns:
            S3 object URL if successful, None otherwise
        """
        try:
            # Upload image to S3
            self.s3_client.put_object(
                Bucket=self.bucket_name,
                Key=s3_key,
                Body=image_data,
                ContentType=content_type,
                Metadata={
                    'uploaded_by': 'social-media-service'
                }
            )
            
            # Generate object URL using the same logic as get_image_url
            s3_url = self.get_image_url(s3_key)
            logger.info(f"Successfully uploaded image to S3: {s3_url}")
            return s3_url
            
        except ClientError as e:
            logger.error(f"Failed to upload image to S3: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error uploading to S3: {e}")
            return None
    
    def get_image_url(self, s3_key: str) -> Optional[str]:
        """
        Get public URL for an image
        
        Args:
            s3_key: S3 object key
            
        Returns:
            Public URL if successful, None otherwise
        """
        try:
            # For LocalStack, return direct URL (handle both localhost and internal Docker IPs)
            if 'localhost' in self.endpoint_url or '172.' in self.endpoint_url or '4566' in self.endpoint_url:
                # Always use localhost:4566 for LocalStack URLs to be accessible from outside
                return f"http://localhost:4566/{self.bucket_name}/{s3_key}"
            
            # For real AWS, generate public URL
            return f"https://{self.bucket_name}.s3.amazonaws.com/{s3_key}"
            
        except Exception as e:
            logger.error(f"Error generating image URL: {e}")
            return None
    
    def generate_presigned_download_url(self, s3_key: str, expiration: int = 3600) -> Optional[str]:
        """
        Generate a presigned URL for downloading an image
        
        Args:
            s3_key: S3 object key
            expiration: URL expiration time in seconds (default 1 hour)
            
        Returns:
            Presigned URL if successful, None otherwise
        """
        try:
            presigned_url = self.s3_client.generate_presigned_url(
                'get_object',
                Params={'Bucket': self.bucket_name, 'Key': s3_key},
                ExpiresIn=expiration
            )
            logger.info(f"Generated presigned URL for {s3_key}")
            return presigned_url
            
        except ClientError as e:
            logger.error(f"Failed to generate presigned URL: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error generating presigned URL: {e}")
            return None
    
    def delete_image(self, s3_key: str) -> bool:
        """
        Delete image from S3
        
        Args:
            s3_key: S3 object key
            
        Returns:
            True if successful, False otherwise
        """
        try:
            self.s3_client.delete_object(
                Bucket=self.bucket_name,
                Key=s3_key
            )
            logger.info(f"Successfully deleted image from S3: {s3_key}")
            return True
            
        except ClientError as e:
            logger.error(f"Failed to delete image from S3: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error deleting from S3: {e}")
            return False
    
    def image_exists(self, s3_key: str) -> bool:
        """
        Check if image exists in S3
        
        Args:
            s3_key: S3 object key
            
        Returns:
            True if image exists, False otherwise
        """
        try:
            self.s3_client.head_object(Bucket=self.bucket_name, Key=s3_key)
            return True
        except ClientError as e:
            if e.response['Error']['Code'] == '404':
                return False
            logger.error(f"Error checking if image exists: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error checking image existence: {e}")
            return False
    
    def get_image_metadata(self, s3_key: str) -> Optional[Dict[str, Any]]:
        """
        Get metadata for an image in S3
        
        Args:
            s3_key: S3 object key
            
        Returns:
            Metadata dictionary if successful, None otherwise
        """
        try:
            response = self.s3_client.head_object(Bucket=self.bucket_name, Key=s3_key)
            return {
                'content_type': response.get('ContentType'),
                'content_length': response.get('ContentLength'),
                'last_modified': response.get('LastModified'),
                'metadata': response.get('Metadata', {})
            }
        except ClientError as e:
            logger.error(f"Failed to get image metadata: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error getting image metadata: {e}")
            return None