"""Run five real inferences from AWS CloudShell with your own identity."""
import boto3
import json
import sys
import time
from examples import cases
from lambda_function import ask, prepare

if __name__ == "__main__":
    client = boto3.client("bedrock-runtime", region_name="us-east-1")
    for name in sys.argv[1:] or list(cases)[:5]:
        data = cases[name]
        request = prepare(data)
        print(name, data["mode"], len(request["messages"]), "messages")
        start = time.monotonic()
        result = ask(client, data["mode"], request)
        print(round(1000*(time.monotonic()-start)), "ms", result["usage"])
        print(result["output"]["message"]["content"][0]["text"], "\n")
