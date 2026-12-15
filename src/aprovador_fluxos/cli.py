import argparse
import json
import sys
from pathlib import Path

from . import core
from .server import servir

AJUDA = """ARA 642 Aprovador de Fluxos — aprovações com um clique e trilha de auditoria.

Uso: ara642 <comando> [opções]

Comandos:
  demo                          demonstração offline (simulação local rotulada)
  avaliar ARQUIVO.json [--agora AAAA-MM-DDTHH:MM]
                                avalia fluxos/pedidos/decisões do arquivo (JSON)
  trilha ARQUIVO.json           só a trilha de auditoria, um registro por linha
  verificar RESULTADO.json      confere a cadeia de hashes de um resultado salvo
  grafico [ARQUIVO]             gera assets/grafico.svg (ou o caminho dado)
  serve [--porta N]             mesa de despacho em 127.0.0.1:6420
  --version / --help

Tudo local: nenhuma rede, nenhuma conta. O instante de referência
("agora") vem do arquivo ou de --agora, para a avaliação ser repetível.
"""


def _ler_json(caminho):
    try:
        return json.loads(Path(caminho).read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise core.ErroFluxo(f"JSON inválido em {caminho}: {e}")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("help", "-h", "--help"):
        print(AJUDA)
        return 0
    if argv[0] in ("--version", "version"):
        print(f"ara642 {core.VERSAO}")
        return 0
    comando, resto = argv[0], argv[1:]
    p = argparse.ArgumentParser(prog=f"ara642 {comando}")
    try:
        if comando == "demo":
            print(json.dumps(core.demo(), ensure_ascii=False, indent=2))
        elif comando in ("avaliar", "trilha"):
            p.add_argument("arquivo")
            p.add_argument("--agora")
            a = p.parse_args(resto)
            resultado = core.avaliar(_ler_json(a.arquivo), agora=a.agora)
            if comando == "avaliar":
                print(json.dumps(resultado, ensure_ascii=False, indent=2))
            else:
                for t in resultado["trilha"]:
                    print(f"#{t['seq']:>3} {t['quando']} {t['evento']:<18} "
                          f"{t['pedido']} · {t['detalhe']} · hash {t['hash'][:12]}…")
                print(f"cadeia {'válida' if resultado['cadeia_valida'] else 'QUEBRADA'} "
                      f"({len(resultado['trilha'])} registros)")
        elif comando == "verificar":
            p.add_argument("arquivo")
            a = p.parse_args(resto)
            dados = _ler_json(a.arquivo)
            trilha = dados.get("trilha") if isinstance(dados, dict) else None
            if not isinstance(trilha, list):
                raise core.ErroFluxo("o arquivo não tem uma 'trilha' para verificar")
            valida, seq = core.verificar_trilha(trilha)
            if valida:
                print(f"cadeia válida: {len(trilha)} registros íntegros")
            else:
                print(f"cadeia QUEBRADA no registro #{seq} (adulteração ou lacuna)")
                return 1
        elif comando == "grafico":
            p.add_argument("arquivo", nargs="?", default="assets/grafico.svg")
            a = p.parse_args(resto)
            destino = Path(a.arquivo)
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(core.grafico_svg(), encoding="utf-8")
            print(f"gráfico em {destino}")
        elif comando == "serve":
            p.add_argument("--porta", type=int, default=6420)
            a = p.parse_args(resto)
            servir(a.porta)
        else:
            print(f"comando desconhecido: {comando}\n\n{AJUDA}", file=sys.stderr)
            return 2
    except (core.ErroFluxo, OSError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    return 0
