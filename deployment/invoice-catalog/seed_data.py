"""
Procure-to-Pay Data Seeding Script

This script generates synthetic test data for the P2P (Procure-to-Pay) system,
including vendors, purchase orders, goods receipts, invoices, and exception cases.

Key Features:
- ALL invoices are linked to purchase orders via PurchaseOrderID field (except 5 for exception testing)
- 50% of invoices are linked to goods receipts via GoodsReceiptID field (for 3-way matching)
- Invoices include line-item details (Quantity, UnitPrice, ItemDescription, Category)
- Multiple matching scenarios: perfect matches, price variances, quantity discrepancies

Invoice Matching Scenarios:
- Perfect Match (40%): Invoice matches PO exactly - auto-approvable
- Price Variance Low (20%): 2-5% price difference - within tolerance
- Price Variance High (20%): 10-25% price difference - requires approval
- Quantity Variance (20%): Quantity differs from PO/GR - requires review

Exception Types Generated:
- MISSING_PO: Invoices without corresponding purchase orders (5 examples)
- PRICE_VARIANCE: Invoice amounts that differ from PO amounts (4+ examples with 5%, 10%, 15%, 25% variances)
- QUANTITY_DISCREPANCY: Invoice quantities that don't match goods receipt quantities (4+ examples)
- VENDOR_NOT_IN_SYSTEM: Invoices from unregistered vendors (4+ examples)
- DUPLICATE_INVOICE: Multiple invoices for the same delivery (4 examples)

Data Generated:
- 10 Vendors
- 15 Purchase Orders
- 12 Goods Receipts (linked to POs)
- 30 Invoices (25 linked to POs, 5 without POs, ~15 linked to GRs)
- 20+ Exception cases

Usage:
    python seed_data.py

Requirements:
    - boto3
    - AWS credentials configured
    - DynamoDB table 'ProcureToPayTable' must exist
"""

import boto3
import uuid
import random
from datetime import datetime, timedelta
from decimal import Decimal

dynamodb = boto3.resource('dynamodb')
table_name = 'ProcureToPayTable'
table = dynamodb.Table(table_name)

# Vendor data
vendors = [
    {'name': 'TechSupply Corp', 'contact': 'orders@techsupply.com', 'payment_terms': 'NET30'},
    {'name': 'Office Solutions Ltd', 'contact': 'billing@officesolutions.com', 'payment_terms': 'NET45'},
    {'name': 'Industrial Equipment Inc', 'contact': 'sales@industrial-eq.com', 'payment_terms': 'NET15'},
    {'name': 'Global Manufacturing', 'contact': 'invoices@globalmfg.com', 'payment_terms': 'NET30'},
    {'name': 'Premium Parts Co', 'contact': 'accounts@premiumparts.com', 'payment_terms': 'NET60'},
    {'name': 'Swift Logistics', 'contact': 'billing@swiftlogistics.com', 'payment_terms': 'NET30'},
    {'name': 'Quality Components', 'contact': 'finance@qualitycomp.com', 'payment_terms': 'NET45'},
    {'name': 'Reliable Suppliers', 'contact': 'orders@reliable.com', 'payment_terms': 'NET30'},
    {'name': 'Advanced Materials', 'contact': 'billing@advmaterials.com', 'payment_terms': 'NET15'},
    {'name': 'Express Services', 'contact': 'accounts@express.com', 'payment_terms': 'NET30'}
]

# Product categories and items
products = [
    {'category': 'Electronics', 'items': ['Laptops', 'Monitors', 'Keyboards', 'Mice', 'Cables', 'Printers']},
    {'category': 'Office Supplies', 'items': ['Paper', 'Pens', 'Folders', 'Staplers', 'Notebooks', 'Toner']},
    {'category': 'Furniture', 'items': ['Desks', 'Chairs', 'Filing Cabinets', 'Bookcases', 'Tables', 'Lamps']},
    {'category': 'Industrial', 'items': ['Machinery Parts', 'Tools', 'Safety Equipment', 'Lubricants', 'Filters', 'Bearings']},
    {'category': 'Software', 'items': ['Licenses', 'Subscriptions', 'Support Services', 'Training', 'Consulting', 'Maintenance']}
]

def generate_timestamp(days_ago=0):
    return (datetime.now() - timedelta(days=days_ago)).isoformat()

