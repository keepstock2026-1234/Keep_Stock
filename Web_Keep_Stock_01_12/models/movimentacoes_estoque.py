from datetime import datetime
from core.database import conectar_workbench
from core.validator import Validator


class MovimentacoesEstoque:
    table = "movimentacoes_estoque"
    primary_key = "id_movimentacoes_estoque"

    fields = [
        "id_lote",
        "id_produto",
        "tipo_movimentacao",
        "quantidade",
        "data_hora",
        "id_usuario",
    ]

    def __init__(
        self,
        id_lote=None,
        id_produto=None,
        tipo_movimentacao=None,
        quantidade=None,
        data_hora=None,
        id_usuario=None,
        id=None,
        id_movimentacoes_estoque=None,
        **kwargs
    ):
        self.id_movimentacoes_estoque = id_movimentacoes_estoque if id_movimentacoes_estoque is not None else id
        self.id = self.id_movimentacoes_estoque
        self.id_lote = id_lote
        self.id_produto = id_produto
        self.tipo_movimentacao = tipo_movimentacao
        self.quantidade = quantidade
        self.data_hora = data_hora
        self.id_usuario = id_usuario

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
            "id_lote": self.id_lote,
            "id_produto": self.id_produto,
            "tipo_movimentacao": self.tipo_movimentacao,
            "quantidade": self.quantidade,
            "data_hora": self.data_hora,
            "id_usuario": self.id_usuario,
        }

    def insert(self):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))
        dados = self._dados()
        colunas = ", ".join(f"`{campo}`" for campo in dados)
        marcadores = ", ".join(["%s"] * len(dados))
        novo_id = self._query(f"INSERT INTO `{self.table}` ({colunas}) VALUES ({marcadores})", tuple(dados.values()), retorno="id")
        self.id = self.id_movimentacoes_estoque = novo_id
        return [self.find_by_id(novo_id)]

    def update(self, id=None):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))
        id_alvo = id if id is not None else self.id_movimentacoes_estoque
        if id_alvo is None:
            raise ValueError("Informe o ID da movimentação.")
        dados = self._dados()
        atribuicoes = ", ".join(f"`{campo}` = %s" for campo in dados)
        self._query(f"UPDATE `{self.table}` SET {atribuicoes} WHERE `{self.primary_key}` = %s", (*dados.values(), id_alvo))
        self.id = self.id_movimentacoes_estoque = id_alvo
        registro = self.find_by_id(id_alvo)
        return [registro] if registro else []

    def validate(self):
        erros = [
            Validator.required(self.id_produto, "id_produto"),
            Validator.required(self.tipo_movimentacao, "tipo_movimentacao"),
            Validator.required(self.quantidade, "quantidade"),
        ]
        return [erro for erro in erros if erro]

    @classmethod
    def safe_delete(cls, id):
        if cls.find_by_id(id) is None:
            raise ValueError("Movimentação de estoque não encontrada.")
        return cls.delete(id)

    @classmethod
    def buscar_por_movimentacao_estoque(cls, id_movimentacao_estoque):
        dados = cls.find_by_id(id_movimentacao_estoque)
        return cls(**dados) if dados else None


