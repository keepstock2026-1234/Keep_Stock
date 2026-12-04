from core.database import conectar_workbench
from core.validator import Validator

class CamaraFria:
    table = "camaras_frias"
    primary_key = "id_camara_fria"

    fields = [
        "nome",
        "gavetas",
        "refrigeradores_disponiveis",
        "temperatura_atual",
        "temperatura_min",
        "temperatura_max",
    ]

    def __init__(
        self,
        nome=None,
        gavetas=None,
        refrigeradores_disponiveis=None,
        temperatura_atual=None,
        temperatura_min=None,
        temperatura_max=None,
        id=None,
        id_camara_fria=None,
        **kwargs
    ):
        self.id_camara_fria = id_camara_fria if id_camara_fria is not None else id
        self.id = self.id_camara_fria
        self.nome = nome
        self.gavetas = gavetas
        self.refrigeradores_disponiveis = refrigeradores_disponiveis
        self.temperatura_atual = temperatura_atual
        self.temperatura_min = temperatura_min
        self.temperatura_max = temperatura_max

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
            "gavetas": self.gavetas,
            "refrigeradores_disponiveis": self.refrigeradores_disponiveis,
            "temperatura_atual": self.temperatura_atual,
            "temperatura_min": self.temperatura_min,
            "temperatura_max": self.temperatura_max,
        }

    def insert(self):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))
        dados = self._dados()
        colunas = ", ".join(f"`{campo}`" for campo in dados)
        marcadores = ", ".join(["%s"] * len(dados))
        novo_id = self._query(f"INSERT INTO `{self.table}` ({colunas}) VALUES ({marcadores})", tuple(dados.values()), retorno="id")
        self.id = self.id_camara_fria = novo_id
        return [self.find_by_id(novo_id)]

    def update(self, id=None):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))
        id_alvo = id if id is not None else self.id_camara_fria
        if id_alvo is None:
            raise ValueError("Informe o ID da câmara.")
        dados = self._dados()
        atribuicoes = ", ".join(f"`{campo}` = %s" for campo in dados)
        self._query(f"UPDATE `{self.table}` SET {atribuicoes} WHERE `{self.primary_key}` = %s", (*dados.values(), id_alvo))
        self.id = self.id_camara_fria = id_alvo
        registro = self.find_by_id(id_alvo)
        return [registro] if registro else []

    def validate(self):
        erros = [
            Validator.required(self.nome, "nome"),
            Validator.required(self.gavetas, "gavetas"),
            Validator.required(self.temperatura_atual, "temperatura_atual"),
            Validator.required(self.temperatura_min, "temperatura_min"),
            Validator.required(self.temperatura_max, "temperatura_max"),
        ]
        return [erro for erro in erros if erro]

    @classmethod
    def safe_delete(cls, id):
        if cls.find_by_id(id) is None:
            raise ValueError("Câmara fria não encontrada.")
        return cls.delete(id)

    @classmethod
    def buscar_por_camara_fria(cls, id_camara_fria):
        dados = cls.find_by_id(id_camara_fria)
        return cls(**dados) if dados else None

    def inserir_camara_fria(self):
        return self.insert()