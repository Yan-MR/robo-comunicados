"""Tela local para revisar e aprovar os comunicados."""
import os
import secrets
import smtplib
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile

from dotenv import load_dotenv
from flask import Flask, abort, flash, redirect, render_template, request, url_for
from openpyxl.utils.exceptions import InvalidFileException

from robo import envio, planilha, redator
from robo.banco import Banco

RAIZ = Path(__file__).parent


def criar_app(pasta=RAIZ):
    app = Flask(__name__)
    app.secret_key = secrets.token_hex(32)
    app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
    app.config["SESSION_COOKIE_SAMESITE"] = "Strict"
    # Impede que outro site aberto no navegador aprove envios por você.
    codigo = secrets.token_urlsafe(24)
    banco = Banco(Path(pasta) / "comunicados.db")
    saida = Path(pasta) / "saida"

    @app.before_request
    def conferir_codigo():
        if request.method == "POST" and not secrets.compare_digest(
            request.form.get("codigo", "").encode(), codigo.encode()
        ):
            abort(403)

    @app.get("/")
    def inicio():
        return render_template(
            "inicio.html",
            comunicados=banco.listar(),
            totais=banco.contar(),
            tipos=planilha.TIPOS,
            codigo=codigo,
            tem_ia=bool(os.getenv("GEMINI_API_KEY", "").strip()),
            modo=envio.modo(),
            destino_teste=os.getenv("DESTINO_TESTE", "").strip(),
        )

    @app.post("/importar")
    def importar():
        if request.form.get("exemplo"):
            origem = RAIZ / "dados" / "pessoas.xlsx"
        else:
            arquivo = request.files.get("planilha")
            if not arquivo or not arquivo.filename:
                flash("Escolha uma planilha primeiro.", "erro")
                return redirect(url_for("inicio"))
            origem = BytesIO(arquivo.read())
        try:
            pessoas, erros = planilha.ler(origem)
        except ValueError as erro:
            flash(str(erro), "erro")
            return redirect(url_for("inicio"))
        except (InvalidFileException, BadZipFile, KeyError, OSError):
            flash("Não consegui abrir. Use um arquivo .xlsx.", "erro")
            return redirect(url_for("inicio"))

        novos = 0
        for pessoa in pessoas:
            if not banco.existe(pessoa):
                novos += banco.criar(pessoa, *redator.escrever(pessoa))
        repetidos = len(pessoas) - novos
        resumo = f"Comunicados novos: {novos}."
        if repetidos:
            resumo += f" Já existiam e foram ignorados: {repetidos}."
        flash(resumo, "ok")
        for erro in erros:
            flash(erro, "erro")
        return redirect(url_for("inicio"))

    @app.post("/aprovar/<int:id_>")
    def aprovar(id_):
        comunicado = banco.buscar(id_) or abort(404)
        assunto = " ".join(request.form.get("assunto", "").split())
        corpo = request.form.get("corpo", "").replace("\r\n", "\n").strip()
        if not assunto or not corpo:
            flash("Assunto e mensagem não podem ficar vazios.", "erro")
        elif not banco.reservar(id_, assunto, corpo):
            flash("Este comunicado já foi tratado.", "erro")
        else:
            try:
                envio.enviar(comunicado, assunto, corpo, saida)
            except (OSError, ValueError, smtplib.SMTPException) as erro:
                banco.falhar(id_, f"Não enviado: {erro}")
                flash(f"O envio para {comunicado['nome']} falhou.", "erro")
            else:
                banco.concluir(id_)
                feito = "salvo em saida/" if envio.modo() == "arquivo" else "enviado"
                flash(f"Comunicado de {comunicado['nome']} {feito}.", "ok")
        return redirect(url_for("inicio"))

    @app.post("/reescrever/<int:id_>")
    def reescrever(id_):
        comunicado = banco.buscar(id_) or abort(404)
        if comunicado["status"] != "pendente":
            flash("Este comunicado já foi tratado.", "erro")
            return redirect(url_for("inicio"))
        assunto, corpo, origem, aviso = redator.escrever(comunicado)
        if origem != "ia":
            flash(aviso or "Configure a chave da IA no arquivo .env.", "erro")
        elif banco.reescrever(id_, assunto, corpo):
            flash(f"A IA escreveu o comunicado de {comunicado['nome']}.", "ok")
        return redirect(url_for("inicio"))

    @app.post("/recusar/<int:id_>")
    def recusar(id_):
        if banco.recusar(id_):
            flash("Comunicado recusado. Nada foi enviado.", "ok")
        else:
            flash("Este comunicado já foi tratado.", "erro")
        return redirect(url_for("inicio"))

    return app


if __name__ == "__main__":
    load_dotenv(RAIZ / ".env")
    criar_app().run(host="127.0.0.1", port=int(os.getenv("PORTA") or 5000))
