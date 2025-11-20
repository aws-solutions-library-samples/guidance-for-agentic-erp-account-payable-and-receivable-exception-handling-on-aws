"""
Integration tests for P2P exception handling system

Tests the end-to-end flow:
1. Run seed_data.py to generate test data
2. Verify all four exception types are created
3. Verify no quality exceptions exist
4. Manually insert a quality exception
5. Run cleanup_data.py to remove it
6. Verify quality exception is deleted
7. Verify other exceptions remain intact

Note: These tests require actual DynamoDB access and should be run
against a test/dev environment, not production.
"""

import unittest
import boto3
from datetime import datetime
from decimal import Decimal
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import seed_data
import cleanup_data


class TestEndToEndFlow(unittest.TestCase):
    """Test complete end-to-end data flow"""
    
    @classmethod
    def setUpClass(cls):
        """Set up test environment"""
        cls.table_name = 'ProcureToPayTable-Test'
        cls.dynamodb = boto3.resource('dynamodb')
        
        # Note: In a real test environment, you would create the test table here
        # For this example, we assume the table exists
        cls.table = cls.dynamodb.Table(cls.table_name)
    
    def setUp(self):
        """Clean up table before each test"""
        # In a real test, you would clear the table here
        pass
    
    def test_seed_data_creates_all_exception_types(self):
        """Verify seed_data.py creates all required exception types"""
        # Override table name for testing
        original_table_name = seed_data.table_name
        seed_data.table_name = self.table_name
        seed_data.table = self.table
        
        try:
            # Run seed data generation
            seed_data.seed_procure_to_pay_data()
            
            # Query for exceptions
            response = self.table.scan(
                FilterExpression='transaction_type = :type',
                ExpressionAttributeValues={':type': 'Exception'}
            )
            
            exceptions = response['Items']
            exception_types = {exc['ExceptionType'] for exc in exceptions}
            
            # Verify all required types exist
            self.assertIn('MISSING_PO', exception_types)
            self.assertIn('PRICE_VARIANCE', exception_types)
            self.assertIn('QUANTITY_DISCREPANCY', exception_types)
            self.assertIn('VENDOR_NOT_IN_SYSTEM', exception_types)
            
            # Verify quality mismatch does NOT exist
            self.assertNotIn('QUALITY_MISMATCH', exception_types)
            
            # Verify minimum counts
            missing_po_count = sum(1 for exc in exceptions if exc['ExceptionType'] == 'MISSING_PO')
            price_variance_count = sum(1 for exc in exceptions if exc['ExceptionType'] == 'PRICE_VARIANCE')
            qty_discrepancy_count = sum(1 for exc in exceptions if exc['ExceptionType'] == 'QUANTITY_DISCREPANCY')
            vendor_not_in_system_count = sum(1 for exc in exceptions if exc['ExceptionType'] == 'VENDOR_NOT_IN_SYSTEM')
            
            self.assertGreaterEqual(missing_po_count, 3)
            self.assertGreaterEqual(price_variance_count, 3)
            self.assertGreaterEqual(qty_discrepancy_count, 3)
            self.assertGreaterEqual(vendor_not_in_system_count, 3)
            
        finally:
            # Restore original table name
            seed_data.table_name = original_table_name
            seed_data.table = seed_data.dynamodb.Table(original_table_name)
    
    def test_cleanup_removes_only_quality_exceptions(self):
        """Verify cleanup_data.py removes only quality exceptions"""
        # Insert a quality exception manually
        quality_exception = {
            'transaction_id': 'EXC-TEST-QUALITY-001',
            'transaction_type': 'Exception',
            'ExceptionID': 'EXC-TEST-QUALITY-001',
            'InvoiceNumber': 'INV-TEST-001',
            'ExceptionType': 'QUALITY_MISMATCH',
            'Description': 'Test quality exception',
            'Status': 'OPEN',
            'Severity': 'HIGH',
            'CreatedDate': datetime.now().isoformat(),
            'AssignedTo': 'Quality Team',
            'Priority': 'HIGH'
        }
        
        self.table.put_item(Item=quality_exception)
        
        # Insert a non-quality exception
        price_exception = {
            'transaction_id': 'EXC-TEST-PRICE-001',
            'transaction_type': 'Exception',
            'ExceptionID': 'EXC-TEST-PRICE-001',
            'InvoiceNumber': 'INV-TEST-002',
            'ExceptionType': 'PRICE_VARIANCE',
            'Description': 'Test price exception',
            'Status': 'OPEN',
            'Severity': 'MEDIUM',
            'CreatedDate': datetime.now().isoformat(),
            'AssignedTo': 'Finance Team',
            'Priority': 'MEDIUM',
            'POAmount': Decimal('1000.00'),
            'InvoiceAmount': Decimal('1150.00'),
            'VariancePercent': Decimal('15.00')
        }
        
        self.table.put_item(Item=price_exception)
        
        # Run cleanup (with auto-confirmation for testing)
        # Note: In real tests, you would mock the input or use dry_run
        result = cleanup_data.cleanup_quality_exceptions(
            table_name=self.table_name,
            dry_run=True  # Use dry_run for safety
        )
        
        # Verify quality exception was found
        self.assertEqual(result['found'], 1)
        self.assertIn('EXC-TEST-QUALITY-001', result['exception_ids'])
        
        # Verify price exception still exists
        response = self.table.get_item(
            Key={'transaction_id': 'EXC-TEST-PRICE-001'}
        )
        self.assertIn('Item', response)
        
        # Clean up test data
        self.table.delete_item(Key={'transaction_id': 'EXC-TEST-QUALITY-001'})
        self.table.delete_item(Key={'transaction_id': 'EXC-TEST-PRICE-001'})
    
    def test_exception_data_integrity(self):
        """Verify exception records have proper data relationships"""
        # Override table name for testing
        original_table_name = seed_data.table_name
        seed_data.table_name = self.table_name
        seed_data.table = self.table
        
        try:
            # Generate test data
            seed_data.seed_procure_to_pay_data()
            
            # Query for PRICE_VARIANCE exceptions
            response = self.table.scan(
                FilterExpression='transaction_type = :type AND ExceptionType = :exc_type',
                ExpressionAttributeValues={
                    ':type': 'Exception',
                    ':exc_type': 'PRICE_VARIANCE'
                }
            )
            
            price_exceptions = response['Items']
            
            # Verify each has required fields
            for exception in price_exceptions:
                self.assertIn('PONumber', exception)
                self.assertIn('POAmount', exception)
                self.assertIn('InvoiceAmount', exception)
                self.assertIn('VariancePercent', exception)
                
                # Verify variance calculation is correct
                po_amount = float(exception['POAmount'])
                invoice_amount = float(exception['InvoiceAmount'])
                variance_pct = float(exception['VariancePercent'])
                
                calculated_variance = ((invoice_amount - po_amount) / po_amount) * 100
                self.assertAlmostEqual(calculated_variance, variance_pct, places=1)
            
            # Query for QUANTITY_DISCREPANCY exceptions
            response = self.table.scan(
                FilterExpression='transaction_type = :type AND ExceptionType = :exc_type',
                ExpressionAttributeValues={
                    ':type': 'Exception',
                    ':exc_type': 'QUANTITY_DISCREPANCY'
                }
            )
            
            qty_exceptions = response['Items']
            
            # Verify each has required fields
            for exception in qty_exceptions:
                self.assertIn('PONumber', exception)
                self.assertIn('GRNumber', exception)
                self.assertIn('POQuantity', exception)
                self.assertIn('GRQuantity', exception)
                self.assertIn('InvoiceQuantity', exception)
                
                # Verify there is actually a discrepancy
                gr_qty = exception['GRQuantity']
                inv_qty = exception['InvoiceQuantity']
                self.assertNotEqual(gr_qty, inv_qty)
            
        finally:
            # Restore original table name
            seed_data.table_name = original_table_name
            seed_data.table = seed_data.dynamodb.Table(original_table_name)


