from core.database import conectar_workbench
from core.validator import Validator


class Lote:
    table = "lotes"
    primary_key = "id_lote"

    fields = [
        "id_fornecedor",
        "id_produto",
        "data_fabricacao",
        "data_validade",
        "quantidade_lote",
        "quantidade_max",
        "quantidade_min",
    ]

    def __init__(
        self,
        id_fornecedor=None,
        id_produto=None,
        data_fabricacao=None,
        data_validade=None,
        quantidade_lote=None,
        quantidade_max=None,
        quantidade_min=None,
        id=None,
        id_lote=None,
        **kwargs
    ):
        self.id_lote = id_lote if id_lote is not None else id
        self.id = self.id_lote
        self.id_fornecedor = id_fornecedor
        self.id_produto = id_produto
        self.data_fabricacao = data_fabricacao
        self.data_validade = data_validade
        self.quantidade_lote = quantidade_lote
        self.quantidade_max = quantidade_max
        self.quantidade_min = quantidade_min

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
            "id_fornecedor": self.id_fornecedor,
            "id_produto": self.id_produto,
            "data_fabricacao": self.data_fabricacao,
            "data_validade": self.data_validade,
            "quantidade_lote": self.quantidade_lote,
            "quantidade_max": self.quantidade_max,
            "quantidade_min": self.quantidade_min,
        }

    def insert(self):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))
        dados = self._dados()
        colunas = ", ".join(f"`{campo}`" for campo in dados)
        marcadores = ", ".join(["%s"] * len(dados))
        novo_id = self._query(f"INSERT INTO `{self.table}` ({colunas}) VALUES ({marcadores})", tuple(dados.values()), retorno="id")
        self.id = self.id_lote = novo_id
        return [self.find_by_id(novo_id)]

    def update(self, id=None):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))
        id_alvo = id if id is not None else self.id_lote
        if id_alvo is None:
            raise ValueError("Informe o ID do lote.")
        dados = self._dados()
        atribuicoes = ", ".join(f"`{campo}` = %s" for campo in dados)
        self._query(f"UPDATE `{self.table}` SET {atribuicoes} WHERE `{self.primary_key}` = %s", (*dados.values(), id_alvo))
        self.id = self.id_lote = id_alvo
        registro = self.find_by_id(id_alvo)
        return [registro] if registro else []

    def validate(self):
        erros = [
            Validator.required(self.id_produto, "id_produto"),
            Validator.required(self.quantidade_lote, "quantidade_lote"),
        ]
        return [erro for erro in erros if erro]

    @classmethod
    def safe_delete(cls, id):
        if cls.find_by_id(id) is None:
            raise ValueError("Lote não encontrado.")
        return cls.delete(id)

    @classmethod
    def buscar_por_lote(cls, id_lote):
        dados = cls.find_by_id(id_lote)
        return cls(**dados) if dados else None

    def inserir_lote(self):
        return self.insert()

