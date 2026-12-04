from core.database import conectar_workbench
from core.validator import Validator


class Notificacoes:
    table = "notificacoes"
    primary_key = "id_notificacao"

    fields = [
        "id_usuario",
        "titulo",
        "mensagem",
        "lida",
        "tipo",
        "link",
        "data_envio",
    ]

    def __init__(
        self,
        id_usuario=None,
        titulo=None,
        mensagem=None,
        lida=False,
        tipo=None,
        link=None,
        data_envio=None,
        id=None,
        id_notificacao=None,
        **kwargs
    ):
        self.id_notificacao = id_notificacao if id_notificacao is not None else id
        self.id = self.id_notificacao
        self.id_usuario = id_usuario
        self.titulo = titulo
        self.mensagem = mensagem
        self.lida = lida
        self.tipo = tipo
        self.link = link
        self.data_envio = data_envio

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
        return cls._query(
            f"SELECT * FROM `{cls.table}` ORDER BY `{coluna}`",
            retorno="all"
        )

    @classmethod
    def find_by_id(cls, id):
        return cls._query(
            f"SELECT * FROM `{cls.table}` WHERE `{cls.primary_key}` = %s",
            (id,),
            retorno="one"
        )

    @classmethod
    def find_by_usuario(cls, id_usuario, limite=None):
        sql = f"SELECT * FROM `{cls.table}` WHERE `id_usuario` = %s ORDER BY `data_envio` DESC, `{cls.primary_key}` DESC"
        if limite:
            sql += f" LIMIT {int(limite)}"
        return cls._query(sql, (id_usuario,), retorno="all")

    @classmethod
    def contar_nao_lidas(cls, id_usuario):
        resultado = cls._query(
            f"SELECT COUNT(*) AS total FROM `{cls.table}` WHERE `id_usuario` = %s AND `lida` = FALSE",
            (id_usuario,),
            retorno="one"
        )
        return int((resultado or {}).get("total") or 0)

    @classmethod
    def marcar_como_lida(cls, id):
        return cls._query(
            f"UPDATE `{cls.table}` SET `lida` = TRUE WHERE `{cls.primary_key}` = %s",
            (id,)
        )

    @classmethod
    def marcar_todas_como_lidas(cls, id_usuario):
        return cls._query(
            f"UPDATE `{cls.table}` SET `lida` = TRUE WHERE `id_usuario` = %s AND `lida` = FALSE",
            (id_usuario,)
        )

    @classmethod
    def delete_lidas(cls, id_usuario):
        return cls._query(
            f"DELETE FROM `{cls.table}` WHERE `id_usuario` = %s AND `lida` = TRUE",
            (id_usuario,)
        )

    @classmethod
    def delete(cls, id):
        registro = cls.find_by_id(id)
        if registro is None:
            return []
        excluidos = cls._query(
            f"DELETE FROM `{cls.table}` WHERE `{cls.primary_key}` = %s",
            (id,)
        )
        return [registro] if excluidos else []

    def _dados(self):
        dados = {
            "id_usuario": self.id_usuario,
            "titulo": self.titulo,
            "mensagem": self.mensagem,
            "lida": bool(self.lida),
            "tipo": self.tipo,
            "link": self.link,
        }

        if self.data_envio:
            dados["data_envio"] = self.data_envio

        return dados

    def insert(self):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))

        dados = self._dados()
        colunas = ", ".join(f"`{campo}`" for campo in dados)
        marcadores = ", ".join(["%s"] * len(dados))

        novo_id = self._query(
            f"INSERT INTO `{self.table}` ({colunas}) VALUES ({marcadores})",
            tuple(dados.values()),
            retorno="id"
        )

        self.id = self.id_notificacao = novo_id
        return [self.find_by_id(novo_id)]

    def update(self, id=None):
        erros = self.validate()
        if erros:
            raise ValueError("; ".join(erros))

        id_alvo = id if id is not None else self.id_notificacao
        if id_alvo is None:
            raise ValueError("Informe o ID da notificação.")

        dados = self._dados()
        atribuicoes = ", ".join(f"`{campo}` = %s" for campo in dados)

        self._query(
            f"UPDATE `{self.table}` SET {atribuicoes} WHERE `{self.primary_key}` = %s",
            (*dados.values(), id_alvo)
        )

        self.id = self.id_notificacao = id_alvo
        registro = self.find_by_id(id_alvo)
        return [registro] if registro else []

    def validate(self):
        erros = [
            Validator.required(self.id_usuario, "id_usuario"),
            Validator.required(self.titulo, "titulo"),
            Validator.required(self.mensagem, "mensagem"),
        ]
        return [erro for erro in erros if erro]

    @classmethod
    def safe_delete(cls, id):
        if cls.find_by_id(id) is None:
            raise ValueError("Notificação não encontrada.")
        return cls.delete(id)

    @classmethod
    def buscar_por_notificacao(cls, id_notificacao):
        dados = cls.find_by_id(id_notificacao)
        return cls(**dados) if dados else None

    def inserir_atualizar_salvar(self):
        if self.id_notificacao is not None:
            return self.update(self.id_notificacao)
        return self.insert()
