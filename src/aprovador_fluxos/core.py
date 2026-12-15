"""Núcleo do ARA 642 — Aprovador de Fluxos.

Fluxos de aprovação locais multi-etapa: cada etapa tem aprovadores,
quórum, prazo em horas e um responsável de escalonamento. Pedidos
avançam etapa a etapa conforme as decisões; uma recusa (ou o número
de recusas configurado) encerra o pedido. Toda movimentação entra
numa trilha de auditoria com hash SHA-256 encadeado, verificável
depois com `verificar_trilha` — adulterar um registro quebra a cadeia.

Tudo local e determinístico: nenhuma rede, nenhum relógio escondido
(o instante de referência vem do arquivo ou do parâmetro `agora`).
"""
import hashlib
import json
from datetime import datetime, timedelta

VERSAO = "1.0.0"
GENESE = "0" * 64
DECISOES = ("aprovado", "recusado")


class ErroFluxo(ValueError):
    pass


def _instante(valor, campo="quando"):
    if not isinstance(valor, str) or not valor.strip():
        raise ErroFluxo(f"{campo} obrigatório (AAAA-MM-DDTHH:MM)")
    try:
        return datetime.fromisoformat(valor.strip())
    except ValueError:
        raise ErroFluxo(f"{campo} inválido: {valor!r} (use AAAA-MM-DDTHH:MM)")


def _fmt(momento):
    return momento.strftime("%Y-%m-%dT%H:%M")


def _hash_registro(anterior, registro):
    canonico = json.dumps(registro, ensure_ascii=False, sort_keys=True,
                          separators=(",", ":"))
    return hashlib.sha256((anterior + "|" + canonico).encode("utf-8")).hexdigest()


def verificar_trilha(trilha):
    """Recomputa a cadeia; devolve (válida, seq do primeiro erro ou None)."""
    anterior = GENESE
    for esperado, registro in enumerate(trilha, start=1):
        if registro.get("seq") != esperado or registro.get("anterior") != anterior:
            return False, registro.get("seq", esperado)
        corpo = {k: v for k, v in registro.items() if k not in ("hash", "anterior")}
        if _hash_registro(anterior, corpo) != registro.get("hash"):
            return False, registro["seq"]
        anterior = registro["hash"]
    return True, None


def _validar_fluxos(fluxos):
    if not isinstance(fluxos, list) or not fluxos:
        raise ErroFluxo("informe ao menos um fluxo em 'fluxos'")
    por_id = {}
    for fluxo in fluxos:
        fid = fluxo.get("id")
        if not fid or fid in por_id:
            raise ErroFluxo(f"fluxo sem id ou id repetido: {fid!r}")
        etapas = fluxo.get("etapas")
        if not isinstance(etapas, list) or not etapas:
            raise ErroFluxo(f"fluxo {fid}: informe ao menos uma etapa")
        for etapa in etapas:
            aprovadores = etapa.get("aprovadores") or []
            if not aprovadores:
                raise ErroFluxo(f"fluxo {fid}, etapa {etapa.get('nome')!r}: sem aprovadores")
            quorum = etapa.get("quorum", 1)
            if not isinstance(quorum, int) or not 1 <= quorum <= len(aprovadores):
                raise ErroFluxo(
                    f"fluxo {fid}, etapa {etapa.get('nome')!r}: quórum {quorum!r} "
                    f"fora de 1..{len(aprovadores)}")
            if etapa.get("prazo_horas", 0) < 0:
                raise ErroFluxo(f"fluxo {fid}: prazo_horas não pode ser negativo")
        por_id[fid] = fluxo
    return por_id


