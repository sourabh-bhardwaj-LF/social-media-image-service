"""
Unit tests for unified Lambda handler
"""
import json
import pytest
from unittest.mock import patch, MagicMock

from src.handlers.handler import lambda_handler


class TestUnifiedHandler:
    """Test cases for unified handler routing"""

    def test_route_post_images(self, api_gateway_event, multipart_form_data, lambda_context):
        """Test routing to upload_image for POST /images"""
        import base64
        
        event = api_gateway_event.copy()
        event['httpMethod'] = 'POST'
        event['path'] = '/images'
        # API Gateway sends binary data as base64 encoded
        event['body'] = base64.b64encode(multipart_form_data).decode()
        event['isBase64Encoded'] = True
        event['headers']['Content-Type'] = 'multipart/form-data; boundary=----test-boundary'

        with patch('src.handlers.handler.S3Client') as mock_s3_client, \
             patch('src.handlers.handler.DynamoDBClient') as mock_dynamodb_client:
            
            # Setup mocks
            mock_s3_instance = mock_s3_client.return_value
            mock_s3_instance.upload_image.return_value = 'http://test-bucket/images/test.jpg'
            
            mock_dynamodb_instance = mock_dynamodb_client.return_value
            mock_dynamodb_instance.create_image_metadata.return_value = True
            
            # Execute handler
            response = lambda_handler(event, lambda_context)
            
            # Verify response
            assert response['statusCode'] == 201
            body = json.loads(response['body'])
            assert body['body']['message'] == 'Image uploaded successfully'

    def test_route_get_images(self, api_gateway_event, lambda_context):
        """Test routing to list_images for GET /images"""
        event = api_gateway_event.copy()
        event['httpMethod'] = 'GET'
        event['path'] = '/images'
        event['queryStringParameters'] = {'limit': '5'}

        with patch('src.handlers.handler.DynamoDBClient') as mock_dynamodb_client, \
             patch('src.handlers.handler.S3Client') as mock_s3_client:
            
            # Setup mocks
            mock_dynamodb_instance = mock_dynamodb_client.return_value
            mock_dynamodb_instance.list_images.return_value = ([], None)
            
            # Execute handler
            response = lambda_handler(event, lambda_context)
            
            # Verify response
            assert response['statusCode'] == 200
            body = json.loads(response['body'])
            assert 'images' in body['body']
            assert body['body']['count'] == 0

    def test_route_get_single_image(self, api_gateway_event, sample_stored_image, lambda_context):
        """Test routing to get_image for GET /images/{image_id}"""
        event = api_gateway_event.copy()
        event['httpMethod'] = 'GET'
        event['path'] = '/images/img_test123456789'
        event['pathParameters'] = {'image_id': 'img_test123456789'}

        with patch('src.handlers.handler.DynamoDBClient') as mock_dynamodb_client, \
             patch('src.handlers.handler.S3Client') as mock_s3_client:
            
            # Setup mocks
            mock_dynamodb_instance = mock_dynamodb_client.return_value
            mock_dynamodb_instance.get_image_metadata.return_value = sample_stored_image
            
            mock_s3_instance = mock_s3_client.return_value
            mock_s3_instance.image_exists.return_value = True
            mock_s3_instance.generate_presigned_download_url.return_value = 'http://presigned-url'
            mock_s3_instance.get_image_url.return_value = 'http://s3-url'
            
            # Execute handler
            response = lambda_handler(event, lambda_context)
            
            # Verify response
            assert response['statusCode'] == 200
            body = json.loads(response['body'])
            assert body['body']['image_id'] == 'img_test123456789'
            assert 'download_url' in body['body']

    def test_route_delete_image(self, api_gateway_event, sample_stored_image, lambda_context):
        """Test routing to delete_image for DELETE /images/{image_id}"""
        event = api_gateway_event.copy()
        event['httpMethod'] = 'DELETE'
        event['path'] = '/images/img_test123456789'
        event['pathParameters'] = {'image_id': 'img_test123456789'}

        with patch('src.handlers.handler.DynamoDBClient') as mock_dynamodb_client, \
             patch('src.handlers.handler.S3Client') as mock_s3_client:
            
            # Setup mocks
            mock_dynamodb_instance = mock_dynamodb_client.return_value
            mock_dynamodb_instance.get_image_metadata.return_value = sample_stored_image
            mock_dynamodb_instance.delete_image_metadata.return_value = True
            
            mock_s3_instance = mock_s3_client.return_value
            mock_s3_instance.delete_image.return_value = True
            
            # Execute handler
            response = lambda_handler(event, lambda_context)
            
            # Verify response
            assert response['statusCode'] == 200
            body = json.loads(response['body'])
            assert body['body']['message'] == 'Image deleted successfully'
            assert body['body']['image_id'] == 'img_test123456789'

    def test_route_not_found(self, api_gateway_event, lambda_context):
        """Test routing for unsupported routes"""
        event = api_gateway_event.copy()
        event['httpMethod'] = 'PUT'
        event['path'] = '/unsupported'
        event['pathParameters'] = None

        # Execute handler
        response = lambda_handler(event, lambda_context)
        
        # Verify error response
        assert response['statusCode'] == 404
        body = json.loads(response['body'])
        assert body['body']['error'] == 'NotFound'
        assert 'Route not found' in body['body']['message']

    def test_route_options_method(self, api_gateway_event, lambda_context):
        """Test OPTIONS method (should return not found since we don't handle it)"""
        event = api_gateway_event.copy()
        event['httpMethod'] = 'OPTIONS'
        event['path'] = '/images'

        # Execute handler
        response = lambda_handler(event, lambda_context)
        
        # Verify response
        assert response['statusCode'] == 404
        body = json.loads(response['body'])
        assert body['body']['error'] == 'NotFound'

    def test_error_handling(self, api_gateway_event, lambda_context):
        """Test global error handling"""
        event = api_gateway_event.copy()
        event['httpMethod'] = 'POST'
        event['path'] = '/images'
        # Missing required headers to trigger an error
        event['headers'] = {}

        # Execute handler
        response = lambda_handler(event, lambda_context)
        
        # Verify error response
        assert response['statusCode'] == 400
        body = json.loads(response['body'])
        assert body['body']['error'] == 'ValidationError'

    def test_path_parameter_detection(self, api_gateway_event, lambda_context):
        """Test that path parameter detection works correctly"""
        # Test case where pathParameters is None but path contains image_id pattern
        event = api_gateway_event.copy()
        event['httpMethod'] = 'GET'
        event['path'] = '/images/some-id'
        event['pathParameters'] = None  # This can happen in some API Gateway configurations

        # Execute handler - should route to not found since pathParameters is empty
        response = lambda_handler(event, lambda_context)
        
        # Should return 404 since pathParameters doesn't contain 'image_id'
        assert response['statusCode'] == 404

    def test_case_sensitive_routing(self, api_gateway_event, lambda_context):
        """Test that routing is working with different path variations"""
        test_cases = [
            ('GET', '/images', 'list'),
            ('GET', '/api/images', 'list'),  # Should work with prefix
            ('GET', '/v1/images', 'list'),   # Should work with prefix
            ('POST', '/images', 'upload'),
            ('POST', '/api/v1/images', 'upload')  # Should work with prefix
        ]

        for method, path, expected_operation in test_cases:
            event = api_gateway_event.copy()
            event['httpMethod'] = method
            event['path'] = path
            
            if method == 'POST':
                event['body'] = 'invalid-multipart-data'  # Will trigger validation error
            
            with patch('src.handlers.handler.DynamoDBClient') as mock_dynamodb:
                mock_dynamodb.return_value.list_images.return_value = ([], None)
                
                response = lambda_handler(event, lambda_context)
                
                # Should not be 404 (route found)
                if expected_operation == 'list':
                    assert response['statusCode'] == 200
                elif expected_operation == 'upload':
                    assert response['statusCode'] == 400  # Due to invalid form data