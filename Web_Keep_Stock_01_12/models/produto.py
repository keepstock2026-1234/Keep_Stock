from core.database import conectar_workbench
from core.validator import Validator


class Produto:
    table = "produtos"
    primary_key = "id_produto"

    fields = [
        "nome",
        "categoria",
        "unidade_medida",
        "descricao",
        "fornecedor",
        "valor_unitario_venda",
        "valor_unitario_custo",
        "quantidade_atual",
        "quantidade_minima",
        "controlado",
        "imagem_url",
        "id_area",
        "prateleira",
        "andar",
    ]

    def __init__(
        self,
        nome=None,
        categoria=None,
        unidade_medida=None,
        descricao=None,
        fornecedor=None,
        valor_unitario_venda=None,
        valor_unitario_custo=None,
        quantidade_atual=None,
        quantidade_minima=None,
        controlado=None,
        imagem_url=None,
        id_area=None,
        prateleira=None,
        andar=None,
        id=None,
        id_produto=None,
        **kwargs
    ):
        self.id_produto = id_produto if id_produto is not None else id
        self.id = self.id_produto
        self.nome = nome
        self.categoria = categoria
        self.unidade_medida = unidade_medida
        self.descricao = descricao
        self.fornecedor = fornecedor
        self.valor_unitario_venda = valor_unitario_venda
        self.valor_unitario_custo = valor_unitario_custo
        self.quantidade_atual = quantidade_atual
        self.quantidade_minima = quantidade_minima
        self.controlado = controlado
        self.imagem_url = imagem_url
        self.id_area = id_area
        self.prateleira = prateleira
        self.andar = andar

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
            "nome": self.nome,
            "categoria": self.categoria,
            "unidade_medida": self.unidade_medida,
            "descricao": self.descricao,
            "fornecedor": self.fornecedor,
            "valor_unitario_venda": self.valor_unitario_venda,
            "valor_unitario_custo": self.valor_unitario_custo,
            "quantidade_atual": self.quantidade_atual,
            "quantidade_minima": self.quantidade_minima,
            "controlado": self.controlado,
            "imagem_url": self.imagem_url,
            "id_area": self.id_area,
            "prateleira": self.prateleira,
            "andar": self.andar,
        }

    def insert(self):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))
        dados = self._dados()
        colunas = ", ".join(f"`{campo}`" for campo in dados)
        marcadores = ", ".join(["%s"] * len(dados))
        novo_id = self._query(f"INSERT INTO `{self.table}` ({colunas}) VALUES ({marcadores})", tuple(dados.values()), retorno="id")
        self.id = self.id_produto = novo_id
        return [self.find_by_id(novo_id)]

    def update(self, id=None):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))
        id_alvo = id if id is not None else self.id_produto
        if id_alvo is None:
            raise ValueError("Informe o ID do produto.")
        dados = self._dados()
        atribuicoes = ", ".join(f"`{campo}` = %s" for campo in dados)
        self._query(f"UPDATE `{self.table}` SET {atribuicoes}, `updated_at` = CURRENT_TIMESTAMP WHERE `{self.primary_key}` = %s", (*dados.values(), id_alvo))
        self.id = self.id_produto = id_alvo
        registro = self.find_by_id(id_alvo)
        return [registro] if registro else []

    def validate(self):
        erros = [
            Validator.required(self.nome, "nome"),
        ]
        return [erro for erro in erros if erro]

    @classmethod
    def tem_dependencias(cls, id):
        conexao = conectar_workbench()
        try:
            with conexao.cursor(dictionary=True) as cursor:
                consultas = {
                    "lotes": "SELECT COUNT(*) AS total FROM `lotes` WHERE `id_produto` = %s",
                    "entradas": "SELECT COUNT(*) AS total FROM `entradas_produtos` WHERE `id_produto` = %s",
                    "saidas": "SELECT COUNT(*) AS total FROM `saidas_produtos` WHERE `id_produto` = %s",
                    "itens_pedido": "SELECT COUNT(*) AS total FROM `pedido_itens` WHERE `id_produto` = %s",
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
            raise ValueError("Produto não encontrado.")

        dependencias = cls.tem_dependencias(id)
        relacionadas = [nome for nome, total in dependencias.items() if total > 0]
        if relacionadas:
            labels = {
                "lotes": "lotes",
                "entradas": "entradas do produto",
                "saidas": "saídas do produto",
                "itens_pedido": "itens de pedido",
            }
            nomes = ", ".join(labels.get(item, item) for item in relacionadas)
            raise ValueError(f"Não é possível excluir este produto porque existem registros relacionados em: {nomes}.")

        return cls.delete(id)

    @classmethod
    def buscar_por_produto(cls, id_produto):
        dados = cls.find_by_id(id_produto)
        return cls(**dados) if dados else None

    def inserir_produto(self):
        return self.insert()


