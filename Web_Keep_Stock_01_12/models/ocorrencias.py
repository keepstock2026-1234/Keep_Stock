from core.database import conectar_workbench
from core.validator import Validator


class Ocorrencia:
    table = "ocorrencias"
    primary_key = "id_ocorrencia"

    TIPOS = ["Problema", "Adequação"]
    STATUS = ["Aberta", "Resolvida"]

    fields = [
        "id_area",
        "id_sensor",
        "tipo",
        "titulo",
        "descricao",
        "status",
        "origem",
        "id_usuario",
        "data_ocorrencia",
    ]

    def __init__(
        self,
        id_area=None,
        id_sensor=None,
        tipo=None,
        titulo=None,
        descricao=None,
        status=None,
        origem=None,
        id_usuario=None,
        data_ocorrencia=None,
        id=None,
        id_ocorrencia=None,
        **kwargs
    ):
        self.id_ocorrencia = id_ocorrencia if id_ocorrencia is not None else id
        self.id = self.id_ocorrencia
        self.id_area = id_area
        self.id_sensor = id_sensor
        self.tipo = tipo
        self.titulo = titulo
        self.descricao = descricao
        self.status = status
        self.origem = origem
        self.id_usuario = id_usuario
        self.data_ocorrencia = data_ocorrencia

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
    def find_by_sensor(cls, id_sensor):
        return cls._query(
            f"SELECT * FROM `{cls.table}` WHERE `id_sensor` = %s ORDER BY `data_ocorrencia` DESC",
            (id_sensor,), retorno="all"
        )

    @classmethod
    def find_by_area(cls, id_area):
        return cls._query(
            f"SELECT * FROM `{cls.table}` WHERE `id_area` = %s ORDER BY `data_ocorrencia` DESC",
            (id_area,), retorno="all"
        )

    @classmethod
    def problema_aberto_do_sensor(cls, id_sensor):
        return cls._query(
            f"SELECT * FROM `{cls.table}` WHERE `id_sensor` = %s AND `tipo` = 'Problema' "
            f"AND `status` = 'Aberta' AND `origem` = 'Sensor' ORDER BY `data_ocorrencia` DESC LIMIT 1",
            (id_sensor,), retorno="one"
        )

    @classmethod
    def alterar_status(cls, id, status):
        return cls._query(
            f"UPDATE `{cls.table}` SET `status` = %s WHERE `{cls.primary_key}` = %s",
            (status, id)
        )

    @classmethod
    def delete(cls, id):
        registro = cls.find_by_id(id)
        if registro is None:
            return []
        excluidos = cls._query(f"DELETE FROM `{cls.table}` WHERE `{cls.primary_key}` = %s", (id,))
        return [registro] if excluidos else []

    def _dados(self):
        dados = {
            "id_area": self.id_area,
            "id_sensor": self.id_sensor,
            "tipo": self.tipo,
            "titulo": self.titulo,
            "descricao": self.descricao,
            "status": self.status or "Aberta",
            "origem": self.origem or "Manual",
            "id_usuario": self.id_usuario,
        }

        if self.data_ocorrencia:
            dados["data_ocorrencia"] = self.data_ocorrencia

        return dados

    def insert(self):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))
        dados = self._dados()
        colunas = ", ".join(f"`{campo}`" for campo in dados)
        marcadores = ", ".join(["%s"] * len(dados))
        novo_id = self._query(f"INSERT INTO `{self.table}` ({colunas}) VALUES ({marcadores})", tuple(dados.values()), retorno="id")
        self.id = self.id_ocorrencia = novo_id
        return [self.find_by_id(novo_id)]

    def update(self, id=None):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))
        id_alvo = id if id is not None else self.id_ocorrencia
        if id_alvo is None:
            raise ValueError("Informe o ID da ocorrência.")
        dados = self._dados()
        atribuicoes = ", ".join(f"`{campo}` = %s" for campo in dados)
        self._query(f"UPDATE `{self.table}` SET {atribuicoes} WHERE `{self.primary_key}` = %s", (*dados.values(), id_alvo))
        self.id = self.id_ocorrencia = id_alvo
        registro = self.find_by_id(id_alvo)
        return [registro] if registro else []

    def validate(self):
        erros = [
            Validator.required(self.tipo, "tipo"),
            Validator.required(self.titulo, "título"),
        ]
        if self.tipo and self.tipo not in self.TIPOS:
            erros.append("Tipo de ocorrência inválido.")
        if not self.id_area and not self.id_sensor:
            erros.append("Informe a área ou o sensor da ocorrência.")
        return [erro for erro in erros if erro]

    @classmethod
    def safe_delete(cls, id):
        if cls.find_by_id(id) is None:
            raise ValueError("Ocorrência não encontrada.")
        return cls.delete(id)

    @classmethod
    def buscar_por_ocorrencia(cls, id_ocorrencia):
        dados = cls.find_by_id(id_ocorrencia)
        return cls(**dados) if dados else None

    def inserir_ocorrencia(self):
        return self.insert()
