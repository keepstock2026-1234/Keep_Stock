from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session, g, Response
from core.validator import Validator
from core.security import gerar_hash_senha, verificar_senha
from core.database import conectar_workbench
from flask_cors import CORS
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from models.produto import Produto
from models.clientes import Cliente
from models.fornecedores import Fornecedor
from models.pedidos import Pedido
from models.pedido_itens import PedidoItens
from models.movimentacoes_estoque import MovimentacoesEstoque
from models.entrada_produtos import EntradasProdutos
from models.saidas_produtos import SaidasProdutos
from models.areas_estoque import Area
from models.usuarios import Usuarios
from models.sensores import Sensor
from models.leituras_sensor import Leitura
from models.lotes import Lote
from models.notificacoes import Notificacoes
from models.ocorrencias import Ocorrencia
from models.preferencias_usuario import PreferenciasUsuario
from datetime import datetime, date, timedelta
from decimal import Decimal
from services.imagem_storage import upload_imagem, deletar_imagem, transformar_imagem_em_data_url
from services.imagem_storage import imagem_para_banco, imagem_do_banco, data_url_para_banco
from services.mqtt_sensores import iniciar_mqtt
import os
import re
import unicodedata

app = Flask(__name__)
CORS(app, supports_credentials=True, resources={r"/*": {"origins": "*"}})

app.secret_key = '133829382937huu92uwnsjw2iqjka93uend9nsmiwnd2982ubnsk'
INVERTEXTO_TOKEN = "25384|j9ZTOhnY61kbOHY59QagFaLy86QvrCeY"

# Token do aplicativo mobile
serializador_api = URLSafeTimedSerializer(app.secret_key, salt="keepstock-api")
VALIDADE_TOKEN_API = 60 * 60 * 24 * 7  # 7 dias


# Filtros usados nos templates

@app.template_filter("data_br")
def filtro_data_br(valor, com_hora=True):
    if not valor:
        return "-"
    if isinstance(valor, str):
        try:
            valor = datetime.fromisoformat(valor.replace("Z", "+00:00"))
        except ValueError:
            return valor
    if isinstance(valor, datetime):
        return valor.strftime("%d/%m/%Y %H:%M") if com_hora else valor.strftime("%d/%m/%Y")
    if isinstance(valor, date):
        return valor.strftime("%d/%m/%Y")
    return str(valor)


@app.template_filter("moeda")
def filtro_moeda(valor):
    numero = to_float(valor)
    texto = f"{numero:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


@app.template_filter("classe_selo")
def filtro_classe_selo(valor):
    texto = unicodedata.normalize("NFKD", str(valor or "")).encode("ascii", "ignore").decode("ascii")
    return "selo-" + re.sub(r"[^a-z0-9]+", "-", texto.lower()).strip("-")


@app.context_processor
def dados_globais_templates():
    # Notificações do botão da barra superior
    total = 0
    recentes = []
    usuario = session.get("usuario")
    if usuario and usuario.get("id"):
        try:
            total = Notificacoes.contar_nao_lidas(usuario["id"])
            recentes = Notificacoes.find_by_usuario(usuario["id"], limite=8)
        except Exception as e:
            print(f"Aviso: não foi possível carregar as notificações: {e}")
    return {"total_notificacoes_nao_lidas": total, "notificacoes_painel": recentes}

# ROTAS DE USUÁRIOS (LOGIN E CADASTRO)

@app.route('/cadastrar_user', methods=['POST'])
def cadastrar():
    # Recebe os dados do JavaScript ou do formulário
    dados = request.get_json(silent=True) or request.form.to_dict() or {}

    if not dados:
        return jsonify({"erro": "Dados não fornecidos"}), 400

    nome = str(dados.get('nome', '')).strip()
    email_cliente = str(dados.get('email', '')).strip().lower()
    cpf_cliente = str(dados.get('cpf', '')).strip()
    senha = str(dados.get('senha', '')).strip()

    if not nome:
        return jsonify({"erro": "Nome obrigatório."}), 400

    if not senha or len(senha) < 6:
        return jsonify({"erro": "Senha obrigatória com no mínimo 6 caracteres."}), 400

    if not Validator.validar_nome(dados):
        return jsonify({"erro": "O nome deve ter entre 1 e 120 caracteres."}), 400

    # Validação de E-mail
    resultado_api_email = Validator.validar_email(email_cliente, INVERTEXTO_TOKEN)

    if not resultado_api_email:
        return jsonify({"erro": "Falha ao conectar com o validador de e-mail."}), 500

    if not resultado_api_email.get("valid_format") or not resultado_api_email.get("valid_mx"):
        return jsonify({"erro": "E-mail informado é inválido ou não existe."}), 400

    # Validação de CPF
    resultado_api_cpf = Validator.validar_cpf(cpf_cliente, INVERTEXTO_TOKEN)

    if not resultado_api_cpf:
        return jsonify({"erro": "Falha técnica ao validar CPF. Tente novamente mais tarde."}), 500

    if not resultado_api_cpf.get("valid"):
        return jsonify({
            "erro": "CPF inválido.",
            "detalhes": "O número informado não passou na validação oficial."
        }), 400

    # Verifica se o e-mail ou CPF já estão cadastrados
    try:
        if Usuarios.find_by_email(email_cliente) or any(u.get('cpf') == cpf_cliente for u in Usuarios.find_all()):
            return jsonify({"erro": "E-mail ou CPF já cadastrados."}), 409
    except Exception as e:
        print(f"Erro ao verificar duplicidade: {e}")

    # Gravação no banco
    try:
        novo_usuario = Usuarios(
            nome=nome,
            email=email_cliente,
            cpf=cpf_cliente,
            senha=gerar_hash_senha(senha),
        )
        novo_usuario.insert()

        return jsonify({"mensagem": "Cadastro realizado com sucesso!"}), 201

    except Exception as e:
        mensagem = str(e).lower()
        if "already" in mensagem or "duplicate" in mensagem or "exists" in mensagem:
            return jsonify({"erro": "E-mail ou CPF já cadastrados."}), 409

        print(f"Erro no banco: {e}")
        return jsonify({"erro": "Erro ao salvar no banco de dados. Verifique se o CPF ou E-mail já existem."}), 500

@app.route('/login', methods=['PUT', 'POST'])
def login():
    try:
        dados = request.get_json(silent=True) or request.form.to_dict() or {}
        email_login = str(dados.get('email', '')).strip().lower()
        senha_login = str(dados.get('senha', ''))

        if not email_login or not senha_login:
            return jsonify({"erro": "E-mail e senha são obrigatórios."}), 400

        usuario = Usuarios.find_by_email(email_login)
        if not usuario:
            return jsonify({"erro": "E-mail não cadastrado."}), 404

        if verificar_senha(senha_login, usuario.get('senha')):
            registrar_sessao_usuario(usuario)

            return jsonify({
                "mensagem": "Login realizado com sucesso!",
                "nome": usuario.get('nome')
            }), 200

        return jsonify({"erro": "Senha incorreta."}), 401

    except Exception as e:
        print(f"Erro interno no Login: {e}")
        return jsonify({"erro": "Erro interno no servidor."}), 500
    
@app.route('/')
def index():
    # Rota raiz abre o dashboard com os dados das demais telas
    produtos = Produto.find_all(order_by="nome")
    pedidos = Pedido.find_all(order_by="id_pedido")
    entradas = EntradasProdutos.find_all(order_by="id_entrada")
    saidas = SaidasProdutos.find_all(order_by="id_saida")
    clientes = Cliente.find_all(order_by="nome")
    areas = Area.find_all(order_by="id_area")
    ocorrencias = Ocorrencia.find_all(order_by="data_ocorrencia")

    produtos_map = {p["id_produto"]: p["nome"] for p in produtos}
    clientes_map = {c["id_cliente"]: c["nome"] for c in clientes}

    # Produtos que atingiram ou passaram da quantidade minima
    estoque_baixo = [
        p for p in produtos
        if (p.get("quantidade_atual") or 0) <= (p.get("quantidade_minima") or 0)
    ]

    pedidos_pendentes = [
        dict(p, cliente=clientes_map.get(p.get("id_cliente"), "N/A"))
        for p in pedidos
        if (p.get("status_pedido") or "").strip().lower() not in STATUS_PEDIDO_FINALIZADO
    ]

    valor_estoque = sum(
        (p.get("quantidade_atual") or 0) * to_float(p.get("valor_unitario_venda"))
        for p in produtos
    )

    pedidos_por_status = {}
    for pedido in pedidos:
        status = pedido.get("status_pedido") or "Sem status"
        pedidos_por_status[status] = pedidos_por_status.get(status, 0) + 1

    ocorrencias_abertas = [
        o for o in ocorrencias
        if o.get("tipo") == "Problema" and o.get("status") == "Aberta"
    ]

    usuario_id = session.get("usuario", {}).get("id")

    return render_template(
        'index.html',
        usuario=session.get("usuario"),
        hoje=datetime.now(),
        total_produtos=len(produtos),
        total_estoque_baixo=len(estoque_baixo),
        total_pedidos_pendentes=len(pedidos_pendentes),
        total_movimentacoes=len(entradas) + len(saidas),
        total_ocorrencias_abertas=len(ocorrencias_abertas),
        valor_estoque=valor_estoque,
        estoque_baixo=estoque_baixo[:5],
        pedidos_pendentes=sorted(pedidos_pendentes, key=lambda p: str(p.get("data_prevista") or "9999"))[:5],
        pedidos_por_status=pedidos_por_status,
        movimentacoes_semana=movimentacoes_por_dia(entradas, saidas, dias=7),
        sensores=resumo_sensores(areas)[:6],
        notificacoes=Notificacoes.find_by_usuario(usuario_id, limite=5) if usuario_id else [],
        entradas=sorted(entradas, key=lambda e: str(e.get("data_entrada") or ""), reverse=True)[:5],
        saidas=sorted(saidas, key=lambda s: str(s.get("data_saida") or ""), reverse=True)[:5],
        produtos_map=produtos_map,
        clientes_map=clientes_map,
    )

@app.route('/login.html')
def login_html():
    # Renderiza a página de login
    return render_template('login.html')

@app.route('/logout')
def logout():
    # Limpa a sessão do Flask
    session.clear()

    # Volta para a tela de login
    return redirect(url_for('login_html'))


# Rotas que não exigem uma sessão ativa
ROTAS_PUBLICAS = {'login', 'login_html', 'cadastrar', 'cadastrar_user', 'logout', 'static'}

def registrar_sessao_usuario(usuario):
    session.clear()
    session['usuario'] = {
        "id": usuario.get('id_usuario'),
        "nome": usuario.get('nome'),
        "email": usuario.get('email'),
        "tem_foto": bool(usuario.get('imagem_url'))
    }

# Rotas da API que não exigem token
ROTAS_API_PUBLICAS = {'api_login', 'api_cadastrar_user', 'api_iot_leituras'}

def gerar_token_api(usuario):
    return serializador_api.dumps({"id": usuario.get("id_usuario"), "email": usuario.get("email")})

def validar_token_api():
    cabecalho = request.headers.get("Authorization", "")
    if not cabecalho.startswith("Bearer "):
        return None
    try:
        return serializador_api.loads(cabecalho[7:], max_age=VALIDADE_TOKEN_API)
    except (BadSignature, SignatureExpired):
        return None

@app.before_request
def exigir_login():
    if request.method == "OPTIONS":
        return

    # O aplicativo mobile envia o token recebido no login
    if request.path.startswith("/api/"):
        if request.endpoint in ROTAS_API_PUBLICAS or 'usuario' in session:
            return
        dados_token = validar_token_api()
        if not dados_token:
            return jsonify({"erro": "Sessão expirada. Faça login novamente."}), 401
        g.usuario_api = dados_token
        return

    if request.endpoint is None or request.endpoint in ROTAS_PUBLICAS:
        return
    if 'usuario' not in session:
        return redirect(url_for('login_html'))

def usuario_atual_id():
    if session.get("usuario"):
        return session["usuario"].get("id")
    usuario_api = getattr(g, "usuario_api", None)
    return usuario_api.get("id") if usuario_api else None

# Status que indicam um pedido ja finalizado
STATUS_PEDIDO_FINALIZADO = {"concluido", "concluído", "entregue", "finalizado", "cancelado"}

# Funções Auxiliares

def filtrar_por_termo(registros, termo, campos):
    # Filtra os registros da tela pelo termo digitado na barra de pesquisa
    if not termo:
        return registros
    termo = termo.lower()
    return [
        registro for registro in registros
        if any(termo in str(registro.get(campo) or "").lower() for campo in campos)
    ]


def filtrar_por_periodo(registros, campo_data, data_inicio, data_fim):
    if not data_inicio and not data_fim:
        return registros

    filtrados = []
    for registro in registros:
        data = str(registro.get(campo_data) or "")[:10]
        if data and (not data_inicio or data >= data_inicio) and (not data_fim or data <= data_fim):
            filtrados.append(registro)
    return filtrados


