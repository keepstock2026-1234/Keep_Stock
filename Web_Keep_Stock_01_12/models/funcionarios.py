from core.database import conectar_workbench
from core.validator import Validator


class Funcionario:
    table = "funcionarios"
    primary_key = "id_funcionario"

    fields = [
        "id_usuario",
        "cargo",
        "setor",
        "salario",
        "imagem_url",
    ]

    def __init__(
        self,
        id_usuario=None,
        cargo=None,
        setor=None,
        salario=None,
        imagem_url=None,
        id=None,
        id_funcionario=None,
        **kwargs
    ):
        self.id_funcionario = id_funcionario if id_funcionario is not None else id
        self.id = self.id_funcionario
        self.id_usuario = id_usuario
        self.cargo = cargo
        self.setor = setor
        self.salario = salario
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
            "id_usuario": self.id_usuario,
            "cargo": self.cargo,
            "setor": self.setor,
            "salario": self.salario,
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
        self.id = self.id_funcionario = novo_id
        return [self.find_by_id(novo_id)]

    def update(self, id=None):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))
        id_alvo = id if id is not None else self.id_funcionario
        if id_alvo is None:
            raise ValueError("Informe o ID do funcionário.")
        dados = self._dados()
        atribuicoes = ", ".join(f"`{campo}` = %s" for campo in dados)
        self._query(f"UPDATE `{self.table}` SET {atribuicoes} WHERE `{self.primary_key}` = %s", (*dados.values(), id_alvo))
        self.id = self.id_funcionario = id_alvo
        registro = self.find_by_id(id_alvo)
        return [registro] if registro else []

    def validate(self):
        erros = [
            Validator.required(self.id_usuario, "id_usuario"),
            Validator.required(self.cargo, "cargo"),
            Validator.required(self.setor, "setor"),
            Validator.required(self.salario, "salario"),
        ]
        return [erro for erro in erros if erro]

    @classmethod
    def safe_delete(cls, id):
        if cls.find_by_id(id) is None:
            raise ValueError("Funcionário não encontrado.")
        return cls.delete(id)

    @classmethod
    def buscar_por_funcionario(cls, id_funcionario):
        dados = cls.find_by_id(id_funcionario)
        return cls(**dados) if dados else None

    def inserir_funcionario(self):
        return self.insert()

