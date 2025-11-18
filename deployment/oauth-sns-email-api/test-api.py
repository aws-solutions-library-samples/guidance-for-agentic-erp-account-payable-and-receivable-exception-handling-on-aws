#!/usr/bin/env python3
"""
End-to-end test script for OAuth SNS Email API
"""

import json
import sys
import requests
import argparse
from urllib.parse import urlencode


def get_oauth_token(token_endpoint, client_id, client_secret):
    """
    Obtain OAuth access token using client credentials flow
    """
    print("🔐 Requesting OAuth access token...")
    
    headers = {
        'Content-Type': 'application/x-www-form-urlencoded'
    }
    
    data = {
        'grant_type': 'client_credentials',
        'client_id': client_id,
        'client_secret': client_secret
    }
    
    try:
        response = requests.post(token_endpoint, headers=headers, data=urlencode(data))
        response.raise_for_status()
        
        token_data = response.json()
        access_token = token_data.get('access_token')
        
        if not access_token:
            print("❌ Failed to obtain access token")
            print(f"Response: {json.dumps(token_data, indent=2)}")
            return None
        
        print(f"✅ Successfully obtained access token")
        print(f"   Token type: {token_data.get('token_type', 'N/A')}")
        print(f"   Expires in: {token_data.get('expires_in', 'N/A')} seconds")
        
        return access_token
    
    except requests.exceptions.RequestException as e:
        print(f"❌ Error obtaining access token: {str(e)}")
        if hasattr(e, 'response') and e.response is not None:
            print(f"Response: {e.response.text}")
        return None


def send_email(api_endpoint, access_token, subject, message):
    """
    Send email via API endpoint
    """
    print(f"\n📧 Sending email via API...")
    print(f"   Subject: {subject}")
    print(f"   Message: {message[:50]}...")
    
    headers = {
        'Authorization': f'Bearer {access_token}',
        'Content-Type': 'application/json'
    }
    
    payload = {
        'subject': subject,
        'message': message
    }
    
    try:
        response = requests.post(api_endpoint, headers=headers, json=payload)
        
        print(f"\n📊 Response Status: {response.status_code}")
        
        try:
            response_data = response.json()
            print(f"Response Body: {json.dumps(response_data, indent=2)}")
        except json.JSONDecodeError:
            print(f"Response Body: {response.text}")
        
        if response.status_code == 200:
            print("✅ Email sent successfully!")
            return True
        else:
            print(f"❌ Failed to send email (status {response.status_code})")
            return False
    
    except requests.exceptions.RequestException as e:
        print(f"❌ Error sending email: {str(e)}")
        if hasattr(e, 'response') and e.response is not None:
            print(f"Response: {e.response.text}")
        return False


def main():
    parser = argparse.ArgumentParser(description='Test OAuth SNS Email API')
    parser.add_argument('--api-endpoint', required=True, help='API Gateway endpoint URL')
    parser.add_argument('--token-endpoint', required=True, help='Cognito token endpoint URL')
    parser.add_argument('--client-id', required=True, help='Cognito app client ID')
    parser.add_argument('--client-secret', required=True, help='Cognito app client secret')
    parser.add_argument('--subject', default='Test Email from API', help='Email subject')
    parser.add_argument('--message', default='This is a test email sent via the OAuth SNS Email API', help='Email message')
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("OAuth SNS Email API - End-to-End Test")
    print("=" * 60)
    
    # Step 1: Get OAuth token
    access_token = get_oauth_token(args.token_endpoint, args.client_id, args.client_secret)
    
    if not access_token:
        print("\n❌ Test failed: Could not obtain access token")
        sys.exit(1)
    
    # Step 2: Send email
    success = send_email(args.api_endpoint, access_token, args.subject, args.message)
    
    print("\n" + "=" * 60)
    if success:
        print("✅ Test completed successfully!")
        print("=" * 60)
        sys.exit(0)
    else:
        print("❌ Test failed!")
        print("=" * 60)
        sys.exit(1)


if __name__ == '__main__':
    main()
