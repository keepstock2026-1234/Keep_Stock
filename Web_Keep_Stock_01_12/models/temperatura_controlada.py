from core.database import conectar_workbench
from core.validator import Validator


class TemperaturaControlada:
    table = "temperaturas_controladas"
    primary_key = "id_registro_temperatura"

    fields = [
        "id_sensor",
        "valor",
        "data_hora",
        "status_sensor"
    ]

    def __init__(
        self,
        id_sensor=None,
        valor=None,
        data_hora=None,
        status_sensor=None,
        id=None,
        id_registro_temperatura=None,
        **kwargs
    ):
        self.id_registro_temperatura = id_registro_temperatura if id_registro_temperatura is not None else id
        self.id = self.id_registro_temperatura
        self.id_sensor = id_sensor
        self.valor = valor
        self.data_hora = data_hora
        self.status_sensor = status_sensor

    @classmethod
    def _query(cls, sql, parametros=(), retorno=None):
        conexao = conectar_workbench()
        try:
            with conexao.cursor() as cursor:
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
        return cls._query(
            f"SELECT * FROM `{cls.table}` ORDER BY `{coluna}`",
            retorno="all"
        )

    @classmethod
    def find_by_id(cls, id):
        return cls._query(
            f"SELECT * FROM `{cls.table}` WHERE `{cls.primary_key}` = %s",
            (id,),
            retorno="one"
        )

    @classmethod
    def delete(cls, id):
        registro = cls.find_by_id(id)
        if registro is None:
            return []
        excluidos = cls._query(
            f"DELETE FROM `{cls.table}` WHERE `{cls.primary_key}` = %s",
            (id,)
        )
        return [registro] if excluidos else []

    def _dados(self):
        return {
            "id_sensor": self.id_sensor,
            "valor": self.valor,
            "data_hora": self.data_hora,
            "status_sensor": self.status_sensor,
        }

    def insert(self):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))

        dados = self._dados()
        colunas = ", ".join(f"`{campo}`" for campo in dados)
        marcadores = ", ".join(["%s"] * len(dados))

        novo_id = self._query(
            f"INSERT INTO `{self.table}` ({colunas}) VALUES ({marcadores})",
            tuple(dados.values()),
            retorno="id"
        )

        self.id = self.id_registro_temperatura = novo_id
        return [self.find_by_id(novo_id)]

    def update(self, id=None):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))

        id_alvo = id if id is not None else self.id_registro_temperatura
        if id_alvo is None:
            raise ValueError("Informe o ID do registro de temperatura.")

        dados = self._dados()
        atribuicoes = ", ".join(f"`{campo}` = %s" for campo in dados)

        self._query(
            f"UPDATE `{self.table}` SET {atribuicoes} WHERE `{self.primary_key}` = %s",
            (*dados.values(), id_alvo)
        )

        self.id = self.id_registro_temperatura = id_alvo
        registro = self.find_by_id(id_alvo)
        return [registro] if registro else []

    def validate(self):
        erros = [
            Validator.required(self.id_sensor, "id_sensor"),
            Validator.required(self.valor, "valor"),
            Validator.required(self.data_hora, "data_hora"),
            Validator.required(self.status_sensor, "status_sensor"),
        ]
        return [erro for erro in erros if erro]

    @classmethod
    def safe_delete(cls, id):
        if cls.find_by_id(id) is None:
            raise ValueError("Registro de temperatura não encontrado.")
        return cls.delete(id)

    @classmethod
    def buscar_por_registro_temperatura(cls, id_registro_temperatura):
        dados = cls.find_by_id(id_registro_temperatura)
        return cls(**dados) if dados else None

    def inserir_registro_temperatura(self):
        return self.insert()