def create_vendors():
    """Create vendor records"""
    vendor_ids = []
    for i, vendor in enumerate(vendors):
        vendor_id = f"VEN-{str(i+1).zfill(4)}"
        vendor_record = {
            'transaction_id': vendor_id,
            'transaction_type': 'Vendor',
            'VendorName': vendor['name'],
            'ContactEmail': vendor['contact'],
            'PaymentTerms': vendor['payment_terms'],
            'Status': 'ACTIVE',
            'CreatedDate': generate_timestamp(random.randint(30, 365))
        }
        table.put_item(Item=vendor_record)
        vendor_ids.append(vendor_id)
        print(f"Created vendor: {vendor['name']}")
    return vendor_ids

def create_purchase_orders(vendor_ids):
    """
    Create purchase order records and return PO data map.
    
    Returns:
        Tuple of (po_numbers, po_data_map) where po_data_map contains PO details
    """
    po_numbers = []
    po_data_map = {}
    
    for i in range(15):
        po_number = f"PO-{str(i+1).zfill(6)}"
        vendor_id = random.choice(vendor_ids)
        category = random.choice(products)
        item = random.choice(category['items'])
        quantity = random.randint(10, 100)
        unit_price = Decimal(str(round(random.uniform(10, 1000), 2)))
        total_amount = quantity * unit_price
        
        po_record = {
            'transaction_id': po_number,
            'transaction_type': 'PurchaseOrder',
            'VendorID': vendor_id,
            'ItemDescription': item,
            'Category': category['category'],
            'Quantity': quantity,
            'UnitPrice': unit_price,
            'TotalAmount': total_amount,
            'Status': random.choice(['OPEN', 'PARTIALLY_RECEIVED', 'CLOSED']),
            'CreatedDate': generate_timestamp(random.randint(1, 60)),
            'DeliveryDate': generate_timestamp(-random.randint(1, 30))
        }
        table.put_item(Item=po_record)
        po_numbers.append(po_number)
        
        # Store PO data for invoice creation
        po_data_map[po_number] = {
            'vendor_id': vendor_id,
            'item_description': item,
            'category': category['category'],
            'quantity': quantity,
            'unit_price': unit_price,
            'total_amount': total_amount
        }
        
        print(f"Created PO: {po_number} for {item} (Qty: {quantity}, Total: ${total_amount})")
    
    return po_numbers, po_data_map

def create_goods_receipts(po_numbers, po_data_map):
    """
    Create goods receipt records and return GR data map.
    
    Args:
        po_numbers: List of purchase order numbers
        po_data_map: Dict mapping PO numbers to their data
    
    Returns:
        Tuple of (gr_numbers, gr_data_map) where gr_data_map contains GR details
    """
    gr_numbers = []
    gr_data_map = {}
    
    for i, po_number in enumerate(po_numbers[:12]):  # Create GRs for most POs
        gr_number = f"GR-{str(i+1).zfill(6)}"
        po_data = po_data_map[po_number]
        
        # Vary received quantity (80-100% of ordered quantity)
        variance_ratio = random.uniform(0.8, 1.0)
        received_qty = int(po_data['quantity'] * variance_ratio)
        
        gr_record = {
            'transaction_id': gr_number,
            'transaction_type': 'GoodsReceipt',
            'PONumber': po_number,
            'ReceivedQuantity': received_qty,
            'ReceivedDate': generate_timestamp(random.randint(1, 30)),
            'QualityStatus': random.choice(['PASSED', 'PASSED', 'PASSED', 'FAILED', 'PENDING']),  # Mostly PASSED
            'ReceivedBy': random.choice(['John Smith', 'Sarah Johnson', 'Mike Wilson', 'Lisa Brown']),
            'Notes': random.choice(['Good condition', 'Minor packaging damage', 'All items accounted for', 'Quality inspection pending'])
        }
        table.put_item(Item=gr_record)
        gr_numbers.append(gr_number)
        
        # Store GR data for invoice creation
        gr_data_map[po_number] = {
            'gr_number': gr_number,
            'received_quantity': received_qty,
            'quality_status': gr_record['QualityStatus']
        }
        
        print(f"Created GR: {gr_number} for PO: {po_number} (Received: {received_qty}/{po_data['quantity']})")
    
    return gr_numbers, gr_data_map

