// Funções comuns às páginas. Os dados são gerados pela rotina em scripts/atualizar.py.
const CHAT_URL = '';   // endereço do chat com IA generativa (veja chat/LEIA-ME.md). Vazio = assistente local.
const DONO = location.hostname.endsWith('.github.io') ? location.hostname.split('.')[0] : '';
const BASE = DONO ? `https://raw.githubusercontent.com/${DONO}/${location.pathname.split('/')[1]}/main/dados/` : 'dados/';
const semAcento = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[-']/g, ' ');
const nBR = x => Number(x).toLocaleString('pt-BR', {maximumFractionDigits: 1});
const dBR = s => s.slice(0, 10).split('-').reverse().join('/');
const pl = (n, um, varios) => `${nBR(n)} ${n === 1 ? um : varios}`;
const el = (tag, txt, cls) => { const e = document.createElement(tag); if (txt != null) e.textContent = txt; if (cls) e.className = cls; return e; };
const AGORA = fetch(BASE + 'agora.json', {cache: 'no-cache'}).then(r => r.ok ? r.json() : null).catch(() => null);
const atrasado = d => (Date.now() - Date.parse(d.ate + 'T00:00:00Z')) / 864e5 > 4;

function comparar(m) {
  if (m.media7 == null) return '';
  if (m.ref7 === 0 && m.media7 < 1) return 'É o habitual para esta época.';
  if (m.media7 < 1) return `A média histórica para estes dias é de ${nBR(m.media7)}.`;
  const r = m.ref7 / m.media7;
  return r >= 1.5 ? `É ${nBR(r)} vezes a média histórica para estes dias (${nBR(m.media7)}).`
    : r <= .67 ? `Está abaixo da média histórica para estes dias (${nBR(m.media7)}).`
    : `Está perto da média histórica para estes dias (${nBR(m.media7)}).`;
}

// ---------- consulta por município ----------
async function iniciarConsulta(sel, alvo) {
  const d = await AGORA;
  if (!d) { alvo.replaceChildren(el('p', 'Os dados por município ainda não foram carregados. Eles aparecem depois da primeira atualização automática. Enquanto isso, use o mapa acima ou o BDQueimadas, do INPE.')); sel.disabled = true; return; }
  const nomes = Object.keys(d.municipios).sort((a, b) => a.localeCompare(b, 'pt-BR'));
  sel.replaceChildren(...nomes.map(n => { const o = el('option', n); o.value = n; return o; }));
  const pedido = new URLSearchParams(location.search).get('m');
  sel.value = nomes.includes(pedido) ? pedido : 'Santarém';
  const mostrar = () => {
    const n = sel.value, m = d.municipios[n], f = [];
    if (atrasado(d)) f.push(el('p', `Atenção: a última atualização é de ${dBR(d.ate)}. Consulte o INPE para dados mais novos.`, 'warn'));
    const g = el('ul', null, 'stats');
    const cx = (v, t) => { const li = el('li'); li.append(el('b', v), t); g.append(li); };
    cx(pl(m.ref7, 'foco', 'focos'), `nos 7 dias até ${dBR(d.ate)}, pelo satélite de referência. ${comparar(m)}`);
    cx(pl(m.viirs3, 'detecção', 'detecções'), 'nos últimos 3 dias, por satélites mais detalhados. O mesmo fogo pode ser contado várias vezes.');
    if (m.pop) cx(nBR(m.pop), 'moradores no município (Censo 2022).');
    f.push(g);
    const mx = Math.max(1, ...m.serie), L = 600, A = 110, w = L / m.serie.length;
    const NS = 'http://www.w3.org/2000/svg', s = document.createElementNS(NS, 'svg');
    s.setAttribute('viewBox', `0 0 ${L} ${A + 22}`); s.setAttribute('role', 'img'); s.setAttribute('class', 'serie');
    s.setAttribute('aria-label', `Focos por dia em ${n}, de ${dBR(d.dias[0])} a ${dBR(d.ate)}. Maior valor: ${mx}.`);
    m.serie.forEach((v, i) => { const r = document.createElementNS(NS, 'rect'), h = v / mx * (A - 16), falta = d.faltam.includes(d.dias[i]);
      for (const [k, x] of Object.entries({x: i * w + 1.5, width: w - 3, y: falta ? 16 : A - Math.max(h, 1), height: falta ? A - 16 : Math.max(h, 1), fill: falta ? '#e4e1da' : '#d9622b'})) r.setAttribute(k, x);
      const t = document.createElementNS(NS, 'title'); t.textContent = `${dBR(d.dias[i])}: ${falta ? 'sem dado' : pl(v, 'foco', 'focos')}`; r.append(t); s.append(r); });
    [[0, d.dias[0], 'start'], [L, d.ate, 'end']].forEach(([x, t, a]) => { const e = document.createElementNS(NS, 'text'); e.setAttribute('x', x); e.setAttribute('y', A + 17); e.setAttribute('text-anchor', a); e.textContent = dBR(t).slice(0, 5); s.append(e); });
    const mt = document.createElementNS(NS, 'text'); mt.setAttribute('x', 0); mt.setAttribute('y', 11); mt.textContent = `Focos por dia (máximo: ${mx})`; s.append(mt);
    f.push(s, el('p', 'Um dia com zero não prova que não houve fogo: o satélite de referência passa poucas vezes, deixa faixas sem cobertura e não vê através de nuvens.', 'src'));
    if (d.tem_locais) {
      const p = m.perto; f.push(el('h3', `A até ${d.raio_km} km de uma detecção dos últimos 3 dias`));
      if (p.comunidade + p.escola + p.saude === 0) f.push(el('p', 'Nenhum local do OpenStreetMap neste raio. O mapa colaborativo é incompleto, principalmente na zona rural: isso não quer dizer que não haja gente perto do fogo.'));
      else {
        f.push(el('p', `${pl(p.comunidade, 'comunidade', 'comunidades')}, ${pl(p.escola, 'escola', 'escolas')} e ${pl(p.saude, 'unidade de saúde', 'unidades de saúde')}, entre os locais que estão no OpenStreetMap. O número real pode ser maior.`));
        const u = el('ul', null, 'plain'); m.lista.forEach(([t, nome, km]) => u.append(el('li', `${nome} (${{comunidade: 'comunidade', escola: 'escola', saude: 'saúde'}[t]}), a cerca de ${nBR(km)} km`))); f.push(u);
      }
    }
    if (m.prev7 != null) { f.push(el('h3', 'Estimativa experimental da rede neural'));
      f.push(el('p', m.prev7 === 0 ? 'Para os próximos 7 dias, a rede estima poucos focos ou nenhum pelo satélite de referência. Isso não significa ausência de risco.' : `Para os próximos 7 dias, a rede estima cerca de ${pl(m.prev7, 'foco', 'focos')} pelo satélite de referência. Não use este número para decidir se um lugar é seguro.`)); }
    if (m.sem_prev) f.push(el('h3', 'Estimativa da rede neural'), el('p', 'Não mostramos estimativa aqui. Nos testes, a rede errou demais em municípios com muito fogo, como este agora.'));
    alvo.replaceChildren(...f);
    if (location.protocol !== 'file:') history.replaceState(null, '', '?m=' + encodeURIComponent(n) + location.hash);
  };
  sel.addEventListener('change', mostrar); mostrar();
}

// ---------- quadro da rede neural ----------
async function mostrarRede(alvo) {
  const d = await AGORA, r = d && d.rede;
  if (!r) return;
  const nomes = Object.entries(r.metricas).sort((a, b) => a[1] - b[1]);
  const t = el('table'), h = el('tr'); h.append(el('th', 'Método'), el('th', 'Erro médio (focos por município em 7 dias)')); t.append(h);
  nomes.forEach(([n, v]) => { const l = el('tr'); l.append(el('td', n), el('td', v.toLocaleString('pt-BR', {minimumFractionDigits: 2, maximumFractionDigits: 2}))); t.append(l); });
  alvo.replaceChildren(el('p', r.aprovada ? `Em municípios com menos de ${r.limite} focos na semana, a rede errou menos que o melhor método simples. A estimativa aparece só para eles. Onde há mais fogo, ela não é confiável e não é mostrada.`
    : 'No teste, a rede não superou com segurança o melhor método simples, ou errou o total de focos por mais de 15%. Por isso a estimativa não é mostrada.'), t,
    el('p', `Teste com ${r.semanas_teste} semanas (${r.teste}) que não entraram no treino. Treinada em ${dBR(r.treinada_em)}.`, 'src'));
}

// ---------- assistente ----------
const RESPOSTAS = [
  [/(fogo|incendio|queimando|chama).*(agora|perto|casa|quintal|aqui|chegando)|socorro|emergencia|to cercad|nao consigo respirar|falta de ar/, 'Se há fogo agora, ligue 193 (Bombeiros). Se alguém tem falta de ar ou passa mal, ligue 192 (SAMU) ou vá ao serviço de saúde mais próximo. Afaste-se do fogo e da fumaça. Não espere resposta deste site.', 1],
  [/seguro|perigo|posso (ir|viajar|passar|voltar)/, 'Não posso dizer se um lugar é seguro. Nuvem, fumaça e mata fechada escondem o fogo dos satélites. Pergunte aos Bombeiros (193) ou à Defesa Civil (199).', 1],
  [/denunci|criminos|quem (botou|colocou|causou)|multa/, 'Para denunciar queimada ilegal, ligue para a Linha Verde do Ibama: 0800 061 8080. Fogo em andamento é com os Bombeiros: 193. Este site não aponta responsáveis.'],
  [/telefone|numero|ligar|contato|bombeiro/, 'Bombeiros: 193. SAMU: 192. Defesa Civil: 199. Denúncia ao Ibama: 0800 061 8080.'],
  [/fumaca|mascara|respira|saude|proteg|tosse|asma/, 'Use máscara ao sair, de preferência PFF2. Feche portas e janelas quando houver muita fumaça, evite exercício ao ar livre e beba água. Crianças, idosos, gestantes e pessoas com doença crônica devem ficar longe da fumaça. Com sintomas, procure a UBS ou a emergência.'],
  [/previs|proxim|amanha|semana que vem|rede neural|vai queimar/, 'A rede neural tenta estimar os focos dos próximos 7 dias. A estimativa só é publicada quando a rede vence métodos simples no teste, e nunca para municípios com muito fogo. O resultado do teste está na seção Rede neural. Não serve como alerta.'],
  [/resex|arapiuns|reserva extrativista/, 'Para a Resex Tapajós-Arapiuns, a estimativa preliminar é de cerca de 1.580 hectares queimados entre 1º de agosto e 23 de dezembro de 2026, com margem de 605 a 3.069. Os pontos foram lidos por IA e nenhuma pessoa conferiu ainda. O mapa deixa parte do fogo de fora.'],
  [/diferenca|o que e (um )?foco|foco de calor|area queimada|cicatriz|hectare/, 'Foco é um ponto onde o satélite detectou calor. Não informa o tamanho do fogo. Área queimada é o contorno do que queimou, medido em hectares, com imagens de antes e depois.'],
  [/fonte|dado|satelite|de onde/, 'Os focos vêm do INPE e da NASA. A área queimada por município vem do Monitor do Fogo, do MapBiomas. A população vem do Censo 2022, e os locais próximos, do OpenStreetMap.'],
  [/quem (fez|e)|autora|criou|projeto/, 'O site é um projeto independente de Fernanda Carine Soares Mendes, mestranda em Engenharia Aeroespacial na UEMA. Não é canal oficial.'],
];
const TOP_NOV = 'Em novembro de 2026, os que mais queimaram foram Almeirim (84 mil ha), Uruará (75 mil ha), Óbidos (70 mil ha), Oriximiná (68 mil ha) e Mojuí dos Campos (64 mil ha), segundo o MapBiomas.';

async function responder(q) {
  const t = semAcento(q), urgente = RESPOSTAS.find(r => r[2] && r[0].test(t));
  if (urgente) return urgente[1];
  const d = await AGORA;
  if (CHAT_URL) try {
    const c = new AbortController(), rel = setTimeout(() => c.abort(), 30000);
    const r = await fetch(CHAT_URL, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({pergunta: q.slice(0, 300)}), signal: c.signal});
    clearTimeout(rel); const j = await r.json(); if (r.ok && j.resposta) return j.resposta;
  } catch (e) { /* sem IA generativa: segue com o assistente local */ }
  if (!d && /como (esta|ta|anda)|situacao/.test(t)) return 'Os dados por município ainda não foram carregados. Enquanto isso, use o mapa desta página ou o BDQueimadas, do INPE.';
  if (d) {
    const achado = Object.keys(d.municipios).filter(n => new RegExp('\\b' + semAcento(n) + '\\b').test(t)).sort((a, b) => b.length - a.length)[0];
    if (achado) { const m = d.municipios[achado], p = m.perto;
      return `${achado}: ${pl(m.ref7, 'foco', 'focos')} nos 7 dias até ${dBR(d.ate)}, pelo satélite de referência. ${comparar(m)}` + (d.tem_locais && p.comunidade + p.escola + p.saude ? ` Há ${pl(p.comunidade, 'comunidade', 'comunidades')}, ${pl(p.escola, 'escola', 'escolas')} e ${pl(p.saude, 'unidade de saúde', 'unidades de saúde')} do OpenStreetMap a até ${d.raio_km} km de uma detecção recente.` : '') + ' Lugar sem foco pode estar queimando.'; }
  }
  if (/(qual|quais|onde|que).*(mais|maior|pior)|ranking|mais (queim|foco|atingid)/.test(t)) {
    if (!d) return TOP_NOV;
    const l = Object.entries(d.municipios).sort((a, b) => b[1].ref7 - a[1].ref7).slice(0, 5).filter(x => x[1].ref7);
    return (l.length ? `Nos 7 dias até ${dBR(d.ate)}, os municípios do Pará com mais focos foram: ${l.map(([n, m]) => `${n} (${m.ref7})`).join(', ')}. ` : '') + TOP_NOV;
  }
  const r = RESPOSTAS.find(r => r[0].test(t));
  return r ? r[1] : 'Não sei responder a isso com os dados deste site. Você pode perguntar sobre um município do Pará, fumaça, telefones, focos, área queimada ou a previsão.';
}

function iniciarChat(form, log) {
  const campo = form.querySelector('input');
  const diz = (t, c) => { const p = el('p', t, c); log.append(p); log.scrollTop = log.scrollHeight; return p; };
  const perguntar = async q => { if (!(q = q.trim())) return; campo.value = ''; diz(q, 'eu'); const p = diz('Consultando…', 'ele'); p.textContent = await responder(q); log.scrollTop = log.scrollHeight; };
  form.addEventListener('submit', e => { e.preventDefault(); perguntar(campo.value); });
  form.parentElement.querySelectorAll('[data-q]').forEach(b => b.addEventListener('click', () => perguntar(b.dataset.q)));
}
