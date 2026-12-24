"""Registra os downloads das releases em downloads.csv e resume em README.md.

O GitHub só informa o total atual de cada arquivo. Este script compara esse
total com o último registrado e anota a diferença, formando o histórico.

Uso: python3 registrar_downloads.py PASTA_DE_SAIDA
"""
import csv
import json
import os
import sys
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPOSITORIO = os.environ.get("GITHUB_REPOSITORY", "Almend3616/synir-thrumu")
BRASILIA = timezone(timedelta(hours=-3))
CAMPOS = ["data_hora", "versao", "arquivo_id", "novos", "total_arquivo", "tipo"]


def buscar_arquivos():
    """Devolve [(versao, id, downloads)] de todos os .zip publicados."""
    arquivos, pagina = [], 1
    while True:
        pedido = urllib.request.Request(
            f"https://api.github.com/repos/{REPOSITORIO}/releases?per_page=100&page={pagina}",
            headers={"Accept": "application/vnd.github+json"},
        )
        if token := os.environ.get("GITHUB_TOKEN"):
            pedido.add_header("Authorization", f"Bearer {token}")
        with urllib.request.urlopen(pedido, timeout=30) as resposta:
            releases = json.load(resposta)
        for release in releases:
            if release["draft"]:
                continue
            for arquivo in release["assets"]:
                if arquivo["name"].endswith(".zip"):
                    arquivos.append(
                        (release["tag_name"], str(arquivo["id"]), arquivo["download_count"])
                    )
        if len(releases) < 100:
            return arquivos
        pagina += 1


def novas_linhas(historico, arquivos, agora):
    """Compara com o histórico. Um zip trocado tem outro id e recomeça do zero."""
    ultimo = {linha["arquivo_id"]: int(linha["total_arquivo"]) for linha in historico}
    # Na primeira execução não se sabe quando os downloads aconteceram.
    tipo = "novo" if historico else "anterior"
    linhas = []
    for versao, arquivo_id, total in arquivos:
        novos = total - ultimo.get(arquivo_id, 0)
        if novos > 0:
            linhas.append(dict(zip(CAMPOS, [agora, versao, arquivo_id, novos, total, tipo])))
    return linhas


def tabela(titulos, linhas):
    saida = ["| " + " | ".join(titulos) + " |", "|" + " --- |" * len(titulos)]
    return saida + ["| " + " | ".join(map(str, linha)) + " |" for linha in linhas]


def resumo(historico):
    por_versao, por_dia = defaultdict(int), defaultdict(int)
    for linha in historico:
        por_versao[linha["versao"]] += int(linha["novos"])
        if linha["tipo"] == "novo":
            por_dia[linha["data_hora"][:10]] += int(linha["novos"])
    ordem = list(dict.fromkeys(linha["versao"] for linha in reversed(historico)))
    novos = [linha for linha in reversed(historico) if linha["tipo"] == "novo"]
    texto = [
        "# Downloads do Synir Þrumu",
        "",
        f"**Total: {sum(por_versao.values())} downloads.** "
        f"O registro começou em {historico[0]['data_hora']} (horário de Brasília).",
        "",
        "O número é de downloads, não de pessoas: inclui testes, robôs e quem baixou "
        "mais de uma vez. O horário é o da verificação, feita de hora em hora.",
        "",
        "## Por dia",
        "",
    ]
    if por_dia:
        texto += tabela(["Dia", "Downloads"], sorted(por_dia.items(), reverse=True)[:60])
    else:
        texto.append("Nenhum download novo desde o início do registro.")
    texto += ["", "## Últimos registros", ""]
    if novos:
        texto += tabela(
            ["Quando", "Versão", "Downloads"],
            [(l["data_hora"], l["versao"], l["novos"]) for l in novos[:50]],
        )
    else:
        texto.append("Ainda vazio.")
    texto += ["", "## Por versão", ""]
    texto += tabela(["Versão", "Downloads"], [(v, por_versao[v]) for v in ordem])
    texto += ["", "Histórico completo: [downloads.csv](downloads.csv), que abre no Excel."]
    return "\n".join(texto) + "\n"


def main():
    pasta = Path(sys.argv[1])
    registro = pasta / "downloads.csv"
    historico = []
    if registro.exists():
        with registro.open(encoding="utf-8", newline="") as arquivo:
            historico = list(csv.DictReader(arquivo))
    agora = datetime.now(BRASILIA).strftime("%Y-%m-%d %H:%M")
    arquivos = buscar_arquivos()
    if not historico:
        arquivos.reverse()  # da versão mais antiga para a mais nova
    linhas = novas_linhas(historico, arquivos, agora)
    if not linhas:
        return
    historico += linhas
    with registro.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, CAMPOS, lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(historico)
    (pasta / "README.md").write_text(resumo(historico), encoding="utf-8")


if __name__ == "__main__":
    main()