def create_invoices(po_numbers, vendor_ids, po_data_map, gr_data_map):
    """
    Create invoice records with proper linkages to POs and GRs.
    
    Args:
        po_numbers: List of purchase order numbers
        vendor_ids: List of vendor IDs
        po_data_map: Dict mapping PO numbers to their data (quantity, amount, vendor, etc.)
        gr_data_map: Dict mapping PO numbers to their GR data (received quantity, etc.)
    
    Returns:
        Tuple of (invoice_numbers, invoices_with_po, invoices_without_po, invoices_with_gr)
    """
    invoice_numbers = []
    invoices_with_po = []
    invoices_without_po = []
    invoices_with_gr = []
    invoice_data_map = {}  # Store invoice data for exception creation
    
    # Create 30 invoices total (increased from 20)
    for i in range(30):
        invoice_number = f"INV-{str(i+1).zfill(6)}"
        
        # First 5 invoices without PO for MISSING_PO exceptions
        if i < 5:
            po_number = None
            vendor_id = random.choice(vendor_ids)
            invoice_amount = Decimal(str(round(random.uniform(100, 5000), 2)))
            quantity = random.randint(1, 50)
            unit_price = invoice_amount / quantity
            
            invoice_record = {
                'transaction_id': invoice_number,
                'transaction_type': 'Invoice',
                'VendorID': vendor_id,
                'InvoiceAmount': invoice_amount,
                'InvoiceDate': generate_timestamp(random.randint(1, 45)),
                'DueDate': generate_timestamp(-random.randint(1, 30)),
                'Status': 'PENDING',
                'PaymentTerms': random.choice(['NET30', 'NET45', 'NET15', 'NET60']),
                'Description': random.choice([
                    'Emergency purchase - PO pending',
                    'Urgent delivery - retroactive PO needed',
                    'Vendor submitted invoice before PO creation'
                ]),
                'Quantity': quantity,
                'UnitPrice': unit_price,
                'Notes': 'Invoice received without PO reference'
            }
            invoices_without_po.append(invoice_number)
            
        else:
            # Link to existing PO
            po_number = random.choice(po_numbers)
            po_data = po_data_map[po_number]
            
            # Determine if this invoice should have a GR link (50% of invoices with PO)
            has_gr = (i % 2 == 0) and (po_number in gr_data_map)
            
            # Get vendor from PO
            vendor_id = po_data['vendor_id']
            
            # Create matching scenarios
            scenario = random.choice([
                'perfect_match',      # 40% - Perfect match
                'perfect_match',
                'perfect_match',
                'perfect_match',
                'price_variance_low', # 20% - Small price variance (within tolerance)
                'price_variance_low',
                'price_variance_high',# 20% - Large price variance (outside tolerance)
                'price_variance_high',
                'qty_variance',       # 20% - Quantity variance
                'qty_variance'
            ])
            
            if scenario == 'perfect_match':
                # Perfect match - invoice matches PO exactly
                quantity = po_data['quantity']
                unit_price = po_data['unit_price']
                invoice_amount = po_data['total_amount']
                status = random.choice(['APPROVED', 'PAID'])
                notes = 'Perfect match with PO'
                
            elif scenario == 'price_variance_low':
                # Small price variance (2-5%)
                quantity = po_data['quantity']
                variance = Decimal(str(random.uniform(1.02, 1.05)))
                unit_price = po_data['unit_price'] * variance
                invoice_amount = quantity * unit_price
                status = 'PENDING'
                variance_pct = int((variance - 1) * 100)
                notes = f'Price variance: {variance_pct}% above PO price'
                
            elif scenario == 'price_variance_high':
                # Large price variance (10-25%)
                quantity = po_data['quantity']
                variance = Decimal(str(random.uniform(1.10, 1.25)))
                unit_price = po_data['unit_price'] * variance
                invoice_amount = quantity * unit_price
                status = 'DISPUTED'
                variance_pct = int((variance - 1) * 100)
                notes = f'Significant price variance: {variance_pct}% above PO price'
                
            else:  # qty_variance
                # Quantity variance
                if has_gr:
                    # Use GR quantity if available
                    gr_data = gr_data_map[po_number]
                    quantity = gr_data['received_quantity']
                else:
                    # Random variance from PO quantity
                    variance_ratio = random.uniform(0.8, 1.2)
                    quantity = int(po_data['quantity'] * variance_ratio)
                
                unit_price = po_data['unit_price']
                invoice_amount = quantity * unit_price
                status = 'PENDING' if quantity != po_data['quantity'] else 'APPROVED'
                notes = f'Quantity variance: Invoiced {quantity} vs PO {po_data["quantity"]}'
            
            invoice_record = {
                'transaction_id': invoice_number,
                'transaction_type': 'Invoice',
                'PurchaseOrderID': po_number,  # KEY FIELD: Link to PO
                'VendorID': vendor_id,
                'InvoiceAmount': invoice_amount,
                'Quantity': quantity,
                'UnitPrice': unit_price,
                'ItemDescription': po_data['item_description'],
                'Category': po_data['category'],
                'InvoiceDate': generate_timestamp(random.randint(1, 45)),
                'DueDate': generate_timestamp(-random.randint(1, 30)),
                'Status': status,
                'PaymentTerms': random.choice(['NET30', 'NET45', 'NET15', 'NET60']),
                'Description': f"Invoice for {po_data['item_description']}",
                'Notes': notes,
                'MatchingScenario': scenario
            }
            
            # Add GR reference if applicable
            if has_gr:
                gr_data = gr_data_map[po_number]
                invoice_record['GoodsReceiptID'] = gr_data['gr_number']
                invoices_with_gr.append(invoice_number)
            
            invoices_with_po.append(invoice_number)
        
        table.put_item(Item=invoice_record)
        invoice_numbers.append(invoice_number)
        
        # Store invoice data for exception creation
        invoice_data_map[invoice_number] = {
            'po_number': po_number,
            'gr_number': invoice_record.get('GoodsReceiptID'),
            'vendor_id': vendor_id,
            'amount': invoice_amount,
            'quantity': quantity,
            'unit_price': unit_price,
            'status': invoice_record['Status'],
            'scenario': invoice_record.get('MatchingScenario', 'no_po')
        }
        
        if po_number:
            gr_status = " + GR" if invoice_number in invoices_with_gr else ""
            print(f"Created Invoice: {invoice_number} -> PO: {po_number}{gr_status} ({invoice_record.get('MatchingScenario', 'no_po')})")
        else:
            print(f"Created Invoice: {invoice_number} (No PO)")
    
    return invoice_numbers, invoices_with_po, invoices_without_po, invoices_with_gr, invoice_data_map

