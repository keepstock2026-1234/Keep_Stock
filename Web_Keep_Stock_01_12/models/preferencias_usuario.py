from core.database import conectar_workbench
from core.validator import Validator


class PreferenciasUsuario:
    table = "preferencias_usuario"
    primary_key = "id_preferencia"

    fields = [
        "id_usuario",
        "notificar_estoque_baixo",
        "notificar_pedidos",
        "notificar_sensores",
    ]

    COLUNA_POR_TIPO = {
        "estoque": "notificar_estoque_baixo",
        "pedido": "notificar_pedidos",
        "sensor": "notificar_sensores",
    }

    def __init__(
        self,
        id_usuario=None,
        notificar_estoque_baixo=True,
        notificar_pedidos=True,
        notificar_sensores=True,
        id=None,
        id_preferencia=None,
        **kwargs
    ):
        self.id_preferencia = id_preferencia if id_preferencia is not None else id
        self.id = self.id_preferencia
        self.id_usuario = id_usuario
        self.notificar_estoque_baixo = notificar_estoque_baixo
        self.notificar_pedidos = notificar_pedidos
        self.notificar_sensores = notificar_sensores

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
    def find_by_usuario(cls, id_usuario):
        return cls._query(f"SELECT * FROM `{cls.table}` WHERE `id_usuario` = %s LIMIT 1", (id_usuario,), retorno="one")

    @classmethod
    def buscar_ou_padrao(cls, id_usuario):
        registro = cls.find_by_usuario(id_usuario)
        if registro:
            return registro
        return {
            "id_usuario": id_usuario,
            "notificar_estoque_baixo": True,
            "notificar_pedidos": True,
            "notificar_sensores": True,
        }

    @classmethod
    def aceita_tipo(cls, id_usuario, tipo):
        coluna = cls.COLUNA_POR_TIPO.get(tipo)
        if not coluna:
            return True
        return bool(cls.buscar_ou_padrao(id_usuario).get(coluna))

    def _dados(self):
        return {
            "id_usuario": self.id_usuario,
            "notificar_estoque_baixo": bool(self.notificar_estoque_baixo),
            "notificar_pedidos": bool(self.notificar_pedidos),
            "notificar_sensores": bool(self.notificar_sensores),
        }

    def salvar(self):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))

        dados = self._dados()
        existente = self.find_by_usuario(self.id_usuario)

        if existente:
            atribuicoes = ", ".join(f"`{campo}` = %s" for campo in dados)
            self._query(
                f"UPDATE `{self.table}` SET {atribuicoes} WHERE `{self.primary_key}` = %s",
                (*dados.values(), existente[self.primary_key])
            )
        else:
            colunas = ", ".join(f"`{campo}`" for campo in dados)
            marcadores = ", ".join(["%s"] * len(dados))
            self._query(f"INSERT INTO `{self.table}` ({colunas}) VALUES ({marcadores})", tuple(dados.values()), retorno="id")

        return self.find_by_usuario(self.id_usuario)

    def validate(self):
        erros = [Validator.required(self.id_usuario, "id_usuario")]
        return [erro for erro in erros if erro]
