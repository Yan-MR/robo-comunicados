"""Guarda os comunicados em SQLite, para nada ser enviado duas vezes."""
import sqlite3
from contextlib import contextmanager

TABELA = """
CREATE TABLE IF NOT EXISTS comunicados (
    id         INTEGER PRIMARY KEY,
    nome       TEXT NOT NULL,
    email      TEXT NOT NULL,
    tipo       TEXT NOT NULL,
    data       TEXT NOT NULL,
    detalhe    TEXT NOT NULL,
    assunto    TEXT NOT NULL,
    corpo      TEXT NOT NULL,
    origem     TEXT NOT NULL,
    aviso      TEXT NOT NULL DEFAULT '',
    status     TEXT NOT NULL DEFAULT 'pendente',
    enviado_em TEXT,
    UNIQUE (email, tipo, data, detalhe)
)
"""


class Banco:
    def __init__(self, caminho):
        self.caminho = str(caminho)
        with self.conectar() as con:
            con.execute(TABELA)

    @contextmanager
    def conectar(self):
        con = sqlite3.connect(self.caminho)
        con.row_factory = sqlite3.Row
        try:
            with con:
                yield con
        finally:
            con.close()

    def existe(self, pessoa):
        with self.conectar() as con:
            return con.execute(
                "SELECT 1 FROM comunicados "
                "WHERE email = :email AND tipo = :tipo AND data = :data AND detalhe = :detalhe",
                pessoa,
            ).fetchone() is not None

    def criar(self, pessoa, assunto, corpo, origem, aviso):
        with self.conectar() as con:
            return con.execute(
                "INSERT OR IGNORE INTO comunicados "
                "(nome, email, tipo, data, detalhe, assunto, corpo, origem, aviso) "
                "VALUES (:nome, :email, :tipo, :data, :detalhe, :assunto, :corpo, :origem, :aviso)",
                {**pessoa, "assunto": assunto, "corpo": corpo, "origem": origem, "aviso": aviso},
            ).rowcount == 1

    def buscar(self, id_):
        with self.conectar() as con:
            return con.execute("SELECT * FROM comunicados WHERE id = ?", (id_,)).fetchone()

    def listar(self):
        with self.conectar() as con:
            return con.execute(
                "SELECT * FROM comunicados ORDER BY "
                "CASE status WHEN 'erro' THEN 0 WHEN 'enviando' THEN 1 WHEN 'pendente' THEN 2 "
                "WHEN 'enviado' THEN 3 ELSE 4 END, id"
            ).fetchall()

    def contar(self):
        with self.conectar() as con:
            return dict(con.execute("SELECT status, COUNT(*) FROM comunicados GROUP BY status").fetchall())

    def reescrever(self, id_, assunto, corpo):
        with self.conectar() as con:
            return con.execute(
                "UPDATE comunicados SET assunto = ?, corpo = ?, origem = 'ia', aviso = '' "
                "WHERE id = ? AND status = 'pendente'",
                (assunto, corpo, id_),
            ).rowcount == 1

    def reservar(self, id_, assunto, corpo):
        """Marca como 'enviando'. Só um clique consegue, mesmo que venham dois juntos."""
        with self.conectar() as con:
            return con.execute(
                "UPDATE comunicados SET status = 'enviando', assunto = ?, corpo = ? "
                "WHERE id = ? AND status IN ('pendente', 'erro')",
                (assunto, corpo, id_),
            ).rowcount == 1

    def concluir(self, id_):
        with self.conectar() as con:
            con.execute(
                "UPDATE comunicados SET status = 'enviado', aviso = '', "
                "enviado_em = datetime('now', 'localtime') WHERE id = ?",
                (id_,),
            )

    def falhar(self, id_, aviso):
        with self.conectar() as con:
            con.execute("UPDATE comunicados SET status = 'erro', aviso = ? WHERE id = ?", (aviso, id_))

    def recusar(self, id_):
        with self.conectar() as con:
            return con.execute(
                "UPDATE comunicados SET status = 'recusado' "
                "WHERE id = ? AND status IN ('pendente', 'erro')",
                (id_,),
            ).rowcount == 1