def create_exception_cases(invoice_numbers, exception_data, invoice_data_map):
    """
    Create exception cases for various invoice processing scenarios.
    
    Generates realistic exception data for testing the P2P exception handling workflow.
    Each exception type has specific data requirements and realistic variance ranges.
    Uses actual invoice data to create meaningful exceptions with proper PO/GR linkages.
    
    Args:
        invoice_numbers: List of all invoice numbers
        exception_data: Dict containing:
            - po_numbers: List of purchase order numbers
            - gr_numbers: List of goods receipt numbers
            - vendor_ids: List of vendor IDs
            - invoices_with_po: List of invoices that have PO references
            - invoices_without_po: List of invoices without PO references
            - invoices_with_gr: List of invoices with GR references
            - po_data_map: Dict mapping PO numbers to their data
            - gr_data_map: Dict mapping PO numbers to their GR data
        invoice_data_map: Dict mapping invoice numbers to their data (PO, GR, amounts, etc.)
    
    Returns:
        int: Total count of exceptions created
    """
    exception_types = [
        {
            'type': 'PRICE_VARIANCE',
            'descriptions': [
                'Invoice amount exceeds PO amount by 15%',
                'Unit price differs from contracted rate',
                'Unexpected price increase without approval',
                'Currency conversion discrepancy'
            ]
        },
        {
            'type': 'QUANTITY_DISCREPANCY',
            'descriptions': [
                'Invoice quantity exceeds goods receipt quantity',
                'Partial delivery invoiced as full delivery',
                'Over-billing for received quantities',
                'Missing items in delivery but invoiced'
            ]
        },
        {
            'type': 'DUPLICATE_INVOICE',
            'descriptions': [
                'Duplicate invoice detected for same PO',
                'Multiple invoices for single delivery',
                'Previously paid invoice resubmitted',
                'System detected potential duplicate'
            ]
        },
        {
            'type': 'MISSING_PO',
            'descriptions': [
                'Invoice received without corresponding PO',
                'PO number not found in system',
                'Unauthorized purchase invoice',
                'Emergency purchase without proper PO'
            ]
        },
        {
            'type': 'VENDOR_NOT_IN_SYSTEM',
            'descriptions': [
                'Vendor ID not found in vendor master',
                'New vendor pending registration',
                'Vendor record not yet created in ERP',
                'Invoice from unregistered vendor'
            ]
        },
        {
            'type': 'APPROVAL_REQUIRED',
            'descriptions': [
                'Invoice amount exceeds approval threshold',
                'New vendor requires additional verification',
                'Budget allocation needs confirmation',
                'Department head approval pending'
            ]
        }
    ]
    
    exception_counter = 0
    
    # Create MISSING_PO exceptions (at least 3, all OPEN status with varied priorities)
    missing_po_configs = [
        ('URGENT', 'CRITICAL'),
        ('HIGH', 'HIGH'),
        ('MEDIUM', 'MEDIUM'),
        ('LOW', 'LOW')
    ]
    
    for i, (priority, severity) in enumerate(missing_po_configs):
        if i < len(exception_data['invoices_without_po']):
            invoice_number = exception_data['invoices_without_po'][i]
        else:
            invoice_number = random.choice(invoice_numbers)
        
        exception_counter += 1
        case_id = f"EXC-{datetime.now().strftime('%Y%m%d')}{str(exception_counter).zfill(3)}"
        exception_type_data = [et for et in exception_types if et['type'] == 'MISSING_PO'][0]
        
        # Get invoice data
        inv_data = invoice_data_map.get(invoice_number, {})
        
        exception_record = {
            'transaction_id': case_id,
            'transaction_type': 'Exception',
            'ExceptionID': case_id,
            'InvoiceNumber': invoice_number,
            'ExceptionType': 'MISSING_PO',
            'Description': random.choice(exception_type_data['descriptions']),
            'Status': 'OPEN',
            'Severity': severity,
            'CreatedDate': generate_timestamp(random.randint(1, 15)),
            'AssignedTo': 'Finance Team',
            'Priority': priority,
            'InvoiceAmount': inv_data.get('amount'),
            'VendorID': inv_data.get('vendor_id')
        }
        table.put_item(Item=exception_record)
        print(f"Created Exception: {case_id} - MISSING_PO (INV: {invoice_number}, Priority: {priority})")
    
    # Create PRICE_VARIANCE exceptions using actual invoices with price_variance scenarios
    # Find invoices with price variance scenarios
    price_variance_invoices = [inv for inv, data in invoice_data_map.items() 
                               if 'price_variance' in data.get('scenario', '')]
    
    for i, invoice_number in enumerate(price_variance_invoices[:4]):  # Use first 4
        exception_counter += 1
        case_id = f"EXC-{datetime.now().strftime('%Y%m%d')}{str(exception_counter).zfill(3)}"
        exception_type_data = [et for et in exception_types if et['type'] == 'PRICE_VARIANCE'][0]
        
        # Get actual invoice data
        inv_data = invoice_data_map[invoice_number]
        po_number = inv_data['po_number']
        po_data = exception_data['po_data_map'][po_number]
        
        # Calculate actual variance
        po_amount = po_data['total_amount']
        invoice_amount = inv_data['amount']
        variance_pct = int(((invoice_amount / po_amount) - 1) * 100)
        
        # Determine priority based on variance
        if variance_pct >= 20:
            priority, severity = 'URGENT', 'CRITICAL'
        elif variance_pct >= 10:
            priority, severity = 'HIGH', 'HIGH'
        elif variance_pct >= 5:
            priority, severity = 'MEDIUM', 'MEDIUM'
        else:
            priority, severity = 'LOW', 'LOW'
        
        exception_record = {
            'transaction_id': case_id,
            'transaction_type': 'Exception',
            'ExceptionID': case_id,
            'InvoiceNumber': invoice_number,
            'PONumber': po_number,
            'ExceptionType': 'PRICE_VARIANCE',
            'Description': f'Invoice amount exceeds PO amount by {variance_pct}%',
            'Status': 'OPEN',
            'Severity': severity,
            'CreatedDate': generate_timestamp(random.randint(1, 20)),
            'AssignedTo': 'Finance Team',
            'Priority': priority,
            'POAmount': po_amount,
            'InvoiceAmount': invoice_amount,
            'VariancePercent': Decimal(str(variance_pct)),
            'VendorID': inv_data['vendor_id']
        }
        table.put_item(Item=exception_record)
        print(f"Created Exception: {case_id} - PRICE_VARIANCE (INV: {invoice_number}, PO: {po_number}, {variance_pct}%, Priority: {priority})")
    
    # Create QUANTITY_DISCREPANCY exceptions using actual invoices with GR links
    # Find invoices with quantity variance or that have GR links
    qty_variance_invoices = [inv for inv, data in invoice_data_map.items() 
                             if data.get('gr_number') and data.get('scenario') == 'qty_variance']
    
    for i, invoice_number in enumerate(qty_variance_invoices[:4]):  # Use first 4
        exception_counter += 1
        case_id = f"EXC-{datetime.now().strftime('%Y%m%d')}{str(exception_counter).zfill(3)}"
        exception_type_data = [et for et in exception_types if et['type'] == 'QUANTITY_DISCREPANCY'][0]
        
        # Get actual invoice, PO, and GR data
        inv_data = invoice_data_map[invoice_number]
        po_number = inv_data['po_number']
        gr_number = inv_data['gr_number']
        po_data = exception_data['po_data_map'][po_number]
        gr_data = exception_data['gr_data_map'][po_number]
        
        # Get actual quantities
        po_quantity = po_data['quantity']
        gr_quantity = gr_data['received_quantity']
        invoice_quantity = inv_data['quantity']
        
        # Calculate discrepancy (invoice vs GR)
        if gr_quantity > 0:
            discrepancy_pct = int(abs((invoice_quantity - gr_quantity) / gr_quantity) * 100)
        else:
            discrepancy_pct = 100
        
        # Determine priority based on discrepancy
        if discrepancy_pct >= 30:
            priority, severity = 'URGENT', 'CRITICAL'
        elif discrepancy_pct >= 20:
            priority, severity = 'HIGH', 'HIGH'
        elif discrepancy_pct >= 10:
            priority, severity = 'MEDIUM', 'MEDIUM'
        else:
            priority, severity = 'LOW', 'LOW'
        
        exception_record = {
            'transaction_id': case_id,
            'transaction_type': 'Exception',
            'ExceptionID': case_id,
            'InvoiceNumber': invoice_number,
            'PONumber': po_number,
            'GRNumber': gr_number,
            'ExceptionType': 'QUANTITY_DISCREPANCY',
            'Description': f'Invoice quantity differs from goods receipt by {discrepancy_pct}%',
            'Status': 'OPEN',
            'Severity': severity,
            'CreatedDate': generate_timestamp(random.randint(1, 20)),
            'AssignedTo': 'Finance Team',
            'Priority': priority,
            'POQuantity': po_quantity,
            'GRQuantity': gr_quantity,
            'InvoiceQuantity': invoice_quantity,
            'VendorID': inv_data['vendor_id']
        }
        table.put_item(Item=exception_record)
        print(f"Created Exception: {case_id} - QUANTITY_DISCREPANCY (INV: {invoice_number}, PO: {po_number}, GR: {gr_number}, {discrepancy_pct}%, Priority: {priority})")
    
    # Create VENDOR_NOT_IN_SYSTEM exceptions (at least 3, all OPEN status with varied priorities)
    vendor_configs = [
        ('New Supplier Co', 'contact1@newsupplier.com', 'LOW', 'LOW'),
        ('Pending Vendor Inc', 'billing@pendingvendor.com', 'MEDIUM', 'MEDIUM'),
        ('Critical Vendor Corp', 'urgent@criticalvendor.com', 'HIGH', 'HIGH'),
        ('Emergency Supplier Ltd', 'emergency@supplier.com', 'URGENT', 'CRITICAL')
    ]
    
    for i, (vendor_name, vendor_contact, priority, severity) in enumerate(vendor_configs):
        exception_counter += 1
        case_id = f"EXC-{datetime.now().strftime('%Y%m%d')}{str(exception_counter).zfill(3)}"
        exception_type_data = [et for et in exception_types if et['type'] == 'VENDOR_NOT_IN_SYSTEM'][0]
        
        # Create a fake vendor ID that doesn't exist
        fake_vendor_id = f"VEN-PENDING-{str(i+1).zfill(3)}"
        invoice_number = random.choice(invoice_numbers)
        
        exception_record = {
            'transaction_id': case_id,
            'transaction_type': 'Exception',
            'ExceptionID': case_id,
            'InvoiceNumber': invoice_number,
            'VendorID': fake_vendor_id,
            'ExceptionType': 'VENDOR_NOT_IN_SYSTEM',
            'Description': random.choice(exception_type_data['descriptions']),
            'Status': 'OPEN',
            'Severity': severity,
            'CreatedDate': generate_timestamp(random.randint(1, 10)),
            'AssignedTo': 'Procurement Team',
            'Priority': priority,
            'VendorName': vendor_name,
            'VendorContact': vendor_contact
        }
        table.put_item(Item=exception_record)
        print(f"Created Exception: {case_id} - VENDOR_NOT_IN_SYSTEM (Priority: {priority}, Status: OPEN)")
    
    # Create DUPLICATE_INVOICE exceptions using actual invoices with PO
    duplicate_configs = [
        ('LOW', 'LOW'),
        ('MEDIUM', 'MEDIUM'),
        ('HIGH', 'HIGH'),
        ('URGENT', 'CRITICAL')
    ]
    
    # Use invoices with PO for duplicate detection
    duplicate_invoice_candidates = exception_data['invoices_with_po'][:4]
    
    for i, (priority, severity) in enumerate(duplicate_configs):
        exception_counter += 1
        case_id = f"EXC-{datetime.now().strftime('%Y%m%d')}{str(exception_counter).zfill(3)}"
        exception_type_data = [et for et in exception_types if et['type'] == 'DUPLICATE_INVOICE'][0]
        
        if i < len(duplicate_invoice_candidates):
            invoice_number = duplicate_invoice_candidates[i]
        else:
            invoice_number = random.choice(exception_data['invoices_with_po'])
        
        # Get invoice data
        inv_data = invoice_data_map.get(invoice_number, {})
        po_number = inv_data.get('po_number')
        
        exception_record = {
            'transaction_id': case_id,
            'transaction_type': 'Exception',
            'ExceptionID': case_id,
            'InvoiceNumber': invoice_number,
            'PONumber': po_number,
            'ExceptionType': 'DUPLICATE_INVOICE',
            'Description': random.choice(exception_type_data['descriptions']),
            'Status': 'OPEN',
            'Severity': severity,
            'CreatedDate': generate_timestamp(random.randint(1, 30)),
            'AssignedTo': 'Finance Team',
            'Priority': priority,
            'InvoiceAmount': inv_data.get('amount'),
            'VendorID': inv_data.get('vendor_id')
        }
        table.put_item(Item=exception_record)
        print(f"Created Exception: {case_id} - DUPLICATE_INVOICE (INV: {invoice_number}, PO: {po_number}, Priority: {priority})")
    
    # Create 5 ESCALATED exceptions (mix of different types)
    escalated_configs = [
        ('PRICE_VARIANCE', 'CRITICAL', 'URGENT'),
        ('QUANTITY_DISCREPANCY', 'CRITICAL', 'URGENT'),
        ('MISSING_PO', 'HIGH', 'HIGH'),
        ('DUPLICATE_INVOICE', 'HIGH', 'HIGH'),
        ('PRICE_VARIANCE', 'CRITICAL', 'URGENT')
    ]
    
    for exc_type, severity, priority in escalated_configs:
        exception_counter += 1
        case_id = f"EXC-{datetime.now().strftime('%Y%m%d')}{str(exception_counter).zfill(3)}"
        exception_type_data = [et for et in exception_types if et['type'] == exc_type][0]
        
        # Select appropriate invoice based on exception type
        if exc_type == 'MISSING_PO':
            if exception_data['invoices_without_po']:
                invoice_number = random.choice(exception_data['invoices_without_po'])
            else:
                invoice_number = random.choice(invoice_numbers)
            inv_data = invoice_data_map.get(invoice_number, {})
            po_number = None
            gr_number = None
            
        elif exc_type == 'PRICE_VARIANCE':
            # Use invoices with price variance
            price_var_invs = [inv for inv, data in invoice_data_map.items() 
                             if 'price_variance' in data.get('scenario', '')]
            if price_var_invs:
                invoice_number = random.choice(price_var_invs)
            else:
                invoice_number = random.choice(exception_data['invoices_with_po'])
            inv_data = invoice_data_map[invoice_number]
            po_number = inv_data.get('po_number')
            gr_number = inv_data.get('gr_number')
            
        elif exc_type == 'QUANTITY_DISCREPANCY':
            # Use invoices with GR
            if exception_data['invoices_with_gr']:
                invoice_number = random.choice(exception_data['invoices_with_gr'])
            else:
                invoice_number = random.choice(exception_data['invoices_with_po'])
            inv_data = invoice_data_map[invoice_number]
            po_number = inv_data.get('po_number')
            gr_number = inv_data.get('gr_number')
            
        else:  # DUPLICATE_INVOICE
            invoice_number = random.choice(exception_data['invoices_with_po'])
            inv_data = invoice_data_map[invoice_number]
            po_number = inv_data.get('po_number')
            gr_number = inv_data.get('gr_number')
        
        exception_record = {
            'transaction_id': case_id,
            'transaction_type': 'Exception',
            'ExceptionID': case_id,
            'InvoiceNumber': invoice_number,
            'ExceptionType': exc_type,
            'Description': f'ESCALATED: {random.choice(exception_type_data["descriptions"])}',
            'Status': 'ESCALATED',
            'Severity': severity,
            'CreatedDate': generate_timestamp(random.randint(30, 60)),  # Older exceptions
            'EscalatedDate': generate_timestamp(random.randint(1, 5)),   # Recently escalated
            'AssignedTo': 'Senior Management',
            'Priority': priority,
            'InvoiceAmount': inv_data.get('amount'),
            'VendorID': inv_data.get('vendor_id'),
            'EscalationReason': random.choice([
                'Unresolved for over 30 days',
                'High financial impact',
                'Vendor dispute requires management intervention',
                'Repeated occurrence with same vendor',
                'Compliance risk identified'
            ])
        }
        
        # Add PO and GR if available
        if po_number:
            exception_record['PONumber'] = po_number
            if exc_type in ['PRICE_VARIANCE', 'QUANTITY_DISCREPANCY']:
                po_data = exception_data['po_data_map'].get(po_number, {})
                exception_record['POAmount'] = po_data.get('total_amount')
        
        if gr_number:
            exception_record['GRNumber'] = gr_number
            if exc_type == 'QUANTITY_DISCREPANCY':
                gr_data = exception_data['gr_data_map'].get(po_number, {})
                exception_record['GRQuantity'] = gr_data.get('received_quantity')
        
        table.put_item(Item=exception_record)
        print(f"Created Exception: {case_id} - {exc_type} (INV: {invoice_number}, Status: ESCALATED, Priority: {priority})")
    
    return exception_counter

