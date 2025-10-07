#!/usr/bin/env python3
"""
Local deployment script for Lambda functions in LocalStack
Creates API Gateway and Lambda functions for the social media service
"""
import os
import sys
import boto3
import json
import zipfile
import tempfile
import shutil
from pathlib import Path
from botocore.exceptions import ClientError

# Configuration
AWS_ENDPOINT_URL = os.environ.get('AWS_ENDPOINT_URL', 'http://localhost:4566')
AWS_REGION = os.environ.get('AWS_DEFAULT_REGION', 'us-east-1')

# Lambda function configuration - single unified handler
LAMBDA_FUNCTION = {
    'name': 'social-media-unified',
    'handler': 'src.handlers.handler.lambda_handler',
    'description': 'Unified handler for all social media image operations'
}


def create_deployment_package():
    """Create deployment package for Lambda functions"""
    print("Creating deployment package...")
    
    # Get project root
    project_root = Path(__file__).parent.parent
    
    # Create temporary directory
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
        
        # Copy source code
        src_dir = project_root / 'src'
        dest_src_dir = temp_path / 'src'
        shutil.copytree(src_dir, dest_src_dir)
        
        # Create zip file
        zip_path = temp_path / 'deployment.zip'
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for root, dirs, files in os.walk(temp_path):
                for file in files:
                    if file.endswith('.py'):
                        file_path = Path(root) / file
                        arcname = file_path.relative_to(temp_path)
                        zipf.write(file_path, arcname)
        
        # Read zip content
        with open(zip_path, 'rb') as f:
            zip_content = f.read()
    
    print(f"✅ Deployment package created ({len(zip_content)} bytes)")
    return zip_content


def create_lambda_function(lambda_client, deployment_package):
    """Create unified Lambda function"""
    print("Creating unified Lambda function...")
    
    func_name = LAMBDA_FUNCTION['name']
    print(f"  Creating function: {func_name}")
    
    try:
        # Delete function if it exists
        try:
            lambda_client.delete_function(FunctionName=func_name)
            print(f"    Deleted existing function: {func_name}")
        except ClientError as e:
            if e.response['Error']['Code'] != 'ResourceNotFoundException':
                print(f"    Warning: Failed to delete existing function: {e}")
        
        # Create function
        response = lambda_client.create_function(
            FunctionName=func_name,
            Runtime='python3.9',
            Role='arn:aws:iam::000000000000:role/lambda-role',
            Handler=LAMBDA_FUNCTION['handler'],
            Code={'ZipFile': deployment_package},
            Description=LAMBDA_FUNCTION['description'],
            Timeout=30,
            Environment={
                'Variables': {
                    'AWS_ENDPOINT_URL': AWS_ENDPOINT_URL,
                    'S3_BUCKET_NAME': os.environ.get('S3_BUCKET_NAME', 'social-media-images'),
                    'DYNAMODB_TABLE_NAME': os.environ.get('DYNAMODB_TABLE_NAME', 'image-metadata'),
                    'AWS_DEFAULT_REGION': AWS_REGION
                }
            },
            Tags={
                'Application': 'SocialMediaService',
                'Environment': 'Development'
            }
        )
        
        created_function = {
            'name': func_name,
            'arn': response['FunctionArn'],
            'config': LAMBDA_FUNCTION
        }
        
        print(f"    ✅ Function created: {func_name}")
        return created_function
        
    except ClientError as e:
        print(f"    ❌ Failed to create function {func_name}: {e}")
        return None


def create_api_gateway(apigateway_client, lambda_function):
    """Create API Gateway and configure routes"""
    print("Creating API Gateway...")
    
    try:
        # Create REST API
        api_response = apigateway_client.create_rest_api(
            name='social-media-api',
            description='Social Media Image Service API',
            tags={
                'Application': 'SocialMediaService',
                'Environment': 'Development'
            }
        )
        
        api_id = api_response['id']
        print(f"  ✅ REST API created: {api_id}")
        
        # Get root resource
        resources_response = apigateway_client.get_resources(restApiId=api_id)
        root_resource_id = None
        
        for resource in resources_response['items']:
            if resource['path'] == '/':
                root_resource_id = resource['id']
                break
        
        # Create /images resource
        images_resource = apigateway_client.create_resource(
            restApiId=api_id,
            parentId=root_resource_id,
            pathPart='images'
        )
        images_resource_id = images_resource['id']
        
        # Create /images/{image_id} resource
        image_id_resource = apigateway_client.create_resource(
            restApiId=api_id,
            parentId=images_resource_id,
            pathPart='{image_id}'
        )
        image_id_resource_id = image_id_resource['id']
        
        print("  ✅ API resources created")
        
        # Configure methods and integrations - all use the same unified function
        method_configs = [
            {
                'resource_id': images_resource_id,
                'method': 'POST',
                'description': 'Upload image'
            },
            {
                'resource_id': images_resource_id,
                'method': 'GET',
                'description': 'List images'
            },
            {
                'resource_id': image_id_resource_id,
                'method': 'GET',
                'description': 'Get single image'
            },
            {
                'resource_id': image_id_resource_id,
                'method': 'DELETE',
                'description': 'Delete image'
            }
        ]
        
        # Use the unified function ARN for all methods
        func_arn = lambda_function['arn']
        
        for method_config in method_configs:
            resource_id = method_config['resource_id']
            method = method_config['method']
            description = method_config['description']
            
            # Create method
            apigateway_client.put_method(
                restApiId=api_id,
                resourceId=resource_id,
                httpMethod=method,
                authorizationType='NONE'
            )
            
            # Create integration
            integration_uri = f"arn:aws:apigateway:{AWS_REGION}:lambda:path/2015-03-31/functions/{func_arn}/invocations"
            
            apigateway_client.put_integration(
                restApiId=api_id,
                resourceId=resource_id,
                httpMethod=method,
                type='AWS_PROXY',
                integrationHttpMethod='POST',
                uri=integration_uri
            )
            
            print(f"    ✅ {method} method configured for {description}")
        
        # Deploy API
        deployment_response = apigateway_client.create_deployment(
            restApiId=api_id,
            stageName='dev',
            description='Development deployment'
        )
        
        print(f"  ✅ API deployed to stage: dev")
        
        # Return API details
        api_url = f"{AWS_ENDPOINT_URL}/restapis/{api_id}/dev"
        
        return {
            'api_id': api_id,
            'api_url': api_url,
            'stage': 'dev'
        }
        
    except ClientError as e:
        print(f"❌ Failed to create API Gateway: {e}")
        return None


