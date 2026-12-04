from core.database import conectar_workbench
from core.validator import Validator


class Fornecedor:
    table = "fornecedores"
    primary_key = "id_fornecedor"

    fields = [
        "nome",
        "cnpj",
        "telefone",
        "email",
        "cep",
        "imagem_url",
    ]

    def __init__(
        self,
        nome=None,
        cnpj=None,
        telefone=None,
        email=None,
        cep=None,
        imagem_url=None,
        id=None,
        id_fornecedor=None,
        **kwargs
    ):
        self.id_fornecedor = id_fornecedor if id_fornecedor is not None else id
        self.id = self.id_fornecedor
        self.nome = nome
        self.cnpj = cnpj
        self.telefone = telefone
        self.email = email
        self.cep = cep
        self.imagem_url = imagem_url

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
            "cnpj": self.cnpj,
            "telefone": self.telefone,
            "email": self.email,
            "cep": self.cep,
            "imagem_url": self.imagem_url,
        }

    def insert(self):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))
        dados = self._dados()
        colunas = ", ".join(f"`{campo}`" for campo in dados)
        marcadores = ", ".join(["%s"] * len(dados))
        novo_id = self._query(f"INSERT INTO `{self.table}` ({colunas}) VALUES ({marcadores})", tuple(dados.values()), retorno="id")
        self.id = self.id_fornecedor = novo_id
        return [self.find_by_id(novo_id)]

    def update(self, id=None):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))
        id_alvo = id if id is not None else self.id_fornecedor
        if id_alvo is None:
            raise ValueError("Informe o ID do fornecedor.")
        dados = self._dados()
        atribuicoes = ", ".join(f"`{campo}` = %s" for campo in dados)
        self._query(f"UPDATE `{self.table}` SET {atribuicoes}, `updated_at` = CURRENT_TIMESTAMP WHERE `{self.primary_key}` = %s", (*dados.values(), id_alvo))
        self.id = self.id_fornecedor = id_alvo
        registro = self.find_by_id(id_alvo)
        return [registro] if registro else []

    def validate(self):
        erros = [
            Validator.required(self.nome, "nome"),
            Validator.required(self.cnpj, "cnpj"),
        ]
        return [erro for erro in erros if erro]

    @classmethod
    def safe_delete(cls, id):
        if cls.find_by_id(id) is None:
            raise ValueError("Fornecedor não encontrado.")
        return cls.delete(id)

    @classmethod
    def buscar_por_fornecedor(cls, id_fornecedor):
        dados = cls.find_by_id(id_fornecedor)
        return cls(**dados) if dados else None

    def inserir_fornecedor(self):
        return self.insert()
