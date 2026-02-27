
import requests
import json

try:
    response = requests.get("http://localhost:8080/api/words?skip=0&limit=5")
    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"Got {len(data)} words.")
        if len(data) > 0:
            print("First word sample:")
            print(json.dumps(data[0], indent=2))
        else:
            print("List is empty.")
    else:
        print(f"Error content: {response.text}")
except Exception as e:
    print(f"Request failed: {e}")
