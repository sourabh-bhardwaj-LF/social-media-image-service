#!/usr/bin/env python3
"""
Build requirements.txt from UV for Serverless Framework deployment
"""
import subprocess
import sys
from pathlib import Path


def generate_requirements():
    """Generate requirements-serverless.txt from UV dependencies"""
    print("📦 Generating requirements from UV...")
    
    try:
        # Export dependencies from UV
        result = subprocess.run([
            'uv', 'export', 
            '--format', 'requirements-txt',
            '--no-hashes',
            '--no-dev'  # Only production dependencies
        ], capture_output=True, text=True, check=True)
        
        # Write to requirements-serverless.txt
        requirements_file = Path('requirements-serverless.txt')
        requirements_file.write_text(result.stdout)
        
        print(f"✅ Generated {requirements_file} with {len(result.stdout.splitlines())} dependencies")
        return True
        
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to generate requirements: {e}")
        print(f"Error output: {e.stderr}")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False


def main():
    """Main function"""
    if not generate_requirements():
        sys.exit(1)
    
    print("🎉 Requirements file ready for Serverless deployment!")


if __name__ == "__main__":
    main()