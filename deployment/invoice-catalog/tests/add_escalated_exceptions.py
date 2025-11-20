"""
Add 10 ESCALATED Exceptions to DynamoDB

This script adds 10 new ESCALATED status exceptions with various categories
to the existing ProcureToPayTable for testing purposes.
"""

import boto3
import random
from datetime import datetime, timedelta
from decimal import Decimal

dynamodb = boto3.resource('dynamodb')
table_name = 'ProcureToPayTable'
table = dynamodb.Table(table_name)

def generate_timestamp(days_ago=0):
    return (datetime.now() - timedelta(days=days_ago)).isoformat()

def get_existing_invoices_and_pos():
    """Fetch existing invoices and POs from DynamoDB"""
    invoices = []
    pos = []
    grs = []
    
    # Scan for invoices
    response = table.scan(
        FilterExpression='transaction_type = :tt',
        ExpressionAttributeValues={':tt': 'Invoice'}
    )
    invoices = response.get('Items', [])
    
    # Scan for POs
    response = table.scan(
        FilterExpression='transaction_type = :tt',
        ExpressionAttributeValues={':tt': 'PurchaseOrder'}
    )
    pos = response.get('Items', [])
    
    # Scan for GRs
    response = table.scan(
        FilterExpression='transaction_type = :tt',
        ExpressionAttributeValues={':tt': 'GoodsReceipt'}
    )
    grs = response.get('Items', [])
    
    return invoices, pos, grs

