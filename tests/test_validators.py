"""
Unit tests for validation utilities
"""
import pytest
from datetime import datetime

from src.utils.validators import RequestValidator, ValidationError


class TestRequestValidator:
    """Test validation utility functions"""

    def test_validate_required_fields_success(self):
        """Test successful required fields validation"""
        data = {'field1': 'value1', 'field2': 'value2'}
        required = ['field1', 'field2']
        
        # Should not raise any exception
        RequestValidator.validate_required_fields(data, required)

    def test_validate_required_fields_missing(self):
        """Test validation with missing required fields"""
        data = {'field1': 'value1'}
        required = ['field1', 'field2', 'field3']
        
        with pytest.raises(ValidationError, match="Missing required fields: field2, field3"):
            RequestValidator.validate_required_fields(data, required)

    def test_validate_required_fields_empty_values(self):
        """Test validation with empty values"""
        data = {'field1': '', 'field2': None, 'field3': 'value'}
        required = ['field1', 'field2', 'field3']
        
        with pytest.raises(ValidationError, match="Missing required fields: field1, field2"):
            RequestValidator.validate_required_fields(data, required)

    def test_validate_image_file_success(self, sample_image_data):
        """Test successful image file validation"""
        # Should not raise any exception
        RequestValidator.validate_image_file(sample_image_data, 'image/jpeg')

    def test_validate_image_file_empty(self):
        """Test validation with empty image data"""
        with pytest.raises(ValidationError, match="No image data provided"):
            RequestValidator.validate_image_file(b'', 'image/jpeg')

    def test_validate_image_file_too_large(self):
        """Test validation with oversized file"""
        large_data = b'\xFF\xD8\xFF\xE0' + b'\x00' * (15 * 1024 * 1024)  # 15MB
        
        with pytest.raises(ValidationError, match="exceeds maximum"):
            RequestValidator.validate_image_file(large_data, 'image/jpeg')

    def test_validate_image_file_unsupported_type(self, sample_image_data):
        """Test validation with unsupported file type"""
        with pytest.raises(ValidationError, match="Unsupported image format"):
            RequestValidator.validate_image_file(sample_image_data, 'text/plain')

    def test_validate_image_file_wrong_signature(self):
        """Test validation with wrong file signature"""
        fake_jpeg = b'This is not a JPEG file'
        
        with pytest.raises(ValidationError, match="File signature doesn't match"):
            RequestValidator.validate_image_file(fake_jpeg, 'image/jpeg')

    def test_validate_user_id_success(self):
        """Test successful user ID validation"""
        valid_ids = ['user123', 'test-user', 'user_name', 'a1b2c3']
        
        for user_id in valid_ids:
            RequestValidator.validate_user_id(user_id)

    def test_validate_user_id_empty(self):
        """Test validation with empty user ID"""
        with pytest.raises(ValidationError, match="User ID cannot be empty"):
            RequestValidator.validate_user_id('')

    def test_validate_user_id_too_long(self):
        """Test validation with overly long user ID"""
        long_id = 'a' * 51
        
        with pytest.raises(ValidationError, match="User ID too long"):
            RequestValidator.validate_user_id(long_id)

    def test_validate_user_id_invalid_characters(self):
        """Test validation with invalid characters"""
        invalid_ids = ['user@domain.com', 'user name', 'user#123', 'user!']
        
        for user_id in invalid_ids:
            with pytest.raises(ValidationError, match="can only contain"):
                RequestValidator.validate_user_id(user_id)

    def test_validate_image_metadata_success(self):
        """Test successful image metadata validation"""
        RequestValidator.validate_image_metadata(
            title='Test Image',
            description='A test image',
            tags=['test', 'sample']
        )

    def test_validate_image_metadata_empty_title(self):
        """Test validation with empty title"""
        with pytest.raises(ValidationError, match="Title cannot be empty"):
            RequestValidator.validate_image_metadata('', None, None)

    def test_validate_image_metadata_title_too_long(self):
        """Test validation with overly long title"""
        long_title = 'a' * 201
        
        with pytest.raises(ValidationError, match="Title too long"):
            RequestValidator.validate_image_metadata(long_title, None, None)

    def test_validate_image_metadata_description_too_long(self):
        """Test validation with overly long description"""
        long_desc = 'a' * 1001
        
        with pytest.raises(ValidationError, match="Description too long"):
            RequestValidator.validate_image_metadata('Title', long_desc, None)

    def test_validate_image_metadata_too_many_tags(self):
        """Test validation with too many tags"""
        many_tags = ['tag' + str(i) for i in range(21)]
        
        with pytest.raises(ValidationError, match="Too many tags"):
            RequestValidator.validate_image_metadata('Title', None, many_tags)

    def test_validate_image_metadata_empty_tag(self):
        """Test validation with empty tag"""
        with pytest.raises(ValidationError, match="Empty tags are not allowed"):
            RequestValidator.validate_image_metadata('Title', None, ['valid', ''])

    def test_validate_image_metadata_tag_too_long(self):
        """Test validation with overly long tag"""
        long_tag = 'a' * 31
        
        with pytest.raises(ValidationError, match="too long"):
            RequestValidator.validate_image_metadata('Title', None, [long_tag])

    def test_validate_date_range_success(self):
        """Test successful date range validation"""
        date_from, date_to = RequestValidator.validate_date_range('2023-01-01', '2023-12-31')
        
        assert date_from == '2023-01-01'
        assert date_to == '2023-12-31'

    def test_validate_date_range_invalid_format(self):
        """Test validation with invalid date format"""
        with pytest.raises(ValidationError, match="must be in YYYY-MM-DD format"):
            RequestValidator.validate_date_range('2023/01/01', None)

    def test_validate_date_range_invalid_date(self):
        """Test validation with invalid date"""
        with pytest.raises(ValidationError, match="Invalid date format"):
            RequestValidator.validate_date_range('2023-02-30', None)  # Feb 30 doesn't exist

    def test_validate_date_range_from_after_to(self):
        """Test validation when from date is after to date"""
        with pytest.raises(ValidationError, match="cannot be later than"):
            RequestValidator.validate_date_range('2023-12-31', '2023-01-01')

    def test_validate_pagination_params_success(self):
        """Test successful pagination parameter validation"""
        limit, last_key = RequestValidator.validate_pagination_params('20', None)
        
        assert limit == 20
        assert last_key is None

    def test_validate_pagination_params_invalid_limit(self):
        """Test validation with invalid limit"""
        with pytest.raises(ValidationError, match="Limit must be a valid integer"):
            RequestValidator.validate_pagination_params('invalid', None)

    def test_validate_pagination_params_negative_limit(self):
        """Test validation with negative limit"""
        with pytest.raises(ValidationError, match="Limit must be greater than 0"):
            RequestValidator.validate_pagination_params('-1', None)

    def test_validate_pagination_params_excessive_limit(self):
        """Test validation with excessive limit"""
        with pytest.raises(ValidationError, match="Limit cannot exceed 100"):
            RequestValidator.validate_pagination_params('101', None)

    def test_parse_tags_success(self):
        """Test successful tag parsing"""
        tags = RequestValidator.parse_tags('tag1,tag2,tag3')
        assert tags == ['tag1', 'tag2', 'tag3']

    def test_parse_tags_with_spaces(self):
        """Test tag parsing with spaces"""
        tags = RequestValidator.parse_tags('tag1, tag2 , tag3')
        assert tags == ['tag1', 'tag2', 'tag3']

    def test_parse_tags_empty(self):
        """Test parsing empty tags"""
        tags = RequestValidator.parse_tags('')
        assert tags is None

    def test_parse_tags_none(self):
        """Test parsing None tags"""
        tags = RequestValidator.parse_tags(None)
        assert tags is None

    def test_validate_image_id_success(self):
        """Test successful image ID validation"""
        valid_ids = ['img_123abc', 'img_abcdef123456', 'img_ABCDEF123456']
        
        for image_id in valid_ids:
            RequestValidator.validate_image_id(image_id)

    def test_validate_image_id_empty(self):
        """Test validation with empty image ID"""
        with pytest.raises(ValidationError, match="Image ID cannot be empty"):
            RequestValidator.validate_image_id('')

    def test_validate_image_id_invalid_format(self):
        """Test validation with invalid image ID format"""
        invalid_ids = ['image_123', 'img_', '123abc', 'img_invalid@id']
        
        for image_id in invalid_ids:
            with pytest.raises(ValidationError, match="Invalid image ID format"):
                RequestValidator.validate_image_id(image_id)

    def test_validate_image_id_too_long(self):
        """Test validation with overly long image ID"""
        long_id = 'img_' + 'a' * 50
        
        with pytest.raises(ValidationError, match="Image ID too long"):
            RequestValidator.validate_image_id(long_id)