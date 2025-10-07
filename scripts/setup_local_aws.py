#!/usr/bin/env python3
"""
Setup script for LocalStack AWS resources
Creates S3 bucket and DynamoDB table needed for the social media service
"""
import os
import sys
import boto3
import json
import time
from botocore.exceptions import ClientError

# Configuration
AWS_ENDPOINT_URL = os.environ.get('AWS_ENDPOINT_URL', 'http://localhost:4566')
AWS_REGION = os.environ.get('AWS_DEFAULT_REGION', 'us-east-1')
S3_BUCKET_NAME = os.environ.get('S3_BUCKET_NAME', 'social-media-images')
DYNAMODB_TABLE_NAME = os.environ.get('DYNAMODB_TABLE_NAME', 'image-metadata')


def wait_for_localstack():
    """Wait for LocalStack to be ready"""
    import requests
    max_retries = 30
    retry_count = 0
    
    print("Waiting for LocalStack to be ready...")
    while retry_count < max_retries:
        try:
            response = requests.get(f"{AWS_ENDPOINT_URL}/health")
            if response.status_code == 200:
                health = response.json()
                if health.get('services', {}).get('s3') == 'available' and \
                   health.get('services', {}).get('dynamodb') == 'available':
                    print("LocalStack is ready!")
                    return True
        except Exception as e:
            pass
        
        retry_count += 1
        print(f"Waiting... (attempt {retry_count}/{max_retries})")
        time.sleep(2)
    
    print("LocalStack not ready after waiting. Please ensure docker-compose is running.")
    return False


def create_s3_bucket():
    """Create S3 bucket for image storage"""
    print(f"Creating S3 bucket: {S3_BUCKET_NAME}")
    
    s3_client = boto3.client(
        's3',
        endpoint_url=AWS_ENDPOINT_URL,
        aws_access_key_id='test',
        aws_secret_access_key='test',
        region_name=AWS_REGION
    )
    
    try:
        # Create bucket
        s3_client.create_bucket(Bucket=S3_BUCKET_NAME)
        print(f"✅ S3 bucket '{S3_BUCKET_NAME}' created successfully")
        
        # Configure bucket CORS for web access
        cors_configuration = {
            'CORSRules': [
                {
                    'AllowedHeaders': ['*'],
                    'AllowedMethods': ['GET', 'POST', 'PUT', 'DELETE'],
                    'AllowedOrigins': ['*'],
                    'ExposeHeaders': ['ETag'],
                    'MaxAgeSeconds': 3000
                }
            ]
        }
        
        s3_client.put_bucket_cors(
            Bucket=S3_BUCKET_NAME,
            CORSConfiguration=cors_configuration
        )
        print(f"✅ CORS configuration set for bucket '{S3_BUCKET_NAME}'")
        
        return True
        
    except ClientError as e:
        error_code = e.response['Error']['Code']
        if error_code == 'BucketAlreadyOwnedByYou':
            print(f"✅ S3 bucket '{S3_BUCKET_NAME}' already exists")
            return True
        else:
            print(f"❌ Failed to create S3 bucket: {e}")
            return False
    except Exception as e:
        print(f"❌ Unexpected error creating S3 bucket: {e}")
        return False


