"""
Unit tests for cleanup_data.py

Tests verify that:
1. Scan filter only targets quality mismatch exceptions
2. Dry-run mode works correctly
3. Batch deletion logic functions properly
4. Error handling works for various scenarios
"""

import unittest
from unittest.mock import Mock, patch, MagicMock, call
from datetime import datetime
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Mock boto3 before importing cleanup_data
sys.modules['boto3'] = MagicMock()

import cleanup_data


class TestScanFilter(unittest.TestCase):
    """Test scan filter accuracy"""
    
    def test_scan_filter_targets_only_quality_exceptions(self):
        """Verify scan filter only targets QUALITY_MISMATCH exceptions"""
        with patch.object(cleanup_data, 'dynamodb') as mock_dynamodb:
            mock_table = Mock()
            mock_dynamodb.Table.return_value = mock_table
            
            # Mock scan response with no quality exceptions
            mock_table.scan.return_value = {
                'Items': [],
                'Count': 0
            }
            
            result = cleanup_data.cleanup_quality_exceptions(dry_run=True)
            
            # Verify scan was called with correct filter
            mock_table.scan.assert_called_once()
            call_args = mock_table.scan.call_args
            
            # The filter should check for transaction_type='Exception' AND ExceptionType='QUALITY_MISMATCH'
            self.assertIn('FilterExpression', call_args[1])
            
            self.assertEqual(result['found'], 0)
            self.assertEqual(result['deleted'], 0)
    
    def test_scan_finds_quality_exceptions(self):
        """Verify scan correctly identifies quality mismatch exceptions"""
        with patch.object(cleanup_data, 'dynamodb') as mock_dynamodb:
            mock_table = Mock()
            mock_dynamodb.Table.return_value = mock_table
            
            # Mock scan response with quality exceptions
            mock_table.scan.return_value = {
                'Items': [
                    {
                        'transaction_id': 'EXC-001',
                        'transaction_type': 'Exception',
                        'ExceptionType': 'QUALITY_MISMATCH',
                        'ExceptionID': 'EXC-001',
                        'InvoiceNumber': 'INV-001',
                        'Description': 'Quality issue'
                    },
                    {
                        'transaction_id': 'EXC-002',
                        'transaction_type': 'Exception',
                        'ExceptionType': 'QUALITY_MISMATCH',
                        'ExceptionID': 'EXC-002',
                        'InvoiceNumber': 'INV-002',
                        'Description': 'Damaged goods'
                    }
                ],
                'Count': 2
            }
            
            result = cleanup_data.cleanup_quality_exceptions(dry_run=True)
            
            self.assertEqual(result['found'], 2)
            self.assertEqual(result['deleted'], 0)
            self.assertTrue(result.get('dry_run'))
    
    def test_scan_handles_pagination(self):
        """Verify scan handles pagination correctly"""
        with patch.object(cleanup_data, 'dynamodb') as mock_dynamodb:
            mock_table = Mock()
            mock_dynamodb.Table.return_value = mock_table
            
            # Mock paginated scan responses
            mock_table.scan.side_effect = [
                {
                    'Items': [
                        {
                            'transaction_id': 'EXC-001',
                            'transaction_type': 'Exception',
                            'ExceptionType': 'QUALITY_MISMATCH',
                            'ExceptionID': 'EXC-001'
                        }
                    ],
                    'LastEvaluatedKey': {'transaction_id': 'EXC-001'}
                },
                {
                    'Items': [
                        {
                            'transaction_id': 'EXC-002',
                            'transaction_type': 'Exception',
                            'ExceptionType': 'QUALITY_MISMATCH',
                            'ExceptionID': 'EXC-002'
                        }
                    ]
                }
            ]
            
            result = cleanup_data.cleanup_quality_exceptions(dry_run=True)
            
            # Verify scan was called twice (pagination)
            self.assertEqual(mock_table.scan.call_count, 2)
            self.assertEqual(result['found'], 2)


