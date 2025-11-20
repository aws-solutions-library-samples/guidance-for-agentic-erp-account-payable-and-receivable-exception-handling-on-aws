import json
import os
import unittest
from unittest.mock import patch, MagicMock
import sys

# Add src directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../src'))

from index import lambda_handler, validate_request


class TestLambdaFunction(unittest.TestCase):
    
    def setUp(self):
        """Set up test environment"""
        os.environ['SNS_TOPIC_ARN'] = 'arn:aws:sns:us-west-2:123456789012:test-topic'
    
    def test_valid_email_request(self):
        """Test valid email request processing"""
        event = {
            'body': json.dumps({
                'subject': 'Test Subject',
                'message': 'Test message content'
            })
        }
        
        with patch('index.sns_client') as mock_sns:
            mock_sns.publish.return_value = {'MessageId': 'test-message-id-123'}
            
            response = lambda_handler(event, None)
            
            self.assertEqual(response['statusCode'], 200)
            body = json.loads(response['body'])
            self.assertEqual(body['message'], 'Email sent successfully')
            self.assertEqual(body['messageId'], 'test-message-id-123')
            mock_sns.publish.assert_called_once()
    
    def test_missing_subject_field(self):
        """Test missing subject field validation"""
        event = {
            'body': json.dumps({
                'message': 'Test message content'
            })
        }
        
        response = lambda_handler(event, None)
        
        self.assertEqual(response['statusCode'], 400)
        body = json.loads(response['body'])
        self.assertIn('subject', body['error'].lower())
    
    def test_missing_message_field(self):
        """Test missing message field validation"""
        event = {
            'body': json.dumps({
                'subject': 'Test Subject'
            })
        }
        
        response = lambda_handler(event, None)
        
        self.assertEqual(response['statusCode'], 400)
        body = json.loads(response['body'])
        self.assertIn('message', body['error'].lower())
    
    def test_subject_length_validation(self):
        """Test subject length validation (max 100 characters)"""
        event = {
            'body': json.dumps({
                'subject': 'A' * 101,  # 101 characters
                'message': 'Test message'
            })
        }
        
        response = lambda_handler(event, None)
        
        self.assertEqual(response['statusCode'], 400)
        body = json.loads(response['body'])
        self.assertIn('subject', body['error'].lower())
        self.assertIn('100', body['error'])
    
    def test_message_length_validation(self):
        """Test message length validation (max 8192 characters)"""
        event = {
            'body': json.dumps({
                'subject': 'Test Subject',
                'message': 'A' * 8193  # 8193 characters
            })
        }
        
        response = lambda_handler(event, None)
        
        self.assertEqual(response['statusCode'], 400)
        body = json.loads(response['body'])
        self.assertIn('message', body['error'].lower())
        self.assertIn('8192', body['error'])
    
    def test_sns_publish_success(self):
        """Test SNS publish success scenario"""
        event = {
            'body': json.dumps({
                'subject': 'Success Test',
                'message': 'This should succeed'
            })
        }
        
        with patch('index.sns_client') as mock_sns:
            mock_sns.publish.return_value = {'MessageId': 'success-id'}
            
            response = lambda_handler(event, None)
            
            self.assertEqual(response['statusCode'], 200)
            mock_sns.publish.assert_called_once_with(
                TopicArn=os.environ['SNS_TOPIC_ARN'],
                Subject='Success Test',
                Message='This should succeed'
            )
    
    def test_sns_publish_failure(self):
        """Test SNS publish failure scenario"""
        event = {
            'body': json.dumps({
                'subject': 'Failure Test',
                'message': 'This should fail'
            })
        }
        
        with patch('index.sns_client') as mock_sns:
            mock_sns.publish.side_effect = Exception('SNS service error')
            
            response = lambda_handler(event, None)
            
            self.assertEqual(response['statusCode'], 500)
            body = json.loads(response['body'])
            self.assertIn('error', body)
    
    def test_malformed_json_handling(self):
        """Test malformed JSON handling"""
        event = {
            'body': 'not valid json {'
        }
        
        response = lambda_handler(event, None)
        
        self.assertEqual(response['statusCode'], 400)
        body = json.loads(response['body'])
        self.assertIn('json', body['error'].lower())
    
    def test_validate_request_function(self):
        """Test validate_request function directly"""
        # Valid request
        valid, error = validate_request({'subject': 'Test', 'message': 'Test message'})
        self.assertTrue(valid)
        self.assertIsNone(error)
        
        # Missing subject
        valid, error = validate_request({'message': 'Test message'})
        self.assertFalse(valid)
        self.assertIn('subject', error.lower())
        
        # Missing message
        valid, error = validate_request({'subject': 'Test'})
        self.assertFalse(valid)
        self.assertIn('message', error.lower())
        
        # Empty subject
        valid, error = validate_request({'subject': '', 'message': 'Test'})
        self.assertFalse(valid)
        
        # Empty message
        valid, error = validate_request({'subject': 'Test', 'message': ''})
        self.assertFalse(valid)


if __name__ == '__main__':
    unittest.main()