def avaliar(dados, agora=None):
    """Processa fluxos + pedidos + decisões e devolve o estado completo.

    `dados`: {"fluxos": [...], "pedidos": [...], "decisoes": [...],
              "agora": "AAAA-MM-DDTHH:MM"} — `agora` é o instante de
    referência para prazos/escalonamento (parâmetro vence o arquivo).
    Decisões inválidas (aprovador fora da etapa, voto repetido, pedido
    já encerrado) não derrubam a avaliação: entram em `rejeitadas`
    com o motivo, e também na trilha, para auditoria.
    """
    if not isinstance(dados, dict):
        raise ErroFluxo("a entrada deve ser um objeto JSON")
    fluxos = _validar_fluxos(dados.get("fluxos"))
    referencia = _instante(agora or dados.get("agora") or "", "agora")

    trilha = []

    def registrar(quando, evento, pedido, detalhe):
        corpo = {"seq": len(trilha) + 1, "quando": _fmt(quando),
                 "evento": evento, "pedido": pedido, "detalhe": detalhe}
        anterior = trilha[-1]["hash"] if trilha else GENESE
        trilha.append({**corpo, "anterior": anterior,
                       "hash": _hash_registro(anterior, corpo)})

    pedidos = {}
    ordem = []
    for bruto in dados.get("pedidos") or []:
        pid = bruto.get("id")
        if not pid or pid in pedidos:
            raise ErroFluxo(f"pedido sem id ou id repetido: {pid!r}")
        fluxo = fluxos.get(bruto.get("fluxo"))
        if fluxo is None:
            raise ErroFluxo(f"pedido {pid}: fluxo desconhecido {bruto.get('fluxo')!r}")
        criado = _instante(bruto.get("criado_em"), f"pedido {pid} criado_em")
        pedidos[pid] = {
            "id": pid, "fluxo": fluxo["id"], "titulo": bruto.get("titulo", pid),
            "solicitante": bruto.get("solicitante", "—"),
            "valor": bruto.get("valor"), "criado_em": _fmt(criado),
            "status": "aguardando", "etapa_atual": 0,
            "entrada_etapa": criado, "votos": [], "historico": [],
            "encerrado_em": None,
        }
        ordem.append(pid)
        registrar(criado, "pedido_criado", pid,
                  f"{bruto.get('titulo', pid)} · fluxo {fluxo['nome']} · "
                  f"solicitante {bruto.get('solicitante', '—')}")

    rejeitadas = []

    def rejeitar(decisao, motivo):
        rejeitadas.append({**decisao, "motivo": motivo})
        registrar(_instante(decisao.get("quando")), "decisao_rejeitada",
                  decisao.get("pedido", "?"),
                  f"{decisao.get('aprovador', '?')}: {motivo}")

    decisoes = sorted(dados.get("decisoes") or [],
                      key=lambda d: (d.get("quando", ""), d.get("pedido", "")))
    for decisao in decisoes:
        pid = decisao.get("pedido")
        pedido = pedidos.get(pid)
        quando = _instante(decisao.get("quando"), "decisão quando")
        voto = decisao.get("decisao")
        aprovador = decisao.get("aprovador", "")
        if pedido is None:
            rejeitar(decisao, "pedido desconhecido")
            continue
        if voto not in DECISOES:
            rejeitar(decisao, f"decisão inválida {voto!r} (use aprovado/recusado)")
            continue
        if pedido["status"] != "aguardando":
            rejeitar(decisao, f"pedido já encerrado ({pedido['status']})")
            continue
        etapas = fluxos[pedido["fluxo"]]["etapas"]
        etapa = etapas[pedido["etapa_atual"]]
        permitidos = list(etapa["aprovadores"])
        if _vencido(pedido, etapa, quando) and etapa.get("escalonar_para"):
            permitidos.append(etapa["escalonar_para"])
        if aprovador not in permitidos:
            rejeitar(decisao, f"{aprovador} não aprova a etapa '{etapa['nome']}'")
            continue
        if any(v["aprovador"] == aprovador for v in pedido["votos"]):
            rejeitar(decisao, f"{aprovador} já votou nesta etapa")
            continue
        pedido["votos"].append({"aprovador": aprovador, "decisao": voto,
                                "quando": _fmt(quando),
                                "comentario": decisao.get("comentario", "")})
        registrar(quando, "voto", pid,
                  f"{aprovador} {voto} na etapa '{etapa['nome']}'"
                  + (f" — {decisao['comentario']}" if decisao.get("comentario") else ""))
        aprovacoes = sum(1 for v in pedido["votos"] if v["decisao"] == "aprovado")
        recusas = sum(1 for v in pedido["votos"] if v["decisao"] == "recusado")
        if recusas >= etapa.get("recusas_para_rejeitar", 1):
            pedido["status"] = "recusado"
            pedido["encerrado_em"] = _fmt(quando)
            registrar(quando, "pedido_recusado", pid,
                      f"recusado na etapa '{etapa['nome']}' ({recusas} recusa(s))")
        elif aprovacoes >= etapa.get("quorum", 1):
            pedido["historico"].append({
                "etapa": etapa["nome"], "votos": pedido["votos"],
                "concluida_em": _fmt(quando)})
            registrar(quando, "etapa_concluida", pid,
                      f"etapa '{etapa['nome']}' aprovada ({aprovacoes}/"
                      f"{etapa.get('quorum', 1)} do quórum)")
            pedido["votos"] = []
            if pedido["etapa_atual"] + 1 >= len(etapas):
                pedido["status"] = "aprovado"
                pedido["encerrado_em"] = _fmt(quando)
                registrar(quando, "pedido_aprovado", pid,
                          f"todas as {len(etapas)} etapa(s) aprovadas")
            else:
                pedido["etapa_atual"] += 1
                pedido["entrada_etapa"] = quando

    saida_pedidos = []
    for pid in ordem:
        pedido = pedidos[pid]
        etapas = fluxos[pedido["fluxo"]]["etapas"]
        item = {k: pedido[k] for k in
                ("id", "fluxo", "titulo", "solicitante", "valor", "criado_em",
                 "status", "encerrado_em", "historico")}
        if pedido["status"] == "aguardando":
            etapa = etapas[pedido["etapa_atual"]]
            vencido = _vencido(pedido, etapa, referencia)
            votaram = {v["aprovador"] for v in pedido["votos"]}
            faltam = [a for a in etapa["aprovadores"] if a not in votaram]
            if vencido and etapa.get("escalonar_para") \
                    and etapa["escalonar_para"] not in votaram:
                faltam.append(etapa["escalonar_para"] + " (escalonamento)")
            item.update({
                "etapa_atual": etapa["nome"],
                "etapa_numero": pedido["etapa_atual"] + 1,
                "total_etapas": len(etapas),
                "quorum": etapa.get("quorum", 1),
                "aprovacoes": sum(1 for v in pedido["votos"]
                                  if v["decisao"] == "aprovado"),
                "votos": pedido["votos"], "faltam": faltam,
                "prazo": _fmt(_prazo(pedido, etapa)) if etapa.get("prazo_horas") else None,
                "vencido": vencido,
                "escalonado_para": etapa.get("escalonar_para") if vencido else None,
            })
            if vencido:
                registrar(referencia, "escalonamento", pid,
                          f"prazo da etapa '{etapa['nome']}' vencido; "
                          f"escalonado para {etapa.get('escalonar_para', '—')}")
        else:
            item.update({"etapa_atual": None, "votos": pedido["votos"],
                         "faltam": [], "vencido": False})
        saida_pedidos.append(item)

    valida, erro = verificar_trilha(trilha)
    resumo = {
        "total": len(saida_pedidos),
        "aprovados": sum(1 for p in saida_pedidos if p["status"] == "aprovado"),
        "recusados": sum(1 for p in saida_pedidos if p["status"] == "recusado"),
        "aguardando": sum(1 for p in saida_pedidos if p["status"] == "aguardando"),
        "vencidos": sum(1 for p in saida_pedidos if p["vencido"]),
        "decisoes_rejeitadas": len(rejeitadas),
        "registros_trilha": len(trilha),
    }
    return {"agora": _fmt(referencia), "resumo": resumo, "pedidos": saida_pedidos,
            "rejeitadas": rejeitadas, "trilha": trilha,
            "cadeia_valida": valida, "cadeia_erro_seq": erro}