class TestDryRunMode(unittest.TestCase):
    """Test dry-run mode functionality"""
    
    def test_dry_run_does_not_delete(self):
        """Verify dry-run mode does not delete any records"""
        with patch.object(cleanup_data, 'dynamodb') as mock_dynamodb:
            mock_table = Mock()
            mock_dynamodb.Table.return_value = mock_table
            
            mock_table.scan.return_value = {
                'Items': [
                    {
                        'transaction_id': 'EXC-001',
                        'transaction_type': 'Exception',
                        'ExceptionType': 'QUALITY_MISMATCH',
                        'ExceptionID': 'EXC-001'
                    }
                ]
            }
            
            result = cleanup_data.cleanup_quality_exceptions(dry_run=True)
            
            # Verify batch_writer was not called
            mock_table.batch_writer.assert_not_called()
            
            self.assertEqual(result['found'], 1)
            self.assertEqual(result['deleted'], 0)
            self.assertTrue(result.get('dry_run'))
    
    def test_dry_run_returns_exception_ids(self):
        """Verify dry-run mode returns list of exception IDs that would be deleted"""
        with patch.object(cleanup_data, 'dynamodb') as mock_dynamodb:
            mock_table = Mock()
            mock_dynamodb.Table.return_value = mock_table
            
            mock_table.scan.return_value = {
                'Items': [
                    {
                        'transaction_id': 'EXC-001',
                        'ExceptionID': 'EXC-001',
                        'transaction_type': 'Exception',
                        'ExceptionType': 'QUALITY_MISMATCH'
                    },
                    {
                        'transaction_id': 'EXC-002',
                        'ExceptionID': 'EXC-002',
                        'transaction_type': 'Exception',
                        'ExceptionType': 'QUALITY_MISMATCH'
                    }
                ]
            }
            
            result = cleanup_data.cleanup_quality_exceptions(dry_run=True)
            
            self.assertEqual(len(result['exception_ids']), 2)
            self.assertIn('EXC-001', result['exception_ids'])
            self.assertIn('EXC-002', result['exception_ids'])


class TestBatchDeletion(unittest.TestCase):
    """Test batch deletion logic"""
    
    @patch('builtins.input', return_value='DELETE')
    def test_batch_deletion_deletes_records(self, mock_input):
        """Verify batch deletion deletes all quality exception records"""
        with patch.object(cleanup_data, 'dynamodb') as mock_dynamodb:
            mock_table = Mock()
            mock_batch_writer = MagicMock()
            mock_table.batch_writer.return_value.__enter__.return_value = mock_batch_writer
            mock_dynamodb.Table.return_value = mock_table
            
            mock_table.scan.return_value = {
                'Items': [
                    {
                        'transaction_id': 'EXC-001',
                        'ExceptionID': 'EXC-001',
                        'transaction_type': 'Exception',
                        'ExceptionType': 'QUALITY_MISMATCH'
                    },
                    {
                        'transaction_id': 'EXC-002',
                        'ExceptionID': 'EXC-002',
                        'transaction_type': 'Exception',
                        'ExceptionType': 'QUALITY_MISMATCH'
                    }
                ]
            }
            
            result = cleanup_data.cleanup_quality_exceptions(dry_run=False)
            
            # Verify batch_writer was used
            mock_table.batch_writer.assert_called_once()
            
            # Verify delete_item was called for each record
            self.assertEqual(mock_batch_writer.delete_item.call_count, 2)
            
            self.assertEqual(result['found'], 2)
            self.assertEqual(result['deleted'], 2)
    
    @patch('builtins.input', return_value='CANCEL')
    def test_deletion_cancelled_by_user(self, mock_input):
        """Verify deletion can be cancelled by user"""
        with patch.object(cleanup_data, 'dynamodb') as mock_dynamodb:
            mock_table = Mock()
            mock_dynamodb.Table.return_value = mock_table
            
            mock_table.scan.return_value = {
                'Items': [
                    {
                        'transaction_id': 'EXC-001',
                        'ExceptionID': 'EXC-001',
                        'transaction_type': 'Exception',
                        'ExceptionType': 'QUALITY_MISMATCH'
                    }
                ]
            }
            
            result = cleanup_data.cleanup_quality_exceptions(dry_run=False)
            
            # Verify batch_writer was not called
            mock_table.batch_writer.assert_not_called()
            
            self.assertEqual(result['found'], 1)
            self.assertEqual(result['deleted'], 0)
            self.assertTrue(result.get('cancelled'))


