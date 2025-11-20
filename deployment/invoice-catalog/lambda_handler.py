import json
import boto3
import os
from datetime import datetime
from decimal import Decimal

# Initialize AWS services
dynamodb = boto3.resource('dynamodb')
bedrock_agent_runtime = boto3.client('bedrock-agent-runtime')

table_name = os.environ.get('DYNAMODB_TABLE', 'ProcureToPayTable')
knowledge_base_id = os.environ.get('KNOWLEDGE_BASE_ID')
table = dynamodb.Table(table_name)

class DecimalEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super(DecimalEncoder, self).default(obj)

def lambda_handler(event, context):
    """Lambda handler for procure-to-pay operations"""
    try:
        # Handle case where event is just a string (exception_id)
        if isinstance(event, str):
            # If event is a string, assume it's an exception_id
            return get_exception_by_id(event)
        
        action = event.get('action')
        
        if action == 'get_po':
            return get_purchase_order(event.get('po_number'))
        elif action == 'validate':
            return validate_goods_receipt(event.get('gr_number'), event.get('po_number'))
        elif action == 'get_invoice':
            return extract_invoice_data(event.get('invoice_number'))
        elif action == 'get_vendor':
            return get_vendor_info(event.get('vendor_id'))
        elif action == 'check_status':
            return check_invoice_status(event.get('invoice_number'))
        elif action == 'create_exception':
            return create_exception_case(
                event.get('exception_type'),
                event.get('invoice_number'),
                event.get('description')
            )
        elif action == 'list_exceptions':
            return list_exceptions_by_status(event.get('status', 'OPEN'))
        elif action == 'get_exception':
            return get_exception_by_id(event.get('exception_id'))
        elif action == 'process_exception':
            return process_exception_with_sop(
                event.get('exception_id'),
                event.get('action_taken'),
                event.get('resolution_notes')
            )
        else:
            raise ValueError(f"Unknown action: {action}")
    
    except Exception as e:
        return {
            'error': str(e),
            'action': event.get('action', 'unknown')
        }

def get_purchase_order(po_number):
    if not po_number:
        raise ValueError("po_number is required")
    
    response = table.get_item(
        Key={
            'transaction_id': po_number,
            'transaction_type': 'PurchaseOrder'
        }
    )
    
    if 'Item' not in response:
        return None
    
    return response['Item']

def validate_goods_receipt(gr_number, po_number):
    if not gr_number or not po_number:
        raise ValueError("gr_number and po_number are required")
    
    response = table.get_item(
        Key={
            'transaction_id': gr_number,
            'transaction_type': 'GoodsReceipt'
        }
    )
    
    if 'Item' not in response:
        return None
    
    gr = response['Item']
    if gr.get('PONumber') != po_number:
        raise ValueError(f"Goods receipt {gr_number} does not match PO {po_number}")
    
    return gr

def extract_invoice_data(invoice_number):
    """Get invoice with linked PO and GR data if available"""
    if not invoice_number:
        raise ValueError("invoice_number is required")
    
    response = table.get_item(
        Key={
            'transaction_id': invoice_number,
            'transaction_type': 'Invoice'
        }
    )
    
    invoice = response.get('Item')
    if not invoice:
        return None
    
    # Enrich with linked PO data if PurchaseOrderID exists
    if 'PurchaseOrderID' in invoice:
        po_response = table.get_item(
            Key={
                'transaction_id': invoice['PurchaseOrderID'],
                'transaction_type': 'PurchaseOrder'
            }
        )
        if 'Item' in po_response:
            invoice['_linked_po'] = po_response['Item']
    
    # Enrich with linked GR data if GoodsReceiptID exists
    if 'GoodsReceiptID' in invoice:
        gr_response = table.get_item(
            Key={
                'transaction_id': invoice['GoodsReceiptID'],
                'transaction_type': 'GoodsReceipt'
            }
        )
        if 'Item' in gr_response:
            invoice['_linked_gr'] = gr_response['Item']
    
    # Enrich with vendor data
    if 'VendorID' in invoice:
        vendor_response = table.get_item(
            Key={
                'transaction_id': invoice['VendorID'],
                'transaction_type': 'Vendor'
            }
        )
        if 'Item' in vendor_response:
            invoice['_linked_vendor'] = vendor_response['Item']
    
    return invoice

def get_vendor_info(vendor_id):
    if not vendor_id:
        raise ValueError("vendor_id is required")
    
    response = table.get_item(
        Key={
            'transaction_id': vendor_id,
            'transaction_type': 'Vendor'
        }
    )
    
    return response.get('Item')

