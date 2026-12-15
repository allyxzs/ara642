# ARA 642 — Aprovador de Fluxos

![Demonstração do ARA 642](assets/demo.gif)

<img src="assets/logo.svg" width="96" alt="Logo: carimbo APROVADO sobre um papel na mesa de despacho">

**Aprovações com um clique e trilha de auditoria — a mesa de despacho
com carimbos, almofada de tinta e papéis, sem sair da sua máquina.**

O ARA 642 organiza fluxos de aprovação locais multi-etapa: cada etapa
diz quem aprova o quê, qual é o quórum, qual é o prazo e para quem
escalona quando o prazo vence. As decisões são avaliadas na hora e
toda movimentação entra numa trilha de auditoria com hash SHA-256
encadeado — adulterar um registro antigo quebra a cadeia e o comando
`verificar` aponta onde. É uma ferramenta local e determinística em
Python, só com a biblioteca padrão: nenhuma dependência, nenhuma rede,
nenhuma conta.

## O que ele faz

- **Fluxos multi-etapa** — compras, férias, contratos: o pedido só
  avança quando a etapa atinge o quórum de aprovações.
- **Quem aprova o quê** — voto de quem não está na etapa, voto
  repetido e voto após o encerramento são rejeitados com o motivo,
  e a rejeição também entra na trilha.
- **Quórum e recusas configuráveis** — `quorum` por etapa e
  `recusas_para_rejeitar` (padrão: uma recusa encerra o pedido).
- **Prazo e escalonamento** — etapa vencida marca o pedido, mostra
  quem falta e libera o voto de `escalonar_para`.
- **Trilha de auditoria verificável** — cada registro carrega o hash
  do anterior; `verificar` recomputa a cadeia de um resultado salvo.
- **Determinístico** — o instante de referência (`agora`) vem do
  arquivo ou de `--agora`; avaliar duas vezes dá o mesmo resultado,
  byte a byte.

## Formato de entrada (JSON)

```json
{
  "agora": "2026-12-15T12:00",
  "fluxos": [{"id": "compras", "nome": "Compras acima de R$ 5 mil", "etapas": [
    {"nome": "Gestor direto", "aprovadores": ["Marina", "Paulo"],
     "quorum": 1, "prazo_horas": 24, "escalonar_para": "Diretoria"},
    {"nome": "Financeiro", "aprovadores": ["Rui", "Sofia", "Téo"],
     "quorum": 2, "prazo_horas": 48, "escalonar_para": "Diretoria"}]}],
  "pedidos": [{"id": "p1", "fluxo": "compras",
               "titulo": "Notebook para a equipe de campo",
               "solicitante": "Ana", "valor": 8400,
               "criado_em": "2026-12-14T09:00"}],
  "decisoes": [{"pedido": "p1", "aprovador": "Marina",
                "decisao": "aprovado", "quando": "2026-12-14T11:00",
                "comentario": "dentro do orçamento"}]
}
```

Veja o arquivo completo em `exemplo/fluxos.json` (3 fluxos, 5 pedidos,
8 decisões).

## Demonstração (valores conferidos)

```console
$ ./bin/ara642 demo
```

A demo embutida (simulação local com dados fictícios fixos, referência
2026-12-15T12:00) resulta em **5 pedidos**: **1 aprovado** (o notebook,
que passou pelo gestor e pelo quórum de 2 do Financeiro), **1 recusado**
(a cadeira gamer), **3 aguardando** — entre eles o contrato predial,
**vencido** no Jurídico (1 de 2 votos) e **escalonado para a
Diretoria** — e **1 decisão rejeitada** (voto de quem não aprova
férias). A trilha fecha com **19 registros** e a **cadeia de hashes
válida**.

![Interface: mesa de despacho com carimbos e almofada de tinta](assets/print.png)

![Gráfico da demo](assets/grafico.svg)

## Como rodar

Pré-requisito: Python 3.10+. Sem dependências externas.

```bash
./bin/ara642 demo                                   # simulação local offline
./bin/ara642 avaliar exemplo/fluxos.json            # estado completo em JSON
./bin/ara642 avaliar exemplo/fluxos.json --agora 2026-12-20T12:00
./bin/ara642 trilha exemplo/fluxos.json             # trilha de auditoria legível
./bin/ara642 avaliar exemplo/fluxos.json > resultado.json
./bin/ara642 verificar resultado.json               # confere a cadeia de hashes
./bin/ara642 grafico                                # regenera assets/grafico.svg
./bin/ara642 serve                                  # http://127.0.0.1:6420
./bin/ara642 --version
```

## Interface web

`./bin/ara642 serve` sobe a mesa de despacho em
**http://127.0.0.1:6420** (somente localhost): os pedidos viram papéis
sobre a madeira, com o carimbo APROVADO/RECUSADO/AGUARDANDO já
estampado, etapa, quórum, quem falta e prazo. Clicar nos carimbos ao
lado da almofada de tinta registra a decisão do primeiro aprovador que
falta no primeiro pedido aguardando e reavalia a mesa na hora; o JSON
também pode ser editado e avaliado manualmente, com a trilha logo
abaixo.

API JSON local:

| Rota | O que devolve |
|---|---|
| `GET /api/health` | `{"ok":true,"agente":"ara642","porta":6420}` |
| `GET /api/demo` | a avaliação da demo (simulação local) |
| `GET /api/exemplo` | o JSON de entrada da demo, para editar |
| `POST /api/avaliar` | corpo JSON de fluxos/pedidos/decisões → estado + trilha |

## Testes

```bash
make test    # unittest: quórum, recusas, prazos, escalonamento, cadeia, servidor
make check   # testes + grafico byte a byte
```

## Privacidade

Local e privado por construção: o JSON é lido do seu disco, a
interface escuta só em `127.0.0.1` e não há nenhum caminho de rede no
código. Sem contas, sem telemetria, sem nuvem — as aprovações e a
trilha ficam na sua máquina.

## Licença

MIT — Copyright (c) 2026 allyxzs. Veja [LICENSE](LICENSE).