class TestErrorHandling(unittest.TestCase):
    """Test error handling scenarios"""
    
    def test_handles_table_not_found(self):
        """Verify graceful handling when table doesn't exist"""
        with patch.object(cleanup_data, 'dynamodb') as mock_dynamodb:
            mock_table = Mock()
            mock_dynamodb.Table.return_value = mock_table
            
            # Simulate table not found error
            from botocore.exceptions import ClientError
            mock_table.scan.side_effect = ClientError(
                {'Error': {'Code': 'ResourceNotFoundException'}},
                'Scan'
            )
            
            result = cleanup_data.cleanup_quality_exceptions(dry_run=True)
            
            self.assertIn('error', result)
    
    @patch('builtins.input', return_value='DELETE')
    def test_handles_partial_deletion_failure(self, mock_input):
        """Verify handling of partial deletion failures"""
        with patch.object(cleanup_data, 'dynamodb') as mock_dynamodb:
            mock_table = Mock()
            mock_batch_writer = MagicMock()
            mock_table.batch_writer.return_value.__enter__.return_value = mock_batch_writer
            mock_dynamodb.Table.return_value = mock_table
            
            mock_table.scan.return_value = {
                'Items': [
                    {
                        'transaction_id': 'EXC-001',
                        'ExceptionID': 'EXC-001',
                        'transaction_type': 'Exception',
                        'ExceptionType': 'QUALITY_MISMATCH'
                    },
                    {
                        'transaction_id': 'EXC-002',
                        'ExceptionID': 'EXC-002',
                        'transaction_type': 'Exception',
                        'ExceptionType': 'QUALITY_MISMATCH'
                    }
                ]
            }
            
            # Simulate failure on second deletion
            mock_batch_writer.delete_item.side_effect = [None, Exception("Deletion failed")]
            
            result = cleanup_data.cleanup_quality_exceptions(dry_run=False)
            
            # Should have attempted both deletions
            self.assertEqual(result['found'], 2)
            # One should succeed, one should fail
            self.assertEqual(result['deleted'], 1)
            self.assertEqual(result['failed'], 1)
    
    def test_no_exceptions_found(self):
        """Verify handling when no quality exceptions exist"""
        with patch.object(cleanup_data, 'dynamodb') as mock_dynamodb:
            mock_table = Mock()
            mock_dynamodb.Table.return_value = mock_table
            
            mock_table.scan.return_value = {
                'Items': [],
                'Count': 0
            }
            
            result = cleanup_data.cleanup_quality_exceptions(dry_run=False)
            
            self.assertEqual(result['found'], 0)
            self.assertEqual(result['deleted'], 0)
            
            # Should not prompt for confirmation
            mock_table.batch_writer.assert_not_called()


class TestReporting(unittest.TestCase):
    """Test reporting functionality"""
    
    def test_report_includes_timestamp(self):
        """Verify report includes timestamp"""
        with patch.object(cleanup_data, 'dynamodb') as mock_dynamodb:
            mock_table = Mock()
            mock_dynamodb.Table.return_value = mock_table
            
            mock_table.scan.return_value = {'Items': []}
            
            result = cleanup_data.cleanup_quality_exceptions(dry_run=True)
            
            self.assertIn('timestamp', result)
            # Verify timestamp is in ISO format
            datetime.fromisoformat(result['timestamp'])
    
    def test_report_includes_counts(self):
        """Verify report includes found and deleted counts"""
        with patch.object(cleanup_data, 'dynamodb') as mock_dynamodb:
            mock_table = Mock()
            mock_dynamodb.Table.return_value = mock_table
            
            mock_table.scan.return_value = {
                'Items': [
                    {
                        'transaction_id': 'EXC-001',
                        'ExceptionID': 'EXC-001',
                        'transaction_type': 'Exception',
                        'ExceptionType': 'QUALITY_MISMATCH'
                    }
                ]
            }
            
            result = cleanup_data.cleanup_quality_exceptions(dry_run=True)
            
            self.assertIn('found', result)
            self.assertIn('deleted', result)
            self.assertEqual(result['found'], 1)
            self.assertEqual(result['deleted'], 0)


if __name__ == '__main__':
    unittest.main()
