import copy
import json
import sys
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from aprovador_fluxos import core
from aprovador_fluxos.cli import main as cli_main
from aprovador_fluxos.server import fazer_handler


def pedido(resultado, pid):
    return next(p for p in resultado["pedidos"] if p["id"] == pid)


class TestDemo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = core.demo()

    def test_resumo(self):
        self.assertEqual(self.r["resumo"], {
            "total": 5, "aprovados": 1, "recusados": 1, "aguardando": 3,
            "vencidos": 1, "decisoes_rejeitadas": 1, "registros_trilha": 19})

    def test_aprovado_duas_etapas(self):
        p1 = pedido(self.r, "p1")
        self.assertEqual(p1["status"], "aprovado")
        self.assertEqual([h["etapa"] for h in p1["historico"]],
                         ["Gestor direto", "Financeiro"])
        self.assertEqual(len(p1["historico"][1]["votos"]), 2)  # quórum 2

    def test_recusado_na_primeira_etapa(self):
        p3 = pedido(self.r, "p3")
        self.assertEqual(p3["status"], "recusado")
        self.assertEqual(p3["historico"], [])

    def test_aguardando_quorum(self):
        p5 = pedido(self.r, "p5")
        self.assertEqual((p5["etapa_atual"], p5["aprovacoes"], p5["quorum"]),
                         ("Financeiro", 1, 2))
        self.assertEqual(p5["faltam"], ["Sofia", "Téo"])
        self.assertFalse(p5["vencido"])

    def test_vencido_escalonado(self):
        p4 = pedido(self.r, "p4")
        self.assertTrue(p4["vencido"])
        self.assertEqual(p4["escalonado_para"], "Diretoria")
        self.assertIn("Diretoria (escalonamento)", p4["faltam"])
        eventos = [t["evento"] for t in self.r["trilha"]]
        self.assertIn("escalonamento", eventos)

    def test_decisao_de_quem_nao_aprova_rejeitada(self):
        self.assertEqual(len(self.r["rejeitadas"]), 1)
        self.assertIn("não aprova", self.r["rejeitadas"][0]["motivo"])
        self.assertEqual(pedido(self.r, "p2")["status"], "aguardando")

    def test_cadeia_valida_e_deterministica(self):
        self.assertTrue(self.r["cadeia_valida"])
        self.assertEqual(core.demo(), self.r)

    def test_grafico_deterministico(self):
        svg = core.grafico_svg()
        self.assertEqual(svg, core.grafico_svg())
        self.assertIn("APROVADO", svg)
        self.assertIn("cadeia de hashes válida", svg)


class TestRegras(unittest.TestCase):
    def base(self, decisoes, agora="2026-12-15T12:00", **etapa_extra):
        etapa = {"nome": "Chefia", "aprovadores": ["A", "B", "C"], "quorum": 2,
                 "prazo_horas": 24, "escalonar_para": "Diretoria", **etapa_extra}
        return {"agora": agora,
                "fluxos": [{"id": "f", "nome": "F", "etapas": [etapa]}],
                "pedidos": [{"id": "x", "fluxo": "f", "titulo": "X",
                             "solicitante": "S", "criado_em": "2026-12-15T08:00"}],
                "decisoes": decisoes}

    def voto(self, quem, decisao="aprovado", quando="2026-12-15T09:00"):
        return {"pedido": "x", "aprovador": quem, "decisao": decisao, "quando": quando}

    def test_quorum_exato(self):
        r = core.avaliar(self.base([self.voto("A")]))
        self.assertEqual(pedido(r, "x")["status"], "aguardando")
        r = core.avaliar(self.base([self.voto("A"), self.voto("B", quando="2026-12-15T10:00")]))
        self.assertEqual(pedido(r, "x")["status"], "aprovado")

    def test_voto_repetido_rejeitado(self):
        r = core.avaliar(self.base([self.voto("A"), self.voto("A", quando="2026-12-15T10:00")]))
        self.assertEqual(r["resumo"]["decisoes_rejeitadas"], 1)
        self.assertIn("já votou", r["rejeitadas"][0]["motivo"])

    def test_voto_apos_encerramento_rejeitado(self):
        r = core.avaliar(self.base([self.voto("A"), self.voto("B", quando="2026-12-15T10:00"),
                                    self.voto("C", quando="2026-12-15T11:00")]))
        self.assertIn("já encerrado", r["rejeitadas"][0]["motivo"])

    def test_recusas_para_rejeitar_configuravel(self):
        dados = self.base([self.voto("A", "recusado")], recusas_para_rejeitar=2)
        self.assertEqual(pedido(core.avaliar(dados), "x")["status"], "aguardando")
        dados["decisoes"].append(self.voto("B", "recusado", "2026-12-15T10:00"))
        self.assertEqual(pedido(core.avaliar(dados), "x")["status"], "recusado")

    def test_escalonado_pode_votar_apos_prazo(self):
        # prazo 24h a partir de 15/12 08:00; voto da Diretoria em 17/12 vale
        r = core.avaliar(self.base(
            [self.voto("Diretoria", quando="2026-12-17T09:00"),
             self.voto("A", quando="2026-12-17T10:00")], agora="2026-12-17T12:00"))
        self.assertEqual(pedido(r, "x")["status"], "aprovado")

    def test_escalonado_nao_vota_antes_do_prazo(self):
        r = core.avaliar(self.base([self.voto("Diretoria")]))
        self.assertEqual(r["resumo"]["decisoes_rejeitadas"], 1)

    def test_prazo_exato_nao_vence(self):
        r = core.avaliar(self.base([], agora="2026-12-16T08:00"))
        self.assertFalse(pedido(r, "x")["vencido"])

    def test_erros_de_entrada(self):
        with self.assertRaises(core.ErroFluxo):
            core.avaliar({"fluxos": [], "agora": "2026-12-15T12:00"})
        with self.assertRaises(core.ErroFluxo):  # quórum maior que aprovadores
            core.avaliar(self.base([], quorum=9))
        dados = self.base([])
        dados["pedidos"][0]["fluxo"] = "inexistente"
        with self.assertRaises(core.ErroFluxo):
            core.avaliar(dados)
        with self.assertRaises(core.ErroFluxo):  # sem agora
            dados = self.base([])
            del dados["agora"]
            core.avaliar(dados)


