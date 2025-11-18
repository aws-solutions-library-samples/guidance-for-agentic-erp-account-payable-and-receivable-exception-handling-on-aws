import json
import os
import boto3
import logging

# Set up logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Initialize SNS client
sns_client = boto3.client('sns')

def validate_request(body):
    """
    Validate the request body for required fields and constraints
    """
    if 'subject' not in body:
        return False, "Missing required field: subject"
    
    if 'message' not in body:
        return False, "Missing required field: message"
    
    subject = body['subject']
    message = body['message']
    
    if not isinstance(subject, str) or not isinstance(message, str):
        return False, "Subject and message must be strings"
    
    if len(subject) == 0:
        return False, "Subject cannot be empty"
    
    if len(subject) > 100:
        return False, "Subject exceeds maximum length of 100 characters"
    
    if len(message) == 0:
        return False, "Message cannot be empty"
    
    if len(message) > 8192:
        return False, "Message exceeds maximum length of 8192 characters"
    
    return True, None

def lambda_handler(event, context):
    """
    Lambda function handler for publishing email notifications to SNS
    """
    logger.info(f"Received event: {json.dumps(event)}")
    
    try:
        # Parse request body
        if 'body' not in event:
            return {
                'statusCode': 400,
                'body': json.dumps({'error': 'Missing request body'})
            }
        
        body = json.loads(event['body'])
        
        # Validate request
        is_valid, error_message = validate_request(body)
        if not is_valid:
            logger.warning(f"Validation failed: {error_message}")
            return {
                'statusCode': 400,
                'body': json.dumps({'error': error_message})
            }
        
        # Get SNS topic ARN from environment variable
        topic_arn = os.environ.get('SNS_TOPIC_ARN')
        if not topic_arn:
            logger.error("SNS_TOPIC_ARN environment variable not set")
            return {
                'statusCode': 500,
                'body': json.dumps({'error': 'Server configuration error'})
            }
        
        # Extract subject and message
        subject = body['subject']
        message = body['message']
        
        # Publish to SNS
        logger.info(f"Publishing to SNS topic: {topic_arn}")
        try:
            response = sns_client.publish(
                TopicArn=topic_arn,
                Subject=subject,
                Message=message
            )
            
            message_id = response['MessageId']
            logger.info(f"Successfully published message with ID: {message_id}")
            
            return {
                'statusCode': 200,
                'body': json.dumps({
                    'message': 'Email sent successfully',
                    'messageId': message_id
                })
            }
        except sns_client.exceptions.NotFoundException:
            logger.error(f"SNS topic not found: {topic_arn}")
            return {
                'statusCode': 500,
                'body': json.dumps({'error': 'Failed to send email', 'details': 'Topic not found'})
            }
        except sns_client.exceptions.InvalidParameterException as e:
            logger.error(f"Invalid parameter for SNS publish: {str(e)}")
            return {
                'statusCode': 500,
                'body': json.dumps({'error': 'Failed to send email', 'details': 'Invalid parameters'})
            }
        except Exception as e:
            logger.error(f"SNS publish error: {str(e)}")
            return {
                'statusCode': 500,
                'body': json.dumps({'error': 'Failed to send email', 'details': str(e)})
            }
    
    except json.JSONDecodeError as e:
        logger.error(f"JSON decode error: {str(e)}")
        return {
            'statusCode': 400,
            'body': json.dumps({'error': 'Invalid JSON in request body'})
        }
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({'error': 'Internal server error', 'details': str(e)})
        }
