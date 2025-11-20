"""
Unit tests for seed_data.py

Tests verify that:
1. QUALITY_MISMATCH is not in exception_types list
2. VENDOR_NOT_IN_SYSTEM is in exception_types list
3. Exception record structure is correct for each type
4. At least 3 examples of each key exception type are generated
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
from decimal import Decimal
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Mock boto3 before importing seed_data
sys.modules['boto3'] = MagicMock()

import seed_data


class TestExceptionTypes(unittest.TestCase):
    """Test exception type definitions"""
    
    def test_quality_mismatch_not_in_exception_types(self):
        """Verify QUALITY_MISMATCH is not in exception_types"""
        # Get exception types from the function
        with patch.object(seed_data, 'table') as mock_table:
            mock_table.put_item = Mock()
            
            # Call function to get exception_types
            exception_data = {
                'po_numbers': ['PO-000001'],
                'gr_numbers': ['GR-000001'],
                'vendor_ids': ['VEN-0001'],
                'invoices_with_po': ['INV-000001'],
                'invoices_without_po': ['INV-000002']
            }
            
            # We need to inspect the function to get exception_types
            # For now, we'll test by checking that no QUALITY_MISMATCH exceptions are created
            seed_data.create_exception_cases(['INV-000001', 'INV-000002'], exception_data)
            
            # Check all put_item calls
            for call in mock_table.put_item.call_args_list:
                item = call[1]['Item']
                if item.get('transaction_type') == 'Exception':
                    self.assertNotEqual(
                        item.get('ExceptionType'),
                        'QUALITY_MISMATCH',
                        "QUALITY_MISMATCH exception should not be created"
                    )
    
    def test_vendor_not_in_system_in_exception_types(self):
        """Verify VENDOR_NOT_IN_SYSTEM is in exception_types and exceptions are created"""
        with patch.object(seed_data, 'table') as mock_table:
            mock_table.put_item = Mock()
            
            exception_data = {
                'po_numbers': ['PO-000001'],
                'gr_numbers': ['GR-000001'],
                'vendor_ids': ['VEN-0001'],
                'invoices_with_po': ['INV-000001'],
                'invoices_without_po': ['INV-000002']
            }
            
            seed_data.create_exception_cases(['INV-000001', 'INV-000002'], exception_data)
            
            # Check that at least one VENDOR_NOT_IN_SYSTEM exception was created
            vendor_exceptions = [
                call[1]['Item'] for call in mock_table.put_item.call_args_list
                if call[1]['Item'].get('ExceptionType') == 'VENDOR_NOT_IN_SYSTEM'
            ]
            
            self.assertGreaterEqual(
                len(vendor_exceptions),
                3,
                "At least 3 VENDOR_NOT_IN_SYSTEM exceptions should be created"
            )


class TestExceptionGeneration(unittest.TestCase):
    """Test exception generation logic"""
    
    def test_missing_po_exceptions_generated(self):
        """Verify at least 3 MISSING_PO exceptions are created"""
        with patch.object(seed_data, 'table') as mock_table:
            mock_table.put_item = Mock()
            
            exception_data = {
                'po_numbers': ['PO-000001', 'PO-000002'],
                'gr_numbers': ['GR-000001', 'GR-000002'],
                'vendor_ids': ['VEN-0001', 'VEN-0002'],
                'invoices_with_po': ['INV-000001', 'INV-000002'],
                'invoices_without_po': ['INV-000003', 'INV-000004', 'INV-000005']
            }
            
            count = seed_data.create_exception_cases(
                ['INV-000001', 'INV-000002', 'INV-000003', 'INV-000004', 'INV-000005'],
                exception_data
            )
            
            # Check MISSING_PO exceptions
            missing_po_exceptions = [
                call[1]['Item'] for call in mock_table.put_item.call_args_list
                if call[1]['Item'].get('ExceptionType') == 'MISSING_PO'
            ]
            
            self.assertGreaterEqual(
                len(missing_po_exceptions),
                3,
                "At least 3 MISSING_PO exceptions should be created"
            )
    
    def test_price_variance_exceptions_generated(self):
        """Verify at least 3 PRICE_VARIANCE exceptions with different variances"""
        with patch.object(seed_data, 'table') as mock_table:
            mock_table.put_item = Mock()
            
            exception_data = {
                'po_numbers': ['PO-000001', 'PO-000002', 'PO-000003'],
                'gr_numbers': ['GR-000001'],
                'vendor_ids': ['VEN-0001'],
                'invoices_with_po': ['INV-000001', 'INV-000002', 'INV-000003'],
                'invoices_without_po': ['INV-000004']
            }
            
            seed_data.create_exception_cases(
                ['INV-000001', 'INV-000002', 'INV-000003', 'INV-000004'],
                exception_data
            )
            
            # Check PRICE_VARIANCE exceptions
            price_exceptions = [
                call[1]['Item'] for call in mock_table.put_item.call_args_list
                if call[1]['Item'].get('ExceptionType') == 'PRICE_VARIANCE'
            ]
            
            self.assertGreaterEqual(
                len(price_exceptions),
                3,
                "At least 3 PRICE_VARIANCE exceptions should be created"
            )
            
            # Verify variance percentages are present
            for exception in price_exceptions:
                self.assertIn('VariancePercent', exception)
                self.assertIn('POAmount', exception)
                self.assertIn('InvoiceAmount', exception)
    
    def test_quantity_discrepancy_exceptions_generated(self):
        """Verify at least 3 QUANTITY_DISCREPANCY exceptions"""
        with patch.object(seed_data, 'table') as mock_table:
            mock_table.put_item = Mock()
            
            exception_data = {
                'po_numbers': ['PO-000001', 'PO-000002', 'PO-000003'],
                'gr_numbers': ['GR-000001', 'GR-000002', 'GR-000003'],
                'vendor_ids': ['VEN-0001'],
                'invoices_with_po': ['INV-000001', 'INV-000002', 'INV-000003'],
                'invoices_without_po': []
            }
            
            seed_data.create_exception_cases(
                ['INV-000001', 'INV-000002', 'INV-000003'],
                exception_data
            )
            
            # Check QUANTITY_DISCREPANCY exceptions
            qty_exceptions = [
                call[1]['Item'] for call in mock_table.put_item.call_args_list
                if call[1]['Item'].get('ExceptionType') == 'QUANTITY_DISCREPANCY'
            ]
            
            self.assertGreaterEqual(
                len(qty_exceptions),
                3,
                "At least 3 QUANTITY_DISCREPANCY exceptions should be created"
            )
            
            # Verify quantity fields are present
            for exception in qty_exceptions:
                self.assertIn('POQuantity', exception)
                self.assertIn('GRQuantity', exception)
                self.assertIn('InvoiceQuantity', exception)


class TestExceptionRecordStructure(unittest.TestCase):
    """Test exception record structure"""
    
    def test_exception_record_has_required_fields(self):
        """Verify exception records have all required fields"""
        with patch.object(seed_data, 'table') as mock_table:
            mock_table.put_item = Mock()
            
            exception_data = {
                'po_numbers': ['PO-000001'],
                'gr_numbers': ['GR-000001'],
                'vendor_ids': ['VEN-0001'],
                'invoices_with_po': ['INV-000001'],
                'invoices_without_po': ['INV-000002']
            }
            
            seed_data.create_exception_cases(['INV-000001', 'INV-000002'], exception_data)
            
            # Check all exception records
            for call in mock_table.put_item.call_args_list:
                item = call[1]['Item']
                if item.get('transaction_type') == 'Exception':
                    # Required fields
                    self.assertIn('transaction_id', item)
                    self.assertIn('transaction_type', item)
                    self.assertIn('ExceptionID', item)
                    self.assertIn('InvoiceNumber', item)
                    self.assertIn('ExceptionType', item)
                    self.assertIn('Description', item)
                    self.assertIn('Status', item)
                    self.assertIn('Severity', item)
                    self.assertIn('CreatedDate', item)
                    self.assertIn('AssignedTo', item)
                    self.assertIn('Priority', item)
    
    def test_price_variance_has_type_specific_fields(self):
        """Verify PRICE_VARIANCE exceptions have type-specific fields"""
        with patch.object(seed_data, 'table') as mock_table:
            mock_table.put_item = Mock()
            
            exception_data = {
                'po_numbers': ['PO-000001'],
                'gr_numbers': ['GR-000001'],
                'vendor_ids': ['VEN-0001'],
                'invoices_with_po': ['INV-000001'],
                'invoices_without_po': []
            }
            
            seed_data.create_exception_cases(['INV-000001'], exception_data)
            
            # Find PRICE_VARIANCE exceptions
            price_exceptions = [
                call[1]['Item'] for call in mock_table.put_item.call_args_list
                if call[1]['Item'].get('ExceptionType') == 'PRICE_VARIANCE'
            ]
            
            for exception in price_exceptions:
                self.assertIn('POAmount', exception)
                self.assertIn('InvoiceAmount', exception)
                self.assertIn('VariancePercent', exception)
                self.assertIn('PONumber', exception)
    
    def test_vendor_not_in_system_has_type_specific_fields(self):
        """Verify VENDOR_NOT_IN_SYSTEM exceptions have type-specific fields"""
        with patch.object(seed_data, 'table') as mock_table:
            mock_table.put_item = Mock()
            
            exception_data = {
                'po_numbers': ['PO-000001'],
                'gr_numbers': ['GR-000001'],
                'vendor_ids': ['VEN-0001'],
                'invoices_with_po': ['INV-000001'],
                'invoices_without_po': []
            }
            
            seed_data.create_exception_cases(['INV-000001'], exception_data)
            
            # Find VENDOR_NOT_IN_SYSTEM exceptions
            vendor_exceptions = [
                call[1]['Item'] for call in mock_table.put_item.call_args_list
                if call[1]['Item'].get('ExceptionType') == 'VENDOR_NOT_IN_SYSTEM'
            ]
            
            for exception in vendor_exceptions:
                self.assertIn('VendorID', exception)
                self.assertIn('VendorName', exception)
                self.assertIn('VendorContact', exception)


class TestInvoiceGeneration(unittest.TestCase):
    """Test invoice generation with and without POs"""
    
    def test_invoices_without_po_generated(self):
        """Verify invoices without PO are created"""
        with patch.object(seed_data, 'table') as mock_table:
            mock_table.put_item = Mock()
            
            invoice_numbers, invoices_with_po, invoices_without_po = seed_data.create_invoices(
                ['PO-000001', 'PO-000002'],
                ['VEN-0001', 'VEN-0002']
            )
            
            # Check that we have invoices without PO
            self.assertGreaterEqual(
                len(invoices_without_po),
                3,
                "At least 3 invoices without PO should be created"
            )
            
            # Verify invoices without PO don't have PONumber field
            for call in mock_table.put_item.call_args_list:
                item = call[1]['Item']
                if item.get('transaction_type') == 'Invoice':
                    invoice_num = item['transaction_id']
                    if invoice_num in invoices_without_po:
                        self.assertNotIn('PONumber', item)
                        self.assertIn('Notes', item)


if __name__ == '__main__':
    unittest.main()
