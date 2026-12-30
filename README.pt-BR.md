# Hands-on | Engenharia de payloads com Amazon Bedrock, API Gateway e AWS Lambda

[English](README.md) · **PayloadPilot** · AIP-C01 · Skill 1.3.3

Em um chat de atendimento, o cliente costuma mencionar o produto uma vez e seguir a conversa. Quando pergunta “Quanto tempo tenho para devolver?”, o atendente sabe a que ele se refere.

O modelo só consegue usar o contexto que a aplicação envia naquela chamada. O corpo da requisição, também chamado de *payload*, pode estar perfeitamente formatado e ainda assim deixar de fora o detalhe que muda a resposta.

Vamos comparar quatro versões da mesma conversa e acompanhar uma requisição inválida até o ponto em que ela é rejeitada. Você vai usar o console da AWS e o CloudShell integrado, sem instalar nada no computador.

## Conhecendo o PayloadPilot

O PayloadPilot é uma API de teste para a equipe de uma loja fictícia. A loja aceita a devolução de notebooks em 14 dias e de fones de ouvido em 30. O cliente comprou um notebook, mas as últimas mensagens só falam sobre o horário da loja no sábado.

Qual é o menor histórico que ainda permite informar o prazo correto? Você fará o papel do aplicativo pelo botão **Test**. O código usa falas fictícias em inglês e um resumo escrito à mão. Não há banco de sessões, site público ou geração automática do resumo.

## Arquitetura de inferência com validação na API REST

![O caminho da requisição desde o teste até os logs](architecture/1-pt.png)

*O caminho da requisição desde o teste até os logs*

1. O CloudShell envia um teste autenticado. A aba **Test** do console oferece a mesma operação.
2. O API Gateway confere o JSON antes de executar a integração.
3. A Lambda valida o conteúdo e intercala as mensagens de cliente e assistente.
4. O Amazon Nova Lite recebe as instruções da loja e o histórico selecionado via Bedrock.
5. A função registra o início de cada chamada e as métricas de cada resposta no CloudWatch Logs. Ela não grava o texto do cliente nos logs da função.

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

## Antes de começar