def check_invoice_status(invoice_number):
    """Check invoice status with matching scenario and linkage info"""
    if not invoice_number:
        raise ValueError("invoice_number is required")
    
    response = table.get_item(
        Key={
            'transaction_id': invoice_number,
            'transaction_type': 'Invoice'
        }
    )
    
    if 'Item' not in response:
        return None
    
    invoice = response['Item']
    
    return {
        'invoice_number': invoice_number,
        'status': invoice.get('Status', 'UNKNOWN'),
        'has_po': 'PurchaseOrderID' in invoice,
        'has_gr': 'GoodsReceiptID' in invoice,
        'po_number': invoice.get('PurchaseOrderID'),
        'gr_number': invoice.get('GoodsReceiptID'),
        'matching_scenario': invoice.get('MatchingScenario'),
        'amount': invoice.get('InvoiceAmount'),
        'vendor_id': invoice.get('VendorID'),
        'line_items': {
            'quantity': invoice.get('Quantity'),
            'unit_price': invoice.get('UnitPrice'),
            'description': invoice.get('ItemDescription'),
            'category': invoice.get('Category')
        }
    }

def create_exception_case(exception_type, invoice_number, description):
    """Create exception with linked invoice/PO/GR data"""
    if not all([exception_type, invoice_number, description]):
        raise ValueError("exception_type, invoice_number, and description are required")
    
    case_id = f"EXC-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    timestamp = datetime.now().isoformat()
    
    # Get invoice data to enrich exception
    invoice_response = table.get_item(
        Key={
            'transaction_id': invoice_number,
            'transaction_type': 'Invoice'
        }
    )
    
    case = {
        'transaction_id': case_id,
        'transaction_type': 'Exception',
        'ExceptionID': case_id,
        'InvoiceNumber': invoice_number,
        'ExceptionType': exception_type,
        'Description': description,
        'Status': 'OPEN',
        'CreatedDate': timestamp,
        'Severity': 'MEDIUM',
        'AssignedTo': 'Finance Team',
        'Priority': 'MEDIUM'
    }
    
    # Add linked data from invoice if available
    if 'Item' in invoice_response:
        invoice = invoice_response['Item']
        if 'PurchaseOrderID' in invoice:
            case['PONumber'] = invoice['PurchaseOrderID']
        if 'GoodsReceiptID' in invoice:
            case['GRNumber'] = invoice['GoodsReceiptID']
        if 'VendorID' in invoice:
            case['VendorID'] = invoice['VendorID']
        if 'InvoiceAmount' in invoice:
            case['InvoiceAmount'] = invoice['InvoiceAmount']
    
    table.put_item(Item=case)
    return case

def list_exceptions_by_status(status=None):
    """List exceptions filtered by status. If no status provided, returns all exceptions."""
    if status:
        # Filter by specific status
        response = table.scan(
            FilterExpression='transaction_type = :tt AND #status = :status',
            ExpressionAttributeNames={'#status': 'Status'},
            ExpressionAttributeValues={
                ':tt': 'Exception',
                ':status': status.upper()
            }
        )
    else:
        # Return all exceptions regardless of status
        response = table.scan(
            FilterExpression='transaction_type = :tt',
            ExpressionAttributeValues={
                ':tt': 'Exception'
            }
        )
    
    exceptions = response.get('Items', [])
    
    # Group exceptions by status for summary
    status_summary = {}
    for exception in exceptions:
        exc_status = exception.get('Status', 'UNKNOWN')
        status_summary[exc_status] = status_summary.get(exc_status, 0) + 1
    
    return {
        'exceptions': exceptions,
        'count': len(exceptions),
        'filter_status': status if status else 'ALL',
        'status_summary': status_summary
    }

def get_exception_by_id(exception_id):
    """Get a specific exception by its ID with full linked context"""
    if not exception_id:
        raise ValueError("exception_id is required")
    
    # Get exception from DynamoDB
    response = table.get_item(
        Key={
            'transaction_id': exception_id,
            'transaction_type': 'Exception'
        }
    )
    
    if 'Item' not in response:
        return {
            'found': False,
            'exception_id': exception_id,
            'message': f'Exception {exception_id} not found'
        }
    
    exception = response['Item']
    
    # Enrich with linked invoice data
    if 'InvoiceNumber' in exception:
        invoice_response = table.get_item(
            Key={
                'transaction_id': exception['InvoiceNumber'],
                'transaction_type': 'Invoice'
            }
        )
        if 'Item' in invoice_response:
            exception['_linked_invoice'] = invoice_response['Item']
    
    # Enrich with linked PO data
    if 'PONumber' in exception:
        po_response = table.get_item(
            Key={
                'transaction_id': exception['PONumber'],
                'transaction_type': 'PurchaseOrder'
            }
        )
        if 'Item' in po_response:
            exception['_linked_po'] = po_response['Item']
    
    # Enrich with linked GR data
    if 'GRNumber' in exception:
        gr_response = table.get_item(
            Key={
                'transaction_id': exception['GRNumber'],
                'transaction_type': 'GoodsReceipt'
            }
        )
        if 'Item' in gr_response:
            exception['_linked_gr'] = gr_response['Item']
    
    # Enrich with linked vendor data
    if 'VendorID' in exception:
        vendor_response = table.get_item(
            Key={
                'transaction_id': exception['VendorID'],
                'transaction_type': 'Vendor'
            }
        )
        if 'Item' in vendor_response:
            exception['_linked_vendor'] = vendor_response['Item']
    
    return {
        'found': True,
        'exception': exception
    }

