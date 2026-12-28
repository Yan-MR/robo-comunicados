"""Cria dados/pessoas.xlsx com pessoas inventadas."""
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook

PESSOAS = [
    ("Marina Teles", "marina.teles", "boas_vindas", 7, "Atendimento"),
    ("Caio Brandão", "caio.brandao", "boas_vindas", 7, "Logística"),
    ("Lívia Sampaio", "livia.sampaio", "documento_pendente", 3, "Comprovante de residência"),
    ("Otávio Reis", "otavio.reis", "documento_pendente", 5, "Foto 3x4"),
    ("Nina Farias", "nina.farias", "treinamento", 10, "Segurança no trabalho"),
    ("Heitor Prado", "heitor.prado", "treinamento", 12, "Atendimento ao cliente"),
    # Linhas com erro de propósito, para mostrar a validação.
    ("Sofia Lemos", "sem-arroba", "treinamento", 12, "Atendimento ao cliente"),
    ("Davi Monteiro", "davi.monteiro", "ferias", 15, "30 dias"),
]


def gerar(caminho):
    planilha = Workbook()
    aba = planilha.active
    aba.title = "Pessoas"
    aba.append(["nome", "email", "tipo", "data", "detalhe"])
    for nome, usuario, tipo, dias, detalhe in PESSOAS:
        email = usuario if usuario == "sem-arroba" else f"{usuario}@auroracafe.example"
        aba.append([nome, email, tipo, date.today() + timedelta(days=dias), detalhe])
    for linha in range(2, aba.max_row + 1):
        aba.cell(linha, 4).number_format = "dd/mm/yyyy"
    for coluna, largura in zip("ABCDE", (22, 36, 22, 14, 30)):
        aba.column_dimensions[coluna].width = largura
    Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    planilha.save(caminho)


if __name__ == "__main__":
    destino = Path(__file__).parent / "dados" / "pessoas.xlsx"
    gerar(destino)
    print(f"Planilha criada em {destino}")
