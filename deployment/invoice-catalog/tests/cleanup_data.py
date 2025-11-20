import boto3
import argparse
from datetime import datetime
from boto3.dynamodb.conditions import Attr

# DynamoDB configuration
dynamodb = boto3.resource('dynamodb')

def cleanup_quality_exceptions(table_name='ProcureToPayTable', dry_run=False, verbose=False):
    """
    Scan DynamoDB table for quality mismatch exceptions and delete them.
    
    Args:
        table_name: Name of the DynamoDB table
        dry_run: If True, only preview deletions without executing
        verbose: If True, print detailed logging
    
    Returns:
        dict: Summary report with counts and deleted exception IDs
    """
    table = dynamodb.Table(table_name)
    
    print(f"{'[DRY RUN] ' if dry_run else ''}Starting cleanup of quality mismatch exceptions...")
    print(f"Table: {table_name}")
    print(f"Timestamp: {datetime.now().isoformat()}\n")
    
    # Scan for quality mismatch exceptions
    deleted_exceptions = []
    scan_count = 0
    
    try:
        # Scan with filter expression
        response = table.scan(
            FilterExpression=Attr('transaction_type').eq('Exception') & 
                           Attr('ExceptionType').eq('QUALITY_MISMATCH')
        )
        
        items = response.get('Items', [])
        scan_count = len(items)
        
        # Handle pagination
        while 'LastEvaluatedKey' in response:
            response = table.scan(
                FilterExpression=Attr('transaction_type').eq('Exception') & 
                               Attr('ExceptionType').eq('QUALITY_MISMATCH'),
                ExclusiveStartKey=response['LastEvaluatedKey']
            )
            items.extend(response.get('Items', []))
            scan_count = len(items)
        
        if scan_count == 0:
            print("✓ No quality mismatch exceptions found. Database is already clean.")
            return {
                'found': 0,
                'deleted': 0,
                'exception_ids': [],
                'timestamp': datetime.now().isoformat()
            }
        
        print(f"Found {scan_count} quality mismatch exception(s) to delete:\n")
        
        # Display found exceptions
        for item in items:
            exception_id = item.get('ExceptionID', item.get('transaction_id'))
            invoice_number = item.get('InvoiceNumber', 'N/A')
            description = item.get('Description', 'N/A')
            
            if verbose:
                print(f"  - {exception_id}")
                print(f"    Invoice: {invoice_number}")
                print(f"    Description: {description}")
                print()
            else:
                print(f"  - {exception_id} (Invoice: {invoice_number})")
        
        if dry_run:
            print(f"\n[DRY RUN] Would delete {scan_count} exception(s)")
            print("Run without --dry-run flag to perform actual deletion.")
            return {
                'found': scan_count,
                'deleted': 0,
                'exception_ids': [item.get('ExceptionID', item.get('transaction_id')) for item in items],
                'timestamp': datetime.now().isoformat(),
                'dry_run': True
            }
        
        # Confirm deletion
        print(f"\n⚠️  About to delete {scan_count} quality mismatch exception(s).")
        confirmation = input("Type 'DELETE' to confirm: ")
        
        if confirmation != 'DELETE':
            print("\n✗ Deletion cancelled by user.")
            return {
                'found': scan_count,
                'deleted': 0,
                'exception_ids': [],
                'timestamp': datetime.now().isoformat(),
                'cancelled': True
            }
        
        # Delete exceptions using batch writer
        print(f"\nDeleting {scan_count} exception(s)...")
        deleted_count = 0
        failed_deletions = []
        
        with table.batch_writer() as batch:
            for item in items:
                try:
                    transaction_id = item['transaction_id']
                    transaction_type = item['transaction_type']
                    batch.delete_item(
                        Key={
                            'transaction_id': transaction_id,
                            'transaction_type': transaction_type
                        }
                    )
                    exception_id = item.get('ExceptionID', transaction_id)
                    deleted_exceptions.append(exception_id)
                    deleted_count += 1
                    
                    if verbose:
                        print(f"  ✓ Deleted: {exception_id}")
                
                except Exception as e:
                    exception_id = item.get('ExceptionID', item.get('transaction_id'))
                    failed_deletions.append({
                        'exception_id': exception_id,
                        'error': str(e)
                    })
                    if verbose:
                        print(f"  ✗ Failed to delete {exception_id}: {str(e)}")
        
        # Summary
        print(f"\n{'='*60}")
        print("CLEANUP SUMMARY")
        print(f"{'='*60}")
        print(f"Found: {scan_count} quality mismatch exception(s)")
        print(f"Deleted: {deleted_count} exception(s)")
        
        if failed_deletions:
            print(f"Failed: {len(failed_deletions)} exception(s)")
            print("\nFailed deletions:")
            for failure in failed_deletions:
                print(f"  - {failure['exception_id']}: {failure['error']}")
        else:
            print("Failed: 0")
        
        print(f"\n✓ Cleanup completed successfully at {datetime.now().isoformat()}")
        
        return {
            'found': scan_count,
            'deleted': deleted_count,
            'failed': len(failed_deletions),
            'exception_ids': deleted_exceptions,
            'failed_deletions': failed_deletions,
            'timestamp': datetime.now().isoformat()
        }
    
    except Exception as e:
        print(f"\n✗ Error during cleanup: {str(e)}")
        return {
            'found': scan_count,
            'deleted': len(deleted_exceptions),
            'exception_ids': deleted_exceptions,
            'timestamp': datetime.now().isoformat(),
            'error': str(e)
        }


def main():
    """Main function with CLI argument parsing"""
    parser = argparse.ArgumentParser(
        description='Clean up quality mismatch exceptions from P2P DynamoDB table',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Preview deletions without executing
  python cleanup_data.py --dry-run
  
  # Delete quality exceptions with confirmation
  python cleanup_data.py
  
  # Use custom table name with verbose output
  python cleanup_data.py --table-name MyP2PTable --verbose
  
  # Dry run with verbose output
  python cleanup_data.py --dry-run --verbose
        """
    )
    
    parser.add_argument(
        '--table-name',
        default='ProcureToPayTable',
        help='DynamoDB table name (default: ProcureToPayTable)'
    )
    
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Preview deletions without executing them'
    )
    
    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Enable detailed logging'
    )
    
    args = parser.parse_args()
    
    # Execute cleanup
    result = cleanup_quality_exceptions(
        table_name=args.table_name,
        dry_run=args.dry_run,
        verbose=args.verbose
    )
    
    # Exit with appropriate code
    if result.get('error'):
        exit(1)
    elif result.get('cancelled'):
        exit(2)
    else:
        exit(0)


if __name__ == "__main__":
    main()