- [ ] Entre no [console da AWS](https://console.aws.amazon.com/) com uma identidade de laboratório e selecione **US East (N. Virginia)**. Reserve 45 a 75 minutos.
- [ ] Confira o acesso ao CloudShell, Lambda, API Gateway REST, CloudWatch Logs e Nova Lite 1.0. O perfil `us.amazon.nova-lite-v1:0` pode encaminhar dados a outras regiões dos EUA. Use somente os exemplos fictícios e confirme que sua organização permite esse processamento.
- [ ] Use uma conta de teste sem recursos chamados PayloadPilot. Se os nomes já estiverem em uso, pare. Combine com o administrador a preparação de acesso descrita abaixo.

**Custo estimado em us-east-1 em 30/12/2026** — menos de US$ 1 para algumas dezenas de chamadas curtas, sem contar créditos ou impostos. Consulte os preços de [Bedrock](https://aws.amazon.com/bedrock/pricing/), [Lambda](https://aws.amazon.com/lambda/pricing/), [API Gateway](https://aws.amazon.com/api-gateway/pricing/) e [logs](https://aws.amazon.com/cloudwatch/pricing/). Repetições e retenção de logs alteram o total.

## Conhecendo a estrutura do projeto

📂 **hands-on-bedrock-payload-engineering** — abra estes arquivos no GitHub para acompanhar o caminho da pergunta. O clone só baixa os arquivos.

- 📄 [samples/full.json](samples/full.json) — o que o cliente envia à API.
- 📄 [code/schema.json](code/schema.json) — os limites do pedido.
- 📄 [code/lambda_function.py](code/lambda_function.py) — monta a conversa e chama o modelo.
- 📄 [code/setup.py](code/setup.py) — cria, testa ou remove um componente por vez. Salva o ID da API em `.rest-id`.

☁️ **O que será criado**

Recurso | Nome | Uso
---|---|---
IAM | PayloadPilotWorker | A função assume esse papel para invocar o Nova Lite e escrever logs.
IAM | PayloadPilotOperators / PayloadPilotConsole | Grupo e política do aluno no ambiente de teste.
CloudWatch Logs | /aws/lambda/PayloadPilot | Permite comparar os pedidos enviados com as execuções reais. Retenção de um dia.
AWS Lambda | PayloadPilot | Executa o código Python 3.13 com 256 MB e até 25 segundos.
API Gateway REST | PayloadPilot | Valida o POST na raiz e chama a função. Não publique um estágio.

## Passo a passo

### 1. O que o modelo sabe antes de receber o histórico?

Abra **Amazon Bedrock → Playgrounds → Chat / Text**. A primeira experiência isola uma variável. A regra contém dois prazos, mas o cliente ainda não disse qual produto comprou. Observe se o modelo pede esclarecimento ou arrisca um número.

![Selecione o modo Chat e clique em Select model.](images/infra-console-01.png)

*Selecione o modo Chat e clique em Select model.*

Escolha **Amazon → Nova Lite 1.0 → Apply**. Usamos a opção sob demanda no Playground. As chamadas do código usam o perfil dos EUA.

![Confirme a versão do modelo antes de aplicar.](images/infra-console-02.png)

*Confirme a versão do modelo antes de aplicar.*

Cole o texto abaixo no campo de mensagem. **Run** inicia a primeira inferência cobrada. Aqui a regra e a pergunta ficam juntas para facilitar o teste manual.

```text
Fictional shop. Laptops can be returned within 14 days, headphones within 30 days. If the product is unknown, ask which product. Do not guess. Reply in English in one short sentence.

Customer: How long do I have to return it?
```

![A pergunta usa “it” sem identificar o produto.](images/infra-console-03.png)

*A pergunta usa “it” sem identificar o produto.*

Antes de continuar, leia a resposta. Um pedido de esclarecimento é útil aqui. Dar um prazo sem conhecer o produto seria um erro.

![Na execução registrada, o modelo perguntou qual era o produto.](images/infra-verify-04.png)

*Na execução registrada, o modelo perguntou qual era o produto.*

Clique no lápis **Edit prompt**. Substitua a última linha por `Customer: I bought a laptop yesterday. How long do I have to return it?` e confirme em **Confirm edit**. Você está repetindo o teste com uma informação a mais.

![O modelo agora aplicou a regra de 14 dias para notebooks.](images/infra-verify-05.png)

*O modelo agora aplicou a regra de 14 dias para notebooks.*

### 2. Prepare o ambiente e confira os arquivos

No topo do console, abra **CloudShell** e aguarde o prompt. Use o ambiente padrão com armazenamento persistente disponível. O Git, a AWS CLI e o Python já vêm instalados e a sessão fornece as credenciais. Se o terminal reabrir na pasta inicial, volte à pasta do projeto.

```bash
export AWS_DEFAULT_REGION=us-east-1 AWS_PAGER=""
git clone --depth 1 https://github.com/higorbarbosa/hands-on-bedrock-payload-engineering.git
cd hands-on-bedrock-payload-engineering
ls code samples
```

**Preparação administrativa.** Se o papel ainda não existir, peça ao administrador que siga o [guia de acesso](code/README.md). Ele cria o papel e o grupo uma vez. No nosso ambiente, o administrador também criou a API vazia com a tag do laboratório. Isso evita permitir que o aluno marque APIs de outros projetos. Anote o ID recebido para a etapa 5.

```bash
aws iam get-role --role-name PayloadPilotWorker --query Role.RoleName
echo "$AWS_DEFAULT_REGION"
pwd
ls code samples
```

![Confira o papel, a região e os diretórios. A versão publicada inclui utilitários adicionais de verificação.](images/infra-create-06.png)

*Confira o papel, a região e os diretórios. A versão publicada inclui utilitários adicionais de verificação.*

Execute [examples.py](code/examples.py) para validar os exemplos localmente no CloudShell. Compare os dois formatos. O API Gateway recebe o objeto diretamente. Já o evento de teste da Lambda carrega o mesmo objeto serializado em `body`.

```bash
python3 code/examples.py
cat samples/full.json samples/lambda-full.json
```

![Um exemplo inválido recebe OK quando a verificação confirma a rejeição esperada.](images/infra-verify-07.png)

*Um exemplo inválido recebe OK quando a verificação confirma a rejeição esperada.*

### 3. Compare InvokeModel e Converse

Abra o código da função e localize `RULES`, `DIALOG` e `SUMMARY`. A aplicação envia a regra separada em `system`. A pergunta sempre vem no fim. Em `DIALOG[-2:]`, o Python preserva apenas a última troca completa.

```bash
sed -n '5,19p' code/lambda_function.py
```

![O nome do produto está no começo da conversa e no resumo.](images/infra-verify-08.png)

*O nome do produto está no começo da conversa e no resumo.*

[compare.py](code/compare.py) chama o modelo diretamente com a identidade do CloudShell. A primeira execução prepara o [JSON nativo do Nova](https://docs.aws.amazon.com/nova/latest/userguide/complete-request-schema.html) com `schemaVersion` e lê o corpo da resposta. A segunda passa os campos ao SDK via [Converse](https://docs.aws.amazon.com/bedrock/latest/userguide/conversation-inference-call.html). Mantemos o mesmo modelo, temperatura zero e limite de 64 tokens de saída.

```bash
sed -n '37,48p' code/lambda_function.py
python3 code/compare.py native full
```

![As duas APIs retornaram 14 dias com 135 tokens de entrada. Uma amostra não determina a API mais rápida.](images/infra-verify-09.png)

*As duas APIs retornaram 14 dias com 135 tokens de entrada. Uma amostra não determina a API mais rápida.*

Agora compare o histórico com quatro chamadas Converse. Antes de rodar, tente prever qual das duas versões com três mensagens ainda contém “laptop”.

```bash
python3 code/compare.py full none window summary
```

![A janela curta perdeu o produto. O resumo permitiu recuperar o prazo.](images/infra-verify-10.png)

*A janela curta perdeu o produto. O resumo permitiu recuperar o prazo.*

### 4. Crie e teste a função Lambda

O primeiro comando cria o grupo de logs com retenção de um dia. O segundo empacota a função e aguarda o estado **Active**. Se um recurso já existir, interrompa o exercício e confira a propriedade dele antes de continuar.

```bash
python3 code/setup.py logs
python3 code/setup.py function
```

![A função está pronta para receber eventos.](images/infra-create-11.png)

*A função está pronta para receber eventos.*

Abra **Lambda → Functions → PayloadPilot → Configuration → General configuration**. Os 25 segundos limitam a duração da função. O limite de tokens restringe a geração de texto. São controles independentes.

![Confira os 256 MB de memória e o tempo limite.](images/infra-console-12.png)

*Confira os 256 MB de memória e o tempo limite.*

Volte ao CloudShell para testar o papel da função com as duas APIs. O primeiro 200 confirma a invocação da Lambda. Abra o arquivo e confira também `statusCode`, `answer` e `stop`.

```bash
for mode in native full; do
  aws lambda invoke --function-name PayloadPilot --payload fileb://samples/lambda-$mode.json reply.json --query StatusCode
  python3 -m json.tool reply.json
done
```

![O campo body inclui a resposta e o consumo do modelo.](images/infra-verify-13.png)

*O campo body inclui a resposta e o consumo do modelo.*

Para repetir pela interface, abra **Test → Create new event**. Cole [lambda-full.json](samples/lambda-full.json) no **Event JSON**. Mantenha o evento privado e clique em **Test**, sem salvar.

![As aspas escapadas pertencem ao texto JSON dentro de body.](images/infra-console-14.png)

*As aspas escapadas pertencem ao texto JSON dentro de body.*

Abra **Details** e confira se o corpo contém o prazo correto. Uma execução bem-sucedida ainda pode devolver um erro da aplicação.

![O indicador verde confirma que a função terminou sem exceção.](images/infra-verify-15.png)

*O indicador verde confirma que a função terminou sem exceção.*

### 5. Configure o contrato da API REST

Use o ID da API vazia criada pelo administrador. Se você tem autorização para criar a API com a tag, pode executar `python3 code/setup.py api` em vez de informar o ID. Escolha apenas um caminho. O comando seguinte confere nome e tag antes de prosseguir.

```bash
read -p 'PayloadPilot REST API ID: ' API_ID
echo "$API_ID" > .rest-id
aws apigateway get-rest-api --rest-api-id "$(cat .rest-id)" --query '[name,id,tags,endpointConfiguration.types]'
```

![A API é regional e tem a tag Lab=PayloadPilot.](images/infra-create-16.png)

*A API é regional e tem a tag Lab=PayloadPilot.*

Abra [schema.json](code/schema.json). A API exige quatro campos, recusa propriedades extras e aceita inteiros de 16 a 128 em `maxTokens`. Esse intervalo é uma escolha da loja. Leia o contrato antes de criá-lo.

![O schema salvo mostra os valores permitidos para mode e history.](images/infra-verify-17.png)

*O schema salvo mostra os valores permitidos para mode e history.*

No CloudShell, execute a etapa abaixo uma vez. Em **API Gateway → APIs → PayloadPilot → Models**, procure o modelo. Aqui “modelo” significa a descrição do JSON aceito pela API.

```bash
python3 code/setup.py schema
```

![ReturnRequest é o contrato do corpo application/json.](images/infra-create-18.png)

*ReturnRequest é o contrato do corpo application/json.*

Associe o validador ao POST na raiz. A integração proxy encaminha o evento para a Lambda. A permissão de invocação fica restrita ao POST da etapa interna de testes desta API.

```bash
python3 code/setup.py method
python3 code/setup.py connect
```

![ValidateBody confere o corpo antes da integração.](images/infra-create-19.png)

*ValidateBody confere o corpo antes da integração.*

Confira os campos abaixo. O valor false em parâmetros deixa de fora dessa validação os parâmetros de URL e cabeçalhos. **Não clique em Deploy API**. O teste usa o plano de gerenciamento e não verifica a autenticação de um cliente externo.

```bash
aws apigateway get-request-validators --rest-api-id "$(cat .rest-id)" --query items
aws apigateway get-stages --rest-api-id "$(cat .rest-id)" --query 'item[].stageName'
```

![Validação do corpo ativa e lista de estágios vazia.](images/infra-verify-20.png)

*Validação do corpo ativa e lista de estágios vazia.*

Em **Resources → / → POST → Method request**, confira **AWS_IAM**, **ValidateBody** e **ReturnRequest** para `application/json` e `$default`. Abra **Integration request** para identificar o destino.

![A integração proxy aponta para a Lambda PayloadPilot em us-east-1.](images/infra-console-21.png)

*A integração proxy aponta para a Lambda PayloadPilot em us-east-1.*

### 6. Descubra quem devolveu o erro 400

![O mesmo código de erro pode vir de duas etapas diferentes.](architecture/2-pt.png)

*O mesmo código de erro pode vir de duas etapas diferentes.*

1. O [validador do API Gateway](https://docs.aws.amazon.com/apigateway/latest/developerguide/api-gateway-method-request-validation.html) recusa uma mensagem com zero caracteres.
2. Espaços contam como caracteres. A Lambda usa `strip()` para reconhecer uma mensagem sem conteúdo.
3. Só uma mensagem aceita pelas duas verificações segue para o Bedrock.

Em **POST → Test**, informe `Content-Type: application/json` em **Headers**. Cole [full.json](samples/full.json) em **Request body** e clique em **Test**. Aqui você não usa o envelope body da Lambda.

![O cliente envia a pergunta e os três parâmetros do teste.](images/infra-console-22.png)

*O cliente envia a pergunta e os três parâmetros do teste.*

Confira **Status 200** e o prazo de 14 dias. Repita no CloudShell com uma segunda entrada vazia para estabelecer um contraste.

```bash
python3 code/setup.py test full empty
```

![O primeiro corpo passou. O segundo falhou na regra de comprimento mínimo.](images/infra-verify-23.png)

*O primeiro corpo passou. O segundo falhou na regra de comprimento mínimo.*

Volte à aba **Test** e troque apenas 64 por 129. Clique em **Test** e leia o fim de **Logs**.

![O log identifica o máximo de 128 e o valor enviado de 129.](images/infra-console-24.png)

*O log identifica o máximo de 128 e o valor enviado de 129.*

Compare essa mensagem com o que o cliente recebe em **Response body**.

![A resposta HTTP 400 contém uma descrição genérica do erro.](images/infra-verify-25.png)

*A resposta HTTP 400 contém uma descrição genérica do erro.*

Agora altere uma regra por vez. Os arquivos removem message, enviam “64” como texto, excedem o máximo ou enviam uma string vazia.

```bash
python3 code/setup.py test missing wrong-type over empty
```

![Quatro respostas 400 e quatro motivos distintos no log de validação.](images/infra-verify-26.png)

*Quatro respostas 400 e quatro motivos distintos no log de validação.*

Espere a contagem estabilizar. O CloudWatch pode demorar a exibir as últimas chamadas. Rode **count.sh** duas vezes antes de começar. Compare a diferença, pois o número absoluto depende das repetições.

```bash
bash code/count.sh
python3 code/setup.py test missing wrong-type over empty | grep 400
bash code/count.sh
python3 code/setup.py test spaces
sleep 20
bash code/count.sh
```

![Os quatro erros mantiveram 16 inícios e 13 respostas. Só espaços elevou os inícios a 17, com as mesmas 13 respostas.](images/infra-verify-27.png)

*Os quatro erros mantiveram 16 inícios e 13 respostas. Só espaços elevou os inícios a 17, com as mesmas 13 respostas.*

A função registra o início antes de validar e o resultado depois da inferência. Em caso de falha, a ausência do resultado por si só não prova onde o fluxo parou. Confira também o erro da aplicação e a ordem das instruções no código.

### 7. Compare as respostas da API completa

![Seleção de histórico antes da chamada Converse](architecture/3-pt.png)

*Seleção de histórico antes da chamada Converse*

1. A Lambda recebe a pergunta fixa e o nome do cenário.
2. A aplicação seleciona um histórico e acrescenta a pergunta. A contagem inclui a pergunta e exclui a instrução do sistema.
3. O Nova Lite recebe uma chamada independente para cada cenário.

```bash
python3 code/setup.py test native full none window summary
```

![Repetição dos três casos reduzidos. Apenas o resumo manteve a referência ao notebook.](images/infra-verify-28.png)

*Repetição dos três casos reduzidos. Apenas o resumo manteve a referência ao notebook.*

Veja uma rodada pelo API Gateway. O tempo mede a chamada ao SDK dentro da Lambda, sem o restante do percurso. A captura da repetição pode mostrar outros tempos.

Modo | Histórico | Tokens de entrada / saída | ms | Resposta
---|---|---|---|---
InvokeModel | full | 135 / 12 | 437 | 14 dias
Converse | full | 135 / 12 | 603 | 14 dias
Converse | none | 51 / 12 | 433 | Qual produto?
Converse | window | 79 / 12 | 463 | Qual produto?
Converse | summary | 76 / 11 | 440 | 14 dias

Em **CloudWatch → Logs → Log groups → /aws/lambda/PayloadPilot**, pesquise `PAYLOADPILOT_RESULT` ou consulte os mesmos eventos pelo comando abaixo. Os números registrados são de uma rodada do laboratório, sem valor estatístico.

```bash
python3 code/setup.py audit
```

![Registro intermediário dos testes, antes das repetições. Compare history, inputTokens e ms.](images/infra-verify-29.png)

*Registro intermediário dos testes, antes das repetições. Compare history, inputTokens e ms.*

O resumo usou **59 tokens de entrada a menos** que o histórico completo. Ele preservou o produto, ao contrário da última troca sobre sábado. Em produção, inclua também o custo de gerar e atualizar o resumo. Se o cliente corrigir o produto, o resumo precisa mudar.

### 8. Como seria o contrato no SageMaker AI?

O formato de entrada depende do contêiner do endpoint. Em [contract.py](code/contract.py), simulamos um contêiner que espera `inputs` e `parameters.max_new_tokens`. O teste local aceita esse formato e rejeita um objeto com apenas messages. Nenhum endpoint foi criado ou invocado. Em uma integração real, confira [InvokeEndpoint](https://docs.aws.amazon.com/sagemaker/latest/APIReference/API_runtime_InvokeEndpoint.html), o ContentType e o código de desserialização do contêiner.

```bash
python3 code/contract.py
```

### 9. Remova os recursos

Confira os nomes e o ID. Prossiga apenas se esses recursos foram criados para esta sessão. A exclusão do grupo remove os registros dos testes.

```bash
cat .rest-id
python3 code/check.py
```

![Inventário antes da limpeza. O papel é reutilizável.](images/infra-cleanup-30.png)

*Inventário antes da limpeza. O papel é reutilizável.*

Remova primeiro a entrada da API e depois o processamento e os logs. Se não tiver acesso à exclusão, informe o ID ao administrador.

```bash
python3 code/setup.py delete-api
python3 code/setup.py delete-function
python3 code/setup.py delete-logs
```

![As confirmações identificam a API, a função e o grupo removidos.](images/infra-cleanup-31.png)

*As confirmações identificam a API, a função e o grupo removidos.*

Execute novamente `python3 code/check.py`. O utilitário reúne as consultas de inventário usadas nas capturas. Verifique se as três listas estão vazias. Se a remoção ainda estiver em andamento, consulte de novo.

![As listas ficaram vazias. Mantivemos o papel e o acesso do aluno para reutilização.](images/infra-cleanup-32.png)

*As listas ficaram vazias. Mantivemos o papel e o acesso do aluno para reutilização.*

Para remover somente o clone descartável, volte à pasta inicial e confira os arquivos antes de confirmar. Se o IAM for exclusivo deste exercício, peça ao administrador para retirar as permissões conforme o guia.

```bash
cd ~
rm -ri -- hands-on-bedrock-payload-engineering
```

## Solução de problemas

- **AccessDenied** — se o Playground funciona e a função falha, confira o papel da função e as regiões do perfil de inferência. Se a criação da API falhar em `/tags/`, use a API vazia preparada pelo administrador.
- **HTTP 400** — confira o Content-Type e o arquivo usado. No teste da API use full.json. No teste direto da função use lambda-full.json.
- **HTTP 500/502** — verifique o ID em .rest-id, a integração proxy, a permissão do estágio de teste e os logs da função antes de repetir.

## Dicas para a prova

- Para recusar um corpo inválido antes da integração, procure o modelo e o validador da API REST. Regras que dependem do significado da mensagem podem exigir código.
- Converse padroniza mensagens para modelos compatíveis. InvokeModel usa o contrato nativo. Reduzir maxTokens limita a saída e não recupera contexto perdido.

## Resumo e conclusão

A pergunta do cliente permaneceu igual. O que mudou foi a informação que chegou ao modelo. Duas versões tinham três mensagens, mas só a que preservou o produto conseguiu informar o prazo. Ao revisar um assistente, verifique primeiro se o pedido chegou à função e depois se o contexto continha o fato necessário para responder.
