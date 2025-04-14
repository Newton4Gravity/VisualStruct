import requests

url = 'http://localhost:5000/upload/'
files = {'file': ('test_image.jpg', open('test_image.jpg', 'rb'), 'image/jpeg')}

try:
    response = requests.post(url, files=files)
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.text[:300]}...")  # Truncate long responses
except Exception as e:
    print(f"Error: {str(e)}")
