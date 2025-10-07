# Test Images

This directory contains sample images for testing purposes.

## Creating Test Images

For testing locally, you can create simple test images:

### JPEG Test Image
```bash
# Create a simple 100x100 red JPEG image
convert -size 100x100 xc:red test_image.jpg
```

### PNG Test Image  
```bash
# Create a simple 100x100 blue PNG image
convert -size 100x100 xc:blue test_image.png
```

### Using Python to create test images
```python
from PIL import Image

# Create a simple test JPEG
img = Image.new('RGB', (100, 100), color='red')
img.save('test_image.jpg', 'JPEG')

# Create a simple test PNG
img = Image.new('RGB', (100, 100), color='blue')
img.save('test_image.png', 'PNG')
```

## Test Scenarios

These images can be used to test:

1. **Upload functionality**
   - Different image formats (JPEG, PNG, GIF)
   - Different file sizes
   - Valid and invalid image headers

2. **Validation testing**
   - Supported vs unsupported formats
   - File size limits
   - Image signature validation

3. **End-to-end testing**
   - Complete upload → list → view → delete flow
   - Multipart form data handling
   - S3 storage and retrieval