def to_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def to_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def formatar_tempo_atualizacao(item):
    if not isinstance(item, dict):
        return "Atualização não registrada"

    data_atualizacao = item.get("updated_at") or item.get("created_at") or item.get("criado_em")
    if not data_atualizacao:
        return "Atualização não registrada"

    try:
        data_atualizacao = datetime.fromisoformat(str(data_atualizacao).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return "Atualização não registrada"

    agora = datetime.now().astimezone()
    if data_atualizacao.tzinfo is None:
        data_atualizacao = data_atualizacao.replace(tzinfo=agora.tzinfo)

    minutos = max(0, int((agora - data_atualizacao.astimezone(agora.tzinfo)).total_seconds() // 60))
    if minutos < 1:
        return "Atualizado agora"
    if minutos < 60:
        return f"Atualizado há {minutos} min"

    horas, minutos_restantes = divmod(minutos, 60)
    if horas < 24:
        if minutos_restantes:
            return f"Atualizado há {horas}h {minutos_restantes} min"
        return f"Atualizado há {horas}h"

    dias = horas // 24
    return f"Atualizado há {dias} dia" if dias == 1 else f"Atualizado há {dias} dias"


def aplicar_tempo_atualizacao(registros):
    lista = []
    for registro in registros:
        item = dict(registro)
        item["tempo_atualizacao"] = formatar_tempo_atualizacao(item)
        lista.append(item)
    return lista


def to_float_ou_none(value):
    if value is None or str(value).strip() == "":
        return None
    try:
        return float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return None


def converter_data(valor):
    if isinstance(valor, datetime):
        return valor
    if isinstance(valor, date):
        return datetime(valor.year, valor.month, valor.day)
    try:
        return datetime.fromisoformat(str(valor or "").replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return None


# Pedidos

STATUS_PEDIDO = ["Pendente", "Processando", "Concluído", "Cancelado"]

def status_concluido(status):
    return str(status or "").strip().lower() in {"concluido", "concluído"}


# Dashboard e relatórios

def movimentacoes_por_dia(entradas, saidas, dias=7):
    # Soma as entradas e saídas de cada dia
    hoje = date.today()
    resumo = {}
    for deslocamento in range(dias - 1, -1, -1):
        dia = hoje - timedelta(days=deslocamento)
        resumo[dia] = {"dia": dia.strftime("%d/%m"), "entradas": 0, "saidas": 0}

    for registros, campo_data, tipo in (
        (entradas, "data_entrada", "entradas"),
        (saidas, "data_saida", "saidas"),
    ):
        for registro in registros:
            data = converter_data(registro.get(campo_data))
            if data and data.date() in resumo:
                resumo[data.date()][tipo] += to_int(registro.get("quantidade"))

    return list(resumo.values())


# Sensores

def avaliar_leitura(leitura, area):
    # Compara a leitura com a faixa da área
    if not leitura:
        return {"status": "Sem leitura", "motivos": []}

    motivos = []
    temperatura = to_float_ou_none(leitura.get("temperatura"))
    umidade = to_float_ou_none(leitura.get("umidade"))
    area = area or {}

    limites = [
        (temperatura, area.get("temperatura_min"), area.get("temperatura_max"), "Temperatura", "°C"),
        (umidade, area.get("umidade_min"), area.get("umidade_max"), "Umidade", "%"),
    ]

    tem_faixa = False
    for valor, minimo, maximo, nome, unidade in limites:
        if minimo is not None or maximo is not None:
            tem_faixa = True
        if valor is None:
            continue
        if minimo is not None and valor < to_float(minimo):
            motivos.append(f"{nome} de {valor:.1f} {unidade} abaixo do mínimo de {minimo} {unidade}")
        if maximo is not None and valor > to_float(maximo):
            motivos.append(f"{nome} de {valor:.1f} {unidade} acima do máximo de {maximo} {unidade}")

    if motivos:
        status = "Fora da faixa"
    elif tem_faixa:
        status = "Adequada"
    else:
        status = "Sem faixa definida"

    return {"status": status, "motivos": motivos}


def resumo_sensores(areas=None):
    areas = areas if areas is not None else Area.find_all(order_by="id_area")
    areas_map = {a["id_area"]: a for a in areas}
    resumo = []
    for sensor in Sensor.find_all(order_by="tipo"):
        area = areas_map.get(sensor.get("id_area"))
        ultima = Leitura.ultima_do_sensor(sensor["id_sensor"], sensor.get("device_id"))
        resumo.append(dict(
            sensor,
            area=area.get("nome") if area else "Sem área",
            ultima_leitura=ultima,
            situacao=avaliar_leitura(ultima, area),
        ))
    return resumo


# Notificações

def notificar(tipo, titulo, mensagem, link=None):
    # Envia para os usuários que aceitam esse tipo de notificação
    try:
        for usuario in Usuarios.find_all(order_by="id_usuario"):
            if not PreferenciasUsuario.aceita_tipo(usuario["id_usuario"], tipo):
                continue
            Notificacoes(
                id_usuario=usuario["id_usuario"],
                titulo=titulo,
                mensagem=mensagem,
                tipo=tipo,
                link=link,
            ).insert()
    except Exception as e:
        print(f"Aviso: não foi possível registrar a notificação: {e}")


def verificar_estoque_baixo(id_produto, quantidade_anterior):
    # Avisa quando o produto acaba de atingir a quantidade mínima
    produto = Produto.find_by_id(id_produto)
    if not produto:
        return
    atual = produto.get("quantidade_atual") or 0
    minima = produto.get("quantidade_minima") or 0
    if atual <= minima < (quantidade_anterior or 0):
        notificar(
            "estoque",
            "Estoque baixo",
            f"O produto {produto.get('nome')} está com {atual} unidade(s). Mínimo definido: {minima}.",
            "/produtos?estoque_baixo=1",
        )


# Conversão dos registros para JSON

def serializar_valor(valor):
    if isinstance(valor, Decimal):
        return float(valor)
    if isinstance(valor, datetime):
        return valor.replace(microsecond=0).isoformat()
    if isinstance(valor, date):
        return valor.isoformat()
    if isinstance(valor, timedelta):
        return str(valor)
    if isinstance(valor, (bytes, bytearray)):
        return valor.decode("utf-8", errors="ignore")
    return valor


def para_json(registros):
    if isinstance(registros, list):
        return [para_json(registro) for registro in registros]
    if isinstance(registros, dict):
        return {chave: para_json(valor) for chave, valor in registros.items()}
    return serializar_valor(registros)


# Get dos Formulários

def get_produto_form():
    return {
        "nome": request.form.get("nome", "").strip(),
        "fornecedor": request.form.get("fornecedor", "").strip(),
        "categoria": request.form.get("categoria", "").strip(),
        "unidade_medida": request.form.get("unidade_medida", "").strip(),
        "descricao": request.form.get("descricao", "").strip(),
        "valor_unitario_venda": to_float(request.form.get("valor_unitario_venda")),
        "valor_unitario_custo": to_float(request.form.get("valor_unitario_custo")),
        "quantidade_atual": to_int(request.form.get("quantidade_atual")),
        "quantidade_minima": to_int(request.form.get("quantidade_minima")),
        "controlado": request.form.get("controlado"),
        "id_area": to_int(request.form.get("id_area"), default=None),
        "prateleira": to_int(request.form.get("prateleira"), default=None),
        "andar": to_int(request.form.get("andar"), default=None),
    }

def get_cliente_form():
    return {
        "nome": request.form.get("nome", "").strip(),
        "cpf_cnpj": request.form.get("cpf_cnpj", "").strip(),
        "telefone": request.form.get("telefone", "").strip(),
        "email": request.form.get("email", "").strip(),
        "codigo_postal": request.form.get("codigo_postal", "").strip()
    }
    
def get_fornecedor_form():
    return {
        "nome": request.form.get("nome", "").strip(),
        "cnpj": request.form.get("cnpj", "").strip(),
        "telefone": request.form.get("telefone", "").strip(),
        "email": request.form.get("email", "").strip(),
        "cep": request.form.get("cep", "").strip(),
    }

def get_pedido_form():
    return {
        "id_cliente": to_int(request.form.get("id_cliente")),
        "data_pedido": request.form.get("data_pedido", "").strip(),
        "status_pedido": request.form.get("status_pedido", "").strip(),
        # Data vazia é salva como NULL
        "data_prevista": request.form.get("data_prevista", "").strip() or None
    }

def get_itens_pedido_form():
    produtos = request.form.getlist("item_produto")
    quantidades = request.form.getlist("item_quantidade")
    precos = request.form.getlist("item_preco")
    itens = []
    for id_produto, quantidade, preco in zip(produtos, quantidades, precos):
        id_produto = to_int(id_produto, default=None)
        quantidade = to_int(quantidade)
        if id_produto and quantidade > 0:
            itens.append({
                "id_produto": id_produto,
                "quantidade": quantidade,
                "preco_unitario": to_float(preco),
            })
    return itens

def get_movimentacao_form():
    return {
        "id_produto": to_int(request.form.get("id_produto")),
        "id_usuario": to_int(request.form.get("id_usuario")),
        "tipo_movimentacao": request.form.get("tipo_movimentacao", "").strip(),
        "quantidade": to_int(request.form.get("quantidade")),
        "data_hora": request.form.get("data_hora", "").strip()
    }

def get_area_form():
    return {
        "nome": request.form.get("nome", "").strip(),
        "descricao": request.form.get("descricao", "").strip(),
        "area_rua": request.form.get("area_rua", "").strip(),
        "area_codigo": request.form.get("area_codigo", "").strip(),
        "distancia_entre_prat": request.form.get("distancia_entre_prat", "").strip(),
        "temperatura_max": to_int(request.form.get("temperatura_max")),
        "temperatura_min": to_int(request.form.get("temperatura_min")),
        "umidade_max": to_int(request.form.get("umidade_max"), default=None),
        "umidade_min": to_int(request.form.get("umidade_min"), default=None),
        "quantidade_prateleiras": to_int(request.form.get("quantidade_prateleiras"), default=4),
        "andares_prateleira": to_int(request.form.get("andares_prateleira"), default=4),
    }

def get_entrada_form():
    return {
        "id_produto": to_int(request.form.get("id_produto"), default=None),
        "quantidade": to_int(request.form.get("quantidade")),
        "data_entrada": request.form.get("data_entrada", "").strip() or datetime.now().isoformat(),
        "id_usuario": to_int(request.form.get("id_usuario"), default=None) or usuario_atual_id()
    }

def get_saida_form():
    return {
        "id_produto": to_int(request.form.get("id_produto"), default=None),
        "quantidade": to_int(request.form.get("quantidade")),
        "tipo_saida": request.form.get("tipo_saida", "").strip(),
        "id_cliente": to_int(request.form.get("id_cliente"), default=None),
        "data_saida": request.form.get("data_saida", "").strip() or datetime.now().isoformat(),
        "id_usuario": to_int(request.form.get("id_usuario"), default=None) or usuario_atual_id(),
        "id_pedido": to_int(request.form.get("id_pedido"), default=None),
    }
    
def get_sensor_form():
    return {
        "id_area": to_int(request.form.get("id_area"), default=None),
        "nome": request.form.get("nome", "").strip(),
        "modelo": request.form.get("modelo", "").strip(),
        "tipo": request.form.get("tipo", "").strip(),
        "localizacao": request.form.get("localizacao", "").strip(),
        "descricao": request.form.get("descricao", "").strip(),
        "device_id": request.form.get("device_id", "").strip(),
        "prateleira": to_int(request.form.get("prateleira"), default=None),
    }

def get_ocorrencia_form():
    return {
        "id_area": to_int(request.form.get("id_area"), default=None),
        "id_sensor": to_int(request.form.get("id_sensor"), default=None),
        "tipo": request.form.get("tipo", "").strip(),
        "titulo": request.form.get("titulo", "").strip(),
        "descricao": request.form.get("descricao", "").strip(),
        "status": request.form.get("status", "").strip() or "Aberta",
        "data_ocorrencia": request.form.get("data_ocorrencia", "").strip() or None,
        "id_usuario": usuario_atual_id(),
    }

# ROTAS DE TELAS

@app.errorhandler(404)
def page_not_found(e):
    # Retorna o template 404.html com status 404
    return render_template('404.html'), 404

# Produtos
@app.route("/produtos")
def produtos():
    termo = request.args.get("q", "").strip()
    categoria = request.args.get("categoria", "").strip()
    controlado = request.args.get("controlado", "").strip()
    estoque_baixo = request.args.get("estoque_baixo") == "1"

    fornecedores = Fornecedor.find_all(order_by="nome")
    produtos = serializar_imagens_para_template(Produto.find_all(order_by="nome"))

    if categoria:
        produtos = [p for p in produtos if str(p.get("categoria") or "").lower() == categoria.lower()]
    if controlado:
        produtos = [p for p in produtos if str(p.get("controlado") or "").lower() == controlado.lower()]
    if estoque_baixo:
        produtos = [p for p in produtos if (p.get("quantidade_atual") or 0) <= (p.get("quantidade_minima") or 0)]

    produtos = filtrar_por_termo(produtos, termo, ["nome", "categoria", "descricao", "fornecedor"])
    produtos = aplicar_tempo_atualizacao(produtos)
    return render_template(
        "produtos.html",
        produtos=produtos,
        fornecedores=fornecedores,
        areas=Area.find_all(order_by="nome"),
        termo=termo,
        categoria_filtro=categoria,
        controlado_filtro=controlado,
        estoque_baixo_filtro=estoque_baixo,
    )

# Lotes
@app.route("/lotes")
def lotes():
    return render_template("lotes.html", lotes=Lote.find_all(order_by="id_lote"))

# Clientes
@app.route("/clientes")
def clientes():
    termo = request.args.get("q", "").strip()
    email = request.args.get("email", "").strip()
    telefone = request.args.get("telefone", "").strip()
    codigo_postal = request.args.get("codigo_postal", "").strip()
    clientes = serializar_imagens_para_template(Cliente.find_all(order_by="nome"))
    clientes = filtrar_por_termo(
        clientes, termo,
        ["nome", "cpf_cnpj", "telefone", "email", "codigo_postal"]
    )
    clientes = filtrar_por_termo(clientes, email, ["email"])
    clientes = filtrar_por_termo(clientes, telefone, ["telefone"])
    clientes = filtrar_por_termo(clientes, codigo_postal, ["codigo_postal"])
    clientes = aplicar_tempo_atualizacao(clientes)
    return render_template(
        "clientes.html", clientes=clientes, termo=termo,
        email_filtro=email, telefone_filtro=telefone, codigo_postal_filtro=codigo_postal,
    )

# Fornecedoes
@app.route("/fornecedores")
def fornecedores():
    termo = request.args.get("q", "").strip()
    cnpj = request.args.get("cnpj", "").strip()
    email = request.args.get("email", "").strip()
    cep = request.args.get("cep", "").strip()
    fornecedores = serializar_imagens_para_template(Fornecedor.find_all(order_by="nome"))
    fornecedores = filtrar_por_termo(
        fornecedores, termo,
        ["nome", "cnpj", "telefone", "email", "cep"]
    )
    fornecedores = filtrar_por_termo(fornecedores, cnpj, ["cnpj"])
    fornecedores = filtrar_por_termo(fornecedores, email, ["email"])
    fornecedores = filtrar_por_termo(fornecedores, cep, ["cep"])
    fornecedores = aplicar_tempo_atualizacao(fornecedores)
    return render_template(
        "fornecedores.html", fornecedores=fornecedores, termo=termo,
        cnpj_filtro=cnpj, email_filtro=email, cep_filtro=cep,
    )

# Pedidos
@app.route("/pedidos")
def pedidos():
    termo = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip()
    data_inicio = request.args.get("data_inicio", "").strip()
    data_fim = request.args.get("data_fim", "").strip()
    clientes = Cliente.find_all(order_by="nome")
    clientes_map = {c["id_cliente"]: c["nome"] for c in clientes}
    produtos = Produto.find_all(order_by="nome")
    produtos_map = {p["id_produto"]: p["nome"] for p in produtos}

    itens_por_pedido = {}
    for item in PedidoItens.find_all(order_by="id_item"):
        itens_por_pedido.setdefault(item["id_pedido"], []).append(
            dict(item, produto=produtos_map.get(item.get("id_produto"), "Produto"))
        )

    pedidos = []
    for p in Pedido.find_all(order_by="id_pedido"):
        itens = itens_por_pedido.get(p["id_pedido"], [])
        pedidos.append(dict(
            p,
            cliente=clientes_map.get(p.get("id_cliente"), ""),
            itens=itens,
            total_itens=sum(to_int(i.get("quantidade")) for i in itens),
            valor_total=sum(to_int(i.get("quantidade")) * to_float(i.get("preco_unitario")) for i in itens),
            situacao_movimentacao=situacao_movimentacao_pedido(p.get("status_pedido")),
        ))

    pedidos = filtrar_por_termo(
        pedidos, termo,
        ["id_pedido", "cliente", "status_pedido", "data_pedido", "data_prevista"]
    )
    if status:
        pedidos = [p for p in pedidos if str(p.get("status_pedido") or "").lower() == status.lower()]
    if data_inicio:
        pedidos = [p for p in pedidos if str(p.get("data_pedido") or "")[:10] >= data_inicio]
    if data_fim:
        pedidos = [p for p in pedidos if str(p.get("data_pedido") or "")[:10] <= data_fim]
    pedidos = aplicar_tempo_atualizacao(pedidos)

    pedidos = sorted(pedidos, key=lambda p: p["id_pedido"], reverse=True)

    return render_template(
        "pedidos.html", pedidos=pedidos, clientes=clientes, produtos=produtos, termo=termo,
        status_lista=STATUS_PEDIDO, status_filtro=status,
        data_inicio_filtro=data_inicio, data_fim_filtro=data_fim,
        itens_por_pedido=para_json(itens_por_pedido),
        hoje=date.today().isoformat(),
    )


def situacao_movimentacao_pedido(status):
    status = str(status or "").strip().lower()
    if status in {"concluido", "concluído"}:
        return "Saída registrada"
    if status == "cancelado":
        return "Sem movimentação"
    if status == "processando":
        return "Em separação"
    return "Aguardando"

# Movimentações
@app.route("/movimentacoes")
def movimentacoes():
    termo = request.args.get("q", "").strip()
    tipo = request.args.get("tipo", "").strip()
    id_produto_filtro = to_int(request.args.get("produto"), default=None)
    data_inicio = request.args.get("data_inicio", "").strip()
    data_fim = request.args.get("data_fim", "").strip()
    produtos = Produto.find_all(order_by="nome")
    clientes = Cliente.find_all(order_by="nome")
    produtos_map = {p["id_produto"]: p["nome"] for p in produtos}
    clientes_map = {c["id_cliente"]: c["nome"] for c in clientes}
    usuarios_map = {u["id_usuario"]: u["nome"] for u in Usuarios.find_all(order_by="id_usuario")}

    # Adiciona o nome do produto e do cliente para permitir a pesquisa por eles
    entradas = [
        dict(e, produto=produtos_map.get(e.get("id_produto"), ""))
        for e in EntradasProdutos.find_all(order_by="id_entrada")
    ]
    saidas = [
        dict(
            s,
            produto=produtos_map.get(s.get("id_produto"), ""),
            cliente=clientes_map.get(s.get("id_cliente"), ""),
            pedido=f"Pedido #{s['id_pedido']}" if s.get("id_pedido") else "",
        )
        for s in SaidasProdutos.find_all(order_by="id_saida")
    ]

    entradas = filtrar_por_termo(entradas, termo, ["produto", "data_entrada"])
    saidas = filtrar_por_termo(saidas, termo, ["produto", "cliente", "tipo_saida", "data_saida", "pedido"])
    entradas = filtrar_por_periodo(entradas, "data_entrada", data_inicio, data_fim)
    saidas = filtrar_por_periodo(saidas, "data_saida", data_inicio, data_fim)
    if id_produto_filtro:
        entradas = [e for e in entradas if e.get("id_produto") == id_produto_filtro]
        saidas = [s for s in saidas if s.get("id_produto") == id_produto_filtro]
    if tipo == "entrada":
        saidas = []
    elif tipo == "saida":
        entradas = []

    # Junta entradas e saídas em uma lista só
    historico = []
    for entrada in entradas:
        historico.append({
            "tipo": "Entrada",
            "id": entrada["id_entrada"],
            "id_produto": entrada.get("id_produto"),
            "produto": entrada.get("produto") or f"Produto #{entrada.get('id_produto')}",
            "quantidade": entrada.get("quantidade") or 0,
            "cliente": "",
            "tipo_saida": "",
            "origem": "Manual",
            "id_pedido": None,
            "usuario": usuarios_map.get(entrada.get("id_usuario"), "-"),
            "data": converter_data(entrada.get("data_entrada")),
            "data_original": serializar_valor(entrada.get("data_entrada")) or "",
        })
    for saida in saidas:
        historico.append({
            "tipo": "Saída",
            "id": saida["id_saida"],
            "id_produto": saida.get("id_produto"),
            "produto": saida.get("produto") or f"Produto #{saida.get('id_produto')}",
            "quantidade": saida.get("quantidade") or 0,
            "cliente": saida.get("cliente") or "",
            "id_cliente": saida.get("id_cliente"),
            "tipo_saida": saida.get("tipo_saida") or "",
            "origem": saida.get("pedido") or "Manual",
            "id_pedido": saida.get("id_pedido"),
            "usuario": usuarios_map.get(saida.get("id_usuario"), "-"),
            "data": converter_data(saida.get("data_saida")),
            "data_original": serializar_valor(saida.get("data_saida")) or "",
        })
    historico = sorted(historico, key=lambda item: item["data"] or datetime.min, reverse=True)

    # Pedidos que ainda vão gerar saída quando forem concluídos
    pedidos_aguardando = []
    if tipo in ("", "pedido"):
        itens_por_pedido = {}
        for item in PedidoItens.find_all(order_by="id_item"):
            itens_por_pedido.setdefault(item["id_pedido"], []).append(
                dict(item, produto=produtos_map.get(item.get("id_produto"), "Produto"))
            )
        for pedido in Pedido.find_all(order_by="data_pedido"):
            status = str(pedido.get("status_pedido") or "").strip().lower()
            if status not in ("pendente", "processando"):
                continue
            itens = itens_por_pedido.get(pedido["id_pedido"], [])
            if id_produto_filtro and not any(i.get("id_produto") == id_produto_filtro for i in itens):
                continue
            pedidos_aguardando.append(dict(
                pedido,
                cliente=clientes_map.get(pedido.get("id_cliente"), "N/A"),
                itens=itens,
                total_itens=sum(to_int(i.get("quantidade")) for i in itens),
            ))
        pedidos_aguardando = filtrar_por_termo(pedidos_aguardando, termo, ["id_pedido", "cliente", "status_pedido"])
        pedidos_aguardando = filtrar_por_periodo(pedidos_aguardando, "data_pedido", data_inicio, data_fim)

    if tipo == "pedido":
        historico = []
        entradas = []
        saidas = []

    total_entradas = sum(to_int(e.get("quantidade")) for e in entradas)
    total_saidas = sum(to_int(s.get("quantidade")) for s in saidas)

    return render_template(
        "movimentacoes.html",
        historico=historico,
        entradas=entradas,
        saidas=saidas,
        pedidos_aguardando=pedidos_aguardando,
        produtos=produtos,
        clientes=clientes,
        produtos_map=produtos_map,
        clientes_map=clientes_map,
        total_entradas=total_entradas,
        total_saidas=total_saidas,
        saldo=total_entradas - total_saidas,
        total_saidas_pedidos=len([s for s in saidas if s.get("id_pedido")]),
        termo=termo,
        tipo_filtro=tipo,
        produto_filtro=id_produto_filtro,
        data_inicio_filtro=data_inicio,
        data_fim_filtro=data_fim,
    )

# Áreas
@app.route("/areas")
def areas():
    termo = request.args.get("q", "").strip()
    area_rua = request.args.get("area_rua", "").strip()
    area_codigo = request.args.get("area_codigo", "").strip()
    areas = filtrar_por_termo(
        Area.find_all(order_by="id_area"), termo,
        ["nome", "descricao", "area_rua", "area_codigo"]
    )
    areas = filtrar_por_termo(areas, area_rua, ["area_rua"])
    areas = filtrar_por_termo(areas, area_codigo, ["area_codigo"])
    areas = aplicar_tempo_atualizacao(areas)

    sensores = Sensor.find_all(order_by="tipo")
    sensores_map = {s["id_sensor"]: s["nome"] for s in sensores}
    produtos = Produto.find_all(order_by="nome")
    usuarios_map = {u["id_usuario"]: u["nome"] for u in Usuarios.find_all(order_by="id_usuario")}

    ocorrencias_por_area = {}
    for ocorrencia in Ocorrencia.find_all(order_by="data_ocorrencia"):
        if ocorrencia.get("id_area"):
            ocorrencias_por_area.setdefault(ocorrencia["id_area"], []).insert(0, dict(
                ocorrencia,
                sensor=sensores_map.get(ocorrencia.get("id_sensor"), ""),
                usuario=usuarios_map.get(ocorrencia.get("id_usuario"), "Sistema"),
                data=filtro_data_br(ocorrencia.get("data_ocorrencia")),
            ))

    for area in areas:
        ocorrencias = ocorrencias_por_area.get(area["id_area"], [])
        area["problemas_abertos"] = len([o for o in ocorrencias if o.get("tipo") == "Problema" and o.get("status") == "Aberta"])
        area["total_sensores"] = len([s for s in sensores if s.get("id_area") == area["id_area"]])
        area["total_produtos"] = len([p for p in produtos if p.get("id_area") == area["id_area"]])

    return render_template(
        "areas.html", areas=areas, termo=termo,
        area_rua_filtro=area_rua, area_codigo_filtro=area_codigo,
        sensores=sensores,
        ocorrencias_por_area=para_json(ocorrencias_por_area),
    )

# Visualização 3D
@app.route("/areas/3d")
def areas_3d():
    areas = Area.find_all(order_by="id_area")
    produtos = Produto.find_all(order_by="nome")
    sensores = resumo_sensores(areas)

    dados_areas = []
    for area in areas:
        dados_areas.append({
            "id_area": area["id_area"],
            "nome": area.get("nome") or "Área sem nome",
            "codigo": area.get("area_codigo") or "",
            "prateleiras": to_int(area.get("quantidade_prateleiras"), default=4) or 4,
            "andares": to_int(area.get("andares_prateleira"), default=4) or 4,
            "temperatura_min": area.get("temperatura_min"),
            "temperatura_max": area.get("temperatura_max"),
            "produtos": [
                {
                    "id_produto": p["id_produto"],
                    "nome": p.get("nome"),
                    "quantidade": p.get("quantidade_atual") or 0,
                    "minima": p.get("quantidade_minima") or 0,
                    "prateleira": p.get("prateleira"),
                    "andar": p.get("andar"),
                }
                for p in produtos if p.get("id_area") == area["id_area"]
            ],
            "sensores": [
                {
                    "id_sensor": s["id_sensor"],
                    "nome": s.get("nome"),
                    "prateleira": s.get("prateleira"),
                    "temperatura": (s.get("ultima_leitura") or {}).get("temperatura"),
                    "umidade": (s.get("ultima_leitura") or {}).get("umidade"),
                    "situacao": s["situacao"]["status"],
                }
                for s in sensores if s.get("id_area") == area["id_area"]
            ],
        })

    sem_area = [p for p in produtos if not p.get("id_area")]

    return render_template(
        "areas_3d.html",
        dados_areas=para_json(dados_areas),
        area_selecionada=to_int(request.args.get("area"), default=None),
        total_sem_area=len(sem_area),
    )

# Sensores
@app.route("/sensores")
def sensores():
    termo = request.args.get("q", "").strip()
    tipo = request.args.get("tipo", "").strip()
    localizacao = request.args.get("localizacao", "").strip()
    areas = Area.find_all(order_by="id_area")
    sensores = resumo_sensores(areas)
    sensores = filtrar_por_termo(sensores, termo, ["nome", "modelo", "tipo", "localizacao", "descricao", "device_id", "area"])
    sensores = filtrar_por_termo(sensores, tipo, ["tipo"])
    sensores = filtrar_por_termo(sensores, localizacao, ["localizacao"])
    sensores = aplicar_tempo_atualizacao(sensores)

    problemas_abertos = {}
    for ocorrencia in Ocorrencia.find_all(order_by="id_ocorrencia"):
        if ocorrencia.get("id_sensor") and ocorrencia.get("tipo") == "Problema" and ocorrencia.get("status") == "Aberta":
            problemas_abertos[ocorrencia["id_sensor"]] = problemas_abertos.get(ocorrencia["id_sensor"], 0) + 1
    for sensor in sensores:
        sensor["problemas_abertos"] = problemas_abertos.get(sensor["id_sensor"], 0)

    return render_template(
        "sensores.html",
        sensores=sensores,
        areas=areas,
        termo=termo,
        tipo_filtro=tipo,
        localizacao_filtro=localizacao,
    )

# Leituras de um sensor
@app.route("/sensor/<int:id>")
def sensor_detalhe(id):
    sensor = Sensor.find_by_id(id)
    if not sensor:
        flash("Sensor não encontrado.", "erro")
        return redirect(url_for("sensores"))

    data_inicio = request.args.get("data_inicio", "").strip()
    data_fim = request.args.get("data_fim", "").strip()
    area = Area.find_by_id(sensor["id_area"]) if sensor.get("id_area") else None

    leituras = Leitura.find_by_sensor(id, sensor.get("device_id"), data_inicio or None, data_fim or None, limite=200)
    for leitura in leituras:
        leitura["situacao"] = avaliar_leitura(leitura, area)["status"]

    temperaturas = [to_float(l["temperatura"]) for l in leituras if l.get("temperatura") is not None]
    umidades = [to_float(l["umidade"]) for l in leituras if l.get("umidade") is not None]

    def resumo(valores):
        if not valores:
            return None
        return {"minima": min(valores), "maxima": max(valores), "media": sum(valores) / len(valores)}

    ultima = leituras[0] if leituras else None
    usuarios_map = {u["id_usuario"]: u["nome"] for u in Usuarios.find_all(order_by="id_usuario")}
    ocorrencias = [
        dict(o, usuario=usuarios_map.get(o.get("id_usuario"), "Sistema"))
        for o in Ocorrencia.find_by_sensor(id)
    ]

    grafico = [
        {
            "hora": filtro_data_br(l.get("timestamp")),
            "temperatura": to_float_ou_none(l.get("temperatura")),
            "umidade": to_float_ou_none(l.get("umidade")),
        }
        for l in reversed(leituras[:100])
    ]

    return render_template(
        "sensor.html",
        sensor=sensor,
        area=area,
        leituras=leituras,
        ultima=ultima,
        situacao=avaliar_leitura(ultima, area),
        resumo_temperatura=resumo(temperaturas),
        resumo_umidade=resumo(umidades),
        fora_da_faixa=len([l for l in leituras if l["situacao"] == "Fora da faixa"]),
        ocorrencias=ocorrencias,
        grafico=grafico,
        tempo_ultima=formatar_tempo_leitura(ultima),
        data_inicio_filtro=data_inicio,
        data_fim_filtro=data_fim,
    )


def formatar_tempo_leitura(leitura):
    if not leitura or not leitura.get("timestamp"):
        return "Nenhuma leitura recebida"
    texto = formatar_tempo_atualizacao({"updated_at": leitura.get("timestamp")})
    return texto.replace("Atualizado", "Última leitura")


# Ocorrências (adequações e problemas)

def voltar_para_origem(padrao="areas"):
    # Volta para a tela que abriu o formulário
    destino = request.form.get("voltar_para", "").strip()
    if destino.startswith("/") and not destino.startswith("//"):
        return redirect(destino)
    return redirect(url_for(padrao))

@app.route("/ocorrencia/salvar", methods=["POST"])
def salvar_ocorrencia():
    dados = get_ocorrencia_form()

    if dados["id_sensor"] and not dados["id_area"]:
        sensor = Sensor.find_by_id(dados["id_sensor"])
        dados["id_area"] = sensor.get("id_area") if sensor else None

    ocorrencia = Ocorrencia(**dados)
    erros = ocorrencia.validate()
    if erros:
        for erro in erros:
            flash(erro, "erro")
        return voltar_para_origem()

    try:
        ocorrencia.insert()
        if dados["tipo"] == "Problema":
            notificar("sensor", "Problema registrado", dados["titulo"], "/relatorios?aba=ocorrencias")
        flash(f"{dados['tipo']} registrado com sucesso.", "sucesso")
    except Exception as e:
        flash(f"Erro ao registrar ocorrência: {e}", "erro")
    return voltar_para_origem()

@app.route("/ocorrencia/status/<int:id>", methods=["POST"])
def alterar_status_ocorrencia(id):
    status = request.form.get("status", "").strip()
    if status not in Ocorrencia.STATUS:
        flash("Status inválido.", "erro")
        return voltar_para_origem()
    try:
        if not Ocorrencia.find_by_id(id):
            flash("Ocorrência não encontrada.", "erro")
            return voltar_para_origem()
        Ocorrencia.alterar_status(id, status)
        flash(f"Ocorrência marcada como {status.lower()}.", "sucesso")
    except Exception as e:
        flash(f"Erro ao atualizar ocorrência: {e}", "erro")
    return voltar_para_origem()

@app.route("/ocorrencia/excluir/<int:id>", methods=["POST"])
def excluir_ocorrencia(id):
    try:
        Ocorrencia.safe_delete(id)
        flash("Ocorrência excluída com sucesso.", "sucesso")
    except ValueError as e:
        flash(str(e), "erro")
    except Exception as e:
        flash(f"Erro ao excluir ocorrência: {e}", "erro")
    return voltar_para_origem()


# Notificações (painel da barra superior)
@app.route("/notificacao/abrir/<int:id>")
def abrir_notificacao(id):
    notificacao = Notificacoes.find_by_id(id)
    if not notificacao or notificacao.get("id_usuario") != usuario_atual_id():
        flash("Notificação não encontrada.", "erro")
        return redirect(request.referrer or url_for("index"))
    Notificacoes.marcar_como_lida(id)
    link = notificacao.get("link") or ""
    if link.startswith("/") and not link.startswith("//"):
        return redirect(link)
    return redirect(request.referrer or url_for("index"))

@app.route("/notificacoes/ler_todas", methods=["POST"])
def ler_todas_notificacoes():
    Notificacoes.marcar_todas_como_lidas(usuario_atual_id())
    flash("Todas as notificações foram marcadas como lidas.", "sucesso")
    return redirect(request.referrer or url_for("index"))

@app.route("/notificacoes/limpar_lidas", methods=["POST"])
def limpar_notificacoes_lidas():
    Notificacoes.delete_lidas(usuario_atual_id())
    flash("Notificações lidas removidas.", "sucesso")
    return redirect(request.referrer or url_for("index"))

# Configurações
@app.route("/configuracoes")
def configuracoes():
    usuario_id = usuario_atual_id()
    usuario = Usuarios.find_by_id(usuario_id) or session.get("usuario") or {}

    return render_template(
        "configuracoes.html",
        usuario=usuario,
        preferencias=PreferenciasUsuario.buscar_ou_padrao(usuario_id),
        total_notificacoes=len(Notificacoes.find_by_usuario(usuario_id)),
    )

# Relatórios
@app.route("/relatorios")
def relatorios():
    produtos = Produto.find_all(order_by="nome")
    entradas = EntradasProdutos.find_all(order_by="id_entrada")
    saidas = SaidasProdutos.find_all(order_by="id_saida")
    clientes = Cliente.find_all(order_by="nome")
    fornecedores = Fornecedor.find_all(order_by="nome")

    total_estoque = sum((p.get("quantidade_atual") or 0) for p in produtos)
    valor_estoque = sum(
        (p.get("quantidade_atual") or 0) * to_float(p.get("valor_unitario_venda"))
        for p in produtos
    )
    estoque_baixo = [p for p in produtos if (p.get("quantidade_atual") or 0) <= (p.get("quantidade_minima") or 0)]

    estoque_por_categoria = {}
    for produto in produtos:
        nome_categoria = str(produto.get("categoria") or "Sem categoria")
        quantidade = to_int(produto.get("quantidade_atual"))
        estoque_por_categoria[nome_categoria] = estoque_por_categoria.get(nome_categoria, 0) + quantidade

    dados_por_mes = {}
    for registros, campo_data, tipo in (
        (entradas, "data_entrada", "entradas"),
        (saidas, "data_saida", "saidas"),
    ):
        for registro in registros:
            try:
                data = datetime.fromisoformat(str(registro.get(campo_data) or "").replace("Z", "+00:00"))
            except ValueError:
                continue

            mes = data.strftime("%Y-%m")
            if mes not in dados_por_mes:
                dados_por_mes[mes] = {"mes": data.strftime("%m/%Y"), "entradas": 0, "saidas": 0}
            dados_por_mes[mes][tipo] += to_int(registro.get("quantidade"))

    movimentacoes_por_mes = [
        dados_por_mes[mes] for mes in sorted(dados_por_mes)[-6:]
    ]

    produtos_map = {p.get("id_produto"): p.get("nome") for p in produtos}
    movimentacoes = []
    for entrada in entradas:
        movimentacoes.append({
            "tipo": "Entrada",
            "produto": produtos_map.get(entrada.get("id_produto"), "Produto"),
            "quantidade": entrada.get("quantidade") or 0,
            "data": entrada.get("data_entrada") or "",
            "valor": "#28a745"
        })
    for saida in saidas:
        movimentacoes.append({
            "tipo": "Saída",
            "produto": produtos_map.get(saida.get("id_produto"), "Produto"),
            "quantidade": saida.get("quantidade") or 0,
            "data": saida.get("data_saida") or "",
            "valor": "#dc3545"
        })
    movimentacoes = sorted(movimentacoes, key=lambda item: str(item["data"]), reverse=True)[:8]

    # Sub aba de pedidos
    clientes_map = {c["id_cliente"]: c["nome"] for c in clientes}
    itens = PedidoItens.find_all(order_by="id_item")
    valor_por_pedido = {}
    for item in itens:
        valor_por_pedido[item["id_pedido"]] = valor_por_pedido.get(item["id_pedido"], 0) + \
            to_int(item.get("quantidade")) * to_float(item.get("preco_unitario"))

    pedidos = Pedido.find_all(order_by="id_pedido")
    pedidos_por_status = {status: {"quantidade": 0, "valor": 0.0} for status in STATUS_PEDIDO}
    for pedido in pedidos:
        status = pedido.get("status_pedido") or "Sem status"
        pedidos_por_status.setdefault(status, {"quantidade": 0, "valor": 0.0})
        pedidos_por_status[status]["quantidade"] += 1
        pedidos_por_status[status]["valor"] += valor_por_pedido.get(pedido["id_pedido"], 0)

    hoje = date.today()
    pedidos_atrasados = [
        dict(p, cliente=clientes_map.get(p.get("id_cliente"), "N/A"))
        for p in pedidos
        if p.get("data_prevista") and converter_data(p["data_prevista"])
        and converter_data(p["data_prevista"]).date() < hoje
        and str(p.get("status_pedido") or "").strip().lower() not in STATUS_PEDIDO_FINALIZADO
    ]

    # Sub aba de sensores e ocorrências
    tipo_ocorrencia = request.args.get("tipo_ocorrencia", "").strip()
    status_ocorrencia = request.args.get("status_ocorrencia", "").strip()
    area_ocorrencia = to_int(request.args.get("area_ocorrencia"), default=None)

    areas = Area.find_all(order_by="nome")
    areas_map = {a["id_area"]: a.get("nome") for a in areas}
    sensores = resumo_sensores(areas)
    sensores_map = {s["id_sensor"]: s.get("nome") for s in sensores}
    usuarios_map = {u["id_usuario"]: u["nome"] for u in Usuarios.find_all(order_by="id_usuario")}

    todas_ocorrencias = [
        dict(
            o,
            area=areas_map.get(o.get("id_area"), "-"),
            sensor=sensores_map.get(o.get("id_sensor"), "-"),
            usuario=usuarios_map.get(o.get("id_usuario"), "Sistema"),
        )
        for o in sorted(Ocorrencia.find_all(order_by="data_ocorrencia"),
                        key=lambda o: str(o.get("data_ocorrencia") or ""), reverse=True)
    ]
    ocorrencias = todas_ocorrencias
    if tipo_ocorrencia:
        ocorrencias = [o for o in ocorrencias if o.get("tipo") == tipo_ocorrencia]
    if status_ocorrencia:
        ocorrencias = [o for o in ocorrencias if o.get("status") == status_ocorrencia]
    if area_ocorrencia:
        ocorrencias = [o for o in ocorrencias if o.get("id_area") == area_ocorrencia]

    ocorrencias_por_area = {}
    for ocorrencia in todas_ocorrencias:
        nome_area = ocorrencia["area"]
        if nome_area not in ocorrencias_por_area:
            ocorrencias_por_area[nome_area] = {"problemas": 0, "adequacoes": 0}
        if ocorrencia.get("tipo") == "Problema":
            ocorrencias_por_area[nome_area]["problemas"] += 1
        else:
            ocorrencias_por_area[nome_area]["adequacoes"] += 1

    # Leituras dos últimos 7 dias de cada sensor
    inicio_semana = (hoje - timedelta(days=6)).isoformat()
    for sensor in sensores:
        area = next((a for a in areas if a["id_area"] == sensor.get("id_area")), None)
        leituras = Leitura.find_by_sensor(sensor["id_sensor"], sensor.get("device_id"), inicio_semana, None, limite=2000)
        temperaturas = [to_float(l["temperatura"]) for l in leituras if l.get("temperatura") is not None]
        umidades = [to_float(l["umidade"]) for l in leituras if l.get("umidade") is not None]
        sensor["total_leituras"] = len(leituras)
        sensor["fora_da_faixa"] = len([l for l in leituras if avaliar_leitura(l, area)["status"] == "Fora da faixa"])
        sensor["temperatura_media"] = sum(temperaturas) / len(temperaturas) if temperaturas else None
        sensor["temperatura_minima"] = min(temperaturas) if temperaturas else None
        sensor["temperatura_maxima"] = max(temperaturas) if temperaturas else None
        sensor["umidade_media"] = sum(umidades) / len(umidades) if umidades else None

    return render_template(
        "relatorios.html",
        aba=request.args.get("aba", "geral"),
        total_produtos=len(produtos),
        total_clientes=len(clientes),
        total_fornecedores=len(fornecedores),
        total_estoque=total_estoque,
        valor_estoque=valor_estoque,
        estoque_baixo=len(estoque_baixo),
        total_movimentacoes=len(entradas) + len(saidas),
        estoque_por_categoria=estoque_por_categoria,
        movimentacoes_por_mes=movimentacoes_por_mes,
        movimentacoes=movimentacoes,
        total_pedidos=len(pedidos),
        pedidos_por_status=pedidos_por_status,
        pedidos_atrasados=pedidos_atrasados,
        valor_total_pedidos=sum(valor_por_pedido.values()),
        ocorrencias=ocorrencias,
        ocorrencias_por_area=ocorrencias_por_area,
        total_problemas_abertos=len([o for o in todas_ocorrencias if o.get("tipo") == "Problema" and o.get("status") == "Aberta"]),
        total_problemas_resolvidos=len([o for o in todas_ocorrencias if o.get("tipo") == "Problema" and o.get("status") == "Resolvida"]),
        total_adequacoes=len([o for o in todas_ocorrencias if o.get("tipo") == "Adequação"]),
        sensores=sensores,
        areas=areas,
        tipo_ocorrencia_filtro=tipo_ocorrencia,
        status_ocorrencia_filtro=status_ocorrencia,
        area_ocorrencia_filtro=area_ocorrencia,
    )

# Sensores (rotas de CRUD)
def device_id_em_uso(device_id, id_sensor=None):
    if not device_id:
        return False
    existente = Sensor.find_by_device_id(device_id)
    return bool(existente) and existente.get("id_sensor") != id_sensor

@app.route("/sensor/salvar", methods=["POST"])
def salvar_sensor():
    dados = get_sensor_form()
    sensor = Sensor(**dados)
    erros = sensor.validate()
    if device_id_em_uso(dados["device_id"]):
        erros.append("Este código do dispositivo (IoT) já está ligado a outro sensor.")

    if erros:
        for erro in erros:
            flash(erro, "erro")
        return redirect(url_for("sensores"))

    try:
        sensor.insert()
        flash("Sensor cadastrado com sucesso.", "sucesso")
    except Exception as e:
        flash(f"Erro ao cadastrar sensor: {e}", "erro")
    return redirect(url_for("sensores"))

@app.route("/sensor/atualizar/<int:id>", methods=["POST"])
def atualizar_sensor(id):
    dados = get_sensor_form()
    dados["id"] = id
    sensor = Sensor(**dados)
    erros = sensor.validate()
    if device_id_em_uso(dados["device_id"], id):
        erros.append("Este código do dispositivo (IoT) já está ligado a outro sensor.")

    if erros:
        for erro in erros:
            flash(erro, "erro")
        return redirect(url_for("sensores"))

    try:
        if not Sensor.find_by_id(id):
            flash("Sensor não encontrado.", "erro")
            return redirect(url_for("sensores"))
        sensor.update(id)
        flash("Sensor atualizado com sucesso.", "sucesso")
    except Exception as e:
        flash(f"Erro ao atualizar sensor: {e}", "erro")
    return redirect(url_for("sensores"))

@app.route("/sensor/excluir/<int:id>")
def excluir_sensor(id):
    try:
        sensor = Sensor.find_by_id(id)
        if not sensor:
            flash("Sensor não encontrado.", "erro")
            return redirect(url_for("sensores"))
        Sensor.safe_delete(id)
        flash("Sensor excluído com sucesso.", "sucesso")
    except ValueError as e:
        flash(str(e), "erro")
    except Exception as e:
        flash(f"Erro ao excluir sensor: {e}", "erro")
    return redirect(url_for("sensores"))

# Produtos

@app.route("/produto/salvar", methods=["POST"])
def salvar_produto():

    dados = get_produto_form()
    imagem = request.files.get("imagem")
    imagem_enviada = None

    try:
        if imagem and imagem.filename:
            imagem_enviada = upload_imagem(imagem)
            dados["imagem_url"] = normalizar_imagem_url(imagem_enviada)
            if imagem_enviada and not dados["imagem_url"]:
                deletar_imagem(imagem_enviada)
                imagem_enviada = None
        else:
            dados["imagem_url"] = None

        produto = Produto(**dados)
        erros = produto.validate()

        if erros:
            if imagem_enviada:
                deletar_imagem(imagem_enviada)

            for erro in erros:
                flash(erro, "erro")
            return render_template("produtos.html", produto=dados)

        produto.inserir_produto()
        flash("Produto cadastrado com sucesso.","sucesso")

        return redirect(url_for("produtos"))

    except Exception as e:
        if imagem_enviada:
            deletar_imagem(imagem_enviada)
        flash(f"Erro ao cadastrar produto: {e}","erro")
        return render_template(
            "produtos.html",
            produto=dados,
            produtos=Produto.find_all(order_by="nome"),
            fornecedores=Fornecedor.find_all(order_by="nome"),
        )

@app.route("/produto/atualizar/<int:id>", methods=["POST"])
def atualizar_produto(id):

    dados = get_produto_form()
    dados["id"] = id
    imagem = request.files.get("imagem")
    nova_imagem = None

    try:
        produto_atual = Produto.find_by_id(id)

        if not produto_atual:
            flash("Produto não encontrado.","erro")
            return redirect(url_for("produtos"))

        dados["imagem_url"] = normalizar_imagem_url(produto_atual.get("imagem_url"))

        if imagem and imagem.filename:
            nova_imagem = upload_imagem(imagem)
            dados["imagem_url"] = normalizar_imagem_url(nova_imagem)
            if nova_imagem and not dados["imagem_url"]:
                deletar_imagem(nova_imagem)
                nova_imagem = None

        produto = Produto(**dados)
        erros = produto.validate()

        if erros:
            if nova_imagem:
                deletar_imagem(nova_imagem)
            for erro in erros:
                flash(erro, "erro")
            return render_template("produtos.html",produto=dados)

        produto.update(id)
        verificar_estoque_baixo(id, produto_atual.get("quantidade_atual"))

        if nova_imagem:
            imagem_antiga = produto_atual.get("imagem_url")
            if imagem_antiga:
                deletar_imagem(imagem_antiga)
        flash("Produto atualizado com sucesso.","sucesso")

        return redirect(url_for("produtos"))
    except Exception as e:
        if nova_imagem:
            deletar_imagem(nova_imagem)

        dados["id"] = id

        flash( f"Erro ao atualizar produto: {e}","erro")
        return render_template( "produtos.html",produto=dados)

@app.route("/produto/excluir/<int:id>")
def excluir_produto(id):
    try:
        produto = Produto.find_by_id(id)
        if not produto:
            flash("Produto não encontrado.", "erro")
            return redirect(url_for("produtos"))

        dependencias = Produto.tem_dependencias(id)
        relacionadas = [nome for nome, total in dependencias.items() if total > 0]
        if relacionadas:
            labels = {
                "lotes": "lotes",
                "entradas": "entradas do produto",
                "saidas": "saídas do produto",
                "itens_pedido": "itens de pedido",
            }
            nomes = ", ".join(labels.get(item, item) for item in relacionadas)
            flash(f"Não é possível excluir este produto porque existem registros relacionados em: {nomes}.", "erro")
            return redirect(url_for("produtos"))

        imagem = produto.get("imagem_url")
        Produto.delete(id)
        if imagem:
            deletar_imagem(imagem)
        flash("Produto excluído com sucesso.", "sucesso")
    except ValueError as e:
        flash(str(e), "erro")
    except Exception as e:
        flash(f"Erro ao excluir produto: {e}", "erro")

    return redirect(url_for("produtos"))

@app.route("/cliente/salvar", methods=["POST"])
def salvar_cliente():

    dados = get_cliente_form()
    imagem = request.files.get("imagem")
    imagem_enviada = None

    try:
        documento = str(dados.get("cpf_cnpj") or "").strip()
        erro_documento = _validar_cpf_cnpj_documento(Cliente, "cpf_cnpj", documento, "CPF / CNPJ", "Cliente")
        if erro_documento:
            flash(erro_documento, "erro")
            return render_template("clientes.html", cliente=dados)

        if imagem and imagem.filename:
            imagem_enviada = upload_imagem(imagem, bucket="Clientes")
            dados["imagem_url"] = normalizar_imagem_url(imagem_enviada)
            if imagem_enviada and not dados["imagem_url"]:
                deletar_imagem(imagem_enviada, bucket="Clientes")
                imagem_enviada = None
        else:
            dados["imagem_url"] = None

        cliente = Cliente(**dados)
        erros = cliente.validate()

        if erros:
            if imagem_enviada:
                deletar_imagem(imagem_enviada, bucket="Clientes")

            for erro in erros:
                flash(erro, "erro")

            return render_template("clientes.html", cliente=dados)

        cliente.inserir_cliente()
        flash("Cliente cadastrado com sucesso.", "sucesso")
        return redirect(url_for("clientes"))

    except Exception as e:
        if imagem_enviada:
            deletar_imagem(imagem_enviada, bucket="Clientes")
        flash(f"Erro ao cadastrar cliente: {e}", "erro")
        return render_template("clientes.html", cliente=dados)

@app.route("/cliente/atualizar/<int:id>", methods=["POST"])
def atualizar_cliente(id):

    dados = get_cliente_form()
    dados["id"] = id
    imagem = request.files.get("imagem")
    nova_imagem = None

    try:
        cliente_atual = Cliente.find_by_id(id)

        if not cliente_atual:
            flash("Cliente não encontrado.", "erro")
            return redirect(url_for("clientes"))
        dados["imagem_url"] = cliente_atual.get("imagem_url")

        if imagem and imagem.filename:
            nova_imagem = upload_imagem(imagem, bucket="Clientes")
            dados["imagem_url"] = normalizar_imagem_url(nova_imagem)
            if nova_imagem and not dados["imagem_url"]:
                deletar_imagem(nova_imagem, bucket="Clientes")
                nova_imagem = None

        cliente = Cliente(**dados)
        erros = cliente.validate()

        if erros:
            if nova_imagem:
                deletar_imagem(nova_imagem, bucket="Clientes")

            for erro in erros:
                flash(erro, "erro")
            return render_template("clientes.html", cliente=dados)

        cliente.update(id)

        if nova_imagem:
            imagem_antiga = cliente_atual.get("imagem_url")
            if imagem_antiga:
                deletar_imagem(imagem_antiga, bucket="Clientes")

        flash("Cliente atualizado com sucesso.", "sucesso")

        return redirect(url_for("clientes"))
    except Exception as e:
        if nova_imagem:
            deletar_imagem(nova_imagem, bucket="Clientes")

        dados["id"] = id
        flash(f"Erro ao atualizar cliente: {e}", "erro")
        return render_template("clientes.html", cliente=dados)

@app.route("/cliente/excluir/<int:id>")
def excluir_cliente(id):
    try:
        cliente = Cliente.find_by_id(id)
        if not cliente:
            flash("Cliente não encontrado.", "erro")
            return redirect(url_for("clientes"))

        imagem = cliente.get("imagem_url")
        Cliente.safe_delete(id)

        if imagem:
            deletar_imagem(imagem, bucket="Clientes")

        flash("Cliente excluído com sucesso.", "sucesso")
    except ValueError as e:
        flash(str(e), "erro")
    except Exception as e:
        flash(f"Erro ao excluir cliente: {e}", "erro")
    return redirect(url_for("clientes"))

# Fornecedores

@app.route("/fornecedor/salvar", methods=["POST"])
def salvar_fornecedor():

    dados = get_fornecedor_form()
    imagem = request.files.get("imagem")
    imagem_enviada = None

    try:
        documento = str(dados.get("cnpj") or "").strip()
        erro_documento = _validar_cpf_cnpj_documento(Fornecedor, "cnpj", documento, "CNPJ", "Fornecedor")
        if erro_documento:
            flash(erro_documento, "erro")
            return render_template("fornecedores.html", fornecedor=dados)

        if imagem and imagem.filename:
            imagem_enviada = upload_imagem(imagem, bucket="Fornecedores")
            dados["imagem_url"] = normalizar_imagem_url(imagem_enviada)
            if imagem_enviada and not dados["imagem_url"]:
                deletar_imagem(imagem_enviada, bucket="Fornecedores")
                imagem_enviada = None
        else:
            dados["imagem_url"] = None

        fornecedor = Fornecedor(**dados)
        erros = fornecedor.validate()

        if erros:
            if imagem_enviada:
                deletar_imagem(imagem_enviada, bucket="Fornecedores")
                
            for erro in erros:
                flash(erro, "erro")

            return render_template("fornecedores.html", fornecedor=dados)
        fornecedor.inserir_fornecedor()
        flash("Fornecedor cadastrado com sucesso.", "sucesso")
        return redirect(url_for("fornecedores"))

    except Exception as e:
        if imagem_enviada:
            deletar_imagem(imagem_enviada, bucket="Fornecedores")

        flash(f"Erro ao cadastrar fornecedor: {e}", "erro")
        return render_template("fornecedores.html", fornecedor=dados)

@app.route("/fornecedor/atualizar/<int:id>", methods=["POST"])
def atualizar_fornecedor(id):

    dados = get_fornecedor_form()
    dados["id"] = id

    imagem = request.files.get("imagem")

    nova_imagem = None

    try:
        fornecedor_atual = Fornecedor.find_by_id(id)

        if not fornecedor_atual:
            flash("Fornecedor não encontrado.", "erro")
            return redirect(url_for("fornecedores"))

        dados["imagem_url"] = fornecedor_atual.get("imagem_url")

        if imagem and imagem.filename:
            nova_imagem = upload_imagem(imagem, bucket="Fornecedores")
            dados["imagem_url"] = normalizar_imagem_url(nova_imagem)
            if nova_imagem and not dados["imagem_url"]:
                deletar_imagem(nova_imagem, bucket="Fornecedores")
                nova_imagem = None

        fornecedor = Fornecedor(**dados)
        erros = fornecedor.validate()

        if erros:
            if nova_imagem:
                deletar_imagem(nova_imagem, bucket="Fornecedores")

            for erro in erros:
                flash(erro, "erro")

            return render_template("fornecedores.html", fornecedor=dados)

        fornecedor.update(id)

        if nova_imagem:
            imagem_antiga = fornecedor_atual.get("imagem_url")
            if imagem_antiga:
                deletar_imagem(imagem_antiga, bucket="Fornecedores")

        flash("Fornecedor atualizado com sucesso.", "sucesso")

        return redirect(url_for("fornecedores"))
    except Exception as e:
        if nova_imagem:
            deletar_imagem(nova_imagem, bucket="Fornecedores")

        dados["id"] = id

        flash(f"Erro ao atualizar fornecedor: {e}", "erro")

        return render_template("fornecedores.html", fornecedor=dados)

@app.route("/fornecedor/excluir/<int:id>")
def excluir_fornecedor(id):
    try:
        fornecedor = Fornecedor.find_by_id(id)
        if not fornecedor:
            flash("Fornecedor não encontrado.", "erro")
            return redirect(url_for("fornecedores"))

        imagem = fornecedor.get("imagem_url")
        Fornecedor.safe_delete(id)

        if imagem:
            deletar_imagem(imagem, bucket="Fornecedores")

        flash("Fornecedor excluído com sucesso.", "sucesso")
    except ValueError as e:
        flash(str(e), "erro")
    except Exception as e:
        flash(f"Erro ao excluir fornecedor: {e}", "erro")
    return redirect(url_for("fornecedores"))

# Pedidos

def verificar_estoque_itens(itens):
    quantidade_por_produto = {}
    for item in itens:
        quantidade_por_produto[item["id_produto"]] = quantidade_por_produto.get(item["id_produto"], 0) + to_int(item.get("quantidade"))

    for id_produto, quantidade in quantidade_por_produto.items():
        produto = Produto.find_by_id(id_produto)
        estoque = (produto.get("quantidade_atual") or 0) if produto else 0
        if quantidade > estoque:
            nome = produto.get("nome") if produto else f"#{id_produto}"
            return f"Estoque insuficiente para o produto {nome}. Disponível: {estoque}, no pedido: {quantidade}."
    return None

def salvar_itens_pedido(id_pedido, itens):
    PedidoItens.delete_by_pedido(id_pedido)
    for item in itens:
        PedidoItens(id_pedido=id_pedido, **item).insert()

def gerar_movimentacoes_pedido(id_pedido):
    # Pedido concluído gera uma saída para cada item
    pedido = Pedido.find_by_id(id_pedido)
    itens = PedidoItens.find_by_pedido(id_pedido)
    for item in itens:
        SaidasProdutos(
            id_produto=item["id_produto"],
            quantidade=item["quantidade"],
            tipo_saida="Venda",
            id_cliente=pedido.get("id_cliente") if pedido else None,
            id_pedido=id_pedido,
            id_usuario=usuario_atual_id(),
            data_saida=datetime.now().isoformat(timespec="seconds"),
        ).insert()
        ajustar_estoque_produto(item["id_produto"], -to_int(item["quantidade"]))
    return len(itens)

def desfazer_movimentacoes_pedido(id_pedido):
    # Desfaz as saídas do pedido e devolve ao estoque
    saidas = SaidasProdutos.find_by_pedido(id_pedido)
    for saida in saidas:
        SaidasProdutos.delete(saida["id_saida"])
        ajustar_estoque_produto(saida["id_produto"], saida.get("quantidade") or 0)
    return len(saidas)

def aplicar_movimentacoes_pedido(id_pedido, status_antigo, status_novo):
    era_concluido = status_concluido(status_antigo)
    sera_concluido = status_concluido(status_novo)

    if era_concluido and not sera_concluido:
        desfazer_movimentacoes_pedido(id_pedido)
    elif sera_concluido and not era_concluido:
        total = gerar_movimentacoes_pedido(id_pedido)
        notificar("pedido", f"Pedido #{id_pedido} concluído",
                  f"{total} saída(s) registrada(s) nas movimentações do estoque.", "/movimentacoes")
        return

    if str(status_antigo or "") != str(status_novo or ""):
        notificar("pedido", f"Pedido #{id_pedido} atualizado",
                  f"O status do pedido mudou para {status_novo}.", "/pedidos")

@app.route("/pedido/salvar", methods=["POST"])
def salvar_pedido():
    dados = get_pedido_form()
    itens = get_itens_pedido_form()
    pedido = Pedido(**dados)
    erros = pedido.validate()

    if status_concluido(dados["status_pedido"]):
        if not itens:
            erros.append("Adicione ao menos um item para concluir o pedido.")
        else:
            erro_estoque = verificar_estoque_itens(itens)
            if erro_estoque:
                erros.append(erro_estoque)

    if erros:
        for erro in erros:
            flash(erro, "erro")
        return redirect(url_for("pedidos"))

    try:
        pedido.insert()
        salvar_itens_pedido(pedido.id_pedido, itens)
        notificar("pedido", f"Novo pedido #{pedido.id_pedido}",
                  f"Pedido cadastrado com {len(itens)} item(ns) e status {dados['status_pedido']}.", "/pedidos")
        if status_concluido(dados["status_pedido"]):
            aplicar_movimentacoes_pedido(pedido.id_pedido, None, dados["status_pedido"])
        flash("Pedido cadastrado com sucesso.", "sucesso")
    except Exception as e:
        flash(f"Erro ao cadastrar pedido: {e}", "erro")
    return redirect(url_for("pedidos"))

@app.route("/pedido/atualizar/<int:id>", methods=["POST"])
def atualizar_pedido(id):
    dados = get_pedido_form()
    dados["id"] = id
    pedido = Pedido(**dados)
    erros = pedido.validate()

    if erros:
        for erro in erros:
            flash(erro, "erro")
        return redirect(url_for("pedidos"))

    try:
        antigo = Pedido.find_by_id(id)
        if not antigo:
            flash("Pedido não encontrado.", "erro")
            return redirect(url_for("pedidos"))

        era_concluido = status_concluido(antigo.get("status_pedido"))
        sera_concluido = status_concluido(dados["status_pedido"])

        # Os itens de um pedido concluído não são alterados
        itens = PedidoItens.find_by_pedido(id) if era_concluido else get_itens_pedido_form()

        if sera_concluido and not era_concluido:
            if not itens:
                flash("Adicione ao menos um item para concluir o pedido.", "erro")
                return redirect(url_for("pedidos"))
            erro_estoque = verificar_estoque_itens(itens)
            if erro_estoque:
                flash(erro_estoque, "erro")
                return redirect(url_for("pedidos"))

        pedido.update(id)
        if not era_concluido:
            salvar_itens_pedido(id, itens)
        aplicar_movimentacoes_pedido(id, antigo.get("status_pedido"), dados["status_pedido"])
        flash("Pedido atualizado com sucesso.", "sucesso")
    except Exception as e:
        flash(f"Erro ao atualizar pedido: {e}", "erro")
    return redirect(url_for("pedidos"))

@app.route("/pedido/excluir/<int:id>")
def excluir_pedido(id):
    try:
        if not Pedido.find_by_id(id):
            raise ValueError("Pedido não encontrado.")
        desfazer_movimentacoes_pedido(id)
        PedidoItens.delete_by_pedido(id)
        Pedido.safe_delete(id)
        flash("Pedido excluído com sucesso.", "sucesso")
    except ValueError as e:
        flash(str(e), "erro")
    except Exception as e:
        flash(f"Erro ao excluir pedido: {e}", "erro")
    return redirect(url_for("pedidos"))

# Movimentações

@app.route("/movimentacao/salvar", methods=["POST"])
def salvar_movimentacao():
    dados = get_movimentacao_form()
    movimentacao = MovimentacoesEstoque(**dados)
    erros = movimentacao.validate()

    if erros:
        for erro in erros:
            flash(erro, "erro")
        return redirect(url_for("movimentacoes"))

    try:
        movimentacao.insert()
        flash("Movimentação cadastrada com sucesso.", "sucesso")
        return redirect(url_for("movimentacoes"))
    except Exception as e:
        flash(f"Erro ao cadastrar movimentação: {e}", "erro")
        return render_template("movimentacoes.html", movimentacao=dados)

@app.route("/movimentacao/atualizar/<int:id>", methods=["POST"])
def atualizar_movimentacao(id):
    dados = get_movimentacao_form()
    dados["id_movimentacoes_estoque"] = id
    movimentacao = MovimentacoesEstoque(**dados)
    erros = movimentacao.validate()

    if erros:
        for erro in erros:
            flash(erro, "erro")
        return render_template("movimentacoes.html", movimentacao=dados)

    try:
        if not MovimentacoesEstoque.find_by_id(id):
            flash("Movimentação não encontrada.", "erro")
            return redirect(url_for("movimentacoes"))

        movimentacao.update(id)
        flash("Movimentação atualizada com sucesso.", "sucesso")
        return redirect(url_for("movimentacoes"))
    except Exception as e:
        dados["id_movimentacoes_estoque"] = id
        flash(f"Erro ao atualizar movimentação: {e}", "erro")
        return render_template("movimentacoes.html", movimentacao=dados)

@app.route("/movimentacao/excluir/<int:id>")
def excluir_movimentacao(id):
    try:
        MovimentacoesEstoque.safe_delete(id)
        flash("Movimentação excluída com sucesso.", "sucesso")
    except ValueError as e:
        flash(str(e), "erro")
    except Exception as e:
        flash(f"Erro ao excluir movimentação: {e}", "erro")
    return redirect(url_for("movimentacoes"))

# Entradas de produtos

@app.route("/entrada/salvar", methods=["POST"])
def salvar_entrada():
    dados = get_entrada_form()
    entrada = EntradasProdutos(**dados)
    erros = entrada.validate()

    if erros:
        for erro in erros:
            flash(erro, "erro")
        return redirect(url_for("movimentacoes"))

    try:
        entrada.insert()
        ajustar_estoque_produto(dados["id_produto"], dados["quantidade"])
        flash("Entrada registrada com sucesso.", "sucesso")
    except Exception as e:
        flash(f"Erro ao registrar entrada: {e}", "erro")
    return redirect(url_for("movimentacoes"))

@app.route("/entrada/atualizar/<int:id>", methods=["POST"])
def atualizar_entrada(id):
    dados = get_entrada_form()
    entrada = EntradasProdutos(**dados)
    erros = entrada.validate()

    if erros:
        for erro in erros:
            flash(erro, "erro")
        return redirect(url_for("movimentacoes"))

    try:
        antiga = EntradasProdutos.find_by_id(id)
        if not antiga:
            flash("Entrada não encontrada.", "erro")
            return redirect(url_for("movimentacoes"))

        # Reverte o efeito da entrada antiga e aplica o da nova
        ajustar_estoque_produto(antiga["id_produto"], -(antiga.get("quantidade") or 0))
        entrada.update(id)
        ajustar_estoque_produto(dados["id_produto"], dados["quantidade"])
        flash("Entrada atualizada com sucesso.", "sucesso")
    except Exception as e:
        flash(f"Erro ao atualizar entrada: {e}", "erro")
    return redirect(url_for("movimentacoes"))

@app.route("/entrada/excluir/<int:id>")
def excluir_entrada(id):
    try:
        antiga = EntradasProdutos.find_by_id(id)
        if not antiga:
            flash("Entrada não encontrada.", "erro")
            return redirect(url_for("movimentacoes"))

        EntradasProdutos.delete(id)
        # Excluir uma entrada desfaz o que ela somou ao estoque
        ajustar_estoque_produto(antiga["id_produto"], -(antiga.get("quantidade") or 0))
        flash("Entrada excluída com sucesso.", "sucesso")
    except Exception as e:
        flash(f"Erro ao excluir entrada: {e}", "erro")
    return redirect(url_for("movimentacoes"))

# Saídas de produtos

@app.route("/saida/salvar", methods=["POST"])
def salvar_saida():
    dados = get_saida_form()
    saida = SaidasProdutos(**dados)
    erros = saida.validate()

    if erros:
        for erro in erros:
            flash(erro, "erro")
        return redirect(url_for("movimentacoes"))

    # Bloqueia a saída se não houver estoque suficiente
    produto = Produto.find_by_id(dados["id_produto"])
    estoque = (produto.get("quantidade_atual") or 0) if produto else 0
    if dados["quantidade"] > estoque:
        flash(f"Estoque insuficiente para a saída. Disponível: {estoque}.", "erro")
        return redirect(url_for("movimentacoes"))

    try:
        saida.insert()
        ajustar_estoque_produto(dados["id_produto"], -dados["quantidade"])
        flash("Saída registrada com sucesso.", "sucesso")
    except Exception as e:
        flash(f"Erro ao registrar saída: {e}", "erro")
    return redirect(url_for("movimentacoes"))

@app.route("/saida/atualizar/<int:id>", methods=["POST"])
def atualizar_saida(id):
    dados = get_saida_form()
    saida = SaidasProdutos(**dados)
    erros = saida.validate()

    if erros:
        for erro in erros:
            flash(erro, "erro")
        return redirect(url_for("movimentacoes"))

    try:
        antiga = SaidasProdutos.find_by_id(id)
        if not antiga:
            flash("Saída não encontrada.", "erro")
            return redirect(url_for("movimentacoes"))

        # Estoque disponível considerando o retorno da saída antiga e a aplicação da nova
        produto = Produto.find_by_id(dados["id_produto"])
        estoque = (produto.get("quantidade_atual") or 0) if produto else 0
        if antiga["id_produto"] == dados["id_produto"]:
            estoque += (antiga.get("quantidade") or 0)
        if dados["quantidade"] > estoque:
            flash(f"Estoque insuficiente para a saída. Disponível: {estoque}.", "erro")
            return redirect(url_for("movimentacoes"))

        ajustar_estoque_produto(antiga["id_produto"], (antiga.get("quantidade") or 0))
        saida.update(id)
        ajustar_estoque_produto(dados["id_produto"], -dados["quantidade"])
        flash("Saída atualizada com sucesso.", "sucesso")
    except Exception as e:
        flash(f"Erro ao atualizar saída: {e}", "erro")
    return redirect(url_for("movimentacoes"))

@app.route("/saida/excluir/<int:id>")
def excluir_saida(id):
    try:
        antiga = SaidasProdutos.find_by_id(id)
        if not antiga:
            flash("Saída não encontrada.", "erro")
            return redirect(url_for("movimentacoes"))

        SaidasProdutos.delete(id)
        # Excluir uma saída retorna o valor da saída ao estoque
        ajustar_estoque_produto(antiga["id_produto"], (antiga.get("quantidade") or 0))
        flash("Saída excluída com sucesso.", "sucesso")
    except Exception as e:
        flash(f"Erro ao excluir saída: {e}", "erro")
    return redirect(url_for("movimentacoes"))

# Para entradas e saídas de produtos

def ajustar_estoque_produto(id_produto, delta):
    # Soma o valor a quantidade_atual do produto
    if not id_produto or delta is None:
        return
    produto = Produto.find_by_id(id_produto)
    if not produto:
        return
    atual = produto.get("quantidade_atual") or 0
    Produto._query(
        "UPDATE `produtos` SET `quantidade_atual` = %s, `updated_at` = CURRENT_TIMESTAMP WHERE `id_produto` = %s",
        (atual + delta, id_produto),
    )
    if delta < 0:
        verificar_estoque_baixo(id_produto, atual)

# Áreas

@app.route("/area/salvar", methods=["POST"])
def salvar_area():
    dados = get_area_form()
    area = Area(**dados)
    erros = area.validate()

    if erros:
        for erro in erros:
            flash(erro, "erro")
        return redirect(url_for("areas"))

    try:
        area.insert()
        flash("Área de estoque cadastrada com sucesso.", "sucesso")
        return redirect(url_for("areas"))
    except Exception as e:
        flash(f"Erro ao cadastrar área: {e}", "erro")
        return render_template("areas.html", area=dados)

@app.route("/area/atualizar/<int:id>", methods=["POST"])
def atualizar_area(id):
    dados = get_area_form()
    dados["id_area"] = id
    area = Area(**dados)
    erros = area.validate()

    if erros:
        for erro in erros:
            flash(erro, "erro")
        return render_template("areas.html", area=dados)

    try:
        if not Area.find_by_id(id):
            flash("Área do estoque não encontrada.", "erro")
            return redirect(url_for("areas"))

        area.update(id)
        flash("Área do estoque atualizada com sucesso.", "sucesso")
        return redirect(url_for("areas"))
    except Exception as e:
        dados["id_area"] = id
        flash(f"Erro ao atualizar área do estoque: {e}", "erro")
        return render_template("areas.html", area=dados)

@app.route("/area/excluir/<int:id>")
def excluir_area(id):
    try:
        Area.safe_delete(id)
        flash("Área do estoque excluída com sucesso.", "sucesso")
    except ValueError as e:
        flash(str(e), "erro")
    except Exception as e:
        flash(f"Erro ao excluir área do estoque: {e}", "erro")
    return redirect(url_for("areas"))

# Relatórios 
# Realizado em Javascript, Html e Css (Direto no Frontend)

# Configurações

@app.route("/usuario/alterar_senha", methods=["POST"])
def alterar_senha():
    senha_atual = request.form.get("senha_atual", "")
    nova_senha = request.form.get("nova_senha", "")
    confirmar_senha = request.form.get("confirmar_senha", "")

    if not senha_atual or not nova_senha:
        flash("Preencha a senha atual e a nova senha.", "erro")
        return redirect(url_for("configuracoes"))

    if nova_senha != confirmar_senha:
        flash("A nova senha e a confirmação não coincidem.", "erro")
        return redirect(url_for("configuracoes"))

    if len(nova_senha) < 6:
        flash("A nova senha deve ter no mínimo 6 caracteres.", "erro")
        return redirect(url_for("configuracoes"))

    try:
        usuario_id = session.get("usuario", {}).get("id")
        if not usuario_id:
            flash("Sessão de usuário inválida.", "erro")
            return redirect(url_for("configuracoes"))

        usuario = Usuarios.find_by_id(usuario_id)
        if not usuario:
            flash("Usuário não encontrado.", "erro")
            return redirect(url_for("configuracoes"))

        senha_hash_atual = usuario.get("senha")
        if not senha_hash_atual:
            flash("Usuário sem senha cadastrada.", "erro")
            return redirect(url_for("configuracoes"))

        if not verificar_senha(senha_atual, senha_hash_atual):
            flash("Senha atual incorreta.", "erro")
            return redirect(url_for("configuracoes"))

        if verificar_senha(nova_senha, senha_hash_atual):
            flash("A nova senha deve ser diferente da atual.", "erro")
            return redirect(url_for("configuracoes"))

        usuario_obj = Usuarios(**usuario)
        usuario_obj.senha = gerar_hash_senha(nova_senha)
        usuario_obj.update(usuario_id)
        flash("Senha alterada com sucesso.", "sucesso")
    except Exception as e:
        flash(f"Erro ao alterar senha: {e}", "erro")

    return redirect(url_for("configuracoes"))

@app.route("/usuario/atualizar_perfil", methods=["POST"])
def atualizar_perfil():
    nome = request.form.get("nome", "").strip()
    email = request.form.get("email", "").strip().lower()

    if not nome or len(nome) >= 120:
        flash("O nome deve ter entre 1 e 120 caracteres.", "erro")
        return redirect(url_for("configuracoes"))

    if not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email):
        flash("Informe um e-mail válido.", "erro")
        return redirect(url_for("configuracoes"))

    try:
        usuario_id = usuario_atual_id()
        usuario = Usuarios.find_by_id(usuario_id)
        if not usuario:
            flash("Usuário não encontrado.", "erro")
            return redirect(url_for("configuracoes"))

        outro = Usuarios.find_by_email(email)
        if outro and outro.get("id_usuario") != usuario_id:
            flash("Este e-mail já está sendo usado por outro usuário.", "erro")
            return redirect(url_for("configuracoes"))

        usuario_obj = Usuarios(**usuario)
        usuario_obj.nome = nome
        usuario_obj.email = email
        usuario_obj.update(usuario_id)

        session["usuario"] = dict(session["usuario"], nome=nome, email=email)
        flash("Dados do perfil atualizados com sucesso.", "sucesso")
    except Exception as e:
        flash(f"Erro ao atualizar perfil: {e}", "erro")

    return redirect(url_for("configuracoes"))

@app.route("/usuario/foto", methods=["POST"])
def alterar_foto_perfil():
    arquivo = request.files.get("foto")
    if not arquivo or not arquivo.filename:
        flash("Selecione uma imagem para a foto de perfil.", "erro")
        return redirect(url_for("configuracoes"))

    try:
        usuario_id = usuario_atual_id()
        usuario = Usuarios.find_by_id(usuario_id)
        if not usuario:
            flash("Usuário não encontrado.", "erro")
            return redirect(url_for("configuracoes"))

        usuario_obj = Usuarios(**usuario)
        usuario_obj.imagem_url = upload_imagem(arquivo, bucket="Usuarios")
        usuario_obj.update(usuario_id)

        session["usuario"] = dict(session["usuario"], tem_foto=True)
        flash("Foto de perfil atualizada.", "sucesso")
    except ValueError as e:
        flash(str(e), "erro")
    except Exception as e:
        flash(f"Erro ao atualizar a foto de perfil: {e}", "erro")

    return redirect(url_for("configuracoes"))

@app.route("/usuario/foto/remover", methods=["POST"])
def remover_foto_perfil():
    try:
        usuario_id = usuario_atual_id()
        usuario = Usuarios.find_by_id(usuario_id)
        if usuario and usuario.get("imagem_url"):
            usuario_obj = Usuarios(**usuario)
            usuario_obj.imagem_url = None
            usuario_obj.update(usuario_id)
        session["usuario"] = dict(session["usuario"], tem_foto=False)
        flash("Foto de perfil removida.", "sucesso")
    except Exception as e:
        flash(f"Erro ao remover a foto de perfil: {e}", "erro")
    return redirect(url_for("configuracoes"))

# Imagens salvas no banco, transformadas de volta em imagem para exibição
MODELOS_COM_IMAGEM = {
    "produto": Produto,
    "cliente": Cliente,
    "fornecedor": Fornecedor,
    "usuario": Usuarios,
}

@app.route("/imagem/<tipo>/<int:id>")
def imagem_registro(tipo, id):
    modelo = MODELOS_COM_IMAGEM.get(tipo)
    registro = modelo.find_by_id(id) if modelo else None
    dados, mime = imagem_do_banco(registro.get("imagem_url") if registro else None)
    if dados is None:
        return Response(status=404)
    resposta = Response(dados, mimetype=mime)
    resposta.headers["Cache-Control"] = "no-cache"
    return resposta

@app.route("/usuario/preferencias", methods=["POST"])
def salvar_preferencias():
    try:
        PreferenciasUsuario(
            id_usuario=usuario_atual_id(),
            notificar_estoque_baixo=request.form.get("notificar_estoque_baixo") == "1",
            notificar_pedidos=request.form.get("notificar_pedidos") == "1",
            notificar_sensores=request.form.get("notificar_sensores") == "1",
        ).salvar()
        flash("Preferências de notificação salvas.", "sucesso")
    except Exception as e:
        flash(f"Erro ao salvar preferências: {e}", "erro")
    return redirect(url_for("configuracoes") + "#notificacoes")

def _normalizar_documento(valor):
    return ''.join(str(valor).strip().lower().replace('.', '').replace('-', '').replace('/', '').replace(' ', '') for _ in [0]) if valor is not None else ''


def _documento_ja_existe(modelo, campo, valor, ignore_id=None):
    if not valor:
        return False

    primary_key = getattr(modelo, "primary_key", None) or "id"
    registros = modelo.find_all(order_by=primary_key)

    for registro in registros:
        if ignore_id is not None and registro.get(primary_key) == ignore_id:
            continue
        if str(registro.get(campo) or "").strip().lower() == str(valor).strip().lower():
            return True

    return False


def _validar_cpf_cnpj_documento(modelo, campo, valor, nome_campo, nome_modelo, ignore_id=None):
    valor_limpo = str(valor or '').strip()
    if not valor_limpo:
        return None

    if _documento_ja_existe(modelo, campo, valor_limpo, ignore_id):
        return f"{nome_campo} já cadastrado no sistema."

    if nome_modelo == "Cliente":
        token = INVERTEXTO_TOKEN
        resultado = Validator.validar_cpf(valor_limpo, token) if len(valor_limpo) <= 11 else Validator.validar_cnpj(valor_limpo, token)
        if not resultado:
            return "Falha técnica ao validar o documento. Tente novamente mais tarde."
        if isinstance(resultado, dict) and resultado.get("status") == "invalid":
            return f"{nome_campo} inválido."
        if isinstance(resultado, dict) and resultado.get("valid") is False:
            return f"{nome_campo} inválido."

    return None

def normalizar_imagem_url(valor):
    if valor is None:
        return None

    if isinstance(valor, (dict, list)):
        return None

    valor = str(valor).strip()
    if not valor:
        return None

    if valor.startswith("enc_img:"):
        return valor

    if valor.startswith("data:") or "base64" in valor.lower():
        return None

    if len(valor) > 4096:
        return None

    return valor

def serializar_imagens_para_template(registros):
    if isinstance(registros, list):
        return [serializar_imagens_para_template(registro) for registro in registros]

    if isinstance(registros, dict):
        for chave in ("imagem_url", "imagem", "foto_url", "foto"):
            if chave in registros and registros[chave] is not None:
                registros[chave] = normalizar_imagem_url(registros[chave])
        return registros

    return registros

# ROTAS DA API (MOBILE E IOT)

# Tabelas liberadas para o aplicativo
TABELAS_API = {
    "produtos": "id_produto",
    "clientes": "id_cliente",
    "fornecedores": "id_fornecedor",
    "pedidos": "id_pedido",
    "pedido_itens": "id_item",
    "entradas_produtos": "id_entrada",
    "saidas_produtos": "id_saida",
    "movimentacoes_estoque": "id_movimentacoes_estoque",
    "areas_estoque": "id_area",
    "lotes": "id_lote",
}

_colunas_tabelas = {}


def executar_sql(sql, parametros=(), retorno=None):
    conexao = conectar_workbench()
    try:
        with conexao.cursor(dictionary=True) as cursor:
            cursor.execute(sql, parametros)
            if retorno == "all":
                return cursor.fetchall()
            if retorno == "one":
                return cursor.fetchone()
            resultado = cursor.lastrowid if retorno == "id" else cursor.rowcount
        conexao.commit()
        return resultado
    except Exception:
        conexao.rollback()
        raise
    finally:
        conexao.close()


def colunas_tabela(tabela):
    if tabela not in _colunas_tabelas:
        colunas = executar_sql(f"SHOW COLUMNS FROM `{tabela}`", retorno="all")
        _colunas_tabelas[tabela] = {coluna["Field"] for coluna in colunas}
    return _colunas_tabelas[tabela]


def normalizar_valor_api(valor):
    if not isinstance(valor, str):
        return valor

    valor = valor.strip()
    if valor == "":
        return None

    # Datas do app chegam no formato ISO
    if re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", valor):
        try:
            data = datetime.fromisoformat(valor.replace("Z", "+00:00"))
            if data.tzinfo:
                data = data.astimezone().replace(tzinfo=None)
            return data.replace(microsecond=0)
        except ValueError:
            return valor
    return valor


def dados_api(tabela, payload, chave):
    colunas = colunas_tabela(tabela)
    ignorar = {chave, "created_at", "updated_at"}
    dados = {}
    for campo, valor in (payload or {}).items():
        if campo not in colunas or campo in ignorar:
            continue
        # A imagem volta do app como data:image/... e é salva criptografada no banco
        if campo == "imagem_url" and str(valor or "").startswith("data:"):
            valor = data_url_para_banco(valor)
        dados[campo] = normalizar_valor_api(valor)
    return dados


def registro_api(registro):
    # A imagem salva no banco vai para o app como data:image/...
    if isinstance(registro, list):
        return [registro_api(item) for item in registro]
    if registro and registro.get("imagem_url"):
        registro = dict(registro, imagem_url=transformar_imagem_em_data_url(registro["imagem_url"]))
    return para_json(registro)


def erro_api(mensagem, status=400):
    return jsonify({"erro": mensagem}), status


def buscar_registro_api(tabela, chave, id):
    return executar_sql(f"SELECT * FROM `{tabela}` WHERE `{chave}` = %s", (id,), retorno="one")


# Login, cadastro e senha

@app.route("/api/login", methods=["POST"])
def api_login():
    dados = request.get_json(silent=True) or {}
    email = str(dados.get("email", "")).strip().lower()
    senha = str(dados.get("senha", ""))

    if not email or not senha:
        return erro_api("E-mail e senha são obrigatórios.")

    try:
        usuario = Usuarios.find_by_email(email)
    except Exception as e:
        return erro_api(f"Erro ao conectar com o banco de dados: {e}", 500)

    if not usuario:
        return erro_api("E-mail não cadastrado.", 404)
    if not usuario.get("senha") or not verificar_senha(senha, usuario["senha"]):
        return erro_api("Senha incorreta.", 401)

    return jsonify({
        "id": usuario["id_usuario"],
        "nome": usuario.get("nome"),
        "email": usuario.get("email"),
        "token": gerar_token_api(usuario),
    })

# O cadastro do app usa a mesma rota do cadastro web
app.add_url_rule("/api/cadastrar_user", "api_cadastrar_user", cadastrar, methods=["POST"])

@app.route("/api/usuario/alterar_senha", methods=["POST"])
def api_alterar_senha():
    dados = request.get_json(silent=True) or {}
    senha_atual = str(dados.get("senha_atual", ""))
    nova_senha = str(dados.get("nova_senha", ""))
    confirmar_senha = str(dados.get("confirmar_senha", ""))

    if not senha_atual or not nova_senha:
        return erro_api("Preencha a senha atual e a nova senha.")
    if nova_senha != confirmar_senha:
        return erro_api("A nova senha e a confirmação não coincidem.")
    if len(nova_senha) < 6:
        return erro_api("A nova senha deve ter no mínimo 6 caracteres.")

    usuario = Usuarios.find_by_id(usuario_atual_id())
    if not usuario:
        return erro_api("Usuário não encontrado.", 404)
    if not usuario.get("senha") or not verificar_senha(senha_atual, usuario["senha"]):
        return erro_api("Senha atual incorreta.")
    if verificar_senha(nova_senha, usuario["senha"]):
        return erro_api("A nova senha deve ser diferente da atual.")

    usuario_obj = Usuarios(**usuario)
    usuario_obj.senha = gerar_hash_senha(nova_senha)
    usuario_obj.update(usuario["id_usuario"])
    return jsonify({"mensagem": "Senha alterada com sucesso."})


# Imagens enviadas pelo app

@app.route("/api/imagem/upload", methods=["POST"])
def api_upload_imagem():
    try:
        imagem = imagem_para_banco(request.get_data(), request.args.get("extensao", ""))
    except ValueError as e:
        return erro_api(str(e))
    return jsonify({"url": imagem}), 201


# Sensores e leituras para o app

@app.route("/api/sensores/resumo")
def api_sensores_resumo():
    problemas = {}
    for ocorrencia in Ocorrencia.find_all(order_by="id_ocorrencia"):
        if ocorrencia.get("tipo") == "Problema" and ocorrencia.get("status") == "Aberta" and ocorrencia.get("id_sensor"):
            problemas[ocorrencia["id_sensor"]] = problemas.get(ocorrencia["id_sensor"], 0) + 1

    lista = []
    for sensor in resumo_sensores():
        lista.append({
            "id_sensor": sensor["id_sensor"],
            "nome": sensor.get("nome"),
            "tipo": sensor.get("tipo"),
            "modelo": sensor.get("modelo"),
            "localizacao": sensor.get("localizacao"),
            "device_id": sensor.get("device_id"),
            "area": sensor.get("area"),
            "ultima_leitura": sensor.get("ultima_leitura"),
            "situacao": sensor["situacao"]["status"],
            "motivos": sensor["situacao"]["motivos"],
            "problemas_abertos": problemas.get(sensor["id_sensor"], 0),
        })
    return jsonify(para_json(lista))

@app.route("/api/sensores/<int:id>/leituras")
def api_leituras_sensor(id):
    sensor = Sensor.find_by_id(id)
    if not sensor:
        return erro_api("Sensor não encontrado.", 404)

    area = Area.find_by_id(sensor["id_area"]) if sensor.get("id_area") else None
    limite = min(to_int(request.args.get("limite"), default=50) or 50, 500)
    leituras = Leitura.find_by_sensor(id, sensor.get("device_id"), limite=limite)
    for leitura in leituras:
        leitura["situacao"] = avaliar_leitura(leitura, area)["status"]

    return jsonify(para_json({"sensor": sensor, "area": area, "leituras": leituras}))


# Leituras do sensor de temperatura e umidade (IoT)

def verificar_leitura_sensor(sensor, leitura):
    area = Area.find_by_id(sensor["id_area"]) if sensor.get("id_area") else None
    situacao = avaliar_leitura(leitura, area)
    problema_aberto = Ocorrencia.problema_aberto_do_sensor(sensor["id_sensor"])
    nome_sensor = sensor.get("nome") or f"#{sensor['id_sensor']}"
    link = f"/sensor/{sensor['id_sensor']}"

    if situacao["status"] == "Fora da faixa" and not problema_aberto:
        Ocorrencia(
            id_area=sensor.get("id_area"),
            id_sensor=sensor["id_sensor"],
            tipo="Problema",
            titulo=f"Leitura fora da faixa no sensor {nome_sensor}",
            descricao="; ".join(situacao["motivos"]),
            origem="Sensor",
        ).insert()
        notificar("sensor", f"Alerta no sensor {nome_sensor}", "; ".join(situacao["motivos"]), link)

    elif situacao["status"] == "Adequada" and problema_aberto:
        Ocorrencia.alterar_status(problema_aberto["id_ocorrencia"], "Resolvida")
        Ocorrencia(
            id_area=sensor.get("id_area"),
            id_sensor=sensor["id_sensor"],
            tipo="Adequação",
            titulo=f"Leitura normalizada no sensor {nome_sensor}",
            descricao=f"Temperatura: {leitura.get('temperatura')} °C | Umidade: {leitura.get('umidade')} %",
            status="Resolvida",
            origem="Sensor",
        ).insert()
        notificar("sensor", f"Sensor {nome_sensor} normalizado", "As leituras voltaram para a faixa da área.", link)

    return situacao

def registrar_leitura_iot(dados):
    # Usado pelas leituras que chegam pelo MQTT (main.py do ESP32) e pela rota HTTP
    device_id = str(dados.get("device_id") or "").strip()
    id_sensor = to_int(dados.get("id_sensor"), default=None)

    if id_sensor:
        sensor = Sensor.find_by_id(id_sensor)
    elif device_id:
        sensor = Sensor.find_by_device_id(device_id)
    else:
        sensor = None

    if not sensor:
        return {"erro": "Sensor não cadastrado. Informe o código do dispositivo na tela de sensores do Keep Stock."}, 404

    leitura = Leitura(
        id_sensor=sensor["id_sensor"],
        device_id=device_id or sensor.get("device_id") or f"sensor-{sensor['id_sensor']}",
        sensor=str(dados.get("sensor") or sensor.get("modelo") or sensor.get("tipo") or "sensor"),
        temperatura=to_float_ou_none(dados.get("temperatura")),
        umidade=to_float_ou_none(dados.get("umidade")),
        distancia=to_float_ou_none(dados.get("distancia")),
        rfid_uid=dados.get("rfid_uid") or None,
    )
    erros = leitura.validate()
    if erros:
        return {"erro": "; ".join(erros)}, 400

    try:
        leitura.insert()
        # RFID e distância ficam registrados, mas só temperatura e umidade são comparadas com a área
        if leitura.temperatura is not None or leitura.umidade is not None:
            situacao = verificar_leitura_sensor(sensor, leitura._dados())
        else:
            situacao = {"status": "Registrada", "motivos": []}
    except Exception as e:
        return {"erro": f"Erro ao registrar leitura: {e}"}, 500

    return {
        "mensagem": "Leitura registrada com sucesso.",
        "id_leitura": leitura.id_leitura,
        "situacao": situacao["status"],
        "motivos": situacao["motivos"],
    }, 201

@app.route("/api/iot/leituras", methods=["POST"])
def api_iot_leituras():
    dados = request.get_json(silent=True) or request.form.to_dict() or {}
    resposta, status = registrar_leitura_iot(dados)
    return jsonify(resposta), status

def receber_leitura_mqtt(dados):
    with app.app_context():
        resposta, status = registrar_leitura_iot(dados)
    if status != 201:
        print(f"Aviso: leitura MQTT de {dados.get('device_id')} não registrada: {resposta.get('erro')}")


# CRUD das tabelas usado pelo aplicativo

@app.route("/api/<tabela>", methods=["GET"])
def api_listar(tabela):
    chave = TABELAS_API.get(tabela)
    if not chave:
        return erro_api("Tabela não disponível na API.", 404)

    ordem = request.args.get("order_by") or chave
    if ordem not in colunas_tabela(tabela):
        ordem = chave
    registros = executar_sql(f"SELECT * FROM `{tabela}` ORDER BY `{ordem}`", retorno="all")
    return jsonify(registro_api(registros))

@app.route("/api/<tabela>/contar", methods=["GET"])
def api_contar(tabela):
    if tabela not in TABELAS_API:
        return erro_api("Tabela não disponível na API.", 404)

    campo = request.args.get("campo", "")
    if campo not in colunas_tabela(tabela):
        return erro_api("Campo inválido.")
    resultado = executar_sql(
        f"SELECT COUNT(*) AS total FROM `{tabela}` WHERE `{campo}` = %s",
        (request.args.get("valor"),), retorno="one"
    )
    return jsonify({"total": int((resultado or {}).get("total") or 0)})

@app.route("/api/<tabela>/<int:id>", methods=["GET"])
def api_buscar(tabela, id):
    chave = TABELAS_API.get(tabela)
    if not chave:
        return erro_api("Tabela não disponível na API.", 404)

    registro = buscar_registro_api(tabela, chave, id)
    if not registro:
        return erro_api("Registro não encontrado.", 404)
    return jsonify(registro_api(registro))

@app.route("/api/<tabela>", methods=["POST"])
def api_inserir(tabela):
    chave = TABELAS_API.get(tabela)
    if not chave:
        return erro_api("Tabela não disponível na API.", 404)

    try:
        dados = dados_api(tabela, request.get_json(silent=True), chave)
    except ValueError as e:
        return erro_api(str(e))
    if not dados:
        return erro_api("Nenhum dado válido foi enviado.")

    try:
        colunas = ", ".join(f"`{campo}`" for campo in dados)
        marcadores = ", ".join(["%s"] * len(dados))
        novo_id = executar_sql(f"INSERT INTO `{tabela}` ({colunas}) VALUES ({marcadores})", tuple(dados.values()), retorno="id")
        registro = buscar_registro_api(tabela, chave, novo_id)
    except Exception as e:
        return erro_api(f"Erro ao salvar no banco de dados: {e}")

    if tabela == "pedidos" and registro:
        notificar("pedido", f"Novo pedido #{novo_id}", "Pedido cadastrado pelo aplicativo mobile.", "/pedidos")

    return jsonify(registro_api([registro])), 201

@app.route("/api/<tabela>/<int:id>", methods=["PUT", "PATCH"])
def api_atualizar(tabela, id):
    chave = TABELAS_API.get(tabela)
    if not chave:
        return erro_api("Tabela não disponível na API.", 404)

    antigo = buscar_registro_api(tabela, chave, id)
    if not antigo:
        return erro_api("Registro não encontrado.", 404)

    try:
        dados = dados_api(tabela, request.get_json(silent=True), chave)
    except ValueError as e:
        return erro_api(str(e))
    if not dados:
        return erro_api("Nenhum dado válido foi enviado.")

    if tabela == "pedidos" and status_concluido(dados.get("status_pedido")) and not status_concluido(antigo.get("status_pedido")):
        erro_estoque = verificar_estoque_itens(PedidoItens.find_by_pedido(id))
        if erro_estoque:
            return erro_api(erro_estoque)

    try:
        atribuicoes = ", ".join(f"`{campo}` = %s" for campo in dados)
        if "updated_at" in colunas_tabela(tabela):
            atribuicoes += ", `updated_at` = CURRENT_TIMESTAMP"
        executar_sql(f"UPDATE `{tabela}` SET {atribuicoes} WHERE `{chave}` = %s", (*dados.values(), id))
        novo = buscar_registro_api(tabela, chave, id)
    except Exception as e:
        return erro_api(f"Erro ao atualizar no banco de dados: {e}")

    if tabela == "pedidos":
        aplicar_movimentacoes_pedido(id, antigo.get("status_pedido"), novo.get("status_pedido"))
    elif tabela == "produtos" and novo.get("quantidade_atual") != antigo.get("quantidade_atual"):
        verificar_estoque_baixo(id, antigo.get("quantidade_atual"))

    return jsonify(registro_api([novo]))

@app.route("/api/<tabela>/<int:id>", methods=["DELETE"])
def api_excluir(tabela, id):
    chave = TABELAS_API.get(tabela)
    if not chave:
        return erro_api("Tabela não disponível na API.", 404)

    antigo = buscar_registro_api(tabela, chave, id)
    if not antigo:
        return erro_api("Registro não encontrado.", 404)

    try:
        if tabela == "pedidos":
            desfazer_movimentacoes_pedido(id)
            PedidoItens.delete_by_pedido(id)
        executar_sql(f"DELETE FROM `{tabela}` WHERE `{chave}` = %s", (id,))
    except Exception as e:
        return erro_api(f"Não foi possível excluir: existem registros vinculados ({e}).")

    return jsonify(registro_api([antigo]))


if __name__ == "__main__":
    # Com o debug ligado o Flask abre dois processos; o MQTT só é iniciado no que atende o sistema
    if os.environ.get("WERKZEUG_RUN_MAIN") == "true":
        iniciar_mqtt(receber_leitura_mqtt)
    app.run(host='0.0.0.0', port=5001, debug=True)
