#!/bin/bash

# End-to-end test script for OAuth SNS Email API

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo "============================================================"
echo "OAuth SNS Email API - End-to-End Test"
echo "============================================================"

# Check required environment variables
if [ -z "$API_ENDPOINT" ]; then
    echo -e "${RED}❌ Error: API_ENDPOINT environment variable not set${NC}"
    echo "Usage: API_ENDPOINT=<url> TOKEN_ENDPOINT=<url> CLIENT_ID=<id> CLIENT_SECRET=<secret> ./test-api.sh"
    exit 1
fi

if [ -z "$TOKEN_ENDPOINT" ]; then
    echo -e "${RED}❌ Error: TOKEN_ENDPOINT environment variable not set${NC}"
    exit 1
fi

if [ -z "$CLIENT_ID" ]; then
    echo -e "${RED}❌ Error: CLIENT_ID environment variable not set${NC}"
    exit 1
fi

if [ -z "$CLIENT_SECRET" ]; then
    echo -e "${RED}❌ Error: CLIENT_SECRET environment variable not set${NC}"
    exit 1
fi

# Step 1: Get OAuth token
echo -e "\n${YELLOW}🔐 Requesting OAuth access token...${NC}"

TOKEN_RESPONSE=$(curl -s -X POST "$TOKEN_ENDPOINT" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "grant_type=client_credentials&client_id=$CLIENT_ID&client_secret=$CLIENT_SECRET")

ACCESS_TOKEN=$(echo "$TOKEN_RESPONSE" | grep -o '"access_token":"[^"]*' | cut -d'"' -f4)

if [ -z "$ACCESS_TOKEN" ]; then
    echo -e "${RED}❌ Failed to obtain access token${NC}"
    echo "Response: $TOKEN_RESPONSE"
    exit 1
fi

echo -e "${GREEN}✅ Successfully obtained access token${NC}"

# Step 2: Send email
echo -e "\n${YELLOW}📧 Sending email via API...${NC}"

SUBJECT="Test Email from API"
MESSAGE="This is a test email sent via the OAuth SNS Email API at $(date)"

API_RESPONSE=$(curl -s -w "\n%{http_code}" -X POST "$API_ENDPOINT" \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"subject\":\"$SUBJECT\",\"message\":\"$MESSAGE\"}")

HTTP_CODE=$(echo "$API_RESPONSE" | tail -1)
RESPONSE_BODY=$(echo "$API_RESPONSE" | sed '$d')

echo -e "\n${YELLOW}📊 Response Status: $HTTP_CODE${NC}"
echo "Response Body: $RESPONSE_BODY"

if [ "$HTTP_CODE" = "200" ]; then
    echo -e "\n${GREEN}✅ Email sent successfully!${NC}"
    echo "============================================================"
    echo -e "${GREEN}✅ Test completed successfully!${NC}"
    echo "============================================================"
    exit 0
else
    echo -e "\n${RED}❌ Failed to send email (status $HTTP_CODE)${NC}"
    echo "============================================================"
    echo -e "${RED}❌ Test failed!${NC}"
    echo "============================================================"
    exit 1
fi