def _prazo(pedido, etapa):
    return pedido["entrada_etapa"] + timedelta(hours=etapa.get("prazo_horas", 0))


def _vencido(pedido, etapa, momento):
    return bool(etapa.get("prazo_horas")) and momento > _prazo(pedido, etapa)


# --------------------------------------------------------------------- demo
DEMO = {
    "agora": "2026-12-15T12:00",
    "fluxos": [
        {"id": "compras", "nome": "Compras acima de R$ 5 mil", "etapas": [
            {"nome": "Gestor direto", "aprovadores": ["Marina", "Paulo"],
             "quorum": 1, "prazo_horas": 24, "escalonar_para": "Diretoria"},
            {"nome": "Financeiro", "aprovadores": ["Rui", "Sofia", "Téo"],
             "quorum": 2, "prazo_horas": 48, "escalonar_para": "Diretoria"}]},
        {"id": "ferias", "nome": "Férias e folgas", "etapas": [
            {"nome": "Gestor direto", "aprovadores": ["Marina"],
             "quorum": 1, "prazo_horas": 72, "escalonar_para": "RH"}]},
        {"id": "contratos", "nome": "Contratos", "etapas": [
            {"nome": "Jurídico", "aprovadores": ["Lia", "Otávio"],
             "quorum": 2, "prazo_horas": 24, "escalonar_para": "Diretoria"},
            {"nome": "Assinatura da diretoria", "aprovadores": ["Diretoria"],
             "quorum": 1, "prazo_horas": 24, "escalonar_para": "Conselho"}]},
    ],
    "pedidos": [
        {"id": "p1", "fluxo": "compras", "titulo": "Notebook para a equipe de campo",
         "solicitante": "Ana", "valor": 8400, "criado_em": "2026-12-14T09:00"},
        {"id": "p2", "fluxo": "ferias", "titulo": "Férias de janeiro (15 dias)",
         "solicitante": "Bruno", "criado_em": "2026-12-15T08:30"},
        {"id": "p3", "fluxo": "compras", "titulo": "Cadeira gamer para o escritório",
         "solicitante": "Caio", "valor": 6200, "criado_em": "2026-12-14T10:00"},
        {"id": "p4", "fluxo": "contratos", "titulo": "Contrato de manutenção predial",
         "solicitante": "Duda", "criado_em": "2026-12-13T09:00"},
        {"id": "p5", "fluxo": "compras", "titulo": "Servidor de backup local",
         "solicitante": "Ana", "valor": 15900, "criado_em": "2026-12-15T09:00"},
    ],
    "decisoes": [
        {"pedido": "p1", "aprovador": "Marina", "decisao": "aprovado",
         "quando": "2026-12-14T11:00", "comentario": "dentro do orçamento"},
        {"pedido": "p1", "aprovador": "Rui", "decisao": "aprovado",
         "quando": "2026-12-14T15:00"},
        {"pedido": "p1", "aprovador": "Sofia", "decisao": "aprovado",
         "quando": "2026-12-14T16:30"},
        {"pedido": "p3", "aprovador": "Paulo", "decisao": "recusado",
         "quando": "2026-12-14T13:00", "comentario": "fora da política de compras"},
        {"pedido": "p4", "aprovador": "Lia", "decisao": "aprovado",
         "quando": "2026-12-13T14:00"},
        {"pedido": "p5", "aprovador": "Marina", "decisao": "aprovado",
         "quando": "2026-12-15T10:00"},
        {"pedido": "p5", "aprovador": "Rui", "decisao": "aprovado",
         "quando": "2026-12-15T11:00"},
        {"pedido": "p2", "aprovador": "Caio", "decisao": "aprovado",
         "quando": "2026-12-15T09:00"},
    ],
}


