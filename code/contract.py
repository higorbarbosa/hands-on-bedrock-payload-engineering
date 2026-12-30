"""Offline example of a custom SageMaker container's input contract."""
import json

def build(data):
    if set(data) != {"inputs", "parameters"} or not isinstance(data["inputs"], str):
        raise ValueError("Expected inputs and parameters")
    if not data["inputs"].strip():
        raise ValueError("Empty prompt")
    n = data["parameters"]["max_new_tokens"]
    if type(n) != int or not 16 <= n <= 128:
        raise ValueError("Invalid max_new_tokens")
    return json.dumps(data).encode()

if __name__ == "__main__":
    request = {"inputs": "I bought a laptop. How long do I have to return it?",
               "parameters": {"max_new_tokens": 64}}
    print(build(request).decode())
    try:
        build({"messages": []})
    except ValueError as exc:
        print("Rejected:", exc)
