"""Synthetic returns desk. The caller selects a fixture, never a system prompt."""
import json
import time

MODEL = "us.amazon.nova-lite-v1:0"
RULES = ("Fictional shop. Laptops can be returned within 14 days, headphones "
         "within 30 days. If the product is unknown, ask which product. "
         "Do not guess. Reply in English in one short sentence.")
DIALOG = [
    "I bought a laptop yesterday and want to return it.",
    "I can help with the return. Do you have the receipt?",
    "Yes. I have the paper receipt and the original box.",
    "Please keep both while we check the return policy.",
    "I can take them to the store on Saturday. Is that possible?",
    "The store accepts returns in person on Saturdays."
]
SUMMARY = ["I want to return a laptop purchased yesterday. I have the receipt.",
           "You can visit on Saturday."]
HISTORY = {"none": [], "full": DIALOG, "window": DIALOG[-2:], "summary": SUMMARY}


def prepare(data):
    if not isinstance(data, dict) or set(data) != {"message", "mode", "history", "maxTokens"}:
        raise ValueError("fields")
    question, limit = data["message"], data["maxTokens"]
    if not isinstance(question, str) or not question.strip() or len(question) > 300:
        raise ValueError("message")
    if type(limit) is not int or not 16 <= limit <= 128:
        raise ValueError("maxTokens")
    if data["mode"] not in ("native", "converse") or data["history"] not in tuple(HISTORY):
        raise ValueError("choice")
    turns = HISTORY[data["history"]] + [question]
    return dict(system=[dict(text=RULES)],
                messages=[dict(role="assistant" if i % 2 else "user",
                               content=[dict(text=text)]) for i, text in enumerate(turns)],
                inferenceConfig=dict(maxTokens=limit, temperature=0))


def ask(client, mode, payload):
    if mode == "native":
        body = json.dumps(dict(schemaVersion="messages-v1", **payload))
        result = client.invoke_model(modelId=MODEL, contentType="application/json",
                                     accept="application/json", body=body)
        return json.loads(result["body"].read())
    return client.converse(modelId=MODEL, **payload)


def response(status, body):
    return dict(statusCode=status, headers={"Content-Type": "application/json"},
                body=json.dumps(body, ensure_ascii=False))


def lambda_handler(event, context):
    import boto3
    print("PAYLOADPILOT_START", context.aws_request_id)
    try:
        data = json.loads(event["body"])
        payload = prepare(data)
    except (ValueError, KeyError, TypeError):
        return response(400, {"error": "invalid application request"})
    client = boto3.client("bedrock-runtime", region_name="us-east-1")
    start = time.monotonic()
    result = ask(client, data["mode"], payload)
    elapsed = round((time.monotonic() - start) * 1000)
    metrics = dict(mode=data["mode"], history=data["history"],
                   messages=len(payload["messages"]), ms=elapsed,
                   inputTokens=result["usage"]["inputTokens"],
                   outputTokens=result["usage"]["outputTokens"],
                   stop=result["stopReason"])
    print("PAYLOADPILOT_RESULT", json.dumps(metrics))
    return response(200, dict(metrics, answer=result["output"]["message"]["content"][0]["text"]))
