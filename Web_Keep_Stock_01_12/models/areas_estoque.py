from core.database import conectar_workbench
from core.validator import Validator


class Area:
    table = "areas_estoque"
    primary_key = "id_area"

    fields = [
        "nome",
        "descricao",
        "area_rua",
        "area_codigo",
        "distancia_entre_prat",
        "temperatura_max",
        "temperatura_min",
        "umidade_max",
        "umidade_min",
        "quantidade_prateleiras",
        "andares_prateleira",
    ]

    def __init__(
        self,
        nome=None,
        descricao=None,
        area_rua=None,
        area_codigo=None,
        distancia_entre_prat=None,
        temperatura_max=None,
        temperatura_min=None,
        umidade_max=None,
        umidade_min=None,
        quantidade_prateleiras=None,
        andares_prateleira=None,
        id=None,
        id_area=None,
        **kwargs
    ):
        self.id_area = id_area if id_area is not None else id
        self.id = self.id_area
        self.nome = nome
        self.descricao = descricao
        self.area_rua = area_rua
        self.area_codigo = area_codigo
        self.distancia_entre_prat = distancia_entre_prat
        self.temperatura_max = temperatura_max
        self.temperatura_min = temperatura_min
        self.umidade_max = umidade_max
        self.umidade_min = umidade_min
        self.quantidade_prateleiras = quantidade_prateleiras
        self.andares_prateleira = andares_prateleira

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
            "descricao": self.descricao,
            "area_rua": self.area_rua,
            "area_codigo": self.area_codigo,
            "distancia_entre_prat": self.distancia_entre_prat,
            "temperatura_max": self.temperatura_max,
            "temperatura_min": self.temperatura_min,
            "umidade_max": self.umidade_max,
            "umidade_min": self.umidade_min,
            "quantidade_prateleiras": self.quantidade_prateleiras,
            "andares_prateleira": self.andares_prateleira,
        }

    def insert(self):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))
        dados = self._dados()
        colunas = ", ".join(f"`{campo}`" for campo in dados)
        marcadores = ", ".join(["%s"] * len(dados))
        novo_id = self._query(f"INSERT INTO `{self.table}` ({colunas}) VALUES ({marcadores})", tuple(dados.values()), retorno="id")
        self.id = self.id_area = novo_id
        return [self.find_by_id(novo_id)]

    def update(self, id=None):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))
        id_alvo = id if id is not None else self.id_area
        if id_alvo is None:
            raise ValueError("Informe o ID da área.")
        dados = self._dados()
        atribuicoes = ", ".join(f"`{campo}` = %s" for campo in dados)
        self._query(f"UPDATE `{self.table}` SET {atribuicoes}, `updated_at` = CURRENT_TIMESTAMP WHERE `{self.primary_key}` = %s", (*dados.values(), id_alvo))
        self.id = self.id_area = id_alvo
        registro = self.find_by_id(id_alvo)
        return [registro] if registro else []

    def validate(self):
        erros = [
            Validator.required(self.nome, "nome"),
            Validator.required(self.area_codigo, "area_codigo"),
        ]
        if self.quantidade_prateleiras is not None and not 1 <= int(self.quantidade_prateleiras) <= 20:
            erros.append("A quantidade de prateleiras deve ser entre 1 e 20.")
        if self.andares_prateleira is not None and not 1 <= int(self.andares_prateleira) <= 10:
            erros.append("A quantidade de andares deve ser entre 1 e 10.")
        return [erro for erro in erros if erro]

    @classmethod
    def tem_dependencias(cls, id):
        conexao = conectar_workbench()
        try:
            with conexao.cursor(dictionary=True) as cursor:
                consultas = {
                    "sensores": "SELECT COUNT(*) AS total FROM `sensores` WHERE `id_area` = %s",
                    "produtos": "SELECT COUNT(*) AS total FROM `produtos` WHERE `id_area` = %s",
                    "ocorrências": "SELECT COUNT(*) AS total FROM `ocorrencias` WHERE `id_area` = %s",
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
            raise ValueError("Área não encontrada.")

        dependencias = cls.tem_dependencias(id)
        relacionadas = [nome for nome, total in dependencias.items() if total > 0]
        if relacionadas:
            nomes = ", ".join(relacionadas)
            raise ValueError(f"Não é possível excluir esta área porque existem registros relacionados em: {nomes}.")

        return cls.delete(id)

    @classmethod
    def buscar_por_area(cls, id_area):
        dados = cls.find_by_id(id_area)
        return cls(**dados) if dados else None

    def inserir_area(self):
        return self.insert()


