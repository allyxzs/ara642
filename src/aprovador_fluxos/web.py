"""Interface-objeto: mesa de despacho com papéis, carimbos e almofada de tinta."""

PAGINA = r"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ARA 642 — Aprovador de Fluxos</title>
<style>
*{box-sizing:border-box}body{margin:0;font-family:Georgia,'Times New Roman',serif;color:#3a2e22;
background:repeating-linear-gradient(90deg,#8a5a33 0 118px,#7d512c 118px 122px);min-height:100vh}
header{text-align:center;color:#fdf3da;padding:20px 10px 2px;text-shadow:0 2px 3px #0007}
h1{margin:0;font-size:34px;letter-spacing:1px}.sub{font-style:italic;margin:4px 0 0;color:#f0ddba}
.mesa{max-width:1080px;margin:14px auto;padding:0 14px 36px}
.almofada{display:flex;gap:18px;justify-content:center;align-items:flex-end;margin:6px 0 16px;flex-wrap:wrap}
.tinta{background:#2b2b33;border:4px solid #17171c;border-radius:10px;padding:8px 22px;color:#cfd2e0;
font-size:13px;letter-spacing:2px;box-shadow:inset 0 0 18px #000}
.carimbo{cursor:pointer;border:0;background:none;font:inherit;text-align:center}
.carimbo .cabo{width:26px;height:34px;margin:0 auto;background:linear-gradient(#b07a45,#7d512c);
border-radius:13px 13px 4px 4px;box-shadow:0 3px 5px #0006}
.carimbo .base{margin-top:2px;padding:5px 14px;border-radius:4px;font-weight:bold;letter-spacing:2px;
background:#efe3c2;border:3px solid currentColor;box-shadow:0 4px 7px #0006;transition:transform .12s}
.carimbo:hover .base{transform:translateY(3px) rotate(-2deg)}
.carimbo:active .base{transform:translateY(7px) scale(.97)}
.verde{color:#2e7d4f}.vermelho{color:#b03a2e}
.papeis{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:18px}
.papel{position:relative;background:linear-gradient(#fffdf4,#f7efda);border-radius:3px;
padding:16px 18px 14px;box-shadow:0 8px 16px #0007;min-height:190px}
.papel:nth-child(odd){transform:rotate(-.7deg)}.papel:nth-child(even){transform:rotate(.6deg)}
.papel h3{margin:0 0 4px;font-size:17px}.quem{font-size:13px;color:#7a6a53;font-style:italic}
.linha{border-bottom:1px dashed #c9b48a;padding:5px 0;font-size:14px}
.selo{position:absolute;right:12px;bottom:14px;padding:4px 12px;border:4px solid currentColor;
border-radius:6px;font-weight:bold;letter-spacing:2px;font-size:19px;transform:rotate(-9deg);
opacity:.88;mix-blend-mode:multiply}
.selo.aprovado{color:#2e7d4f}.selo.recusado{color:#b03a2e}.selo.aguardando{color:#c9932b;font-size:15px}
.vencido{color:#b03a2e;font-weight:bold}
.painel{background:#f7efda;border:3px solid #5d3b18;border-radius:12px;padding:16px;margin-top:20px;
box-shadow:0 8px 18px #0006}
textarea{width:100%;min-height:150px;font-family:ui-monospace,monospace;font-size:12px;
border:2px solid #8a5a33;border-radius:8px;background:#fffdf4;padding:8px}
button.enviar{background:#2e7d4f;color:#fff;border:0;border-radius:8px;padding:9px 18px;font:inherit;cursor:pointer}
.nota{font-size:13px;color:#5d4c36;font-style:italic}
code{font-family:ui-monospace,monospace;font-size:12px}
#trilha{font-size:13px;max-height:220px;overflow:auto}
</style></head><body>
<header><h1>Aprovador de Fluxos</h1>
<p class="sub">ARA 642 · aprovações com um clique e trilha de auditoria — mesa de despacho local, 127.0.0.1:6420</p></header>
<div class="mesa">
<div class="almofada">
  <button class="carimbo verde" onclick="carimbar('aprovado')" title="Carimbar o pedido selecionado">
    <div class="cabo"></div><div class="base">APROVADO</div></button>
  <div class="tinta">ALMOFADA DE TINTA</div>
  <button class="carimbo vermelho" onclick="carimbar('recusado')" title="Carimbar o pedido selecionado">
    <div class="cabo"></div><div class="base">RECUSADO</div></button>
</div>
<p class="nota" style="color:#f0ddba;text-align:center" id="placar">carregando a pilha de papéis da demo…</p>
<section class="papeis" id="papeis"></section>
<section class="painel">
<h2 style="margin-top:0">Despachar outro lote</h2>
<p class="nota">Cole o JSON com <code>fluxos</code>, <code>pedidos</code>, <code>decisoes</code> e
<code>agora</code>. Quem aprova o quê, quórum, prazo e escalonamento são avaliados aqui mesmo;
nada sai da máquina. Clicar num carimbo acima adiciona a decisão do primeiro aprovador que
falta no primeiro pedido aguardando e reavalia.</p>
<textarea id="entrada" spellcheck="false"></textarea>
<p><button class="enviar" onclick="avaliar()">Avaliar na mesa</button>
<span class="nota" id="erro"></span></p>
<h3>Trilha de auditoria (hash encadeado)</h3>
<div id="trilha"></div>
</section>
</div>
<script>
let dados=null;
function selo(p){const t=p.status==='aprovado'?'APROVADO':p.status==='recusado'?'RECUSADO':'AGUARDANDO';
 return `<div class="selo ${p.status}">${t}</div>`}
function mostrar(r){
 const s=r.resumo;
 document.getElementById('placar').textContent=
  `${s.total} pedidos na mesa · ${s.aprovados} aprovados · ${s.recusados} recusados · `+
  `${s.aguardando} aguardando · ${s.vencidos} vencidos/escalonados · `+
  `cadeia de auditoria ${r.cadeia_valida?'válida ✓':'QUEBRADA ✗'} (${s.registros_trilha} registros)`;
 document.getElementById('papeis').innerHTML=r.pedidos.map(p=>`
  <article class="papel"><h3>${p.titulo}</h3>
  <div class="quem">solicitante ${p.solicitante} · fluxo ${p.fluxo}${p.valor?' · R$ '+p.valor:''}</div>
  ${p.status==='aguardando'
    ?`<div class="linha">etapa ${p.etapa_numero}/${p.total_etapas}: <b>${p.etapa_atual}</b>
      (${p.aprovacoes}/${p.quorum} do quórum)</div>
      <div class="linha">falta: ${p.faltam.join(', ')||'—'}</div>
      <div class="linha">prazo: ${p.prazo||'sem prazo'}${p.vencido?
        ` <span class="vencido">VENCIDO → escalonado para ${p.escalonado_para}</span>`:''}</div>`
    :`<div class="linha">encerrado em ${p.encerrado_em}</div>
      <div class="linha">${p.historico.map(h=>h.etapa+' ✓').join(' · ')||'sem etapas concluídas'}</div>`}
  ${selo(p)}</article>`).join('');
 document.getElementById('trilha').innerHTML=r.trilha.map(t=>
  `<div class="linha">#${t.seq} ${t.quando} · <b>${t.evento}</b> · ${t.detalhe}
   <code title="${t.hash}">${t.hash.slice(0,12)}…</code></div>`).join('');
}
async function avaliar(){
 document.getElementById('erro').textContent='';
 try{dados=JSON.parse(document.getElementById('entrada').value);
  const resp=await fetch('/api/avaliar',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify(dados)});
  const r=await resp.json();
  if(!resp.ok)throw new Error(r.erro||resp.status);
  mostrar(r);
 }catch(e){document.getElementById('erro').textContent='erro: '+e.message}
}
async function carimbar(decisao){
 if(!dados)return;
 const resp=await fetch('/api/avaliar',{method:'POST',body:JSON.stringify(dados)});
 const r=await resp.json();
 const alvo=r.pedidos.find(p=>p.status==='aguardando'&&p.faltam.length);
 if(!alvo){document.getElementById('erro').textContent='nenhum pedido aguardando na mesa';return}
 const aprovador=alvo.faltam[0].replace(' (escalonamento)','');
 dados.decisoes=dados.decisoes||[];
 dados.decisoes.push({pedido:alvo.id,aprovador,decisao,quando:dados.agora,
  comentario:'carimbado na mesa de despacho'});
 document.getElementById('entrada').value=JSON.stringify(dados,null,1);
 avaliar();
}
fetch('/api/demo').then(r=>r.json()).then(r=>{mostrar(r)});
fetch('/api/exemplo').then(r=>r.json()).then(d=>{dados=d;
 document.getElementById('entrada').value=JSON.stringify(d,null,1)});
</script></body></html>
"""
