"""Run individual lab steps from the repository root in CloudShell."""
import boto3
import json
import sys
import zipfile
from pathlib import Path

region = "us-east-1"
session = boto3.Session(region_name=region)
account = session.client("sts").get_caller_identity()["Account"]
gateway = session.client("apigateway")
worker = session.client("lambda")
logs = session.client("logs")
name = "PayloadPilot"
group = "/aws/lambda/" + name
file = Path(".rest-id")
fn = f"arn:aws:lambda:{region}:{account}:function:{name}"
action = sys.argv[1]


def ids():
    api = file.read_text().strip()
    info = gateway.get_rest_api(restApiId=api)
    assert info["name"] == name and info["tags"]["Lab"] == name
    root = next(x for x in gateway.get_resources(restApiId=api)["items"] if x["path"] == "/")
    return dict(restApiId=api, resourceId=root["id"], httpMethod="POST")


if action == "logs":
    logs.create_log_group(logGroupName=group)
    logs.put_retention_policy(logGroupName=group, retentionInDays=1)
    print(group, "retention 1 day")
elif action == "function":
    with zipfile.ZipFile("worker.zip", "w") as package:
        package.write("code/lambda_function.py", "lambda_function.py")
    worker.create_function(FunctionName=name, Runtime="python3.13", MemorySize=256,
        Timeout=25, Role=f"arn:aws:iam::{account}:role/PayloadPilotWorker",
        Handler="lambda_function.lambda_handler", Code={"ZipFile": Path("worker.zip").read_bytes()})
    worker.get_waiter("function_active_v2").wait(FunctionName=name)
    print(name, "Active | Python 3.13 | 256 MB | 25 seconds")
elif action == "api":
    if file.exists():
        raise SystemExit("Existing API ID. Stop and inspect .rest-id")
    api = gateway.create_rest_api(name=name, endpointConfiguration={"types":["REGIONAL"]},
                                  tags={"Lab":name})["id"]
    file.write_text(api)
    print(name, api, "REGIONAL | Lab=PayloadPilot | no deployment")
elif action == "schema":
    api = ids()["restApiId"]
    gateway.create_model(restApiId=api, name="ReturnRequest", contentType="application/json",
                         schema=Path("code/schema.json").read_text())
    print("ReturnRequest | application/json")
elif action == "method":
    args = ids()
    api = args["restApiId"]
    validator = gateway.create_request_validator(restApiId=api, name="ValidateBody",
                                                 validateRequestBody=True)
    gateway.put_method(**args, authorizationType="AWS_IAM", requestValidatorId=validator["id"],
                       requestModels={"application/json":"ReturnRequest", "$default":"ReturnRequest"})
    print("POST / | AWS_IAM | ValidateBody | ReturnRequest")
elif action == "connect":
    args = ids()
    api = args["restApiId"]
    gateway.put_integration(**args, type="AWS_PROXY", integrationHttpMethod="POST",
        uri=f"arn:aws:apigateway:{region}:lambda:path/2015-03-31/functions/{fn}/invocations")
    worker.add_permission(FunctionName=name, StatementId="ConsoleTest",
        Principal="apigateway.amazonaws.com", Action="lambda:InvokeFunction",
        SourceArn=f"arn:aws:execute-api:{region}:{account}:{api}/test-invoke-stage/POST/")
    print("Lambda proxy | test-invoke-stage only | POST /")
elif action == "test":
    args = ids()
    for key in sys.argv[2:]:
        body = Path(f"samples/{key}.json").read_text()
        result = gateway.test_invoke_method(**args, headers={"Content-Type":"application/json"}, body=body)
        print(key, result["status"], result["body"])
        for line in result.get("log","").splitlines():
            if "validation" in line.lower() or "does not match" in line.lower():
                print(line)
elif action == "audit":
    events = logs.filter_log_events(logGroupName=group, filterPattern='"PAYLOADPILOT_START"')
    print("Lambda starts:", len(events["events"]))
    for e in logs.filter_log_events(logGroupName=group,filterPattern='"PAYLOADPILOT_RESULT"')["events"]:
        print(e["message"].strip())
elif action == "delete-api":
    gateway.delete_rest_api(restApiId=ids()["restApiId"])
    print("Deleted REST API", file.read_text())
elif action == "delete-function":
    assert worker.get_function_configuration(FunctionName=name)["Role"].endswith("/PayloadPilotWorker")
    worker.delete_function(FunctionName=name)
    print("Deleted Lambda", name)
elif action == "delete-logs":
    logs.delete_log_group(logGroupName=group)
    print("Deleted", group)
else:
    raise SystemExit("Unknown step")
