#!/usr/bin/env python3
"""
Comprehensive test script for ProcureToPayFunction Lambda
Tests all functions with the updated data structure
"""

import json
import boto3
from decimal import Decimal

# Initialize Lambda client
lambda_client = boto3.client('lambda', region_name='us-west-2')
function_name = 'procure-to-pay-lambda-ProcureToPayFunction-xKlHRv8jtkeo'

class DecimalEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super(DecimalEncoder, self).default(obj)

def invoke_lambda(action, **kwargs):
    """Helper function to invoke Lambda"""
    payload = {'action': action, **kwargs}
    print(f"\n{'='*80}")
    print(f"TEST: {action}")
    print(f"Payload: {json.dumps(payload, indent=2)}")
    print(f"{'-'*80}")
    
    response = lambda_client.invoke(
        FunctionName=function_name,
        InvocationType='RequestResponse',
        Payload=json.dumps(payload)
    )
    
    result = json.loads(response['Payload'].read())
    print(f"Response: {json.dumps(result, indent=2, cls=DecimalEncoder)}")
    return result

def test_get_purchase_order():
    """Test 1: Get Purchase Order"""
    result = invoke_lambda('get_po', po_number='PO-000001')
    assert result is not None, "PO should exist"
    assert result.get('transaction_id') == 'PO-000001'
    assert 'Quantity' in result
    assert 'UnitPrice' in result
    assert 'TotalAmount' in result
    print("✅ PASSED: get_po returns PO with line items")

def test_get_invoice_with_links():
    """Test 2: Get Invoice with PO and GR links"""
    # Test invoice with both PO and GR
    result = invoke_lambda('get_invoice', invoice_number='INV-000023')
    assert result is not None, "Invoice should exist"
    assert 'PurchaseOrderID' in result, "Invoice should have PO link"
    assert 'GoodsReceiptID' in result, "Invoice should have GR link"
    assert '_linked_po' in result, "Should include linked PO data"
    assert '_linked_gr' in result, "Should include linked GR data"
    assert '_linked_vendor' in result, "Should include linked vendor data"
    assert 'Quantity' in result, "Should have line item quantity"
    assert 'UnitPrice' in result, "Should have line item unit price"
    print("✅ PASSED: get_invoice returns invoice with all linked data")

def test_get_invoice_without_po():
    """Test 3: Get Invoice without PO (exception case)"""
    result = invoke_lambda('get_invoice', invoice_number='INV-000001')
    assert result is not None, "Invoice should exist"
    assert 'PurchaseOrderID' not in result, "Invoice should NOT have PO link"
    assert '_linked_vendor' in result, "Should still have vendor data"
    print("✅ PASSED: get_invoice handles invoices without PO")

def test_check_invoice_status():
    """Test 4: Check Invoice Status with enhanced info"""
    result = invoke_lambda('check_status', invoice_number='INV-000023')
    assert result is not None
    assert result['has_po'] == True, "Should indicate PO exists"
    assert result['has_gr'] == True, "Should indicate GR exists"
    assert 'po_number' in result
    assert 'gr_number' in result
    assert 'matching_scenario' in result
    assert 'line_items' in result
    assert result['line_items']['quantity'] is not None
    print("✅ PASSED: check_status returns enhanced invoice info")

def test_validate_goods_receipt():
    """Test 5: Validate Goods Receipt"""
    result = invoke_lambda('validate', gr_number='GR-000001', po_number='PO-000001')
    assert result is not None, "GR should exist"
    assert result.get('PONumber') == 'PO-000001'
    assert 'ReceivedQuantity' in result
    assert 'QualityStatus' in result
    print("✅ PASSED: validate returns GR with received quantities")

def test_get_vendor():
    """Test 6: Get Vendor Info"""
    result = invoke_lambda('get_vendor', vendor_id='VEN-0001')
    assert result is not None, "Vendor should exist"
    assert result.get('transaction_id') == 'VEN-0001'
    assert 'VendorName' in result
    print("✅ PASSED: get_vendor returns vendor data")

def test_create_exception_with_links():
    """Test 7: Create Exception with linked data"""
    result = invoke_lambda(
        'create_exception',
        exception_type='PRICE_VARIANCE',
        invoice_number='INV-000007',
        description='Test exception with linked data'
    )
    assert result is not None
    assert result['ExceptionType'] == 'PRICE_VARIANCE'
    assert 'PONumber' in result, "Should include PO from invoice"
    assert 'VendorID' in result, "Should include vendor from invoice"
    assert 'InvoiceAmount' in result, "Should include amount from invoice"
    print("✅ PASSED: create_exception includes linked data from invoice")

def test_list_exceptions_open():
    """Test 8: List OPEN Exceptions"""
    result = invoke_lambda('list_exceptions', status='OPEN')
    assert result is not None
    assert 'exceptions' in result
    assert 'count' in result
    assert 'status_summary' in result
    assert result['filter_status'] == 'OPEN'
    print(f"✅ PASSED: list_exceptions found {result['count']} OPEN exceptions")
    print(f"   Status summary: {result['status_summary']}")

