# Hands-on | Payload engineering with Amazon Bedrock, API Gateway and AWS Lambda

[Português (Brasil)](README.pt-BR.md) · **PayloadPilot** · AIP-C01 · Skill 1.3.3

During a support chat, a customer often names the product once and moves on. When they ask “How long do I have to return it?”, the agent already knows what “it” means.

A model can only use the context the application supplies for that call. The request body, or *payload*, can be perfectly formatted and still leave out the detail that changes the answer.

We'll compare four versions of one conversation and trace where an invalid request stops. You'll use the AWS console and its built-in CloudShell, with no local installation.

## Meet PayloadPilot

PayloadPilot is a test API for a fictional retailer. Its return period is 14 days for laptops and 30 days for headphones. The customer bought a laptop, but the latest messages only discuss Saturday opening hours.

How little history can we send and still give the right deadline? You'll play the client using **Test**. The code uses synthetic English messages and a hand-written summary. There is no session database, public site or automatic summarizer.

## Inference architecture with REST request validation

![Request path from the test client to the logs](architecture/1-en.png)

*Request path from the test client to the logs*

1. CloudShell sends an authenticated test. The console's **Test** tab offers the same operation.
2. API Gateway checks the JSON before running the integration.
3. Lambda checks the content and alternates user and assistant messages.
4. Amazon Nova Lite receives the shop instructions and selected history through Bedrock.
5. The function logs each start and the metrics for each model response to CloudWatch Logs. It keeps customer text out of the function logs.

<details><summary>Mermaid</summary>

```mermaid
flowchart LR
  A[CloudShell] --> B[API Gateway REST]
  B -->|POST /| C[Lambda]
  B -->|400| X[JSON Schema]
  C -->|Converse / InvokeModel| D[Bedrock Nova Lite]
  C --> E[CloudWatch Logs]
```
</details>

## Before you start