def create_iam_role(iam_client):
    """Create IAM role for Lambda functions"""
    print("Creating IAM role for Lambda functions...")
    
    assume_role_policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Principal": {
                    "Service": "lambda.amazonaws.com"
                },
                "Action": "sts:AssumeRole"
            }
        ]
    }
    
    try:
        # Delete role if it exists
        try:
            iam_client.delete_role(RoleName='lambda-role')
            print("  Deleted existing IAM role")
        except ClientError:
            pass
        
        # Create role
        iam_client.create_role(
            RoleName='lambda-role',
            AssumeRolePolicyDocument=json.dumps(assume_role_policy),
            Path='/',
            Description='Role for social media Lambda functions'
        )
        
        print("  ✅ IAM role created: lambda-role")
        return True
        
    except ClientError as e:
        print(f"  ❌ Failed to create IAM role: {e}")
        return False


def main():
    """Main deployment function"""
    print("🚀 Deploying Social Media Service to LocalStack")
    print("=" * 60)
    
    # Initialize AWS clients
    lambda_client = boto3.client(
        'lambda',
        endpoint_url=AWS_ENDPOINT_URL,
        aws_access_key_id='test',
        aws_secret_access_key='test',
        region_name=AWS_REGION
    )
    
    apigateway_client = boto3.client(
        'apigateway',
        endpoint_url=AWS_ENDPOINT_URL,
        aws_access_key_id='test',
        aws_secret_access_key='test',
        region_name=AWS_REGION
    )
    
    iam_client = boto3.client(
        'iam',
        endpoint_url=AWS_ENDPOINT_URL,
        aws_access_key_id='test',
        aws_secret_access_key='test',
        region_name=AWS_REGION
    )
    
    # Create IAM role
    if not create_iam_role(iam_client):
        print("❌ IAM role creation failed")
        sys.exit(1)
    
    # Create deployment package
    deployment_package = create_deployment_package()
    
    # Create Lambda function
    lambda_function = create_lambda_function(lambda_client, deployment_package)
    if not lambda_function:
        print("❌ Lambda function creation failed")
        sys.exit(1)
    
    # Create API Gateway
    api_details = create_api_gateway(apigateway_client, lambda_function)
    if not api_details:
        print("❌ API Gateway creation failed")
        sys.exit(1)
    
    print("\n" + "=" * 60)
    print("✅ Deployment completed successfully!")
    
    print(f"\n🌐 API Endpoints:")
    print(f"   Base URL: {api_details['api_url']}")
    print(f"   POST   {api_details['api_url']}/images              - Upload image")
    print(f"   GET    {api_details['api_url']}/images              - List images")
    print(f"   GET    {api_details['api_url']}/images/{{image_id}}   - Get single image")
    print(f"   DELETE {api_details['api_url']}/images/{{image_id}}   - Delete image")
    
    print(f"\n📝 Example Usage:")
    print(f"   # Upload image")
    print(f"   curl -X POST {api_details['api_url']}/images \\")
    print(f"        -H 'Content-Type: multipart/form-data' \\")
    print(f"        -F 'image=@sample.jpg' \\")
    print(f"        -F 'title=My Photo' \\")
    print(f"        -F 'user_id=user123' \\")
    print(f"        -F 'tags=nature,sunset'")
    
    print(f"\n   # List images")
    print(f"   curl '{api_details['api_url']}/images?user_id=user123&limit=5'")
    
    print(f"\n🎉 Service is ready for testing!")


if __name__ == "__main__":
    main()