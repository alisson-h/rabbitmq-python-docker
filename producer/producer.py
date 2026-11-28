# Produtor da cantina do CEFET Divinópolis.
# Simula o caixa anotando pedidos e mandando cada um para a fila,
# onde a cozinha (o consumidor) vai pegar e preparar.

import json
import os
import random
import time
from datetime import datetime

import pika

HOST = os.getenv("RABBITMQ_HOST", "rabbitmq")
USUARIO = os.getenv("RABBITMQ_DEFAULT_USER")
SENHA = os.getenv("RABBITMQ_DEFAULT_PASS")
FILA = os.getenv("QUEUE_NAME", "pedidos_cantina")
QUANTIDADE = int(os.getenv("MESSAGE_COUNT", "10"))
INTERVALO = float(os.getenv("INTERVAL", "1"))

CARDAPIO = [
    "pão de queijo",
    "coxinha",
    "café com leite",
    "suco de laranja",
    "misto quente",
    "pastel de carne",
    "bolo de fubá",
]


def conectar():
    """Tenta conectar algumas vezes, caso o broker ainda esteja subindo."""
    credenciais = pika.PlainCredentials(USUARIO, SENHA)
    parametros = pika.ConnectionParameters(host=HOST, credentials=credenciais)

    for tentativa in range(1, 31):
        try:
            return pika.BlockingConnection(parametros)
        except pika.exceptions.AMQPConnectionError:
            print(f"[CAIXA] RabbitMQ ainda não respondeu (tentativa {tentativa}/30)...")
            time.sleep(3)

    raise SystemExit("[CAIXA] Não consegui conectar no RabbitMQ. Desisti.")


conexao = conectar()
canal = conexao.channel()

# durable=True: a fila continua existindo mesmo se o RabbitMQ reiniciar
canal.queue_declare(queue=FILA, durable=True)

print(f"[CAIXA] Conectado em '{HOST}'. Mandando {QUANTIDADE} pedidos para a fila '{FILA}'.")

for numero in range(1, QUANTIDADE + 1):
    pedido = {
        "pedido": numero,
        "item": random.choice(CARDAPIO),
        "quantidade": random.randint(1, 3),
        "horario": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
    }

    canal.basic_publish(
        exchange="",
        routing_key=FILA,
        body=json.dumps(pedido, ensure_ascii=False),
        # delivery_mode=2: a mensagem é gravada em disco, não só na memória
        properties=pika.BasicProperties(delivery_mode=2),
    )

    print(f"[CAIXA] Enviado pedido #{numero}: {pedido['quantidade']}x {pedido['item']} às {pedido['horario']}")
    time.sleep(INTERVALO)

print("[CAIXA] Todos os pedidos foram enviados. Fechando o caixa.")
conexao.close()
