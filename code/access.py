"""Render policies for review. No AWS calls or changes."""
import json
import sys
from pathlib import Path

account = sys.argv[1]
assert len(account)==12 and account.isdigit()
def save(file,*statements):
    Path(file+'.json').write_text(json.dumps(dict(Version="2012-10-17",Statement=statements),indent=2))

def allow(actions,resource,**conditions):
    stmt=dict(Effect="Allow",Action=actions,Resource=resource)
    if conditions:
        stmt["Condition"]=conditions
    return stmt

logs=f"arn:aws:logs:us-east-1:{account}:log-group:/aws/lambda/PayloadPilot"
api="arn:aws:apigateway:us-east-1::/restapis"
role=f"arn:aws:iam::{account}:role/PayloadPilotWorker"
fn=f"arn:aws:lambda:us-east-1:{account}:function:PayloadPilot"
save("trust",dict(Effect="Allow",Principal={"Service":"lambda.amazonaws.com"},Action="sts:AssumeRole"))
save("worker",allow(["logs:CreateLogStream","logs:PutLogEvents"],logs+":*"),
     allow("bedrock:InvokeModel",[f"arn:aws:bedrock:us-east-1:{account}:inference-profile/us.amazon.nova-lite-v1:0",
                                 "arn:aws:bedrock:us-*::foundation-model/amazon.nova-lite-v1:0"]))
save("operator",allow("iam:GetRole",role),
     allow("iam:PassRole",role,StringEquals={"iam:PassedToService":"lambda.amazonaws.com"}),
     allow(["lambda:"+a for a in "CreateFunction GetFunction InvokeFunction GetFunctionConfiguration GetPolicy DeleteFunction ListTags".split()],fn),
     allow("lambda:AddPermission",fn,StringEquals={"lambda:Principal":"apigateway.amazonaws.com"}),
     allow(["logs:"+a for a in "CreateLogGroup DeleteLogGroup PutRetentionPolicy FilterLogEvents DescribeLogStreams GetLogEvents".split()],[logs,logs+":*"]),
     allow("logs:DescribeLogGroups","*"),allow("apigateway:GET",api),
     allow(["apigateway:"+a for a in "GET POST PUT DELETE PATCH".split()],api+"/*",StringEquals={"aws:ResourceTag/Lab":"PayloadPilot"}))
