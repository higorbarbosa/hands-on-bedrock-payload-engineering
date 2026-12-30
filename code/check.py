import boto3

s = boto3.Session(region_name="us-east-1")
for title, service, method, result, field, name in [
    ("REST APIs","apigateway","get_rest_apis","items","name","PayloadPilot"),
    ("Lambda functions","lambda","list_functions","Functions","FunctionName","PayloadPilot"),
    ("Log groups","logs","describe_log_groups","logGroups","logGroupName","/aws/lambda/PayloadPilot")
]:
    pages = s.client(service).get_paginator(method).paginate()
    print(title, [obj[field] for page in pages for obj in page[result] if obj[field]==name])
print("Reusable IAM role",s.client("iam").get_role(RoleName="PayloadPilotWorker")["Role"]["RoleName"])
