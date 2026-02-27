
import requests
import json

try:
    response = requests.get("http://localhost:8080/api/daily-batch")
    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        print(f"Error content: {response.text}")
except Exception as e:
    print(f"Request failed: {e}")
