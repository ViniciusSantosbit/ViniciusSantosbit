"""Gera o cartão estilo terminal (ASCII + informações) em assets/cartao-dark.svg e assets/cartao-light.svg.

Uso:  python scripts/gerar_cartao.py
Com a variável GITHUB_TOKEN definida (o workflow faz isso), também busca o total de commits do ano.
Só usa a biblioteca padrão do Python.
"""
import json
import os
import urllib.request
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path

USUARIO = "ViniciusSantosbit"
RAIZ = Path(__file__).resolve().parent.parent
LARGURA_INFO = 64  # colunas de texto do lado direito

TOKEN = os.environ.get("GITHUB_TOKEN")


# ---------------------------------------------------------------- GitHub API
def _req(url, data=None):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "readme-card"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    r = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(r, timeout=30) as resp:
        return json.load(resp)


def buscar_dados():
    user = _req(f"https://api.github.com/users/{USUARIO}")
    estrelas, pagina = 0, 1
    while True:
        repos = _req(f"https://api.github.com/users/{USUARIO}/repos?per_page=100&page={pagina}")
        estrelas += sum(r["stargazers_count"] for r in repos)
        if len(repos) < 100:
            break
        pagina += 1

    commits = None
    if TOKEN:
        ano = date.today().year
        query = """query($login:String!,$from:DateTime!,$to:DateTime!){
          user(login:$login){ contributionsCollection(from:$from,to:$to){
            totalCommitContributions restrictedContributionsCount } } }"""
        body = json.dumps({"query": query, "variables": {
            "login": USUARIO,
            "from": f"{ano}-01-01T00:00:00Z",
            "to": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }}).encode()
        try:
            c = _req("https://api.github.com/graphql", data=body)["data"]["user"]["contributionsCollection"]
            commits = c["totalCommitContributions"] + c["restrictedContributionsCount"]
        except Exception as e:  # não derruba o cartão se o GraphQL falhar
            print("Aviso: não consegui buscar commits:", e)

    return {
        "repos": user["public_repos"],
        "seguidores": user["followers"],
        "estrelas": estrelas,
        "commits": commits,
        "criado": datetime.strptime(user["created_at"], "%Y-%m-%dT%H:%M:%SZ").date(),
    }


# ---------------------------------------------------------------- utilidades
def _somar_meses(d, meses):
    ano, mes = divmod(d.month - 1 + meses, 12)
    ano, mes = d.year + ano, mes + 1
    ultimo = (date(ano + (mes == 12), mes % 12 + 1, 1) - timedelta(days=1)).day
    return date(ano, mes, min(d.day, ultimo))


def tempo_desde(inicio, hoje=None):
    hoje = hoje or date.today()
    meses = (hoje.year - inicio.year) * 12 + hoje.month - inicio.month
    if _somar_meses(inicio, meses) > hoje:
        meses -= 1
    dias = (hoje - _somar_meses(inicio, meses)).days
    anos, meses = divmod(meses, 12)

    def p(n, s, pl):
        return f"{n} {s if n == 1 else pl}"
    partes = [p(anos, "ano", "anos")] if anos else []
    partes += [p(meses, "mês", "meses"), p(dias, "dia", "dias")]
    return ", ".join(partes)


def fmt(n):
    return "—" if n is None else f"{n:,}".replace(",", ".")


# ---------------------------------------------------------------- linhas do painel
# Cada linha é uma lista de (classe, texto). Classes: key, value, cc (pontos), txt.
def kv(chave, valor, largura=LARGURA_INFO):
    pontos = max(1, largura - len(". ") - len(chave) - len(": ") - len(valor) - 1)
    return [("cc", ". "), ("key", chave), ("txt", ": "), ("cc", "." * pontos + " "), ("value", valor)]


def kv2(c1, v1, c2, v2, largura=LARGURA_INFO):
    meia = (largura - 3) // 2
    esq = kv(c1, v1, meia)
    p2 = max(1, largura - meia - 3 - len(c2) - len(": ") - len(v2) - 1)
    return esq + [("txt", " | "), ("key", c2), ("txt", ": "), ("cc", "." * p2 + " "), ("value", v2)]


def titulo(texto, largura=LARGURA_INFO):
    return [("txt", f"- {texto} " + "—" * (largura - len(texto) - 3))]


def vazio():
    return [("cc", ".")]


