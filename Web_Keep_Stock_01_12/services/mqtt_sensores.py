import json
import os
import ssl
import uuid

# Carrega o .env mesmo que este arquivo seja importado antes do app
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

try:
    import paho.mqtt.client as mqtt
except Exception:
    mqtt = None

try:
    import pymysql
except Exception:
    pymysql = None


_cliente_mqtt = None


def log(*args):
    # flush=True faz a mensagem aparecer na hora no terminal do VS Code
    print(*args, flush=True)


# ==========================================
# 1. BANCO DE DADOS
# ==========================================

def conectar_banco():
    return pymysql.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORTA", "3306")),
        user=os.getenv("DB_USUARIO", "root"),
        password=os.getenv("DB_SENHA", ""),
        database=os.getenv("DB_NOME", "Keep_Stock"),
        charset="utf8mb4",
        autocommit=True,
    )


def salvar_leitura(dados):
    # Grava uma leitura do ESP32 na tabela leituras
    if pymysql is None:
        log("Leitura não salva: pymysql não instalado. Instale com: pip install pymysql")
        return

    device_id = dados.get("device_id")
    temperatura = dados.get("temperatura")
    umidade = dados.get("umidade")
    status = dados.get("status", "")

    if not device_id or temperatura is None:
        log(f"Aviso: leitura incompleta ignorada: {dados}")
        return

    conexao = conectar_banco()
    try:
        with conexao.cursor() as cursor:
            # Liga a leitura ao sensor cadastrado com o mesmo device_id
            cursor.execute(
                "SELECT id_sensor FROM sensores WHERE device_id = %s LIMIT 1",
                (device_id,),
            )
            linha = cursor.fetchone()
            id_sensor = linha[0] if linha else None

            # Confira se os nomes das colunas batem com a sua tabela leituras
            cursor.execute(
                "INSERT INTO leituras (device_id, id_sensor, temperatura, umidade, `timestamp`) "
                "VALUES (%s, %s, %s, %s, NOW())",
                (device_id, id_sensor, temperatura, umidade),
            )
    finally:
        conexao.close()

    if id_sensor is None:
        log(f"Aviso: nenhum sensor cadastrado com device_id '{device_id}'. Leitura salva sem id_sensor.")

    log(f"Leitura salva: {device_id} | {temperatura} °C | {umidade}% | {status}")


# ==========================================
# 2. MQTT
# ==========================================

def iniciar_mqtt(ao_receber_leitura=salvar_leitura):
    # Recebe as leituras que o ESP32 publica no broker (main.py do dispositivo)
    global _cliente_mqtt

    if _cliente_mqtt is not None:
        return _cliente_mqtt

    broker = os.getenv("MQTT_BROKER", "")
    if not broker:
        log("MQTT desativado: informe o MQTT_BROKER no arquivo .env.")
        return None
    if mqtt is None:
        log("MQTT desativado: paho-mqtt não instalado. Instale com: pip install paho-mqtt")
        return None

    topico = os.getenv("MQTT_TOPICO", "sensores/leitura")
    porta = int(os.getenv("MQTT_PORTA", "8883"))

    log(f"MQTT: conectando a {broker}:{porta} | tópico: {topico}")

    def ao_conectar(cliente, dados, flags, codigo, propriedades=None):
        if codigo.is_failure:
            log(f"MQTT recusou a conexão: {codigo}. Confira usuário, senha e broker no .env.")
            return
        log(f"MQTT conectado ao broker ({codigo}). Ouvindo o tópico {topico}")
        cliente.subscribe(topico)

    def ao_falhar(cliente, dados):
        log(f"MQTT: não foi possível alcançar {broker}:{porta}. Tentando de novo...")

    def ao_desconectar(cliente, dados, flags, codigo, propriedades=None):
        log(f"MQTT desconectado ({codigo}). Tentando reconectar...")

    def ao_receber(cliente, dados, mensagem):
        log(f"Mensagem recebida: {mensagem.payload.decode(errors='replace')}")
        try:
            ao_receber_leitura(json.loads(mensagem.payload))
        except Exception as e:
            log(f"Aviso: mensagem MQTT ignorada: {type(e).__name__}: {e}")

    cliente = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"keepstock-{uuid.uuid4().hex[:8]}",
    )

    # Usuario e senha so quando o broker exige (o broker publico nao usa)
    usuario = os.getenv("MQTT_USUARIO", "")
    if usuario:
        cliente.username_pw_set(usuario, os.getenv("MQTT_SENHA", ""))

    # TLS so na porta 8883 (o broker publico usa 1883, sem TLS)
    if porta == 8883:
        cliente.tls_set_context(ssl.create_default_context())

    cliente.on_connect = ao_conectar
    cliente.on_connect_fail = ao_falhar
    cliente.on_disconnect = ao_desconectar
    cliente.on_message = ao_receber

    # connect_async + loop_start reconectam sozinhos se a internet cair
    cliente.connect_async(broker, porta, keepalive=60)
    cliente.loop_start()

    _cliente_mqtt = cliente
    return cliente


# ==========================================
# 3. TESTE SEPARADO DO SISTEMA
# Rode: python mqtt_receptor.py
# ==========================================

if __name__ == "__main__":
    import time

    iniciar_mqtt()
    log("Aguardando leituras do ESP32... (Ctrl+C para sair)")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        log("Encerrado.")