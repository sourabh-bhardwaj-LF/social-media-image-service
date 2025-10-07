# Social Media Image Service

Instagram-like image service built with Serverless Framework, AWS Lambda, S3, and DynamoDB.

![Demo](assets/demo.gif)

## Features

- ✅ Upload images with metadata
- ✅ List images with filtering (user, tags, date)
- ✅ Get single image with download URL
- ✅ Delete images
- ✅ Local development with LocalStack

## Quick Start

### Prerequisites
- Python 3.9+, Node.js 16+, Docker
- [UV](https://docs.astral.sh/uv/) and npm

### Setup & Run
```bash
# Install dependencies
make install

# Start local development (LocalStack + deploy)
make dev

# Run tests
make test
```

That's it! You'll get an API endpoint URL to test with.

## API Testing

### Option 1: Postman (Recommended)
Import the collection: [`assets/Social Media Clone Assignment.postman_collection.json`](assets/Social%20Media%20Clone%20Assignment.postman_collection.json)

### Option 2: cURL Examples
```bash
# Upload image
curl -X POST "http://localhost:4566/restapis/{api-id}/local/_user_request_/images" \
  -F 'image=@test.jpg' -F 'title=My Photo' -F 'user_id=user123' -F 'tags=test'

# List images
curl "http://localhost:4566/restapis/{api-id}/local/_user_request_/images?user_id=user123"

# Get image
curl "http://localhost:4566/restapis/{api-id}/local/_user_request_/images/{image_id}"

# Delete image
curl -X DELETE "http://localhost:4566/restapis/{api-id}/local/_user_request_/images/{image_id}"
```

## Available Commands

```bash
make help           # Show all commands
make dev            # Start LocalStack + deploy
make test           # Run tests
make deploy-dev     # Deploy to AWS dev
make deploy-prod    # Deploy to AWS prod
make logs           # View function logs
make clean          # Clean up
```

## Architecture

- **AWS Lambda**: Single unified handler for all operations
- **API Gateway**: RESTful endpoints
- **S3**: Image storage with presigned URLs
- **DynamoDB**: Metadata with GSI for filtering
- **LocalStack**: Local development environment

## Deployment

**Local (LocalStack):**
```bash
make dev
```

**AWS:**
```bash
# Configure AWS credentials first
aws configure

# Deploy to dev/prod
make deploy-dev
make deploy-prod
```

## Project Structure

```
├── src/handlers/handler.py    # Unified Lambda handler
├── src/utils/                 # S3, DynamoDB, validation utilities
├── src/models/image.py        # Image data model
├── tests/                     # Unit tests (44 tests, 57% coverage)
├── serverless.yml             # Serverless Framework config
├── assets/                    # Postman collection & demo
└── Makefile                   # Development shortcuts
```

## Troubleshooting

**LocalStack issues:**
```bash
make dev-down && make dev-up    # Restart LocalStack
docker ps | grep localstack    # Check if running
```

**Test failures:**
```bash
make test-cov                   # Run with coverage
uv sync --extra dev             # Reinstall dependencies
```

---

Built with Serverless Framework + UV package manager. See [`assets/`](assets/) for Postman collection and demo.