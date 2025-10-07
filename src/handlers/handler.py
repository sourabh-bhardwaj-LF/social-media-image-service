"""
Unified Lambda handler for all image operations.

Decided to go with a single handler approach after dealing with cold start issues
in previous projects. Much easier to maintain and debug when everything's in one place.

Routes:
- POST /images -> upload
- GET /images -> list with filters  
- GET /images/{id} -> get single
- DELETE /images/{id} -> delete

TODO: Consider adding PATCH for metadata updates if we need it later
"""
import json
import base64
import logging
from decimal import Decimal
from typing import Dict, Any

from ..models.image import Image
from ..utils.s3_client import S3Client
from ..utils.dynamodb_client import DynamoDBClient
from ..utils.validation_helpers import (
    ValidationError, validate_image_id, validate_user_id, 
    validate_image_metadata, validate_file_upload,
    parse_tags_param, parse_limit, parse_date_filter
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DecimalEncoder(json.JSONEncoder):
    """Custom JSON encoder to handle Decimal objects from DynamoDB"""
    def default(self, obj):
        if isinstance(obj, Decimal):
            # Convert Decimal to int if it's a whole number, otherwise float
            if obj % 1 == 0:
                return int(obj)
            else:
                return float(obj)
        return super(DecimalEncoder, self).default(obj)


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Main entry point - routes requests based on method and path"""
    try:
        method = event.get('httpMethod', '').upper()
        path = event.get('path', '')
        path_params = event.get('pathParameters') or {}
        
        logger.info(f"{method} {path} - routing request")
        
        # Simple routing logic - could use a proper router but this works fine for now
        if method == 'POST' and path.endswith('/images'):
            return handle_upload(event, context)
        elif method == 'GET' and path.endswith('/images'):
            return handle_list(event, context) 
        elif method == 'GET' and path_params.get('image_id'):
            return handle_get(event, context)
        elif method == 'DELETE' and path_params.get('image_id'):
            return handle_delete(event, context)
        
        # If we get here, route wasn't found
        return error_response(404, "Route not found", "NotFound")
        
    except Exception as e:
        # Log the full error but don't expose internals to client
        logger.error(f"Handler error: {e}", exc_info=True)
        return error_response(500, "Something went wrong")


def handle_upload(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle image upload - this was trickier than expected due to multipart parsing"""
    try:
        logger.info("Processing image upload request")
        
        # Parse multipart form data
        form_data = parse_multipart_form_data(event)
        
        # Extract and validate required fields
        image_data = form_data.get('image', {})
        if not image_data:
            return error_response(400, "No image file provided", "ValidationError")
        
        file_content = image_data.get('content')
        content_type = image_data.get('content_type', 'application/octet-stream')
        
        # Validate form fields
        title = form_data.get('title', {}).get('content', b'').decode() if 'title' in form_data else ''
        description = form_data.get('description', {}).get('content', b'').decode() if 'description' in form_data else ''
        user_id = form_data.get('user_id', {}).get('content', b'').decode() if 'user_id' in form_data else ''
        tags_str = form_data.get('tags', {}).get('content', b'').decode() if 'tags' in form_data else ''
        
        # Basic validation
        if not title or not user_id:
            return error_response(400, "Title and user_id are required")
            
        tags = parse_tags_param(tags_str) if tags_str else []
        
        # Validate everything upfront
        try:
            validate_user_id(user_id)
            validate_image_metadata(title, description, tags)
            validate_file_upload(file_content, content_type)
        except ValidationError as e:
            return error_response(400, str(e))
        
        # Create image model
        image = Image(
            title=title,
            description=description,
            user_id=user_id,
            tags=tags or [],
            file_size=len(file_content),
            content_type=content_type
        )
        
        # Initialize AWS clients
        s3_client = S3Client()
        dynamodb_client = DynamoDBClient()
        
        # Upload to S3 first
        s3_url = s3_client.upload_image(file_content, image.s3_key, content_type)
        if not s3_url:
            return error_response(500, "S3 upload failed")
        
        # Store metadata - if this fails, clean up S3
        metadata_stored = dynamodb_client.create_image_metadata(image.to_dict())
        if not metadata_stored:
            # Clean up the S3 object since we can't store metadata
            s3_client.delete_image(image.s3_key)
            logger.warning(f"Cleaned up S3 object {image.s3_key} after DB failure")
            return error_response(500, "Failed to store metadata")
        
        # Create success response
        response_data = {
            "message": "Image uploaded successfully",
            "image_id": image.image_id,
            "s3_url": s3_url
        }
        
        logger.info(f"Image uploaded: {image.image_id} ({len(file_content)} bytes)")
        return success_response(201, response_data)
        
    except ValidationError as e:
        logger.warning(f"Upload validation failed: {e}")
        return error_response(400, str(e), "ValidationError")
    
    except Exception as e:
        logger.error(f"Upload failed: {e}", exc_info=True)
        return error_response(500, "Upload failed")


def handle_list(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """List images with filters - supports user_id, date range, tags"""
    try:
        logger.info("Processing list images request")
        
        # Extract query parameters
        query_params = event.get('queryStringParameters') or {}
        
        user_id = query_params.get('user_id')
        date_from = query_params.get('date_from')
        date_to = query_params.get('date_to')
        tags_str = query_params.get('tags')
        limit_str = query_params.get('limit', '10')
        last_key_str = query_params.get('last_key')
        
        # Validate and parse parameters
        tags = parse_tags_param(tags_str) if tags_str else []
        limit = parse_limit(limit_str)
        
        # Parse pagination token
        last_key = None
        if last_key_str:
            try:
                token_json = base64.b64decode(last_key_str.encode()).decode()
                last_key = json.loads(token_json)
            except Exception as e:
                logger.warning(f"Invalid pagination token: {e}")
        
        # Validate user_id if provided
        if user_id:
            validate_user_id(user_id)
        
        # Parse date filters
        date_from_normalized = parse_date_filter(date_from) if date_from else None
        date_to_normalized = parse_date_filter(date_to) if date_to else None
        
        # Initialize DynamoDB client
        dynamodb_client = DynamoDBClient()
        
        # Query images with filters
        images_data, next_key = dynamodb_client.list_images(
            user_id=user_id,
            date_from=date_from_normalized,
            date_to=date_to_normalized,
            tags=tags,
            limit=limit,
            last_key=last_key
        )
        
        # Initialize S3 client for URL generation
        s3_client = S3Client()
        
        # Convert to Image objects and generate URLs
        images = []
        for image_data in images_data:
            try:
                image = Image.from_dict(image_data)
                s3_url = s3_client.get_image_url(image.s3_key)
                image_response = image.to_api_response(s3_url=s3_url)
                images.append(image_response)
            except Exception as e:
                logger.warning(f"Failed to process image {image_data.get('image_id', 'unknown')}: {e}")
                continue
        
        # Prepare pagination token
        next_pagination_token = None
        if next_key:
            try:
                # Encode pagination token
                token_json = json.dumps(next_key)
                next_pagination_token = base64.b64encode(token_json.encode()).decode()
            except Exception as e:
                logger.warning(f"Failed to encode pagination token: {e}")
        
        # Create response data
        response_data = {
            "images": images,
            "count": len(images),
            "has_more": next_pagination_token is not None
        }
        
        if next_pagination_token:
            response_data["last_key"] = next_pagination_token
        
        logger.info(f"Successfully retrieved {len(images)} images")
        return success_response(200, response_data)
        
    except ValidationError as e:
        logger.warning(f"Validation error in list: {str(e)}")
        return error_response(400, str(e), "ValidationError")
    
    except Exception as e:
        logger.error(f"Unexpected error in list: {str(e)}")
        return error_response(500, "An unexpected error occurred")


def handle_get(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Get a single image with download URL"""
    try:
        logger.info("Processing get image request")
        
        # Extract image_id from path parameters
        path_params = event.get('pathParameters') or {}
        image_id = path_params.get('image_id')
        
        if not image_id:
            return error_response(400, "Image ID is required", "ValidationError")
        
        # Validate image_id format
        validate_image_id(image_id)
        
        # Initialize AWS clients
        dynamodb_client = DynamoDBClient()
        s3_client = S3Client()
        
        # Get image metadata from DynamoDB
        image_data = dynamodb_client.get_image_metadata(image_id)
        if not image_data:
            return error_response(404, f"Image not found: {image_id}", "NotFound")
        
        # Convert to Image object
        try:
            image = Image.from_dict(image_data)
        except Exception as e:
            logger.error(f"Failed to parse image data: {e}")
            return error_response(500, "Invalid image data", "DataError")
        
        # Check if image exists in S3
        if not s3_client.image_exists(image.s3_key):
            logger.warning(f"Image metadata exists but file missing in S3: {image_id}")
            return error_response(404, "Image file not found", "NotFound")
        
        # Generate presigned download URL
        download_url = s3_client.generate_presigned_download_url(image.s3_key)
        if not download_url:
            logger.warning(f"Failed to generate download URL for image: {image_id}")
            # Still return metadata even if download URL generation fails
            download_url = s3_client.get_image_url(image.s3_key)
        
        # Generate public S3 URL
        s3_url = s3_client.get_image_url(image.s3_key)
        
        # Create response
        response_data = image.to_api_response(s3_url=s3_url, download_url=download_url)
        
        logger.info(f"Successfully retrieved image: {image_id}")
        return success_response(200, response_data)
        
    except ValidationError as e:
        logger.warning(f"Validation error in get: {str(e)}")
        return error_response(400, str(e), "ValidationError")
    
    except Exception as e:
        logger.error(f"Unexpected error in get: {str(e)}")
        return error_response(500, "An unexpected error occurred")


def handle_delete(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Delete image and clean up both S3 and DynamoDB"""
    try:
        logger.info("Processing delete image request")
        
        # Extract image_id from path parameters
        path_params = event.get('pathParameters') or {}
        image_id = path_params.get('image_id')
        
        if not image_id:
            return error_response(400, "Image ID is required", "ValidationError")
        
        # Validate image_id format
        validate_image_id(image_id)
        
        # Initialize AWS clients
        dynamodb_client = DynamoDBClient()
        s3_client = S3Client()
        
        # First, get the image metadata to retrieve S3 key
        image_data = dynamodb_client.get_image_metadata(image_id)
        if not image_data:
            return error_response(404, f"Image not found: {image_id}", "NotFound")
        
        # Convert to Image object to get S3 key
        try:
            image = Image.from_dict(image_data)
        except Exception as e:
            logger.error(f"Failed to parse image data: {e}")
            return error_response(500, "Invalid image data", "DataError")
        
        # Delete from S3 first
        s3_deletion_success = s3_client.delete_image(image.s3_key)
        if not s3_deletion_success:
            # Continue with DynamoDB deletion even if S3 deletion fails
            logger.warning(f"Failed to delete image from S3: {image_id}, continuing with metadata deletion")
        
        # Delete metadata from DynamoDB
        metadata_deletion_success = dynamodb_client.delete_image_metadata(image_id)
        if not metadata_deletion_success:
            # If DynamoDB deletion fails but S3 succeeded, we have an inconsistent state
            if s3_deletion_success:
                logger.error(f"Inconsistent state: S3 deleted but DynamoDB failed for image: {image_id}")
                return error_response(500, "Failed to delete image metadata", "DatabaseError")
            else:
                # Both failed
                return error_response(500, "Failed to delete image from both S3 and database", "DeletionError")
        
        # Determine response based on deletion results
        if s3_deletion_success and metadata_deletion_success:
            message = "Image deleted successfully"
            logger.info(f"Successfully deleted image: {image_id}")
        elif metadata_deletion_success:
            message = "Image metadata deleted successfully (S3 file may not exist)"
            logger.warning(f"Deleted metadata but S3 file may not exist: {image_id}")
        else:
            # This shouldn't happen based on logic above, but just in case
            return error_response(500, "Failed to delete image", "DeletionError")
        
        # Create success response
        response_data = {
            "message": message,
            "image_id": image_id
        }
        
        return success_response(200, response_data)
        
    except ValidationError as e:
        logger.warning(f"Validation error in delete: {str(e)}")
        return error_response(400, str(e), "ValidationError")
    
    except Exception as e:
        logger.error(f"Unexpected error in delete: {str(e)}")
        return error_response(500, "An unexpected error occurred")


def parse_multipart_form_data(event: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """
    Parse multipart form data from API Gateway event
    
    Args:
        event: API Gateway event
        
    Returns:
        Dictionary of form fields
    """
    try:
        # Get content type and boundary
        content_type = event.get('headers', {}).get('Content-Type', '') or event.get('headers', {}).get('content-type', '')
        if 'multipart/form-data' not in content_type:
            raise ValidationError("Content-Type must be multipart/form-data")
        
        boundary = None
        for part in content_type.split(';'):
            if 'boundary=' in part:
                boundary = part.split('boundary=')[1].strip()
                break
        
        if not boundary:
            raise ValidationError("No boundary found in Content-Type header")
        
        # Get body (base64 decode if necessary)
        body = event.get('body', '')
        is_base64 = event.get('isBase64Encoded', False)
        
        if is_base64:
            body = base64.b64decode(body)
        else:
            body = body.encode()
        
        # Parse multipart data
        parts = body.split(f'--{boundary}'.encode())
        form_data = {}
        
        for part in parts:
            if not part or part == b'--\r\n' or part == b'--':
                continue
            
            # Skip boundary markers
            if part.startswith(b'--'):
                continue
            
            # Parse part headers and content
            if b'\r\n\r\n' not in part:
                continue
                
            header_section, content = part.split(b'\r\n\r\n', 1)
            content = content.rstrip(b'\r\n')
            
            # Parse Content-Disposition header
            headers = header_section.decode().strip().split('\r\n')
            field_name = None
            field_content_type = 'text/plain'
            
            for header in headers:
                if header.startswith('Content-Disposition:'):
                    # Extract field name
                    if 'name="' in header:
                        start = header.find('name="') + 6
                        end = header.find('"', start)
                        field_name = header[start:end]
                elif header.startswith('Content-Type:'):
                    field_content_type = header.split(':', 1)[1].strip()
            
            if field_name:
                form_data[field_name] = {
                    'content': content,
                    'content_type': field_content_type
                }
        
        return form_data
        
    except Exception as e:
        logger.error(f"Failed to parse multipart form data: {e}")
        raise ValidationError("Invalid multipart form data")


def success_response(status_code: int, data: Dict[str, Any]) -> Dict[str, Any]:
    """Standard success response format"""  
    return {
        'statusCode': status_code,
        'headers': _cors_headers(),
        'body': json.dumps({
            'statusCode': status_code,
            'body': data
        }, cls=DecimalEncoder)
    }

def error_response(status_code: int, message: str, error_type: str = None) -> Dict[str, Any]:
    """Standard error response - keeping it simple"""
    body = {'message': message}
    if error_type:
        body['error'] = error_type
        
    return {
        'statusCode': status_code, 
        'headers': _cors_headers(),
        'body': json.dumps({
            'statusCode': status_code,
            'body': body
        }, cls=DecimalEncoder)
    }

def _cors_headers():
    """CORS headers - probably overkill for this demo but good practice"""
    return {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Headers': 'Content-Type,Authorization',
        'Access-Control-Allow-Methods': 'OPTIONS,POST,GET,DELETE'
    }