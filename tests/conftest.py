"""
Pytest configuration and shared fixtures for tests
"""
import os
import pytest
import boto3
from moto import mock_aws  # Updated import
from datetime import datetime
import tempfile
import json


# Set test environment variables
os.environ['AWS_ACCESS_KEY_ID'] = 'test'
os.environ['AWS_SECRET_ACCESS_KEY'] = 'test'
os.environ['AWS_DEFAULT_REGION'] = 'us-east-1'
os.environ['S3_BUCKET_NAME'] = 'test-social-media-images'
os.environ['DYNAMODB_TABLE_NAME'] = 'test-image-metadata'


@pytest.fixture
def aws_credentials():
    """Mocked AWS Credentials for moto."""
    os.environ['AWS_ACCESS_KEY_ID'] = 'test'
    os.environ['AWS_SECRET_ACCESS_KEY'] = 'test'
    os.environ['AWS_DEFAULT_REGION'] = 'us-east-1'


@pytest.fixture
def s3_client(aws_credentials):
    """Create mocked S3 client with bucket"""
    with mock_aws():  # Updated context manager
        s3_client = boto3.client('s3', region_name='us-east-1')
        bucket_name = os.environ['S3_BUCKET_NAME']
        s3_client.create_bucket(Bucket=bucket_name)
        yield s3_client


@pytest.fixture
def dynamodb_resource(aws_credentials):
    """Create mocked DynamoDB resource with table"""
    with mock_aws():  # Updated context manager
        dynamodb = boto3.resource('dynamodb', region_name='us-east-1')
        table_name = os.environ['DYNAMODB_TABLE_NAME']
        
        # Create table
        table = dynamodb.create_table(
            TableName=table_name,
            KeySchema=[
                {'AttributeName': 'image_id', 'KeyType': 'HASH'}
            ],
            AttributeDefinitions=[
                {'AttributeName': 'image_id', 'AttributeType': 'S'},
                {'AttributeName': 'user_id', 'AttributeType': 'S'},
                {'AttributeName': 'upload_date', 'AttributeType': 'S'}
            ],
            GlobalSecondaryIndexes=[
                {
                    'IndexName': 'user-id-upload-date-index',
                    'KeySchema': [
                        {'AttributeName': 'user_id', 'KeyType': 'HASH'},
                        {'AttributeName': 'upload_date', 'KeyType': 'RANGE'}
                    ],
                    'Projection': {'ProjectionType': 'ALL'},
                    'BillingMode': 'PAY_PER_REQUEST'
                }
            ],
            BillingMode='PAY_PER_REQUEST'
        )
        
        # Wait for table to be created
        table.wait_until_exists()
        yield dynamodb


@pytest.fixture
def sample_image_data():
    """Sample image binary data for testing"""
    # Create a minimal JPEG header for testing
    jpeg_header = b'\xFF\xD8\xFF\xE0\x00\x10JFIF\x00\x01\x01\x01\x00H\x00H\x00\x00\xFF\xDB'
    # Add some dummy data to make it a reasonable size
    dummy_data = b'\x00' * 1000
    return jpeg_header + dummy_data


@pytest.fixture
def sample_png_data():
    """Sample PNG binary data for testing"""
    png_header = b'\x89\x50\x4E\x47\x0D\x0A\x1A\x0A'
    dummy_data = b'\x00' * 1000
    return png_header + dummy_data


@pytest.fixture
def sample_image_metadata():
    """Sample image metadata for testing"""
    return {
        'title': 'Test Image',
        'description': 'A test image for unit tests',
        'user_id': 'test-user-123',
        'tags': ['test', 'unit-test', 'sample'],
        'content_type': 'image/jpeg'
    }


@pytest.fixture
def lambda_context():
    """Mock Lambda context"""
    class LambdaContext:
        def __init__(self):
            self.function_name = 'test-function'
            self.function_version = '1'
            self.invoked_function_arn = 'arn:aws:lambda:us-east-1:123456789012:function:test-function'
            self.memory_limit_in_mb = '128'
            self.remaining_time_in_millis = lambda: 30000
            self.log_group_name = '/aws/lambda/test-function'
            self.log_stream_name = '2023/01/01/[$LATEST]test'
            self.aws_request_id = 'test-request-id'
    
    return LambdaContext()