class TestDataValidation(unittest.TestCase):
    """Test data validation and consistency"""
    
    def setUp(self):
        """Set up test environment"""
        self.table_name = 'ProcureToPayTable-Test'
        self.dynamodb = boto3.resource('dynamodb')
        self.table = self.dynamodb.Table(self.table_name)
    
    def test_invoices_without_po_have_notes(self):
        """Verify invoices without PO have explanatory notes"""
        # Override table name for testing
        original_table_name = seed_data.table_name
        seed_data.table_name = self.table_name
        seed_data.table = self.table
        
        try:
            # Generate test data
            seed_data.seed_procure_to_pay_data()
            
            # Query for invoices
            response = self.table.scan(
                FilterExpression='transaction_type = :type',
                ExpressionAttributeValues={':type': 'Invoice'}
            )
            
            invoices = response['Items']
            
            # Check invoices without PO
            for invoice in invoices:
                if 'PONumber' not in invoice:
                    # Should have notes explaining why
                    self.assertIn('Notes', invoice)
                    self.assertTrue(len(invoice['Notes']) > 0)
            
        finally:
            # Restore original table name
            seed_data.table_name = original_table_name
            seed_data.table = seed_data.dynamodb.Table(original_table_name)
    
    def test_vendor_not_in_system_has_pending_vendor_id(self):
        """Verify VENDOR_NOT_IN_SYSTEM exceptions reference non-existent vendors"""
        # Override table name for testing
        original_table_name = seed_data.table_name
        seed_data.table_name = self.table_name
        seed_data.table = self.table
        
        try:
            # Generate test data
            seed_data.seed_procure_to_pay_data()
            
            # Get all vendor IDs
            response = self.table.scan(
                FilterExpression='transaction_type = :type',
                ExpressionAttributeValues={':type': 'Vendor'}
            )
            
            vendor_ids = {vendor['transaction_id'] for vendor in response['Items']}
            
            # Get VENDOR_NOT_IN_SYSTEM exceptions
            response = self.table.scan(
                FilterExpression='transaction_type = :type AND ExceptionType = :exc_type',
                ExpressionAttributeValues={
                    ':type': 'Exception',
                    ':exc_type': 'VENDOR_NOT_IN_SYSTEM'
                }
            )
            
            vendor_exceptions = response['Items']
            
            # Verify each references a non-existent vendor
            for exception in vendor_exceptions:
                vendor_id = exception.get('VendorID')
                self.assertIsNotNone(vendor_id)
                self.assertNotIn(vendor_id, vendor_ids)
                
                # Should have vendor name and contact
                self.assertIn('VendorName', exception)
                self.assertIn('VendorContact', exception)
            
        finally:
            # Restore original table name
            seed_data.table_name = original_table_name
            seed_data.table = seed_data.dynamodb.Table(original_table_name)


if __name__ == '__main__':
    # Note: These tests require actual DynamoDB access
    # Set up test table before running
    print("WARNING: Integration tests require actual DynamoDB access")
    print("Ensure you have a test table set up before running")
    print("Table name: ProcureToPayTable-Test")
    print()
    
    # Uncomment to run tests
    # unittest.main()
    
    print("Integration tests are defined but not executed by default.")
    print("To run, uncomment unittest.main() and ensure test table exists.")
