# PayloadPilot · Access / Acesso

[English guide](../README.md) · [Guia PT-BR](../README.pt-BR.md)

**EN** — In a dedicated sandbox use CloudShell in us-east-1. The student needs existing CloudShell access, Lambda list access and permission to use Nova Lite in the Playground and through the US inference profile. Console panels may request additional read permissions. The REST lab does not require access to HTTP APIs. Never grant administrator access to solve a panel warning. Use separate administrator and student sessions. No credentials belong in this project.

**PT** — Use o CloudShell em us-east-1 em uma conta isolada. O aluno já deve ter acesso ao CloudShell, à listagem de funções Lambda e ao Nova Lite pelo Playground e pelo perfil dos EUA. Alguns painéis podem solicitar leituras adicionais. O lab REST não exige listar APIs HTTP. Não conceda acesso administrativo para eliminar avisos de um painel. Separe as sessões de aluno e administrador. Não salve credenciais neste projeto.

## Administrator only / Somente administrador

**EN** — Clone the project as in step 2. Run from the project root. Review [access.py](access.py) and the three generated files. Only proceed with unused names. The operator can pass this specific role to Lambda, manage the named function and logs, list REST APIs and manage APIs tagged Lab=PayloadPilot. Reserve that tag for this sandbox. These are reviewed examples of the permissions used, packaged after testing. Adapt for federation instead of creating a user.

**PT** — Clone como no passo 2 e execute na raiz. Revise [access.py](access.py) e os três arquivos gerados. Prossiga apenas com nomes livres. O operador pode passar esse papel à Lambda, gerenciar a função e logs do lab, listar APIs REST e gerenciar as APIs com Lab=PayloadPilot. Reserve essa tag para o exercício. Os exemplos reproduzem as permissões usadas e foram organizados após o teste. Em acesso federado, adapte o conjunto de permissões.

```bash
export AWS_DEFAULT_REGION=us-east-1 AWS_PAGER=""
python3 code/access.py "$(aws sts get-caller-identity --query Account --output text)"
cat trust.json worker.json operator.json
```

Once per sandbox / Uma vez por ambiente

```bash
read -p 'Existing IAM user: ' STUDENT
aws iam get-user --user-name "$STUDENT" --query User.UserName
aws iam create-role --role-name PayloadPilotWorker --assume-role-policy-document file://trust.json &&
aws iam put-role-policy --role-name PayloadPilotWorker --policy-name Inference --policy-document file://worker.json
aws iam create-group --group-name PayloadPilotOperators &&
aws iam put-group-policy --group-name PayloadPilotOperators --policy-name PayloadPilotConsole --policy-document file://operator.json &&
aws iam add-user-to-group --group-name PayloadPilotOperators --user-name "$STUDENT"
```

**EN** — For each run create one empty API. Share only the resulting ID with the student. This avoids granting general tagging access. Do not also run the student's optional api command.

**PT** — A cada execução, crie uma API vazia e passe somente o ID ao aluno. Assim, ele não precisa de permissão geral para aplicar tags. Não execute também o comando opcional api.

```bash
aws apigateway create-rest-api --name PayloadPilot --endpoint-configuration types=REGIONAL --tags Lab=PayloadPilot --query id --output text
```

## Student / Aluno

Use [examples.py](examples.py) before inference. Run [compare.py](compare.py) for direct calls. Follow the guides in order for [setup.py](setup.py). [count.sh](count.sh) counts starts and completed responses in the small lab log group. [check.py](check.py) lists matching resources. [contract.py](contract.py) runs offline. CloudShell supplies Python 3, boto3, Bash and AWS CLI. Verify with the following commands.

Use [examples.py](examples.py) antes da inferência e [compare.py](compare.py) para chamadas diretas. Siga os guias em ordem para [setup.py](setup.py). [count.sh](count.sh) conta inícios e respostas no grupo pequeno do lab. [check.py](check.py) lista os recursos. [contract.py](contract.py) funciona offline. Confira as ferramentas do CloudShell.

```bash
python3 --version
python3 -c 'import boto3; print(boto3.__version__)'
aws --version
git --version
```

## Optional IAM removal / Remoção opcional do IAM

Administrator only, after step 9, exclusively for disposable roles and groups created here with no other users or workloads. Skip when reusing IAM.

Somente administrador, após o passo 9, exclusivamente para recursos IAM descartáveis criados aqui e sem outros usuários ou dependências. Pule se houver reutilização.

```bash
aws iam remove-user-from-group --group-name PayloadPilotOperators --user-name "$STUDENT" &&
aws iam delete-group-policy --group-name PayloadPilotOperators --policy-name PayloadPilotConsole &&
aws iam delete-group --group-name PayloadPilotOperators
aws iam delete-role-policy --role-name PayloadPilotWorker --policy-name Inference &&
aws iam delete-role --role-name PayloadPilotWorker
```