def process_exception_with_sop(exception_id, action_taken=None, resolution_notes=None):
    """Process exception using SOP guidance from Knowledge Base with full context"""
    if not exception_id:
        raise ValueError("exception_id is required")
    
    # Get exception details from DynamoDB
    exception_response = table.get_item(
        Key={
            'transaction_id': exception_id,
            'transaction_type': 'Exception'
        }
    )
    
    if 'Item' not in exception_response:
        raise ValueError(f"Exception {exception_id} not found")
    
    exception_data = exception_response['Item']
    exception_type = exception_data.get('ExceptionType')
    
    # Enrich exception with linked invoice, PO, and GR data
    if 'InvoiceNumber' in exception_data:
        invoice_response = table.get_item(
            Key={
                'transaction_id': exception_data['InvoiceNumber'],
                'transaction_type': 'Invoice'
            }
        )
        if 'Item' in invoice_response:
            exception_data['_linked_invoice'] = invoice_response['Item']
    
    if 'PONumber' in exception_data:
        po_response = table.get_item(
            Key={
                'transaction_id': exception_data['PONumber'],
                'transaction_type': 'PurchaseOrder'
            }
        )
        if 'Item' in po_response:
            exception_data['_linked_po'] = po_response['Item']
    
    if 'GRNumber' in exception_data:
        gr_response = table.get_item(
            Key={
                'transaction_id': exception_data['GRNumber'],
                'transaction_type': 'GoodsReceipt'
            }
        )
        if 'Item' in gr_response:
            exception_data['_linked_gr'] = gr_response['Item']
    
    if 'VendorID' in exception_data:
        vendor_response = table.get_item(
            Key={
                'transaction_id': exception_data['VendorID'],
                'transaction_type': 'Vendor'
            }
        )
        if 'Item' in vendor_response:
            exception_data['_linked_vendor'] = vendor_response['Item']
    
    # Query Knowledge Base for SOP guidance
    sop_guidance = None
    if knowledge_base_id:
        try:
            query = f"How to process {exception_type} exception? What are the steps and requirements?"
            
            kb_response = bedrock_agent_runtime.retrieve(
                knowledgeBaseId=knowledge_base_id,
                retrievalQuery={
                    'text': query
                }
            )
            
            # Extract and format the retrieved results
            retrieval_results = kb_response.get('retrievalResults', [])
            if retrieval_results:
                # Combine the top results into guidance text
                guidance_parts = []
                for i, result in enumerate(retrieval_results[:3]):  # Use top 3 results
                    content = result.get('content', {}).get('text', '')
                    if content:
                        guidance_parts.append(f"Result {i+1}: {content}")
                
                sop_guidance = "\n\n".join(guidance_parts) if guidance_parts else 'No relevant guidance found'
            else:
                sop_guidance = 'No guidance found in knowledge base'
            
        except Exception as e:
            print(f"Error querying Knowledge Base: {str(e)}")
            sop_guidance = f"Error retrieving SOP guidance: {str(e)}"
    
    # Update exception with processing information if action_taken is provided
    if action_taken:
        timestamp = datetime.now().isoformat()
        
        # Update the exception record
        update_expression = "SET ProcessedDate = :pd, ActionTaken = :at, #status = :status"
        expression_values = {
            ':pd': timestamp,
            ':at': action_taken,
            ':status': 'IN_PROGRESS'
        }
        
        if resolution_notes:
            update_expression += ", ResolutionNotes = :rn"
            expression_values[':rn'] = resolution_notes
        
        table.update_item(
            Key={
                'transaction_id': exception_id,
                'transaction_type': 'Exception'
            },
            UpdateExpression=update_expression,
            ExpressionAttributeNames={'#status': 'Status'},
            ExpressionAttributeValues=expression_values
        )
        
        # Get updated exception data
        updated_response = table.get_item(
            Key={
                'transaction_id': exception_id,
                'transaction_type': 'Exception'
            }
        )
        exception_data = updated_response.get('Item', exception_data)
    
    return {
        'exception_id': exception_id,
        'exception_data': exception_data,
        'sop_guidance': sop_guidance,
        'processing_status': 'completed' if action_taken else 'guidance_only'
    }