- [ ] Sign into the [AWS console](https://console.aws.amazon.com/) with a lab identity and select **US East (N. Virginia)**. Allow 45–75 minutes.
- [ ] Check access to CloudShell, Lambda, API Gateway REST, CloudWatch Logs and Nova Lite 1.0. The `us.amazon.nova-lite-v1:0` profile can route data to other US Regions. Use synthetic data and confirm your organization allows this processing.
- [ ] Use a sandbox without existing PayloadPilot resources. Stop if the names are in use. Arrange the access setup below with your administrator.

**Estimated cost in us-east-1 on December 30, 2026** — under US$1 for a few dozen short calls before credits or taxes. Check [Bedrock](https://aws.amazon.com/bedrock/pricing/), [Lambda](https://aws.amazon.com/lambda/pricing/), [API Gateway](https://aws.amazon.com/api-gateway/pricing/) and [log pricing](https://aws.amazon.com/cloudwatch/pricing/). Repeated calls and log retention affect the total.

## Explore the project

📂 **hands-on-bedrock-payload-engineering** — open these files on GitHub to follow the question through the system. Cloning only downloads files.

- 📄 [samples/full.json](samples/full.json) — what the client sends to the API.
- 📄 [code/schema.json](code/schema.json) — request constraints.
- 📄 [code/lambda_function.py](code/lambda_function.py) — builds the conversation and calls the model.
- 📄 [code/setup.py](code/setup.py) — creates, tests or removes one component at a time. The API ID goes in `.rest-id`.

☁️ **What you'll create**

Resource | Name | Purpose
---|---|---
IAM | PayloadPilotWorker | The function assumes this role to call Nova Lite and write logs.
IAM | PayloadPilotOperators / PayloadPilotConsole | Student group and policy in the test account.
CloudWatch Logs | /aws/lambda/PayloadPilot | Compare requests with actual executions. One-day retention.
AWS Lambda | PayloadPilot | Runs Python 3.13 with 256 MB and a 25-second timeout.
API Gateway REST | PayloadPilot | Validates POST at the root and invokes the function. Leave it undeployed.

## Walkthrough

### 1. What does the model know without history?

Open **Amazon Bedrock → Playgrounds → Chat / Text**. This first experiment isolates one variable. The policy gives two deadlines, but the customer hasn't named the product. Watch whether the model asks for clarification or guesses a number.

![Select Chat mode and choose Select model.](images/infra-console-01.png)

*Select Chat mode and choose Select model.*

Choose **Amazon → Nova Lite 1.0 → Apply**. We used the on-demand option in the Playground. The code uses the US inference profile.

![Check the model version before applying.](images/infra-console-02.png)

*Check the model version before applying.*

Paste the following into the message box. **Run** starts the first billable inference. The rule and question share one message for this manual check.

```text
Fictional shop. Laptops can be returned within 14 days, headphones within 30 days. If the product is unknown, ask which product. Do not guess. Reply in English in one short sentence.

Customer: How long do I have to return it?
```

![The question uses “it” without naming the item.](images/infra-console-03.png)

*The question uses “it” without naming the item.*

Read the answer before moving on. Asking for clarification is useful here. Giving a deadline without knowing the product would be a mistake.

![In our run the model asked which product the customer meant.](images/infra-verify-04.png)

*In our run the model asked which product the customer meant.*

Choose the **Edit prompt** pencil. Replace the last line with `Customer: I bought a laptop yesterday. How long do I have to return it?` and choose **Confirm edit**. You're repeating the test with one extra fact.

![The model now applied the 14-day laptop rule.](images/infra-verify-05.png)

*The model now applied the 14-day laptop rule.*

### 2. Prepare the environment and check the files

Open **CloudShell** in the console header and wait for the prompt. Use the default environment with available persistent storage. Git, AWS CLI and Python are preinstalled and the session supplies credentials. If you return to the home directory, change back to the project folder.

```bash
export AWS_DEFAULT_REGION=us-east-1 AWS_PAGER=""
git clone --depth 1 https://github.com/higorbarbosa/hands-on-bedrock-payload-engineering.git
cd hands-on-bedrock-payload-engineering
ls code samples
```

**Administrator setup.** If the role is missing, ask your administrator to follow the [access guide](code/README.md). They create the role and group once. In our environment the administrator also created the empty API with the lab tag. This avoids giving students permission to tag other projects' APIs. Keep that ID for step 5.

```bash
aws iam get-role --role-name PayloadPilotWorker --query Role.RoleName
echo "$AWS_DEFAULT_REGION"
pwd
ls code samples
```

![Check the role, Region and folders. The published version includes extra verification utilities.](images/infra-create-06.png)

*Check the role, Region and folders. The published version includes extra verification utilities.*

Run [examples.py](code/examples.py) to check fixtures locally in CloudShell. Compare the two shapes. API Gateway receives the object directly. The Lambda test event carries the same object serialized inside `body`.

```bash
python3 code/examples.py
cat samples/full.json samples/lambda-full.json
```

![An invalid sample gets OK when the check confirms the expected rejection.](images/infra-verify-07.png)

*An invalid sample gets OK when the check confirms the expected rejection.*

### 3. Compare InvokeModel and Converse

Open the function code and locate `RULES`, `DIALOG` and `SUMMARY`. The application sends the rule separately in `system`. The question always comes last. In `DIALOG[-2:]`, Python keeps just the last complete exchange.

```bash
sed -n '5,19p' code/lambda_function.py
```

![The product appears at the start of the conversation and in the summary.](images/infra-verify-08.png)

*The product appears at the start of the conversation and in the summary.*

[compare.py](code/compare.py) calls the model directly with the CloudShell identity. The first run builds [Nova's native JSON](https://docs.aws.amazon.com/nova/latest/userguide/complete-request-schema.html) with `schemaVersion` and reads the response body. The second passes fields to the SDK via [Converse](https://docs.aws.amazon.com/bedrock/latest/userguide/conversation-inference-call.html). We keep the model, zero temperature and 64-token output limit fixed.

```bash
sed -n '37,48p' code/lambda_function.py
python3 code/compare.py native full
```

![Both APIs returned 14 days with 135 input tokens. One observation cannot establish which API is faster.](images/infra-verify-09.png)

*Both APIs returned 14 days with 135 input tokens. One observation cannot establish which API is faster.*

Now compare histories with four Converse calls. Before running them, predict which three-message version still contains “laptop”.

```bash
python3 code/compare.py full none window summary
```

![The short window lost the product. The summary restored the deadline.](images/infra-verify-10.png)

*The short window lost the product. The summary restored the deadline.*

### 4. Create and test the Lambda function

The first command creates the log group with one-day retention. The second packages the function and waits for **Active**. If a resource exists, stop and verify ownership before continuing.

```bash
python3 code/setup.py logs
python3 code/setup.py function
```

![The function is ready to receive events.](images/infra-create-11.png)

*The function is ready to receive events.*

Open **Lambda → Functions → PayloadPilot → Configuration → General configuration**. The 25-second timeout limits function duration. The token limit constrains text generation. These are independent controls.

![Verify the 256 MB memory setting and timeout.](images/infra-console-12.png)

*Verify the 256 MB memory setting and timeout.*

Return to CloudShell to test the function role with both APIs. The first 200 confirms the Lambda invocation. Open the file and also check `statusCode`, `answer` and `stop`.

```bash
for mode in native full; do
  aws lambda invoke --function-name PayloadPilot --payload fileb://samples/lambda-$mode.json reply.json --query StatusCode
  python3 -m json.tool reply.json
done
```

![The body includes the answer and model usage.](images/infra-verify-13.png)

*The body includes the answer and model usage.*

To repeat in the UI, open **Test → Create new event**. Paste [lambda-full.json](samples/lambda-full.json) into **Event JSON**. Keep the event private and choose **Test** without saving.

![The escaped quotes belong to the JSON string inside body.](images/infra-console-14.png)

*The escaped quotes belong to the JSON string inside body.*

Open **Details** and check the deadline in the body. A successful execution can still return an application error.

![The green indicator confirms that the function completed without an exception.](images/infra-verify-15.png)

*The green indicator confirms that the function completed without an exception.*

### 5. Configure the REST API contract

Use the empty API ID provided by your administrator. If authorized to create a tagged API, run `python3 code/setup.py api` instead of entering an ID. Pick one path. The following check displays the name and tag for verification.

```bash
read -p 'PayloadPilot REST API ID: ' API_ID
echo "$API_ID" > .rest-id
aws apigateway get-rest-api --rest-api-id "$(cat .rest-id)" --query '[name,id,tags,endpointConfiguration.types]'
```

![The API is Regional and tagged Lab=PayloadPilot.](images/infra-create-16.png)

*The API is Regional and tagged Lab=PayloadPilot.*

Open [schema.json](code/schema.json). The API requires four fields, rejects extra properties and accepts integers from 16 to 128 for `maxTokens`. This range is a shop policy. Read the contract before creating it.

![The saved schema shows the allowed mode and history values.](images/infra-verify-17.png)

*The saved schema shows the allowed mode and history values.*

In CloudShell, run this step once. Under **API Gateway → APIs → PayloadPilot → Models**, find the model. Here “model” means the description of the JSON accepted by the API.

```bash
python3 code/setup.py schema
```

![ReturnRequest defines the application/json body.](images/infra-create-18.png)

*ReturnRequest defines the application/json body.*

Attach the validator to POST at the root. The proxy integration forwards the event to Lambda. The invocation permission is scoped to POST on this API's internal test stage.

```bash
python3 code/setup.py method
python3 code/setup.py connect
```

![ValidateBody checks the body before integration.](images/infra-create-19.png)

*ValidateBody checks the body before integration.*

Check the fields below. False for parameters excludes URL parameters and headers from this validation. **Leave Deploy API untouched**. The management-plane test does not verify an external client's authentication.

```bash
aws apigateway get-request-validators --rest-api-id "$(cat .rest-id)" --query items
aws apigateway get-stages --rest-api-id "$(cat .rest-id)" --query 'item[].stageName'
```

![Body validation is enabled and the stage list is empty.](images/infra-verify-20.png)

*Body validation is enabled and the stage list is empty.*

Under **Resources → / → POST → Method request**, verify **AWS_IAM**, **ValidateBody** and **ReturnRequest** for `application/json` and `$default`. Open **Integration request** to identify the target.

![The proxy integration targets the PayloadPilot Lambda in us-east-1.](images/infra-console-21.png)

*The proxy integration targets the PayloadPilot Lambda in us-east-1.*

### 6. Find out who returned HTTP 400

![The same error code can come from two different steps.](architecture/2-en.png)

*The same error code can come from two different steps.*

1. The [API Gateway validator](https://docs.aws.amazon.com/apigateway/latest/developerguide/api-gateway-method-request-validation.html) rejects a zero-length message.
2. Spaces count as characters. Lambda uses `strip()` to catch a blank message.
3. Only a message passing both checks reaches Bedrock.

Under **POST → Test**, enter `Content-Type: application/json` in **Headers**. Paste [full.json](samples/full.json) into **Request body** and choose **Test**. Omit the Lambda body wrapper here.

![The client sends the question and three test parameters.](images/infra-console-22.png)

*The client sends the question and three test parameters.*

Check for **Status 200** and a 14-day deadline. Repeat in CloudShell with a second, empty input for contrast.

```bash
python3 code/setup.py test full empty
```

![The first body passed. The second failed the minimum length rule.](images/infra-verify-23.png)

*The first body passed. The second failed the minimum length rule.*

Return to **Test**, change only 64 to 129, run **Test** and read the end of **Logs**.

![The log identifies the maximum of 128 and submitted value of 129.](images/infra-console-24.png)

*The log identifies the maximum of 128 and submitted value of 129.*

Compare the detailed log with what the client sees in **Response body**.

![The HTTP 400 response contains a generic description of the error.](images/infra-verify-25.png)

*The HTTP 400 response contains a generic description of the error.*

Now change one rule at a time. The files omit message, send “64” as text, exceed the limit or send an empty string.

```bash
python3 code/setup.py test missing wrong-type over empty
```

![Four 400 responses with four distinct validation reasons.](images/infra-verify-26.png)

*Four 400 responses with four distinct validation reasons.*

Wait for counts to settle. CloudWatch may take time to display recent calls. Run **count.sh** twice before starting. Compare differences since absolute counts depend on retries.

```bash
bash code/count.sh
python3 code/setup.py test missing wrong-type over empty | grep 400
bash code/count.sh
python3 code/setup.py test spaces
sleep 20
bash code/count.sh
```

![Four errors left 16 starts and 13 responses unchanged. Spaces alone increased starts to 17 while responses stayed at 13.](images/infra-verify-27.png)

*Four errors left 16 starts and 13 responses unchanged. Spaces alone increased starts to 17 while responses stayed at 13.*

The function logs a start before validation and a result after inference. A missing result alone cannot establish where a failed request stopped. Also check the application error and the order of operations in the code.

### 7. Compare responses through the complete API

![History selection before Converse](architecture/3-en.png)

*History selection before Converse*

1. Lambda receives the fixed question and scenario name.
2. The application selects a history and appends the question. Counts include the question and exclude the system instruction.
3. Nova Lite receives an independent call for each scenario.

```bash
python3 code/setup.py test native full none window summary
```

![Repeat of the three reduced cases. Only the summary retained the laptop reference.](images/infra-verify-28.png)

*Repeat of the three reduced cases. Only the summary retained the laptop reference.*

Here is one API Gateway run. Timing covers the SDK call inside Lambda, excluding the rest of the request path. The repeat capture may show different timings.

Mode | History | Input / output tokens | ms | Answer
---|---|---|---|---
InvokeModel | full | 135 / 12 | 437 | 14 days
Converse | full | 135 / 12 | 603 | 14 days
Converse | none | 51 / 12 | 433 | Which product?
Converse | window | 79 / 12 | 463 | Which product?
Converse | summary | 76 / 11 | 440 | 14 days

In **CloudWatch → Logs → Log groups → /aws/lambda/PayloadPilot**, search for `PAYLOADPILOT_RESULT` or read the same events below. These are observations from one lab run, not a benchmark.

```bash
python3 code/setup.py audit
```

![An earlier snapshot before retries. Compare history, inputTokens and ms.](images/infra-verify-29.png)

*An earlier snapshot before retries. Compare history, inputTokens and ms.*

The summary used **59 fewer input tokens** than the full history. It preserved the product while the last exchange about Saturday lost it. In production, include the cost of generating and updating summaries. A customer correction must also change the summary.

### 8. What would the SageMaker AI contract look like?

The endpoint container determines the input format. In [contract.py](code/contract.py) we simulate a container expecting `inputs` and `parameters.max_new_tokens`. This local check accepts that shape and rejects an object containing only messages. No endpoint was created or invoked. For a live integration check [InvokeEndpoint](https://docs.aws.amazon.com/sagemaker/latest/APIReference/API_runtime_InvokeEndpoint.html), ContentType and the container's deserializer.

```bash
python3 code/contract.py
```

### 9. Remove the resources

Check names and ID. Continue only if these resources were created for this session. Deleting the group removes the test logs.

```bash
cat .rest-id
python3 code/check.py
```

![Inventory before cleanup. The role is reusable.](images/infra-cleanup-30.png)

*Inventory before cleanup. The role is reusable.*

Remove the API entry point first, followed by compute and logs. If you lack deletion rights, give the ID to your administrator.

```bash
python3 code/setup.py delete-api
python3 code/setup.py delete-function
python3 code/setup.py delete-logs
```

![Confirmations identify the deleted API, function and group.](images/infra-cleanup-31.png)

*Confirmations identify the deleted API, function and group.*

Run `python3 code/check.py` again. The helper combines the inventory queries used in the screenshots. Check that all three lists are empty. If deletion is still in progress, check again.

![The lists are empty. We kept the role and student permissions for reuse.](images/infra-cleanup-32.png)

*The lists are empty. We kept the role and student permissions for reuse.*

To remove only the disposable clone, return home and review the files before confirming. For a one-time IAM setup, ask the administrator to revoke access as described in the guide.

```bash
cd ~
rm -ri -- hands-on-bedrock-payload-engineering
```

## Troubleshooting

- **AccessDenied** — if the Playground works but Lambda fails, check the function role and inference profile Regions. If API creation fails on `/tags/`, use the administrator's empty API.
- **HTTP 400** — check Content-Type and the file used. Use full.json in API tests and lambda-full.json for direct function tests.
- **HTTP 500/502** — check .rest-id, the proxy integration, test-stage permission and function logs before retrying.

## Exam tips

- To reject invalid bodies before integration, look for a REST API model and validator. Meaning-dependent rules may require code.
- Converse standardizes messages across supported models. InvokeModel uses the native contract. Lowering maxTokens caps output and cannot recover lost context.

## Summary and conclusion

The customer's question stayed the same. What changed was the information reaching the model. Two versions had three messages, but only the one retaining the product could give a deadline. When debugging an assistant, first check whether the request reached the function and then whether the context contained the fact needed to answer.