def seed_procure_to_pay_data():
    """Main function to seed all procure-to-pay data"""
    print("Starting to seed procure-to-pay data...")
    print("=" * 80)
    
    # Create vendors first
    print("\n1. Creating Vendors...")
    vendor_ids = create_vendors()
    
    # Create purchase orders
    print("\n2. Creating Purchase Orders...")
    po_numbers, po_data_map = create_purchase_orders(vendor_ids)
    
    # Create goods receipts
    print("\n3. Creating Goods Receipts...")
    gr_numbers, gr_data_map = create_goods_receipts(po_numbers, po_data_map)
    
    # Create invoices with proper linkages
    print("\n4. Creating Invoices with PO and GR linkages...")
    invoice_numbers, invoices_with_po, invoices_without_po, invoices_with_gr, invoice_data_map = create_invoices(
        po_numbers, vendor_ids, po_data_map, gr_data_map
    )
    
    # Create exception cases with enhanced data
    print("\n5. Creating Exception Cases...")
    exception_data = {
        'po_numbers': po_numbers,
        'gr_numbers': gr_numbers,
        'vendor_ids': vendor_ids,
        'invoices_with_po': invoices_with_po,
        'invoices_without_po': invoices_without_po,
        'invoices_with_gr': invoices_with_gr,
        'po_data_map': po_data_map,
        'gr_data_map': gr_data_map
    }
    exception_count = create_exception_cases(invoice_numbers, exception_data, invoice_data_map)
    
    print("\n" + "=" * 80)
    print("Data seeding completed successfully!")
    print("=" * 80)
    print(f"✓ Created {len(vendor_ids)} vendors")
    print(f"✓ Created {len(po_numbers)} purchase orders")
    print(f"✓ Created {len(gr_numbers)} goods receipts")
    print(f"✓ Created {len(invoice_numbers)} invoices")
    print(f"  - {len(invoices_with_po)} invoices linked to POs (for 2-way matching)")
    print(f"  - {len(invoices_with_gr)} invoices linked to GRs (for 3-way matching)")
    print(f"  - {len(invoices_without_po)} invoices without POs (for exception testing)")
    print(f"✓ Created {exception_count} exception cases")
    print(f"\nTotal records: {len(vendor_ids) + len(po_numbers) + len(gr_numbers) + len(invoice_numbers) + exception_count}")
    print("=" * 80)

if __name__ == "__main__":
    seed_procure_to_pay_data()