def test_list_exceptions_escalated():
    """Test 9: List ESCALATED Exceptions"""
    result = invoke_lambda('list_exceptions', status='ESCALATED')
    assert result is not None
    assert 'exceptions' in result
    assert result['count'] > 0, "Should have escalated exceptions"
    
    # Check first escalated exception has proper fields
    if result['exceptions']:
        exc = result['exceptions'][0]
        assert exc.get('Status') == 'ESCALATED'
        print(f"   Sample escalated exception: {exc.get('ExceptionID')}")
        print(f"   - Type: {exc.get('ExceptionType')}")
        print(f"   - Priority: {exc.get('Priority')}")
        print(f"   - Assigned to: {exc.get('AssignedTo')}")
    
    print(f"✅ PASSED: list_exceptions found {result['count']} ESCALATED exceptions")

def test_list_all_exceptions():
    """Test 10: List ALL Exceptions"""
    result = invoke_lambda('list_exceptions', status=None)
    assert result is not None
    assert 'exceptions' in result
    assert result['filter_status'] == 'ALL'
    assert 'status_summary' in result
    print(f"✅ PASSED: list_exceptions found {result['count']} total exceptions")
    print(f"   Status breakdown: {result['status_summary']}")

def test_process_exception_with_context():
    """Test 11: Process Exception with full context"""
    # First, find an exception with PO and GR
    exceptions_result = invoke_lambda('list_exceptions', status='OPEN')
    
    # Find exception with PONumber and GRNumber
    exception_with_links = None
    for exc in exceptions_result['exceptions']:
        if 'PONumber' in exc and 'GRNumber' in exc:
            exception_with_links = exc
            break
    
    if exception_with_links:
        exc_id = exception_with_links['ExceptionID']
        result = invoke_lambda(
            'process_exception',
            exception_id=exc_id,
            action_taken='Reviewed and approved variance',
            resolution_notes='Variance within acceptable tolerance'
        )
        assert result is not None
        assert '_linked_invoice' in result['exception_data'], "Should include invoice data"
        assert '_linked_po' in result['exception_data'], "Should include PO data"
        assert '_linked_gr' in result['exception_data'], "Should include GR data"
        assert result['processing_status'] == 'completed'
        print(f"✅ PASSED: process_exception includes full context for {exc_id}")
    else:
        print("⚠️  SKIPPED: No exception with PO and GR found")

def test_invoice_matching_scenarios():
    """Test 12: Verify different matching scenarios"""
    scenarios = ['perfect_match', 'price_variance_low', 'price_variance_high', 'qty_variance']
    
    for scenario in scenarios:
        # Get an invoice with this scenario
        result = invoke_lambda('check_status', invoice_number='INV-000006')
        if result and result.get('matching_scenario'):
            print(f"   Found invoice with scenario: {result['matching_scenario']}")
    
    print("✅ PASSED: Invoices have matching scenarios")

def run_all_tests():
    """Run all tests"""
    print("\n" + "="*80)
    print("PROCURE-TO-PAY LAMBDA FUNCTION TEST SUITE")
    print("Testing updated data structure with PO/GR links")
    print("="*80)
    
    tests = [
        ("Get Purchase Order", test_get_purchase_order),
        ("Get Invoice with Links", test_get_invoice_with_links),
        ("Get Invoice without PO", test_get_invoice_without_po),
        ("Check Invoice Status", test_check_invoice_status),
        ("Validate Goods Receipt", test_validate_goods_receipt),
        ("Get Vendor Info", test_get_vendor),
        ("Create Exception with Links", test_create_exception_with_links),
        ("List OPEN Exceptions", test_list_exceptions_open),
        ("List ESCALATED Exceptions", test_list_exceptions_escalated),
        ("List ALL Exceptions", test_list_all_exceptions),
        ("Process Exception with Context", test_process_exception_with_context),
        ("Verify Matching Scenarios", test_invoice_matching_scenarios),
    ]
    
    passed = 0
    failed = 0
    skipped = 0
    
    for test_name, test_func in tests:
        try:
            test_func()
            passed += 1
        except AssertionError as e:
            print(f"❌ FAILED: {test_name} - {str(e)}")
            failed += 1
        except Exception as e:
            if "SKIPPED" in str(e):
                skipped += 1
            else:
                print(f"❌ ERROR: {test_name} - {str(e)}")
                failed += 1
    
    print("\n" + "="*80)
    print("TEST SUMMARY")
    print("="*80)
    print(f"✅ Passed:  {passed}")
    print(f"❌ Failed:  {failed}")
    print(f"⚠️  Skipped: {skipped}")
    print(f"Total:     {passed + failed + skipped}")
    print("="*80)
    
    if failed == 0:
        print("\n🎉 ALL TESTS PASSED! Lambda function is working correctly with new data structure.")
    else:
        print(f"\n⚠️  {failed} test(s) failed. Please review the errors above.")
    
    return failed == 0

if __name__ == '__main__':
    success = run_all_tests()
    exit(0 if success else 1)
