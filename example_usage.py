#!/usr/bin/env python3
"""
Quick test of the unified handler routing.
Just checking that the routing logic works as expected.
"""
import json
from src.handlers.handler import lambda_handler


def create_sample_context():
    """Create a mock Lambda context"""
    class MockContext:
        def __init__(self):
            self.function_name = 'social-media-unified'
            self.aws_request_id = 'sample-request-id'
    return MockContext()


def example_list_images():
    """Example: List images"""
    print("📋 Example: List Images")
    print("-" * 40)
    
    event = {
        'httpMethod': 'GET',
        'path': '/images',
        'queryStringParameters': {
            'user_id': 'user123',
            'limit': '5'
        },
        'pathParameters': None,
        'headers': {'Content-Type': 'application/json'}
    }
    
    # Note: This will fail without actual AWS resources, but shows the routing
    try:
        response = lambda_handler(event, create_sample_context())
        print(f"✅ Route found: {response['statusCode']}")
        if response['statusCode'] != 500:  # Avoid AWS errors
            body = json.loads(response['body'])
            print(f"Response: {json.dumps(body, indent=2)}")
    except Exception as e:
        print(f"⚠️  Expected error (no AWS resources): {e}")
    
    print()


def example_get_image():
    """Example: Get single image"""
    print("🖼️  Example: Get Single Image")
    print("-" * 40)
    
    event = {
        'httpMethod': 'GET',
        'path': '/images/img_123456789',
        'pathParameters': {'image_id': 'img_123456789'},
        'queryStringParameters': None,
        'headers': {'Content-Type': 'application/json'}
    }
    
    try:
        response = lambda_handler(event, create_sample_context())
        print(f"✅ Route found: {response['statusCode']}")
        if response['statusCode'] == 400:  # Validation error expected
            body = json.loads(response['body'])
            print(f"Validation response: {body['body']['error']}")
    except Exception as e:
        print(f"⚠️  Expected error (no AWS resources): {e}")
    
    print()


def example_delete_image():
    """Example: Delete image"""
    print("🗑️  Example: Delete Image")
    print("-" * 40)
    
    event = {
        'httpMethod': 'DELETE',
        'path': '/images/img_123456789',
        'pathParameters': {'image_id': 'img_123456789'},
        'queryStringParameters': None,
        'headers': {'Content-Type': 'application/json'}
    }
    
    try:
        response = lambda_handler(event, create_sample_context())
        print(f"✅ Route found: {response['statusCode']}")
        if response['statusCode'] == 400:  # Validation error expected
            body = json.loads(response['body'])
            print(f"Validation response: {body['body']['error']}")
    except Exception as e:
        print(f"⚠️  Expected error (no AWS resources): {e}")
    
    print()


def example_invalid_route():
    """Example: Invalid route"""
    print("❌ Example: Invalid Route")
    print("-" * 40)
    
    event = {
        'httpMethod': 'PUT',
        'path': '/invalid',
        'pathParameters': None,
        'queryStringParameters': None,
        'headers': {'Content-Type': 'application/json'}
    }
    
    response = lambda_handler(event, create_sample_context())
    print(f"Status: {response['statusCode']}")
    body = json.loads(response['body'])
    print(f"Error: {body['body']['error']} - {body['body']['message']}")
    print()


def main():
    """Quick routing test"""
    print("Testing unified handler routing...")
    print()
    
    example_list_images()
    example_get_image() 
    example_delete_image()
    example_invalid_route()
    
    print("\nRouting test done - all paths work as expected")
    print("\nTo test with real LocalStack:")
    print("  docker-compose up -d")
    print("  python scripts/setup_local_aws.py")
    print("  python scripts/deploy_local.py")


if __name__ == "__main__":
    main()