"""Lê a planilha e separa as linhas boas das que têm erro."""
import re
from datetime import date, datetime

from openpyxl import load_workbook

COLUNAS = ["nome", "email", "tipo", "data", "detalhe"]
TIPOS = {
    "boas_vindas": "Boas-vindas",
    "documento_pendente": "Documento pendente",
    "treinamento": "Treinamento",
}
EMAIL = re.compile(r"[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+")


def ler_data(valor):
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    return datetime.strptime(str(valor or "").strip(), "%d/%m/%Y").date()


def ler(arquivo):
    """Devolve (pessoas, erros). Uma linha ruim não impede as outras."""
    livro = load_workbook(arquivo, read_only=True, data_only=True)
    try:
        linhas = livro.active.iter_rows(values_only=True)
        cabecalho = [str(c or "").strip().lower() for c in next(linhas, ())]
        faltando = [c for c in COLUNAS if c not in cabecalho]
        if faltando:
            raise ValueError("Faltam colunas na planilha: " + ", ".join(faltando))

        pessoas, erros = [], []
        for numero, valores in enumerate(linhas, start=2):
            if not any(valores):
                continue
            linha = dict(zip(cabecalho, valores))
            pessoa = {c: " ".join(str(linha.get(c) or "").split()) for c in COLUNAS}
            pessoa["tipo"] = pessoa["tipo"].lower()

            problemas = []
            if not pessoa["nome"]:
                problemas.append("nome vazio")
            if not EMAIL.fullmatch(pessoa["email"]):
                problemas.append("e-mail inválido")
            if pessoa["tipo"] not in TIPOS:
                problemas.append(f"tipo desconhecido ({pessoa['tipo'] or 'vazio'})")
            if not pessoa["detalhe"]:
                problemas.append("detalhe vazio")
            try:
                pessoa["data"] = ler_data(linha.get("data")).strftime("%d/%m/%Y")
            except ValueError:
                problemas.append("data inválida")

            if problemas:
                erros.append(f"Linha {numero}: {', '.join(problemas)}")
            else:
                pessoas.append(pessoa)
        return pessoas, erros
    finally:
        livro.close()