def montar_linhas(d):
    ano = date.today().year
    return [
        [("txt", "vinicius@santos " + "—" * (LARGURA_INFO - 16))],
        kv("SO", "Windows, macOS, Linux"),
        kv("Uptime", tempo_desde(d["criado"])),
        kv("Host", "Engenharia de Software"),
        kv("Kernel", "Desenvolvedor Back-end"),
        kv("Foco", "Back-end & Banco de Dados"),
        vazio(),
        kv("Linguagens.Programação", "Java, Python, JavaScript, TypeScript"),
        kv("Linguagens.Web", "HTML, CSS, SQL"),
        kv("Linguagens.Humanas", "Português"),
        vazio(),
        kv("Stack.Frontend", "React, Vite, Node.js, Vercel"),
        kv("Stack.Backend", "Docker, Supabase, PostgreSQL"),
        kv("Stack.Outros", "AWS, Postman, n8n"),
        vazio(),
        titulo("Projetos"),
        kv("Melon Wallet", "melonwalletplataform.vercel.app"),
        vazio(),
        titulo("Contato"),
        kv("GitHub", USUARIO),
        vazio(),
        titulo("GitHub Stats"),
        kv2("Repos", fmt(d["repos"]), "Estrelas", fmt(d["estrelas"])),
        kv2(f"Commits ({ano})", fmt(d["commits"]), "Seguidores", fmt(d["seguidores"])),
    ]


# ---------------------------------------------------------------- SVG
TEMAS = {
    "dark": dict(bg="#161b22", txt="#c9d1d9", key="#ffa657", value="#a5d6ff", cc="#616e7f"),
    "light": dict(bg="#f6f8fa", txt="#24292f", key="#953800", value="#0a3069", cc="#c2cfde"),
}
FONTE = 14
CHAR = FONTE * 0.6  # largura do caractere em fontes monoespaçadas comuns
LINHA = 20
# O retrato usa uma fonte menor para caber mais caracteres (imagem mais nítida)
FONTE_ASCII = 7
CHAR_ASCII = FONTE_ASCII * 0.6
LINHA_ASCII = 8.4
PAD = 18


def gerar_svg(ascii_linhas, info, tema):
    t = TEMAS[tema]
    cols_ascii = max(len(l) for l in ascii_linhas)
    x_info = PAD + cols_ascii * CHAR_ASCII + 24
    largura = round(x_info + LARGURA_INFO * CHAR + PAD)
    alt_ascii = len(ascii_linhas) * LINHA_ASCII
    alt_info = len(info) * LINHA
    miolo = max(alt_ascii, alt_info)
    altura = PAD * 2 + miolo
    y_ascii = PAD + (miolo - alt_ascii) / 2 + LINHA_ASCII - 2
    y_info = PAD + (miolo - alt_info) / 2 + LINHA - 5

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" xml:space="preserve" width="{largura}px" height="{altura:.0f}px" '
        f'font-family="ConsolasFallback,Consolas,\'Courier New\',monospace" font-size="{FONTE}px">',
        "<style>",
        f".key{{fill:{t['key']}}} .value{{fill:{t['value']}}} .cc{{fill:{t['cc']}}} .txt{{fill:{t['txt']}}}",
        "text,tspan{white-space:pre}",
        "</style>",
        f'<rect width="{largura}px" height="{altura:.0f}px" fill="{t["bg"]}" rx="15"/>',
        f'<text x="{PAD}" y="{y_ascii:.0f}" fill="{t["txt"]}" font-size="{FONTE_ASCII}px">',
    ]
    for i, l in enumerate(ascii_linhas):
        out.append(f'<tspan x="{PAD}" y="{y_ascii + i * LINHA_ASCII:.0f}">{escape(l)}</tspan>')
    out.append("</text>")
    out.append(f'<text x="{x_info:.0f}" y="{y_info:.0f}" fill="{t["txt"]}">')
    for i, partes in enumerate(info):
        spans = "".join(f'<tspan class="{c}">{escape(s)}</tspan>' for c, s in partes)
        out.append(f'<tspan x="{x_info:.0f}" y="{y_info + i * LINHA:.0f}">{spans}</tspan>')
    out.append("</text>")
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main():
    # Um retrato por tema: no escuro a pele fica clara e os olhos escuros (como na foto);
    # no claro a imagem é invertida para manter o mesmo efeito sobre fundo branco.
    info = montar_linhas(buscar_dados())
    for tema in TEMAS:
        arq = RAIZ / "assets" / f"ascii-{tema}.txt"
        ascii_linhas = arq.read_text(encoding="utf-8").strip("\n").split("\n")
        destino = RAIZ / "assets" / f"cartao-{tema}.svg"
        destino.write_text(gerar_svg(ascii_linhas, info, tema), encoding="utf-8")
        print("Gerado:", destino.relative_to(RAIZ))


if __name__ == "__main__":
    main()
