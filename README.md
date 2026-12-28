# Robô de comunicados

Lê uma planilha, escreve um e-mail para cada pessoa com ajuda de IA e só envia depois que alguém revisa e aprova.

A empresa (Aurora Café) e todas as pessoas são inventadas.

![Tela de revisão](docs/tela.png)

## O problema

Mandar comunicado um por um toma tempo e dá margem para erro: data trocada, pessoa esquecida, e-mail repetido. Automatizar tudo resolve o tempo, mas uma mensagem errada sai sem ninguém ver. Aqui o robô faz a parte repetitiva e a decisão de enviar continua com uma pessoa.

## Como funciona

1. **Planilha:** lê o Excel, separa as linhas com erro e avisa o motivo.
2. **Texto:** a IA (Gemini) escreve o assunto e a mensagem.
3. **Conferência:** se o texto não citar o nome, a data e o detalhe certos, é descartado e entra um modelo pronto.
4. **Revisão:** a pessoa edita, aprova ou recusa na tela.
5. **Envio:** o e-mail sai por SMTP ou, no modo simulado, vira um arquivo `.eml`.

## Rodar

Precisa de Python 3.11 ou mais novo. No Windows:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python app.py
```

Abra http://127.0.0.1:5000 e clique em **Usar exemplo**. Não precisa de chave nem de conta de e-mail: sem configuração, ele usa os modelos prontos e salva os e-mails na pasta `saida/`.

Para usar IA ou enviar de verdade, copie `.env.example` para `.env` e preencha. Para criar a planilha de exemplo com datas novas, rode `gerar_dados.py`.

## Decisões

- **Privacidade:** a IA recebe só o primeiro nome, a data e o detalhe. Sobrenome e e-mail não saem do computador. O plano gratuito do Gemini pode usar o conteúdo para melhorar os produtos do Google, então não use dados reais nele.
- **Sem envio repetido:** o SQLite tem uma regra de unicidade, e cada comunicado é reservado antes do envio. Dois cliques não geram dois e-mails.
- **Falha da IA não para o trabalho:** se a API estiver cheia, o robô tenta até três vezes. Se ainda não der, entra o modelo pronto, a tela mostra o motivo e um botão permite pedir o texto à IA de novo.
- **Teste seguro:** com `DESTINO_TESTE`, todos os e-mails vão para um único endereço.

## Limites

- No plano gratuito, o Gemini aceitou 5 pedidos por minuto e 20 por dia (dezembro de 2026). Numa planilha maior, parte dos textos começa com o modelo pronto.
- Foi feito para uma pessoa usar no próprio computador. Não tem login.
- A conferência garante que nome, data e detalhe aparecem, mas não que o resto do texto está certo. Por isso existe a revisão.

## Testes

```powershell
.venv\Scripts\python -m pip install pytest
.venv\Scripts\python -m pytest
```

## Tecnologias

Python, Flask, SQLite, openpyxl, API do Gemini e pytest.
