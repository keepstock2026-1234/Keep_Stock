from core.database import conectar_workbench
from core.validator import Validator


class Sensor:
    table = "sensores"
    primary_key = "id_sensor"

    fields = [
        "id_area",
        "nome",
        "modelo",
        "tipo",
        "localizacao",
        "descricao",
        "device_id",
        "prateleira",
    ]

    def __init__(
        self,
        id_area=None,
        nome=None,
        modelo=None,
        tipo=None,
        localizacao=None,
        descricao=None,
        device_id=None,
        prateleira=None,
        id=None,
        id_sensor=None,
        **kwargs
    ):
        self.id_sensor = id_sensor if id_sensor is not None else id
        self.id = self.id_sensor
        self.id_area = id_area
        self.nome = nome
        self.modelo = modelo
        self.tipo = tipo
        self.localizacao = localizacao
        self.descricao = descricao
        self.device_id = device_id
        self.prateleira = prateleira

    @classmethod
    def _query(cls, sql, parametros=(), retorno=None):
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

    @classmethod
    def find_all(cls, order_by=None):
        coluna = order_by or cls.primary_key
        return cls._query(f"SELECT * FROM `{cls.table}` ORDER BY `{coluna}`", retorno="all")

    @classmethod
    def find_by_id(cls, id):
        return cls._query(f"SELECT * FROM `{cls.table}` WHERE `{cls.primary_key}` = %s", (id,), retorno="one")

    @classmethod
    def delete(cls, id):
        registro = cls.find_by_id(id)
        if registro is None:
            return []
        excluidos = cls._query(f"DELETE FROM `{cls.table}` WHERE `{cls.primary_key}` = %s", (id,))
        return [registro] if excluidos else []

    def _dados(self):
        return {
            "id_area": self.id_area,
            "nome": self.nome,
            "modelo": self.modelo,
            "tipo": self.tipo,
            "localizacao": self.localizacao,
            "descricao": self.descricao,
            "device_id": self.device_id or None,
            "prateleira": self.prateleira,
        }

    def insert(self):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))
        dados = self._dados()
        colunas = ", ".join(f"`{campo}`" for campo in dados)
        marcadores = ", ".join(["%s"] * len(dados))
        novo_id = self._query(f"INSERT INTO `{self.table}` ({colunas}) VALUES ({marcadores})", tuple(dados.values()), retorno="id")
        self.id = self.id_sensor = novo_id
        return [self.find_by_id(novo_id)]

    def update(self, id=None):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))
        id_alvo = id if id is not None else self.id_sensor
        if id_alvo is None:
            raise ValueError("Informe o ID do sensor.")
        dados = self._dados()
        atribuicoes = ", ".join(f"`{campo}` = %s" for campo in dados)
        self._query(f"UPDATE `{self.table}` SET {atribuicoes}, `updated_at` = CURRENT_TIMESTAMP WHERE `{self.primary_key}` = %s", (*dados.values(), id_alvo))
        self.id = self.id_sensor = id_alvo
        registro = self.find_by_id(id_alvo)
        return [registro] if registro else []

    def validate(self):
        erros = [
            Validator.required(self.nome, "nome"),
            Validator.required(self.tipo, "tipo"),
        ]
        return [erro for erro in erros if erro]

    @classmethod
    def find_by_device_id(cls, device_id):
        return cls._query(f"SELECT * FROM `{cls.table}` WHERE `device_id` = %s LIMIT 1", (device_id,), retorno="one")

    @classmethod
    def find_by_area(cls, id_area):
        return cls._query(f"SELECT * FROM `{cls.table}` WHERE `id_area` = %s ORDER BY `nome`", (id_area,), retorno="all")

    @classmethod
    def tem_dependencias(cls, id):
        conexao = conectar_workbench()
        try:
            with conexao.cursor(dictionary=True) as cursor:
                consultas = {
                    "leituras": "SELECT COUNT(*) AS total FROM `leituras` WHERE `id_sensor` = %s",
                    "ocorrencias": "SELECT COUNT(*) AS total FROM `ocorrencias` WHERE `id_sensor` = %s",
                }
                dependencias = {}
                for nome, sql in consultas.items():
                    cursor.execute(sql, (id,))
                    resultado = cursor.fetchone()
                    dependencias[nome] = int((resultado or {}).get("total") or 0)
                return dependencias
        finally:
            conexao.close()

    @classmethod
    def safe_delete(cls, id):
        if cls.find_by_id(id) is None:
            raise ValueError("Sensor não encontrado.")

        dependencias = cls.tem_dependencias(id)
        relacionadas = [nome for nome, total in dependencias.items() if total > 0]
        if relacionadas:
            labels = {"leituras": "leituras do sensor", "ocorrencias": "ocorrências"}
            nomes = ", ".join(labels.get(item, item) for item in relacionadas)
            raise ValueError(f"Não é possível excluir este sensor porque existem registros relacionados em: {nomes}.")

        return cls.delete(id)

    @classmethod
    def buscar_por_sensor(cls, id_sensor):
        dados = cls.find_by_id(id_sensor)
        return cls(**dados) if dados else None

    def inserir_sensor(self):
        return self.insert()



