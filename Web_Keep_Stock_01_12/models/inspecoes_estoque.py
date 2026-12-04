from core.database import conectar_workbench
from core.validator import Validator


class InspecoesEstoque:
    table = "inspecoes_estoque"
    primary_key = "id_inspecao_estoque"

    fields = [
        "id_lote",
        "quantidade_contada",
        "status_inspecoes_estoque",
        "observacao",
        "data_inspecao",
        "id_usuario"
    ]

    def __init__(
        self,
        id_lote=None,
        quantidade_contada=None,
        status_inspecoes_estoque=None,
        observacao=None,
        data_inspecao=None,
        id_usuario=None,
        id=None,
        id_inspecao_estoque=None,
        **kwargs
    ):
        self.id_inspecao_estoque = id_inspecao_estoque if id_inspecao_estoque is not None else id
        self.id = self.id_inspecao_estoque
        self.id_lote = id_lote
        self.quantidade_contada = quantidade_contada
        self.status_inspecoes_estoque = status_inspecoes_estoque
        self.observacao = observacao
        self.data_inspecao = data_inspecao
        self.id_usuario = id_usuario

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
            "id_lote": self.id_lote,
            "quantidade_contada": self.quantidade_contada,
            "status_inspecoes_estoque": self.status_inspecoes_estoque,
            "observacao": self.observacao,
            "data_inspecao": self.data_inspecao,
            "id_usuario": self.id_usuario,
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

        self.id = self.id_inspecao_estoque = novo_id
        return [self.find_by_id(novo_id)]

    def update(self, id=None):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))

        id_alvo = id if id is not None else self.id_inspecao_estoque
        if id_alvo is None:
            raise ValueError("Informe o ID da inspeção.")

        dados = self._dados()
        atribuicoes = ", ".join(f"`{campo}` = %s" for campo in dados)

        self._query(
            f"UPDATE `{self.table}` SET {atribuicoes} WHERE `{self.primary_key}` = %s",
            (*dados.values(), id_alvo)
        )

        self.id = self.id_inspecao_estoque = id_alvo
        registro = self.find_by_id(id_alvo)
        return [registro] if registro else []

    def validate(self):
        erros = [
            Validator.required(self.id_lote, "id_lote"),
            Validator.required(self.quantidade_contada, "quantidade_contada"),
            Validator.required(self.status_inspecoes_estoque, "status_inspecoes_estoque"),
            Validator.required(self.observacao, "observacao"),
            Validator.required(self.data_inspecao, "data_inspecao"),
            Validator.required(self.id_usuario, "id_usuario"),
        ]
        return [erro for erro in erros if erro]

    @classmethod
    def safe_delete(cls, id):
        if cls.find_by_id(id) is None:
            raise ValueError("Inspeção do estoque não encontrada.")
        return cls.delete(id)

    @classmethod
    def buscar_por_inspecao_estoque(cls, id_inspecao_estoque):
        dados = cls.find_by_id(id_inspecao_estoque)
        return cls(**dados) if dados else None

    def inserir_inspecao_estoque(self):
        return self.insert()

