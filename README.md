# Grupo 10 — RabbitMQ + Python com Docker Compose

Projeto prático da disciplina **Programação Linux** (Engenharia de Computação — CEFET-MG, Unidade Divinópolis).  
O ambiente orquestra um broker **RabbitMQ** e duas aplicações em **Python** (usando a biblioteca `pika`) via **Docker Compose**, simulando o fluxo de pedidos da **Cantina do CEFET Divinópolis**:

- **`producer` (Caixa):** gera pedidos aleatórios em formato JSON (número sequencial, item do cardápio, quantidade e horário) e publica na fila durável `pedidos_cantina` com entrega persistente (`delivery_mode=2`).
- **`consumer` (Cozinha):** conecta-se ao broker pelo nome de serviço `rabbitmq`, consome um pedido por vez (`basic_qos(prefetch_count=1)`) e envia confirmação manual (`basic_ack`) somente após concluir o preparo.
- **`rabbitmq` (Broker):** servidor `rabbitmq:3-management` com portas AMQP (`5672`), painel web (`15672`), `hostname` fixo (`rabbitmq`), volume persistente (`rabbitmq_data`) e `healthcheck` via `check_port_connectivity`.

---

## Estrutura do Projeto

```text
grupo10-rabbitmq/
├── docker-compose.yml   # Orquestração comentada dos serviços e volumes
├── .env.example         # Modelo das variáveis de ambiente (sem senhas reais)
├── README.md            # Instruções para iniciar, testar, parar e remover
├── producer/
│   ├── Dockerfile       # Imagem Python 3.12-slim do produtor
│   ├── requirements.txt # Dependência pika==1.3.2
│   └── producer.py      # Código-fonte do caixa (produtor)
└── consumer/
    ├── Dockerfile       # Imagem Python 3.12-slim do consumidor
    ├── requirements.txt # Dependência pika==1.3.2
    └── consumer.py      # Código-fonte da cozinha (consumidor)
```

> **Segurança:** o arquivo `.env` real é ignorado pelo `.gitignore` e **não deve** ser incluído no repositório público nem no `.zip` final de entrega.

---

## Pré-requisitos

- **Docker Engine** instalado (ex.: Docker 24+ / 29+)
- **Docker Compose v2** (`docker compose` plugin)

Verifique no terminal:

```bash
docker --version
docker compose version
```

> **Nota sobre permissões:** caso o seu usuário não faça parte do grupo `docker`, adicione `sudo` antes de todos os comandos `docker` e `docker compose` abaixo.

---

## Variáveis de Ambiente (`.env.example`)

| Variável | Valor padrão de exemplo | Descrição |
| --- | --- | --- |
| `RABBITMQ_DEFAULT_USER` | `grupo10` | Usuário administrador criado no RabbitMQ |
| `RABBITMQ_DEFAULT_PASS` | `troque_esta_senha` | Senha do usuário (altere no seu `.env` local) |
| `RABBITMQ_HOST` | `rabbitmq` | Nome DNS do serviço broker na rede do Compose |
| `QUEUE_NAME` | `pedidos_cantina` | Nome da fila durável compartilhada |
| `MESSAGE_COUNT` | `10` | *(Opcional)* Quantidade de pedidos enviados pelo produtor |
| `INTERVAL` | `1` | *(Opcional)* Intervalo em segundos entre cada envio |

---

## Como Iniciar o Ambiente

1. Entre na pasta raiz do projeto:
   ```bash
   cd grupo10-rabbitmq
   ```
   *(Se clonou do GitHub, entre na pasta `rabbitmq-python-docker`; o arquivo `docker-compose.yml` fixa `name: grupo10-rabbitmq` para manter os nomes de rede, volume e imagens padronizados.)*

2. Crie o arquivo `.env` a partir do modelo:
   ```bash
   cp .env.example .env
   ```
   *(Opcional)* Edite o `.env` para definir a senha desejada antes de subir os containers.

3. Construa as imagens do produtor e do consumidor e inicie os serviços em segundo plano:
   ```bash
   docker compose up -d --build
   ```

4. Verifique o estado de todos os containers (incluindo os encerrados):
   ```bash
   docker compose ps -a
   ```
   Comportamento esperado:
   - **`rabbitmq`**: `Up ... (healthy)` — pronto para aceitar conexões AMQP e HTTP;
   - **`consumer`**: `Up ...` — aguardando novos pedidos continuamente;
   - **`producer`**: `Exited (0)` — comportamento esperado após enviar o lote inicial de 10 pedidos e encerrar.

