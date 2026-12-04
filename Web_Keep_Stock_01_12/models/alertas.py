
from core.database import conectar_workbench
from core.validator import Validator


class Alertas:
    table = "alertas"
    primary_key = "id_alerta"

    fields = [
        "id_camara",
        "id_lote",
        "tipo_alerta",
        "mensagem",
        "nivel",
        "data_criacao"
    ]

    def __init__(
        self,
        tipo_alerta=None,
        mensagem=None,
        nivel=None,
        data_criacao=None,
        id=None,
        id_alerta=None,
        id_camara=None,
        id_lote=None,
        **kwargs
    ):
        self.id_alerta = id_alerta if id_alerta is not None else id
        self.id = self.id_alerta
        self.id_camara = id_camara
        self.id_lote = id_lote
        self.tipo_alerta = tipo_alerta
        self.mensagem = mensagem
        self.nivel = nivel
        self.data_criacao = data_criacao

    @classmethod
    def _query(cls, sql, parametros=(), retorno=None):
        conexao = conectar_workbench

        try:
            with conexao.cursor() as cursor:
                cursor.execute(sql, parametros)

                if retorno == "all":
                    return cursor.fetchall()

                if retorno == "one":
                    return cursor.fetchone()

                resultado = (
                    cursor.lastrowid
                    if retorno == "id"
                    else cursor.rowcount
                )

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

        if coluna not in set(cls.fields + [cls.primary_key]):
            raise ValueError("Coluna de ordenação inválida.")

        return cls._query(
            f"SELECT * FROM `alertas` ORDER BY `{coluna}`",
            retorno="all"
        )

    @classmethod
    def find_by_id(cls, id):
        return cls._query(
            "SELECT * FROM `alertas` WHERE `id_alerta` = %s",
            (id,),
            retorno="one"
        )

    @classmethod
    def delete(cls, id):
        registro = cls.find_by_id(id)

        if registro is None:
            return []

        excluidos = cls._query(
            "DELETE FROM `alertas` WHERE `id_alerta` = %s",
            (id,)
        )

        return [registro] if excluidos else []

    def _dados(self):
        dados = {
            "id_camara": self.id_camara,
            "id_lote": self.id_lote,
            "tipo_alerta": self.tipo_alerta,
            "mensagem": self.mensagem,
            "nivel": self.nivel
        }

        if self.data_criacao is not None:
            dados["data_criacao"] = self.data_criacao

        return dados

    def insert(self):
        erros = self.validate()

        if erros:
            raise ValueError("; ".join(erros))

        dados = self._dados()

        colunas = ", ".join(
            f"`{campo}`" for campo in dados
        )

        marcadores = ", ".join(
            ["%s"] * len(dados)
        )

        novo_id = self._query(
            f"INSERT INTO `alertas` ({colunas}) "
            f"VALUES ({marcadores})",
            tuple(dados.values()),
            retorno="id"
        )

        self.id = self.id_alerta = novo_id

        return [self.find_by_id(novo_id)]

    def update(self, id=None):
        erros = self.validate()

        if erros:
            raise ValueError("; ".join(erros))

        id_alvo = id if id is not None else self.id_alerta

        if id_alvo is None:
            raise ValueError("Informe o ID do alerta.")

        dados = self._dados()

        atribuicoes = ", ".join(
            f"`{campo}` = %s" for campo in dados
        )

        self._query(
            f"UPDATE `alertas` SET {atribuicoes} "
            "WHERE `id_alerta` = %s",
            (*dados.values(), id_alvo)
        )

        self.id = self.id_alerta = id_alvo

        registro = self.find_by_id(id_alvo)
        return [registro] if registro else []

    def validate(self):
        erros = [
            Validator.required(
                self.tipo_alerta, "tipo de alerta"
            ),
            Validator.required(
                self.mensagem, "mensagem"
            ),
            Validator.required(
                self.nivel, "nível"
            )
        ]

        return [erro for erro in erros if erro]

    @classmethod
    def has_related_records(cls, id):
        conexao = conectar_workbench

        try:
            with conexao.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT TABLE_NAME, COLUMN_NAME
                    FROM information_schema.KEY_COLUMN_USAGE
                    WHERE REFERENCED_TABLE_SCHEMA = DATABASE()
                      AND REFERENCED_TABLE_NAME = %s
                      AND REFERENCED_COLUMN_NAME = %s
                    """,
                    (cls.table, cls.primary_key)
                )

                for relacao in cursor.fetchall():
                    tabela = relacao["TABLE_NAME"].replace(
                        "`", "``"
                    )
                    coluna = relacao["COLUMN_NAME"].replace(
                        "`", "``"
                    )

                    cursor.execute(
                        f"SELECT 1 FROM `{tabela}` "
                        f"WHERE `{coluna}` = %s LIMIT 1",
                        (id,)
                    )

                    if cursor.fetchone():
                        return True

            return False

        finally:
            conexao.close()

    @classmethod
    def safe_delete(cls, id):
        if cls.find_by_id(id) is None:
            raise ValueError("Alerta não encontrado.")

        if cls.has_related_records(id):
            raise ValueError(
                "Não é possível excluir: existem registros vinculados."
            )

        return cls.delete(id)

    @classmethod
    def buscar_por_alerta(cls, id_alerta):
        dados = cls.find_by_id(id_alerta)
        return cls(**dados) if dados else None

    def inserir_alerta(self):
        return self.insert()
