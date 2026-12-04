from core.database import conectar_workbench
from core.validator import Validator


class Leitura:
    table = "leituras"
    primary_key = "id_leitura"

    fields = [
        "id_sensor",
        "device_id",
        "sensor",
        "temperatura",
        "umidade",
        "distancia",
        "rfid_uid",
        "timestamp",
    ]

    def __init__(
        self,
        id_sensor=None,
        device_id=None,
        sensor=None,
        temperatura=None,
        umidade=None,
        distancia=None,
        rfid_uid=None,
        timestamp=None,
        id=None,
        id_leitura=None,
        **kwargs
    ):
        self.id_leitura = id_leitura if id_leitura is not None else id
        self.id = self.id_leitura
        self.id_sensor = id_sensor
        self.device_id = device_id
        self.sensor = sensor
        self.temperatura = temperatura
        self.umidade = umidade
        self.distancia = distancia
        self.rfid_uid = rfid_uid
        self.timestamp = timestamp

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
    def find_by_sensor(cls, id_sensor, device_id=None, data_inicio=None, data_fim=None, limite=200):
        sql = f"SELECT * FROM `{cls.table}` WHERE (`id_sensor` = %s"
        parametros = [id_sensor]
        if device_id:
            sql += " OR `device_id` = %s"
            parametros.append(device_id)
        sql += ") AND (`temperatura` IS NOT NULL OR `umidade` IS NOT NULL)"
        if data_inicio:
            sql += " AND DATE(`timestamp`) >= %s"
            parametros.append(data_inicio)
        if data_fim:
            sql += " AND DATE(`timestamp`) <= %s"
            parametros.append(data_fim)
        sql += f" ORDER BY `timestamp` DESC, `{cls.primary_key}` DESC LIMIT {int(limite)}"
        return cls._query(sql, tuple(parametros), retorno="all")

    @classmethod
    def ultima_do_sensor(cls, id_sensor, device_id=None):
        leituras = cls.find_by_sensor(id_sensor, device_id, limite=1)
        return leituras[0] if leituras else None

    @classmethod
    def delete(cls, id):
        registro = cls.find_by_id(id)
        if registro is None:
            return []
        excluidos = cls._query(f"DELETE FROM `{cls.table}` WHERE `{cls.primary_key}` = %s", (id,))
        return [registro] if excluidos else []

    def _dados(self):
        dados = {
            "id_sensor": self.id_sensor,
            "device_id": self.device_id,
            "sensor": self.sensor,
            "temperatura": self.temperatura,
            "umidade": self.umidade,
            "distancia": self.distancia,
            "rfid_uid": self.rfid_uid,
        }

        if self.timestamp:
            dados["timestamp"] = self.timestamp

        return dados

    def insert(self):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))
        dados = self._dados()
        colunas = ", ".join(f"`{campo}`" for campo in dados)
        marcadores = ", ".join(["%s"] * len(dados))
        novo_id = self._query(f"INSERT INTO `{self.table}` ({colunas}) VALUES ({marcadores})", tuple(dados.values()), retorno="id")
        self.id = self.id_leitura = novo_id
        return [self.find_by_id(novo_id)]

    def update(self, id=None):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))
        id_alvo = id if id is not None else self.id_leitura
        if id_alvo is None:
            raise ValueError("Informe o ID da leitura.")
        dados = self._dados()
        atribuicoes = ", ".join(f"`{campo}` = %s" for campo in dados)
        self._query(f"UPDATE `{self.table}` SET {atribuicoes} WHERE `{self.primary_key}` = %s", (*dados.values(), id_alvo))
        self.id = self.id_leitura = id_alvo
        registro = self.find_by_id(id_alvo)
        return [registro] if registro else []

    def validate(self):
        erros = [
            Validator.required(self.device_id, "device_id"),
            Validator.required(self.sensor, "sensor"),
        ]
        if self.temperatura is None and self.umidade is None and self.distancia is None and not self.rfid_uid:
            erros.append("A leitura não tem temperatura, umidade, distância ou RFID.")
        return [erro for erro in erros if erro]

    @classmethod
    def safe_delete(cls, id):
        if cls.find_by_id(id) is None:
            raise ValueError("Leitura não encontrada.")
        return cls.delete(id)

    @classmethod
    def buscar_por_leitura(cls, id_leitura):
        dados = cls.find_by_id(id_leitura)
        return cls(**dados) if dados else None

    def inserir_leitura(self):
        return self.insert()
