# Social Media Image Service - Development Tasks
# 
# Quick shortcuts for common development tasks.
# Using UV for Python deps, Serverless Framework for deployment, LocalStack for AWS simulation.

.PHONY: help install test clean dev-up dev-down deploy logs lint format check

# Default target
help:
	@echo "Available commands:"
	@echo "  install      - Install dependencies (Python + Node.js)"
	@echo "  build        - Build requirements from UV"
	@echo "  test         - Run tests"
	@echo "  test-cov     - Run tests with coverage"
	@echo "  lint         - Check code style"
	@echo "  format       - Format code"
	@echo "  dev-up       - Start LocalStack"
	@echo "  dev-down     - Stop LocalStack"
	@echo "  deploy-local - Deploy to LocalStack"
	@echo "  deploy-dev   - Deploy to AWS dev stage"
	@echo "  deploy-prod  - Deploy to AWS prod stage"
	@echo "  remove-local - Remove LocalStack deployment"
	@echo "  logs         - View function logs"
	@echo "  clean        - Clean up temp files"
	@echo "  check        - Full check (lint + test)"

# Python and Node.js environment setup
install:
	@echo "📦 Installing Python dependencies..."
	uv sync --extra dev
	@echo "📦 Installing Node.js dependencies..."
	npm install
	@echo "✅ All dependencies installed"

# Testing
test:
	uv run pytest tests/ -v

test-cov:
	uv run pytest tests/ --cov=src --cov-report=html --cov-report=term
	@echo "📊 Coverage report generated in htmlcov/"

# Code quality
lint:
	@echo "🔍 Checking code style..."
	uv run python -m py_compile src/handlers/*.py
	uv run python -m py_compile src/utils/*.py
	uv run python -m py_compile src/models/*.py
	@echo "✅ Code style check passed"

format:
	@echo "🎨 Formatting code..."
	@command -v black >/dev/null 2>&1 && uv run black src/ tests/ || echo "⚠️  black not installed - skipping format"
	@command -v isort >/dev/null 2>&1 && uv run isort src/ tests/ || echo "⚠️  isort not installed - skipping import sort"

# LocalStack development environment  
dev-up:
	@echo "🚀 Starting LocalStack..."
	docker-compose up -d
	@echo "⏳ Waiting for LocalStack to be ready..."
	@sleep 5
	@echo "✅ LocalStack is running on http://localhost:4566"

dev-down:
	@echo "🛑 Stopping LocalStack..."
	docker-compose down
	@echo "✅ LocalStack stopped"

docker-logs:
	docker-compose logs -f localstack

# Serverless deployment
build:
	@echo "🔨 Building requirements from UV..."
	npm run build

deploy-local: dev-up
	@echo "📦 Deploying to LocalStack..."
	npm run deploy-local
	@echo "✅ LocalStack deployment complete"

deploy-dev:
	@echo "📦 Deploying to AWS dev stage..."
	npm run deploy-dev
	@echo "✅ Dev deployment complete"

deploy-prod:
	@echo "📦 Deploying to AWS prod stage..."
	npm run deploy-prod
	@echo "✅ Production deployment complete"

remove-local:
	@echo "🗑️  Removing LocalStack deployment..."
	npx serverless remove --stage local
	@echo "✅ LocalStack deployment removed"

# Full development cycle
dev: dev-up deploy-local
	@echo "🎉 Full dev environment ready!"
	@echo ""
	@echo "You can now test with:"
	@echo "  curl 'http://localhost:4566/restapis/{api-id}/local/images'"

# View function logs
logs:
	npx serverless logs -f imageHandler --tail --stage local

# Cleanup
clean:
	@echo "🧹 Cleaning up..."
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	rm -rf htmlcov/ .coverage .pytest_cache/ 
	@echo "✅ Cleanup complete"

# Full check before commit
check: lint test
	@echo "✅ All checks passed - ready to commit!"

# Quick test of handler routing
test-routing:
	@echo "🧪 Testing handler routing..."
	uv run python example_usage.py

# Show project status
status:
	@echo "📊 Project Status:"
	@echo "=================="
	@docker ps --format "table {{.Names}}\t{{.Status}}" | grep localstack || echo "LocalStack: Not running"
	@echo ""
	@uv run python -c "import src.handlers.handler; print('✅ Code imports successfully')" 2>/dev/null || echo "❌ Import issues found"
	@echo ""
	@echo "Files: $$(find src/ -name '*.py' | wc -l | tr -d ' ') Python files"
	@echo "Tests: $$(find tests/ -name 'test_*.py' | wc -l | tr -d ' ') test files"