---

## Como Testar

### 1. Comprovar entrega das mensagens (prova principal)
Compare as mensagens enviadas pelo caixa com as recebidas e confirmadas pela cozinha:

```bash
docker compose logs producer
docker compose logs consumer
```

Verifique na fila que todas as mensagens foram entregues (`messages = 0`), a fila é durável (`durable = true`) e há 1 consumidor conectado:

```bash
docker compose exec rabbitmq rabbitmqctl list_queues name durable messages consumers
```

### 2. Enviar um lote extra avulso (sem recriar o ambiente)
Você pode rodar uma nova instância temporária do produtor sobrescrevendo as variáveis de ambiente na linha de comando:

```bash
docker compose run --rm -e MESSAGE_COUNT=30 -e INTERVAL=0.5 producer
```

### 3. Painel web de gerenciamento
Acesse no navegador:

- **URL:** `http://localhost:15672`
- **Credenciais:** valores de `RABBITMQ_DEFAULT_USER` e `RABBITMQ_DEFAULT_PASS` configurados no `.env`.

Na aba **Queues and Streams**, clique na fila `pedidos_cantina` para visualizar o gráfico de mensagens enfileiradas (*Queued messages*) e as taxas de confirmação manual (*Deliver (manual ack)* / *Consumer ack*).

### 4. Comprovar comunicação pela rede interna
Confirme a rede `bridge` criada pelo Compose, a resolução DNS do nome `rabbitmq` dentro do container Python e a conexão ativa no broker:

```bash
docker network inspect grupo10-rabbitmq_default
docker compose exec consumer python -c "import socket; print(socket.gethostbyname('rabbitmq'))"
docker compose exec rabbitmq rabbitmqctl list_connections user peer_host state
```

### 5. Testar persistência após recriar os containers
Este roteiro comprova que mensagens não consumidas sobrevivem à remoção dos containers graças à fila durável, `delivery_mode=2`, `hostname: rabbitmq` e volume `rabbitmq_data`:

1. Pare apenas o consumidor (cozinha fechada):
   ```bash
   docker compose stop consumer
   ```
2. Envie 5 novos pedidos enquanto não há consumidor ativo:
   ```bash
   docker compose run --rm -e MESSAGE_COUNT=5 producer
   ```
3. Confirme que os 5 pedidos ficaram retidos na fila:
   ```bash
   docker compose exec rabbitmq rabbitmqctl list_queues
   ```
4. Remova os containers e a rede **sem** apagar o volume (não use `-v`):
   ```bash
   docker compose down
   ```
5. Suba um container novo apenas do broker e aguarde o `healthcheck`:
   ```bash
   docker compose up -d --wait rabbitmq
   ```
6. Confirme que os 5 pedidos continuam intactos na fila:
   ```bash
   docker compose exec rabbitmq rabbitmqctl list_queues
   ```
7. Suba novamente o consumidor e confira nos logs que os 5 pedidos originais foram entregues:
   ```bash
   docker compose up -d consumer
   docker compose logs consumer
   ```

---

## Como Parar o Ambiente

- **Pausar os serviços (mantém containers, rede e volume):**
  ```bash
  docker compose stop
  ```

- **Parar e remover containers e rede (mantém o volume `rabbitmq_data`):**
  ```bash
  docker compose down
  ```

---

## Como Remover Tudo (Limpeza Completa)

Para parar e remover containers, rede **e apagar o volume persistente** (`rabbitmq_data`):

```bash
docker compose down -v
```

Para remover também as imagens construídas/baixadas pelo projeto:

```bash
docker image rm grupo10-rabbitmq-producer grupo10-rabbitmq-consumer rabbitmq:3-management
```
*(Alternativa em comando único: `docker compose down -v --rmi all`.)*

---

## Comandos Úteis do Docker Compose

| Comando | Descrição |
| --- | --- |
| `docker compose up -d --build` | Constrói as imagens e sobe os containers em segundo plano. |
| `docker compose down` | Para e remove containers e rede (use `-v` para remover também volumes). |
| `docker compose ps -a` | Lista todos os containers do projeto, incluindo os já finalizados (`producer`). |
| `docker compose logs [serviço]` | Exibe os logs dos serviços (`producer`, `consumer`, `rabbitmq`); use `-f` para seguir em tempo real. |
| `docker compose exec <serviço> <cmd>` | Executa um comando dentro de um container em execução (ex.: `rabbitmqctl list_queues`). |
