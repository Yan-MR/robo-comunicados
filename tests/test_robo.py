import re
import sys
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).parent.parent))

from app import criar_app
from gerar_dados import gerar
from robo import planilha, redator
from robo.banco import Banco

PESSOA = {
    "nome": "Marina Teles",
    "email": "marina.teles@auroracafe.example",
    "tipo": "treinamento",
    "data": "10/01/2027",
    "detalhe": "Segurança no trabalho",
}


@pytest.fixture(autouse=True)
def ambiente_limpo(monkeypatch):
    for nome in ("GEMINI_API_KEY", "MODO_ENVIO", "DESTINO_TESTE", "SMTP_HOST"):
        monkeypatch.delenv(nome, raising=False)


@pytest.fixture
def cliente(tmp_path):
    cliente = criar_app(tmp_path).test_client()
    pagina = cliente.get("/").get_data(as_text=True)
    cliente.codigo = re.search(r'name="codigo" value="([^"]+)"', pagina)[1]
    return cliente


def resposta_ia(monkeypatch, texto, status=200):
    enviados = []

    def post(url, **opcoes):
        enviados.append(opcoes)
        resposta = requests.Response()
        resposta.status_code = status
        resposta.json = lambda: {
            "steps": [{"type": "model_output", "content": [{"type": "text", "text": texto}]}]
        }
        return resposta

    monkeypatch.setenv("GEMINI_API_KEY", "chave-de-teste")
    monkeypatch.setattr(redator.requests, "post", post)
    monkeypatch.setattr(redator.time, "sleep", lambda segundos: None)
    return enviados


def test_planilha_separa_linhas_com_erro(tmp_path):
    gerar(tmp_path / "p.xlsx")
    pessoas, erros = planilha.ler(tmp_path / "p.xlsx")
    assert len(pessoas) == 6
    assert erros == ["Linha 8: e-mail inválido", "Linha 9: tipo desconhecido (ferias)"]


@pytest.mark.parametrize("tipo", planilha.TIPOS)
def test_todo_modelo_passa_na_propria_conferencia(tipo):
    pessoa = {**PESSOA, "tipo": tipo}
    assunto, corpo = redator.usar_modelo(pessoa)
    redator.conferir({"assunto": assunto, "corpo": corpo}, redator.dados_para_texto(pessoa))


def test_ia_nao_recebe_email_nem_sobrenome(monkeypatch):
    enviados = resposta_ia(
        monkeypatch,
        '{"assunto": "Treinamento", "paragrafos": ["Oi, Marina!", "Dia 10/01/2027: Segurança no trabalho."]}',
    )
    _, corpo, origem, aviso = redator.escrever(PESSOA)
    assert (origem, aviso) == ("ia", "")
    assert corpo == "Oi, Marina!\n\nDia 10/01/2027: Segurança no trabalho."
    assert "Marina" in enviados[0]["json"]["input"]
    assert "Teles" not in str(enviados[0]["json"])
    assert "marina.teles" not in str(enviados[0]["json"])


@pytest.mark.parametrize(
    "texto, status",
    [
        ('{"assunto": "Oi", "paragrafos": ["Oi, Marina!", "Dia 11/01/2027: Segurança no trabalho."]}', 200),
        ('{"assunto": "Oi"}', 200),
        ("isto não é json", 200),
        ("[]", 200),
        ("{}", 429),
    ],
)
def test_resposta_ruim_da_ia_vira_modelo_pronto(monkeypatch, texto, status):
    resposta_ia(monkeypatch, texto, status)
    _, corpo, origem, aviso = redator.escrever(PESSOA)
    assert origem == "modelo" and "10/01/2027" in corpo
    assert aviso.startswith("IA não usada")


@pytest.mark.parametrize("status, tentativas", [(503, 3), (429, 1), (400, 1)])
def test_tenta_de_novo_so_quando_a_api_esta_cheia(monkeypatch, status, tentativas):
    enviados = resposta_ia(monkeypatch, "{}", status)
    redator.escrever(PESSOA)
    assert len(enviados) == tentativas


def test_so_um_clique_reserva_o_envio(tmp_path):
    banco = Banco(tmp_path / "b.db")
    assert banco.criar(PESSOA, "a", "b", "modelo", "")
    assert not banco.criar(PESSOA, "a", "b", "modelo", "")
    assert banco.reservar(1, "a", "b")
    assert not banco.reservar(1, "a", "b")


def test_fluxo_pela_tela(cliente, tmp_path):
    importar = {"codigo": cliente.codigo, "exemplo": "1"}
    pagina = cliente.post("/importar", data=importar, follow_redirects=True).get_data(as_text=True)
    assert "Comunicados novos: 6." in pagina
    pagina = cliente.post("/importar", data=importar, follow_redirects=True).get_data(as_text=True)
    assert "ignorados: 6." in pagina
    assert not (tmp_path / "saida").exists()

    aprovar = {"codigo": cliente.codigo, "assunto": "Olá", "corpo": "Texto revisado"}
    cliente.post("/aprovar/1", data=aprovar)
    cliente.post("/aprovar/1", data=aprovar)
    cliente.post("/recusar/2", data={"codigo": cliente.codigo})
    cliente.post("/aprovar/2", data=aprovar)
    assert [a.name for a in (tmp_path / "saida").iterdir()] == ["0001.eml"]


def test_reescrever_com_ia_pela_tela(cliente, monkeypatch):
    cliente.post("/importar", data={"codigo": cliente.codigo, "exemplo": "1"})
    assert "Escrever com IA" not in cliente.get("/").get_data(as_text=True)

    monkeypatch.setenv("GEMINI_API_KEY", "chave-de-teste")
    monkeypatch.setattr(redator, "usar_ia", lambda pessoa, chave: ("Novo", "Texto da IA"))
    dados = {"codigo": cliente.codigo}
    pagina = cliente.post("/reescrever/1", data=dados, follow_redirects=True).get_data(as_text=True)
    assert "Texto da IA" in pagina and "escrito por IA" in pagina

    cliente.post("/recusar/2", data=dados)
    pagina = cliente.post("/reescrever/2", data=dados, follow_redirects=True).get_data(as_text=True)
    assert "já foi tratado" in pagina


def test_post_sem_codigo_e_recusado(cliente):
    assert cliente.post("/importar", data={"exemplo": "1"}).status_code == 403


def test_falha_no_envio_pode_ser_tentada_de_novo(cliente, monkeypatch, tmp_path):
    cliente.post("/importar", data={"codigo": cliente.codigo, "exemplo": "1"})
    monkeypatch.setenv("MODO_ENVIO", "smtp")
    aprovar = {"codigo": cliente.codigo, "assunto": "Olá", "corpo": "Texto"}
    pagina = cliente.post("/aprovar/1", data=aprovar, follow_redirects=True).get_data(as_text=True)
    assert "preencha SMTP_HOST" in pagina and "Tentar de novo" in pagina
    monkeypatch.setenv("MODO_ENVIO", "arquivo")
    cliente.post("/aprovar/1", data=aprovar)
    assert (tmp_path / "saida" / "0001.eml").exists()
