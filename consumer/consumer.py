# Consumidor da cantina do CEFET Divinópolis.
# Faz o papel da cozinha: fica esperando pedidos chegarem na fila,
# "prepara" cada um e avisa o RabbitMQ que terminou (ack).

import json
import os
import time

import pika

HOST = os.getenv("RABBITMQ_HOST", "rabbitmq")
USUARIO = os.getenv("RABBITMQ_DEFAULT_USER")
SENHA = os.getenv("RABBITMQ_DEFAULT_PASS")
FILA = os.getenv("QUEUE_NAME", "pedidos_cantina")


def conectar():
    """Fica tentando até o RabbitMQ estar pronto para receber conexões."""
    credenciais = pika.PlainCredentials(USUARIO, SENHA)
    parametros = pika.ConnectionParameters(host=HOST, credentials=credenciais)

    tentativa = 1
    while True:
        try:
            return pika.BlockingConnection(parametros)
        except pika.exceptions.AMQPConnectionError:
            print(f"[COZINHA] Esperando o RabbitMQ ficar pronto (tentativa {tentativa})...")
            tentativa += 1
            time.sleep(3)


def preparar_pedido(canal, metodo, propriedades, corpo):
    pedido = json.loads(corpo)
    print(
        f"[COZINHA] Recebido pedido #{pedido['pedido']}: "
        f"{pedido['quantidade']}x {pedido['item']} (feito às {pedido['horario']})"
    )

    time.sleep(1)  # finge que está preparando

    # Só agora confirmamos. Se a cozinha cair antes disso,
    # o RabbitMQ devolve o pedido para a fila e ninguém fica sem lanche.
    canal.basic_ack(delivery_tag=metodo.delivery_tag)
    print(f"[COZINHA] Pedido #{pedido['pedido']} pronto!")


conexao = conectar()
canal = conexao.channel()

canal.queue_declare(queue=FILA, durable=True)

# Pega um pedido por vez: só recebe o próximo depois de confirmar o atual
canal.basic_qos(prefetch_count=1)
canal.basic_consume(queue=FILA, on_message_callback=preparar_pedido, auto_ack=False)

print(f"[COZINHA] Conectada em '{HOST}'. Aguardando pedidos na fila '{FILA}'...")

try:
    canal.start_consuming()
except KeyboardInterrupt:
    print("[COZINHA] Encerrando o expediente.")
    canal.stop_consuming()
    conexao.close()
