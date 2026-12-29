#!/usr/bin/env python3

import requests
import json
import time

def test_api():
    print("Testing API server...")
    
    # Test health endpoint first
    try:
        response = requests.get('http://127.0.0.1:5000/health')
        print(f"Health check status: {response.status_code}")
        if response.status_code == 200:
            print("Health check successful:", response.json())
        else:
            print("Health check failed")
    except Exception as e:
        print("Health check error:", str(e))
    
    # Test chat endpoint
    try:
        url = "http://127.0.0.1:5000/chat"
        data = {
            "message": "Hello, how are you?"
        }
        
        response = requests.post(url, json=data)
        print(f"Chat endpoint status: {response.status_code}")
        if response.status_code == 200:
            print("Response:", response.json())
        else:
            print("Chat endpoint failed:", response.text)
    except Exception as e:
        print("Chat test error:", str(e))

if __name__ == "__main__":
    test_api()