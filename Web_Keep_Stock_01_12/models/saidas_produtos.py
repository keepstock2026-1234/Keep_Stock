from core.database import conectar_workbench
from core.validator import Validator


class SaidasProdutos:
    table = "saidas_produtos"
    primary_key = "id_saida"

    fields = [
        "id_produto",
        "quantidade",
        "tipo_saida",
        "data_saida",
        "id_usuario",
        "id_cliente",
        "id_pedido",
    ]

    def __init__(
        self,
        id_produto=None,
        quantidade=None,
        tipo_saida=None,
        data_saida=None,
        id_usuario=None,
        id_cliente=None,
        id_pedido=None,
        id=None,
        id_saida=None,
        **kwargs
    ):
        self.id_saida = id_saida if id_saida is not None else id
        self.id = self.id_saida
        self.id_produto = id_produto
        self.quantidade = quantidade
        self.tipo_saida = tipo_saida
        self.data_saida = data_saida
        self.id_usuario = id_usuario
        self.id_cliente = id_cliente
        self.id_pedido = id_pedido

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
            "id_produto": self.id_produto,
            "quantidade": self.quantidade,
            "tipo_saida": self.tipo_saida,
            "data_saida": self.data_saida,
            "id_usuario": self.id_usuario,
            "id_cliente": self.id_cliente,
            "id_pedido": self.id_pedido,
        }

    def insert(self):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))
        dados = self._dados()
        colunas = ", ".join(f"`{campo}`" for campo in dados)
        marcadores = ", ".join(["%s"] * len(dados))
        novo_id = self._query(f"INSERT INTO `{self.table}` ({colunas}) VALUES ({marcadores})", tuple(dados.values()), retorno="id")
        self.id = self.id_saida = novo_id
        return [self.find_by_id(novo_id)]

    def update(self, id=None):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))
        id_alvo = id if id is not None else self.id_saida
        if id_alvo is None:
            raise ValueError("Informe o ID da saída.")
        dados = self._dados()
        atribuicoes = ", ".join(f"`{campo}` = %s" for campo in dados)
        self._query(f"UPDATE `{self.table}` SET {atribuicoes} WHERE `{self.primary_key}` = %s", (*dados.values(), id_alvo))
        self.id = self.id_saida = id_alvo
        registro = self.find_by_id(id_alvo)
        return [registro] if registro else []

    def validate(self):
        erros = [
            Validator.required(self.id_produto, "id_produto"),
            Validator.required(self.quantidade, "quantidade"),
            Validator.required(self.tipo_saida, "tipo_saida"),
        ]
        return [erro for erro in erros if erro]

    @classmethod
    def safe_delete(cls, id):
        if cls.find_by_id(id) is None:
            raise ValueError("Saída de produtos não encontrada.")
        return cls.delete(id)

    @classmethod
    def find_by_pedido(cls, id_pedido):
        return cls._query(f"SELECT * FROM `{cls.table}` WHERE `id_pedido` = %s", (id_pedido,), retorno="all")

    @classmethod
    def buscar_por_saida_produtos(cls, id_saida):
        dados = cls.find_by_id(id_saida)
        return cls(**dados) if dados else None

    def inserir_saida_produtos(self):
        return self.insert()
