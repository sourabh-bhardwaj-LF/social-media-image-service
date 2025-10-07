"""
DynamoDB wrapper for image metadata.

Keeping this simple - just the operations we need. Could probably use 
a proper ORM but for this scope, basic boto3 calls work fine.
"""
import os
import boto3
from boto3.dynamodb.conditions import Key, Attr
from botocore.exceptions import ClientError
from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)


class DynamoDBClient:
    """DynamoDB client wrapper for image metadata operations"""
    
    def __init__(self):
        self.table_name = os.environ.get('DYNAMODB_TABLE_NAME', 'image-metadata')
        self.endpoint_url = os.environ.get('AWS_ENDPOINT_URL', 'http://localhost:4566')
        
        # Initialize DynamoDB resource
        self.dynamodb = boto3.resource(
            'dynamodb',
            endpoint_url=self.endpoint_url if 'localhost' in self.endpoint_url else None,
            aws_access_key_id=os.environ.get('AWS_ACCESS_KEY_ID', 'test'),
            aws_secret_access_key=os.environ.get('AWS_SECRET_ACCESS_KEY', 'test'),
            region_name=os.environ.get('AWS_DEFAULT_REGION', 'us-east-1')
        )
        
        self.table = self.dynamodb.Table(self.table_name)
    
    def create_image_metadata(self, image_data: Dict[str, Any]) -> bool:
        """Save image metadata to DynamoDB"""
        try:
            # Add some helper fields for querying
            item = image_data.copy()
            item['user_id_upload_date'] = f"{item['user_id']}#{item['upload_date']}"
            
            # Flatten tags for easier searching if needed
            if item.get('tags'):
                item['tags_str'] = ','.join(item['tags'])
            
            self.table.put_item(Item=item)
            logger.info(f"Stored metadata for {item['image_id']}")
            return True
            
        except ClientError as e:
            logger.error(f"Failed to store image metadata: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error storing metadata: {e}")
            return False
    
    def get_image_metadata(self, image_id: str) -> Optional[Dict[str, Any]]:
        """
        Get image metadata by ID
        
        Args:
            image_id: Unique image identifier
            
        Returns:
            Image metadata if found, None otherwise
        """
        try:
            response = self.table.get_item(
                Key={'image_id': image_id}
            )
            
            if 'Item' in response:
                logger.info(f"Retrieved metadata for image: {image_id}")
                return response['Item']
            else:
                logger.warning(f"Image not found: {image_id}")
                return None
                
        except ClientError as e:
            logger.error(f"Failed to get image metadata: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error getting metadata: {e}")
            return None
    
    def list_images(
        self,
        user_id: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        tags: Optional[List[str]] = None,
        limit: int = 10,
        last_key: Optional[Dict[str, Any]] = None
    ) -> Tuple[List[Dict[str, Any]], Optional[Dict[str, Any]]]:
        """
        List images with filtering options
        
        Args:
            user_id: Filter by user ID
            date_from: Filter by upload date from (YYYY-MM-DD)
            date_to: Filter by upload date to (YYYY-MM-DD)
            tags: Filter by tags (must contain all specified tags)
            limit: Maximum number of results
            last_key: Pagination token from previous request
            
        Returns:
            Tuple of (images_list, next_pagination_token)
        """
        try:
            # Build filter expression
            filter_expressions = []
            expression_values = {}
            
            # Date range filtering
            if date_from:
                filter_expressions.append("upload_date >= :date_from")
                expression_values[':date_from'] = f"{date_from}T00:00:00"
            
            if date_to:
                filter_expressions.append("upload_date <= :date_to")
                expression_values[':date_to'] = f"{date_to}T23:59:59"
            
            # Tags filtering
            if tags:
                tag_conditions = []
                for i, tag in enumerate(tags):
                    tag_key = f":tag{i}"
                    tag_conditions.append(f"contains(tags, {tag_key})")
                    expression_values[tag_key] = tag
                
                if tag_conditions:
                    filter_expressions.append(f"({' AND '.join(tag_conditions)})")
            
            # Prepare scan/query parameters
            scan_params = {
                'Limit': limit,
                'Select': 'ALL_ATTRIBUTES'
            }
            
            if last_key:
                scan_params['ExclusiveStartKey'] = last_key
            
            # If filtering by user_id, use GSI query for better performance
            if user_id:
                scan_params['IndexName'] = 'user-id-upload-date-index'
                scan_params['KeyConditionExpression'] = Key('user_id').eq(user_id)
                
                # Add additional filters
                if filter_expressions:
                    # Remove user_id filter since it's in KeyConditionExpression
                    remaining_filters = [f for f in filter_expressions if 'user_id' not in f]
                    if remaining_filters:
                        scan_params['FilterExpression'] = ' AND '.join(remaining_filters)
                        scan_params['ExpressionAttributeValues'] = expression_values
                
                response = self.table.query(**scan_params)
            else:
                # Full table scan with filters
                if filter_expressions:
                    scan_params['FilterExpression'] = ' AND '.join(filter_expressions)
                    scan_params['ExpressionAttributeValues'] = expression_values
                
                response = self.table.scan(**scan_params)
            
            items = response.get('Items', [])
            next_key = response.get('LastEvaluatedKey')
            
            logger.info(f"Retrieved {len(items)} images with filters")
            return items, next_key
            
        except ClientError as e:
            logger.error(f"Failed to list images: {e}")
            return [], None
        except Exception as e:
            logger.error(f"Unexpected error listing images: {e}")
            return [], None
    
    def delete_image_metadata(self, image_id: str) -> bool:
        """
        Delete image metadata by ID
        
        Args:
            image_id: Unique image identifier
            
        Returns:
            True if successful, False otherwise
        """
        try:
            response = self.table.delete_item(
                Key={'image_id': image_id},
                ReturnValues='ALL_OLD'
            )
            
            if 'Attributes' in response:
                logger.info(f"Successfully deleted metadata for image: {image_id}")
                return True
            else:
                logger.warning(f"Image not found for deletion: {image_id}")
                return False
                
        except ClientError as e:
            logger.error(f"Failed to delete image metadata: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error deleting metadata: {e}")
            return False
    
    def update_image_metadata(self, image_id: str, updates: Dict[str, Any]) -> bool:
        """
        Update image metadata
        
        Args:
            image_id: Unique image identifier
            updates: Dictionary of fields to update
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Build update expression
            update_expression_parts = []
            expression_values = {}
            
            for key, value in updates.items():
                if key != 'image_id':  # Can't update primary key
                    update_expression_parts.append(f"{key} = :{key}")
                    expression_values[f":{key}"] = value
            
            if not update_expression_parts:
                logger.warning("No valid fields to update")
                return False
            
            update_expression = "SET " + ", ".join(update_expression_parts)
            
            self.table.update_item(
                Key={'image_id': image_id},
                UpdateExpression=update_expression,
                ExpressionAttributeValues=expression_values,
                ReturnValues='UPDATED_NEW'
            )
            
            logger.info(f"Successfully updated metadata for image: {image_id}")
            return True
            
        except ClientError as e:
            logger.error(f"Failed to update image metadata: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error updating metadata: {e}")
            return False
    
    def get_images_by_user(self, user_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get all images for a specific user
        
        Args:
            user_id: User identifier
            limit: Maximum number of results
            
        Returns:
            List of image metadata
        """
        try:
            response = self.table.query(
                IndexName='user-id-upload-date-index',
                KeyConditionExpression=Key('user_id').eq(user_id),
                Limit=limit,
                ScanIndexForward=False  # Most recent first
            )
            
            items = response.get('Items', [])
            logger.info(f"Retrieved {len(items)} images for user: {user_id}")
            return items
            
        except ClientError as e:
            logger.error(f"Failed to get images for user {user_id}: {e}")
            return []
        except Exception as e:
            logger.error(f"Unexpected error getting user images: {e}")
            return []