def create_dynamodb_table():
    """Create DynamoDB table for image metadata"""
    print(f"Creating DynamoDB table: {DYNAMODB_TABLE_NAME}")
    
    dynamodb = boto3.resource(
        'dynamodb',
        endpoint_url=AWS_ENDPOINT_URL,
        aws_access_key_id='test',
        aws_secret_access_key='test',
        region_name=AWS_REGION
    )
    
    try:
        # Define table schema
        table = dynamodb.create_table(
            TableName=DYNAMODB_TABLE_NAME,
            KeySchema=[
                {
                    'AttributeName': 'image_id',
                    'KeyType': 'HASH'  # Partition key
                }
            ],
            AttributeDefinitions=[
                {
                    'AttributeName': 'image_id',
                    'AttributeType': 'S'
                },
                {
                    'AttributeName': 'user_id',
                    'AttributeType': 'S'
                },
                {
                    'AttributeName': 'upload_date',
                    'AttributeType': 'S'
                }
            ],
            GlobalSecondaryIndexes=[
                {
                    'IndexName': 'user-id-upload-date-index',
                    'KeySchema': [
                        {
                            'AttributeName': 'user_id',
                            'KeyType': 'HASH'  # Partition key for GSI
                        },
                        {
                            'AttributeName': 'upload_date',
                            'KeyType': 'RANGE'  # Sort key for GSI
                        }
                    ],
                    'Projection': {
                        'ProjectionType': 'ALL'
                    },
                    'BillingMode': 'PAY_PER_REQUEST'
                }
            ],
            BillingMode='PAY_PER_REQUEST',
            Tags=[
                {
                    'Key': 'Application',
                    'Value': 'SocialMediaService'
                },
                {
                    'Key': 'Environment',
                    'Value': 'Development'
                }
            ]
        )
        
        # Wait for table to be created
        print("Waiting for table to be created...")
        table.wait_until_exists()
        
        print(f"✅ DynamoDB table '{DYNAMODB_TABLE_NAME}' created successfully")
        
        # Print table details
        table_desc = table.meta.client.describe_table(TableName=DYNAMODB_TABLE_NAME)
        print(f"   Table Status: {table_desc['Table']['TableStatus']}")
        print(f"   Item Count: {table_desc['Table']['ItemCount']}")
        
        return True
        
    except ClientError as e:
        error_code = e.response['Error']['Code']
        if error_code == 'ResourceInUseException':
            print(f"✅ DynamoDB table '{DYNAMODB_TABLE_NAME}' already exists")
            return True
        else:
            print(f"❌ Failed to create DynamoDB table: {e}")
            return False
    except Exception as e:
        print(f"❌ Unexpected error creating DynamoDB table: {e}")
        return False


def verify_setup():
    """Verify that all resources are properly set up"""
    print("\nVerifying setup...")
    
    # Check S3 bucket
    s3_client = boto3.client(
        's3',
        endpoint_url=AWS_ENDPOINT_URL,
        aws_access_key_id='test',
        aws_secret_access_key='test',
        region_name=AWS_REGION
    )
    
    try:
        s3_client.head_bucket(Bucket=S3_BUCKET_NAME)
        print(f"✅ S3 bucket '{S3_BUCKET_NAME}' is accessible")
    except Exception as e:
        print(f"❌ S3 bucket verification failed: {e}")
        return False
    
    # Check DynamoDB table
    dynamodb = boto3.resource(
        'dynamodb',
        endpoint_url=AWS_ENDPOINT_URL,
        aws_access_key_id='test',
        aws_secret_access_key='test',
        region_name=AWS_REGION
    )
    
    try:
        table = dynamodb.Table(DYNAMODB_TABLE_NAME)
        table.load()
        print(f"✅ DynamoDB table '{DYNAMODB_TABLE_NAME}' is accessible")
        print(f"   Table Status: {table.table_status}")
        return True
    except Exception as e:
        print(f"❌ DynamoDB table verification failed: {e}")
        return False


def main():
    """Main setup function"""
    print("🚀 Setting up AWS resources for Social Media Service")
    print("=" * 60)
    
    # Wait for LocalStack
    if not wait_for_localstack():
        print("❌ LocalStack setup failed")
        sys.exit(1)
    
    # Create resources
    s3_success = create_s3_bucket()
    dynamodb_success = create_dynamodb_table()
    
    if s3_success and dynamodb_success:
        print("\n" + "=" * 60)
        print("✅ AWS resources setup completed successfully!")
        
        # Verify setup
        if verify_setup():
            print("\n🎉 All resources are ready for use!")
            print("\nEnvironment variables:")
            print(f"   AWS_ENDPOINT_URL={AWS_ENDPOINT_URL}")
            print(f"   S3_BUCKET_NAME={S3_BUCKET_NAME}")
            print(f"   DYNAMODB_TABLE_NAME={DYNAMODB_TABLE_NAME}")
            print(f"   AWS_DEFAULT_REGION={AWS_REGION}")
            
            print(f"\nYou can now:")
            print(f"   1. Deploy Lambda functions: uv run python scripts/deploy_local.py")
            print(f"   2. Run tests: uv run pytest tests/ -v")
            
        else:
            print("❌ Setup verification failed")
            sys.exit(1)
    else:
        print("❌ Setup failed")
        sys.exit(1)


if __name__ == "__main__":
    main()