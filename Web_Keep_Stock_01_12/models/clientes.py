from core.database import conectar_workbench
from core.validator import Validator


class Cliente:
    table = "clientes"
    primary_key = "id_cliente"

    fields = [
        "nome",
        "cpf_cnpj",
        "telefone",
        "email",
        "codigo_postal",
        "imagem_url",
    ]

    def __init__(
        self,
        nome=None,
        cpf_cnpj=None,
        telefone=None,
        email=None,
        codigo_postal=None,
        imagem_url=None,
        id=None,
        id_cliente=None,
        **kwargs
    ):
        self.id_cliente = id_cliente if id_cliente is not None else id
        self.id = self.id_cliente
        self.nome = nome
        self.cpf_cnpj = cpf_cnpj
        self.telefone = telefone
        self.email = email
        self.codigo_postal = codigo_postal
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
            "cpf_cnpj": self.cpf_cnpj,
            "telefone": self.telefone,
            "email": self.email,
            "codigo_postal": self.codigo_postal,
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
        self.id = self.id_cliente = novo_id
        return [self.find_by_id(novo_id)]

    def update(self, id=None):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))
        id_alvo = id if id is not None else self.id_cliente
        if id_alvo is None:
            raise ValueError("Informe o ID do cliente.")
        dados = self._dados()
        atribuicoes = ", ".join(f"`{campo}` = %s" for campo in dados)
        self._query(f"UPDATE `{self.table}` SET {atribuicoes}, `updated_at` = CURRENT_TIMESTAMP WHERE `{self.primary_key}` = %s", (*dados.values(), id_alvo))
        self.id = self.id_cliente = id_alvo
        registro = self.find_by_id(id_alvo)
        return [registro] if registro else []

    def validate(self):
        erros = [
            Validator.required(self.nome, "nome"),
            Validator.required(self.email, "email"),
        ]
        return [erro for erro in erros if erro]

    @classmethod
    def safe_delete(cls, id):
        if cls.find_by_id(id) is None:
            raise ValueError("Cliente não encontrado.")
        return cls.delete(id)

    @classmethod
    def buscar_por_cliente(cls, id_cliente):
        dados = cls.find_by_id(id_cliente)
        return cls(**dados) if dados else None

    def inserir_cliente(self):
        return self.insert()