def demo():
    resultado = avaliar(DEMO)
    resultado["simulacao"] = ("simulação local com dados fictícios fixos; "
                              "nenhuma aprovação real foi registrada")
    return resultado


def grafico_svg():
    resultado = demo()
    r = resultado["resumo"]
    linhas = [("aprovados", r["aprovados"], "#2e7d4f"),
              ("recusados", r["recusados"], "#b03a2e"),
              ("aguardando", r["aguardando"], "#c9932b"),
              ("vencidos/escalonados", r["vencidos"], "#6b4e8e"),
              ("decisões rejeitadas", r["decisoes_rejeitadas"], "#7a6a53")]
    maior = max(v for _, v, _ in linhas) or 1
    barras = ""
    y = 108
    for nome, valor, cor in linhas:
        largura = 400 * valor // maior
        barras += (f'<text x="40" y="{y + 16}" font-size="15" fill="#3a2e22">{nome}</text>\n'
                   f'<rect x="240" y="{y}" width="{largura}" height="22" rx="4" fill="{cor}"/>\n'
                   f'<text x="{252 + largura}" y="{y + 16}" font-size="15" '
                   f'fill="#3a2e22">{valor}</text>\n')
        y += 38
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="720" height="400" '
        'viewBox="0 0 720 400" font-family="Georgia, serif">\n'
        '<rect width="720" height="400" fill="#f3e9d2"/>\n'
        '<text x="40" y="46" font-size="24" fill="#3a2e22">ARA 642 — Aprovador de Fluxos</text>\n'
        f'<text x="40" y="74" font-size="15" fill="#7a6a53">demo local: {r["total"]} pedidos · '
        f'{r["registros_trilha"]} registros na trilha · cadeia de hashes '
        f'{"válida" if resultado["cadeia_valida"] else "QUEBRADA"}</text>\n'
        f'{barras}'
        '<g transform="rotate(-8 600 330)"><rect x="520" y="306" width="160" height="48" '
        'rx="6" fill="none" stroke="#2e7d4f" stroke-width="4"/>'
        '<text x="600" y="337" font-size="20" fill="#2e7d4f" text-anchor="middle" '
        'font-weight="bold">APROVADO</text></g>\n'
        '</svg>\n')
