#!/bin/bash

BASE_URL="https://navimaxx-cc.test.seewo.com"
API_KEY="sk-d50a33175661a44d8d4c4908b0442a2e"

echo "Testing connection to: $BASE_URL"
echo "---"

response=$(curl -s -w "\n%{http_code}" -X POST "$BASE_URL/v1/messages" \
  -H "Content-Type: application/json" \
  -H "x-api-key: $API_KEY" \
  -H "anthropic-version: 2023-06-01" \
  -d '{
    "model": "claude-sonnet-4-6",
    "max_tokens": 10,
    "messages": [{"role": "user", "content": "hi"}]
  }')

http_code=$(echo "$response" | tail -n1)
body=$(echo "$response" | head -n-1)

echo "HTTP Status: $http_code"
echo "Response: $body"
echo "---"

if [ "$http_code" -eq 200 ]; then
  echo "SUCCESS: Auth method = x-api-key"
else
  echo "FAILED: x-api-key auth, HTTP $http_code"
  echo "Retrying with Bearer token..."
  response2=$(curl -s -w "\n%{http_code}" -X POST "$BASE_URL/v1/messages" \
    -H "Content-Type: application/json" \
    -H "Authorization: Bearer $API_KEY" \
    -H "anthropic-version: 2023-06-01" \
    -d '{
      "model": "claude-sonnet-4-6",
      "max_tokens": 10,
      "messages": [{"role": "user", "content": "hi"}]
    }')
  http_code2=$(echo "$response2" | tail -n1)
  body2=$(echo "$response2" | head -n-1)
  echo "HTTP Status: $http_code2"
  echo "Response: $body2"
  if [ "$http_code2" -eq 200 ]; then
    echo "SUCCESS: Bearer auth works"
  else
    echo "FAILED: Both auth methods failed"
  fi
fi