@pytest.fixture
def api_gateway_event():
    """Base API Gateway event structure"""
    return {
        'resource': '/images',
        'path': '/images',
        'httpMethod': 'POST',
        'headers': {
            'Content-Type': 'multipart/form-data; boundary=----test-boundary'
        },
        'multiValueHeaders': {},
        'queryStringParameters': None,
        'multiValueQueryStringParameters': None,
        'pathParameters': None,
        'stageVariables': None,
        'requestContext': {
            'resourceId': 'test',
            'resourcePath': '/images',
            'httpMethod': 'POST',
            'extendedRequestId': 'test',
            'requestTime': '01/Jan/2023:00:00:00 +0000',
            'path': '/dev/images',
            'accountId': '123456789012',
            'protocol': 'HTTP/1.1',
            'stage': 'dev',
            'domainPrefix': 'test',
            'requestTimeEpoch': 1672531200000,
            'requestId': 'test-request-id',
            'identity': {
                'sourceIp': '127.0.0.1'
            },
            'domainName': 'test.execute-api.us-east-1.amazonaws.com',
            'apiId': 'test'
        },
        'body': '',
        'isBase64Encoded': False
    }


@pytest.fixture
def multipart_form_data():
    """Sample multipart form data for image upload"""
    boundary = '----test-boundary'
    
    # Create proper JPEG header bytes
    jpeg_header = b'\xFF\xD8\xFF\xE0\x00\x10JFIF\x00\x01\x01\x01\x00H\x00H\x00\x00\xFF\xDB'
    jpeg_data = jpeg_header + b'\x00' * 1000
    
    # Build multipart form data as bytes
    form_parts = []
    
    # Title field
    form_parts.append(f'--{boundary}\r\n'.encode())
    form_parts.append(b'Content-Disposition: form-data; name="title"\r\n\r\n')
    form_parts.append(b'Test Image\r\n')
    
    # Description field
    form_parts.append(f'--{boundary}\r\n'.encode())
    form_parts.append(b'Content-Disposition: form-data; name="description"\r\n\r\n')
    form_parts.append(b'A test image\r\n')
    
    # User ID field
    form_parts.append(f'--{boundary}\r\n'.encode())
    form_parts.append(b'Content-Disposition: form-data; name="user_id"\r\n\r\n')
    form_parts.append(b'test-user-123\r\n')
    
    # Tags field
    form_parts.append(f'--{boundary}\r\n'.encode())
    form_parts.append(b'Content-Disposition: form-data; name="tags"\r\n\r\n')
    form_parts.append(b'test,sample\r\n')
    
    # Image field
    form_parts.append(f'--{boundary}\r\n'.encode())
    form_parts.append(b'Content-Disposition: form-data; name="image"; filename="test.jpg"\r\n')
    form_parts.append(b'Content-Type: image/jpeg\r\n\r\n')
    form_parts.append(jpeg_data)
    form_parts.append(b'\r\n')
    
    # End boundary
    form_parts.append(f'--{boundary}--\r\n'.encode())
    
    return b''.join(form_parts)


@pytest.fixture 
def sample_stored_image():
    """Sample image data that would be stored in DynamoDB"""
    return {
        'image_id': 'img_test123456789',
        'title': 'Stored Test Image',
        'description': 'A test image stored in the database',
        'user_id': 'test-user-123',
        'tags': ['stored', 'test'],
        'file_size': 1024,
        'content_type': 'image/jpeg',
        'upload_date': datetime.utcnow().isoformat(),
        's3_key': 'images/img_test123456789.jpg',
        'user_id_upload_date': f'test-user-123#{datetime.utcnow().isoformat()}'
    }


@pytest.fixture
def temp_image_file():
    """Create a temporary image file for testing"""
    with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as temp_file:
        # Write minimal JPEG data
        jpeg_header = b'\xFF\xD8\xFF\xE0\x00\x10JFIF\x00\x01\x01\x01\x00H\x00H\x00\x00\xFF\xDB'
        temp_file.write(jpeg_header + b'\x00' * 1000)
        temp_file.flush()
        yield temp_file.name
    
    # Cleanup
    try:
        os.unlink(temp_file.name)
    except OSError:
        pass

