#!/usr/bin/env python3

import requests
import json

# Test the API endpoint
def test_api():
    url = "http://localhost:5000/chat"
    
    # Test message
    test_message = "Hello, can you help me with Python programming?"
    
    data = {
        "message": test_message
    }
    
    try:
        response = requests.post(url, json=data)
        print("Status Code:", response.status_code)
        print("Response:", response.json())
    except Exception as e:
        print("Error:", str(e))

if __name__ == "__main__":
    test_api()