def create_escalated_exceptions():
    """Create 10 ESCALATED exceptions with different categories"""
    
    print("Fetching existing data from DynamoDB...")
    invoices, pos, grs = get_existing_invoices_and_pos()
    
    if not invoices:
        print("ERROR: No invoices found in the database. Please run seed_data.py first.")
        return
    
    print(f"Found {len(invoices)} invoices, {len(pos)} POs, {len(grs)} GRs")
    
    # Define 10 ESCALATED exceptions with different categories
    escalated_exceptions = [
        {
            'type': 'QUANTITY_DISCREPANCY',
            'description': 'Invoice quantity 35% higher than goods receipt - vendor claims additional shipment',
            'severity': 'CRITICAL',
            'priority': 'URGENT',
            'escalation_reason': 'Vendor dispute requires management intervention - high financial impact',
            'assigned_to': 'Senior Management',
            'needs_gr': True
        },
        {
            'type': 'PRICE_VARIANCE',
            'description': 'Unit price 28% above contracted rate - vendor claims market price adjustment',
            'severity': 'CRITICAL',
            'priority': 'URGENT',
            'escalation_reason': 'Unresolved for over 45 days - contract terms dispute',
            'assigned_to': 'Procurement Director',
            'needs_gr': False
        },
        {
            'type': 'DUPLICATE_INVOICE',
            'description': 'Third submission of same invoice - vendor insists payment not received',
            'severity': 'HIGH',
            'priority': 'HIGH',
            'escalation_reason': 'Repeated occurrence with same vendor - potential fraud investigation needed',
            'assigned_to': 'Finance Director',
            'needs_gr': False
        },
        {
            'type': 'MISSING_PO',
            'description': 'Emergency procurement without authorization - department head approval required',
            'severity': 'HIGH',
            'priority': 'HIGH',
            'escalation_reason': 'Policy violation - requires executive approval for retroactive PO',
            'assigned_to': 'CFO Office',
            'needs_gr': False
        },
        {
            'type': 'QUANTITY_DISCREPANCY',
            'description': 'Partial delivery invoiced as complete - 40% shortage in received goods',
            'severity': 'CRITICAL',
            'priority': 'URGENT',
            'escalation_reason': 'Supply chain disruption - critical materials shortage affecting production',
            'assigned_to': 'Operations VP',
            'needs_gr': True
        },
        {
            'type': 'PRICE_VARIANCE',
            'description': 'Currency exchange rate discrepancy - 18% variance from agreed terms',
            'severity': 'HIGH',
            'priority': 'HIGH',
            'escalation_reason': 'International vendor dispute - legal review required',
            'assigned_to': 'Legal & Finance',
            'needs_gr': False
        },
        {
            'type': 'APPROVAL_REQUIRED',
            'description': 'Invoice exceeds budget allocation by $50K - requires board approval',
            'severity': 'CRITICAL',
            'priority': 'URGENT',
            'escalation_reason': 'Budget overrun - capital expenditure approval needed',
            'assigned_to': 'Board of Directors',
            'needs_gr': False
        },
        {
            'type': 'VENDOR_NOT_IN_SYSTEM',
            'description': 'Critical supplier not registered - immediate onboarding required for ongoing project',
            'severity': 'HIGH',
            'priority': 'URGENT',
            'escalation_reason': 'Project timeline at risk - expedited vendor registration needed',
            'assigned_to': 'Procurement VP',
            'needs_gr': False
        },
        {
            'type': 'QUANTITY_DISCREPANCY',
            'description': 'Quality rejection not reflected in invoice - 25% of goods failed inspection',
            'severity': 'HIGH',
            'priority': 'HIGH',
            'escalation_reason': 'Quality control issue - vendor refuses credit note',
            'assigned_to': 'Quality Assurance Manager',
            'needs_gr': True
        },
        {
            'type': 'DUPLICATE_INVOICE',
            'description': 'System detected duplicate across multiple POs - complex consolidation issue',
            'severity': 'MEDIUM',
            'priority': 'HIGH',
            'escalation_reason': 'Complex multi-PO scenario - requires detailed reconciliation',
            'assigned_to': 'Senior Accountant',
            'needs_gr': False
        }
    ]
    
    exception_counter = 0
    
    for exc_config in escalated_exceptions:
        exception_counter += 1
        case_id = f"EXC-{datetime.now().strftime('%Y%m%d')}E{str(exception_counter).zfill(3)}"
        
        # Select appropriate invoice based on exception type
        if exc_config['needs_gr']:
            # Find invoices with GR
            invoices_with_gr = [inv for inv in invoices if inv.get('GoodsReceiptID')]
            if invoices_with_gr:
                selected_invoice = random.choice(invoices_with_gr)
            else:
                selected_invoice = random.choice(invoices)
        else:
            selected_invoice = random.choice(invoices)
        
        invoice_number = selected_invoice['transaction_id']
        po_number = selected_invoice.get('PurchaseOrderID')
        gr_number = selected_invoice.get('GoodsReceiptID')
        vendor_id = selected_invoice.get('VendorID')
        invoice_amount = selected_invoice.get('InvoiceAmount')
        
        # Build exception record
        exception_record = {
            'transaction_id': case_id,
            'transaction_type': 'Exception',
            'ExceptionID': case_id,
            'InvoiceNumber': invoice_number,
            'ExceptionType': exc_config['type'],
            'Description': exc_config['description'],
            'Status': 'ESCALATED',
            'Severity': exc_config['severity'],
            'Priority': exc_config['priority'],
            'CreatedDate': generate_timestamp(random.randint(45, 90)),  # Old exceptions
            'EscalatedDate': generate_timestamp(random.randint(1, 7)),   # Recently escalated
            'AssignedTo': exc_config['assigned_to'],
            'EscalationReason': exc_config['escalation_reason'],
            'VendorID': vendor_id,
            'InvoiceAmount': invoice_amount
        }
        
        # Add PO reference if available
        if po_number:
            exception_record['PONumber'] = po_number
            
            # Find PO data for additional context
            po_data = next((po for po in pos if po['transaction_id'] == po_number), None)
            if po_data and exc_config['type'] in ['PRICE_VARIANCE', 'QUANTITY_DISCREPANCY']:
                exception_record['POAmount'] = po_data.get('TotalAmount')
                if exc_config['type'] == 'QUANTITY_DISCREPANCY':
                    exception_record['POQuantity'] = po_data.get('Quantity')
        
        # Add GR reference if available
        if gr_number:
            exception_record['GRNumber'] = gr_number
            
            # Find GR data for additional context
            gr_data = next((gr for gr in grs if gr['transaction_id'] == gr_number), None)
            if gr_data and exc_config['type'] == 'QUANTITY_DISCREPANCY':
                exception_record['GRQuantity'] = gr_data.get('ReceivedQuantity')
                exception_record['InvoiceQuantity'] = selected_invoice.get('Quantity')
        
        # Add type-specific fields
        if exc_config['type'] == 'PRICE_VARIANCE':
            if po_number and 'POAmount' in exception_record:
                po_amount = exception_record['POAmount']
                if po_amount and invoice_amount:
                    variance_pct = int(((invoice_amount / po_amount) - 1) * 100)
                    exception_record['VariancePercent'] = Decimal(str(variance_pct))
        
        elif exc_config['type'] == 'VENDOR_NOT_IN_SYSTEM':
            # Add fake vendor details
            exception_record['VendorName'] = f'Escalated Vendor {exception_counter}'
            exception_record['VendorContact'] = f'urgent{exception_counter}@escalated-vendor.com'
        
        # Write to DynamoDB
        table.put_item(Item=exception_record)
        
        print(f"✓ Created ESCALATED Exception: {case_id}")
        print(f"  Type: {exc_config['type']}")
        print(f"  Invoice: {invoice_number}")
        if po_number:
            print(f"  PO: {po_number}")
        if gr_number:
            print(f"  GR: {gr_number}")
        print(f"  Priority: {exc_config['priority']} | Severity: {exc_config['severity']}")
        print(f"  Assigned To: {exc_config['assigned_to']}")
        print(f"  Reason: {exc_config['escalation_reason']}")
        print()
    
    print("=" * 80)
    print(f"✓ Successfully created {exception_counter} ESCALATED exceptions")
    print("=" * 80)

if __name__ == "__main__":
    print("=" * 80)
    print("Adding 10 ESCALATED Exceptions to DynamoDB")
    print("=" * 80)
    print()
    create_escalated_exceptions()
