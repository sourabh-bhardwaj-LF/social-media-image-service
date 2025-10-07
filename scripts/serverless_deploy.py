#!/usr/bin/env python3
"""
Serverless Framework deployment helper script
Provides additional setup and validation for Serverless deployments
"""
import os
import sys
import subprocess
import json
import time
import requests
from pathlib import Path


def check_prerequisites():
    """Check if all prerequisites are installed"""
    print("🔍 Checking prerequisites...")
    
    # Check Node.js and npm
    try:
        result = subprocess.run(['node', '--version'], capture_output=True, text=True)
        if result.returncode != 0:
            print("❌ Node.js is not installed")
            return False
        print(f"  ✅ Node.js: {result.stdout.strip()}")
    except FileNotFoundError:
        print("❌ Node.js is not installed")
        return False
    
    # Check Serverless Framework
    try:
        result = subprocess.run(['npx', 'serverless', '--version'], capture_output=True, text=True)
        if result.returncode != 0:
            print("❌ Serverless Framework is not available")
            return False
        print(f"  ✅ Serverless Framework available")
    except FileNotFoundError:
        print("❌ Serverless Framework is not available")
        return False
    
    # Check Python and UV
    try:
        result = subprocess.run(['uv', '--version'], capture_output=True, text=True)
        if result.returncode != 0:
            print("❌ UV is not installed")
            return False
        print(f"  ✅ UV: {result.stdout.strip()}")
    except FileNotFoundError:
        print("❌ UV is not installed")
        return False
    
    return True


def wait_for_localstack():
    """Wait for LocalStack to be ready"""
    if os.environ.get('STAGE') != 'local':
        return True
    
    print("⏳ Waiting for LocalStack to be ready...")
    max_retries = 30
    retry_count = 0
    
    while retry_count < max_retries:
        try:
            response = requests.get("http://localhost:4566/health", timeout=5)
            if response.status_code == 200:
                health = response.json()
                services = health.get('services', {})
                if (services.get('s3') == 'available' and 
                    services.get('dynamodb') == 'available' and
                    services.get('lambda') == 'available' and
                    services.get('apigateway') == 'available'):
                    print("  ✅ LocalStack is ready!")
                    return True
        except Exception:
            pass
        
        retry_count += 1
        print(f"  Waiting... (attempt {retry_count}/{max_retries})")
        time.sleep(2)
    
    print("❌ LocalStack not ready after waiting")
    return False


def install_dependencies():
    """Install Node.js and Python dependencies"""
    print("📦 Installing dependencies...")
    
    # Install Node.js dependencies
    try:
        result = subprocess.run(['npm', 'install'], check=True)
        print("  ✅ Node.js dependencies installed")
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install Node.js dependencies: {e}")
        return False
    
    # Install Python dependencies with UV
    try:
        result = subprocess.run(['uv', 'sync', '--extra', 'dev'], check=True)
        print("  ✅ Python dependencies installed with UV")
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install Python dependencies: {e}")
        return False
    
    return True


def build_requirements():
    """Build requirements file from UV for Serverless"""
    print("🔨 Building requirements from UV...")
    
    try:
        result = subprocess.run(['npm', 'run', 'build'], check=True)
        print("  ✅ Requirements file generated")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to build requirements: {e}")
        return False


def deploy_serverless(stage='local'):
    """Deploy using Serverless Framework"""
    print(f"🚀 Deploying to {stage} stage...")
    
    try:
        cmd = ['npx', 'serverless', 'deploy', '--stage', stage]
        if stage == 'local':
            # Add verbose output for local debugging
            cmd.append('--verbose')
        
        result = subprocess.run(cmd, check=True)
        print(f"  ✅ Deployment to {stage} completed successfully!")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Deployment to {stage} failed: {e}")
        return False


def get_api_info(stage='local'):
    """Get API Gateway information after deployment"""
    try:
        result = subprocess.run(
            ['npx', 'serverless', 'info', '--stage', stage], 
            capture_output=True, text=True, check=True
        )
        
        output = result.stdout
        print("\n📋 Deployment Information:")
        print("=" * 50)
        
        # Extract API Gateway URL
        for line in output.split('\n'):
            if 'ServiceEndpoint:' in line or 'endpoints:' in line:
                print(f"  {line.strip()}")
            elif 'functions:' in line:
                print(f"  {line.strip()}")
            elif line.strip().startswith('imageHandler:'):
                print(f"  {line.strip()}")
        
        return True
    except subprocess.CalledProcessError as e:
        print(f"⚠️  Could not retrieve deployment info: {e}")
        return False


def print_usage_examples(stage='local'):
    """Print usage examples"""
    print(f"\n🎯 Usage Examples for {stage} stage:")
    print("=" * 50)
    
    if stage == 'local':
        base_url = "https://localhost:4566/restapis/{api-id}/local"
    else:
        base_url = f"https://{{api-id}}.execute-api.us-east-1.amazonaws.com/{stage}"
    
    print(f"""
# Upload an image
curl -X POST {base_url}/images \\
  -H 'Content-Type: multipart/form-data' \\
  -F 'image=@sample.jpg' \\
  -F 'title=My Photo' \\
  -F 'user_id=user123' \\
  -F 'tags=nature,sunset'

# List images
curl '{base_url}/images?user_id=user123&limit=5'

# Get single image
curl '{base_url}/images/{{image_id}}'

# Delete image
curl -X DELETE '{base_url}/images/{{image_id}}'
""")


def main():
    """Main deployment function"""
    stage = os.environ.get('STAGE', 'local')
    
    print(f"🚀 Serverless Framework Deployment - {stage.upper()} Stage")
    print("=" * 60)
    
    # Check prerequisites
    if not check_prerequisites():
        print("❌ Prerequisites check failed")
        sys.exit(1)
    
    # Install dependencies
    if not install_dependencies():
        print("❌ Dependency installation failed")
        sys.exit(1)
    
    # Build requirements file
    if not build_requirements():
        print("❌ Requirements build failed")
        sys.exit(1)
    
    # Wait for LocalStack if deploying locally
    if stage == 'local' and not wait_for_localstack():
        print("❌ LocalStack is not ready")
        sys.exit(1)
    
    # Deploy
    if not deploy_serverless(stage):
        print("❌ Deployment failed")
        sys.exit(1)
    
    # Get deployment info
    get_api_info(stage)
    
    # Print usage examples
    print_usage_examples(stage)
    
    print(f"\n🎉 {stage.upper()} deployment completed successfully!")
    
    if stage == 'local':
        print("\n💡 Next steps:")
        print("  1. Run tests: make test")
        print("  2. View logs: make logs")
        print("  3. Remove deployment: make remove-local")


if __name__ == "__main__":
    main()