import requests

class Bot:
    def __init__(self, token):
        self.token = token

    def call(self, method, **body):
        try:
            return requests.post(f"https://api.telegram.org/bot{self.token}/{method}", json=body, timeout=10).json()
        except (requests.RequestException, ValueError):
            return {"ok": False, "description": "ارتباط با تلگرام برقرار نشد"}