class TestTrilha(unittest.TestCase):
    def test_adulteracao_quebra_cadeia(self):
        trilha = copy.deepcopy(core.demo()["trilha"])
        trilha[3]["detalhe"] = "voto forjado"
        valida, seq = core.verificar_trilha(trilha)
        self.assertFalse(valida)
        self.assertEqual(seq, 4)

    def test_remocao_quebra_cadeia(self):
        trilha = copy.deepcopy(core.demo()["trilha"])
        del trilha[2]
        self.assertFalse(core.verificar_trilha(trilha)[0])

    def test_trilha_vazia_valida(self):
        self.assertEqual(core.verificar_trilha([]), (True, None))


class TestCliEServidor(unittest.TestCase):
    def test_cli_demo_e_version(self):
        self.assertEqual(cli_main(["--version"]), 0)
        self.assertEqual(cli_main(["demo"]), 0)
        self.assertEqual(cli_main(["comando-que-nao-existe"]), 2)

    def test_cli_avaliar_exemplo_e_verificar(self):
        raiz = Path(__file__).resolve().parents[1]
        self.assertEqual(cli_main(["avaliar", str(raiz / "exemplo" / "fluxos.json")]), 0)
        self.assertEqual(cli_main(["trilha", str(raiz / "exemplo" / "fluxos.json")]), 0)

    def test_servidor(self):
        servidor = ThreadingHTTPServer(("127.0.0.1", 0), fazer_handler())
        porta = servidor.server_address[1]
        fio = threading.Thread(target=servidor.serve_forever, daemon=True)
        fio.start()
        try:
            def pegar(caminho):
                with urllib.request.urlopen(
                        f"http://127.0.0.1:{porta}{caminho}", timeout=5) as resp:
                    return resp.status, resp.read().decode("utf-8")

            status, corpo = pegar("/api/health")
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(corpo),
                             {"ok": True, "agente": "ara642", "porta": 6420})
            status, corpo = pegar("/api/demo")
            self.assertEqual(json.loads(corpo)["resumo"]["total"], 5)
            status, corpo = pegar("/")
            self.assertIn("ALMOFADA DE TINTA", corpo)
            self.assertIn("APROVADO", corpo)
            pedido_http = urllib.request.Request(
                f"http://127.0.0.1:{porta}/api/avaliar",
                data=json.dumps(core.DEMO).encode("utf-8"),
                headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(pedido_http, timeout=5) as resp:
                resultado = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(resultado["cadeia_valida"])
            ruim = urllib.request.Request(
                f"http://127.0.0.1:{porta}/api/avaliar", data=b"{}",
                headers={"Content-Type": "application/json"}, method="POST")
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(ruim, timeout=5)
            self.assertEqual(ctx.exception.code, 400)
        finally:
            servidor.shutdown()


if __name__ == "__main__":
    unittest.main()
