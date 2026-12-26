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

// ---------- gráfico de colunas ----------
// itens: {r: rótulo do eixo, t: nome completo, v: valor, x: destaque, m: média, rot: mostra o valor, falta: sem dado}
function colunas(alvo, itens, {un, alt, cab, grade = true, media}) {
  const mx = Math.max(1, ...itens.map(i => Math.max(i.v, i.m || 0))), p = 10 ** Math.floor(Math.log10(mx)), passo = [.5, 1, 2, 2.5, 5].map(k => k * p).find(k => mx / k <= 4) || p * 5;
  const topo = mx * 1.08, area = el('div', null, 'area'), eixo = el('div', null, 'eixo'), dica = el('div', null, 'dica');
  area.setAttribute('role', 'img'); area.setAttribute('aria-label', `${alt}. Os números estão na tabela abaixo do gráfico.`); eixo.setAttribute('aria-hidden', 'true'); dica.hidden = true;
  if (grade) for (let y = passo; y <= mx && passo >= 1; y += passo) { const l = el('div', null, 'grade'); l.style.bottom = y / topo * 100 + '%'; l.append(el('span', nBR(y))); area.append(l); }
  const frase = i => i.falta ? 'sem dado' : pl(i.v, ...un) + (i.m != null ? ` (média: ${nBR(i.m)})` : '');
  const cols = itens.map(i => { const c = el('div', null, 'col' + (i.x ? ' x' : '') + (i.falta ? ' falta' : '')), b = el('i'); b.style.height = i.v / topo * 100 + '%'; c.append(b);
    if (i.m != null) { const m = el('em'); m.style.bottom = i.m / topo * 100 + '%'; c.append(m); }
    if (i.rot) { const s = el('strong', nBR(i.v)); s.style.bottom = Math.max(i.v, i.m || 0) / topo * 100 + '%'; c.append(s); }
    const e = el('span', i.r || ''); if (i.ponta) e.className = 'ponta'; eixo.append(e); area.append(c); return c; });
  const mostra = k => { cols.forEach((c, j) => c.classList.toggle('on', j === k)); dica.hidden = k == null; if (k == null) return;
    dica.textContent = `${itens[k].t}: ${frase(itens[k])}`; const w = area.clientWidth, x = cols[k].offsetLeft + cols[k].offsetWidth / 2, d = dica.offsetWidth / 2; dica.style.left = Math.max(d, Math.min(w - d, x)) + 'px'; };
  const acha = e => { const r = area.getBoundingClientRect(), k = cols.findIndex(c => { const q = c.getBoundingClientRect(); return e.clientX >= q.left - 1 && e.clientX <= q.right + 1; }); return k < 0 || !r.width ? null : k; };
  area.onpointermove = area.onpointerdown = e => mostra(acha(e)); area.onpointerleave = () => mostra(null);
  area.append(dica);
  const det = el('details'), t = el('table'), h = el('tr'); det.append(el('summary', 'Ver os números')); h.append(el('th', cab), el('th', un[1][0].toUpperCase() + un[1].slice(1))); if (media) h.append(el('th', media)); t.append(h);
  itens.forEach(i => { const l = el('tr'); l.append(el('td', i.t), el('td', i.falta ? 'sem dado' : nBR(i.v))); if (media) l.append(el('td', nBR(i.m))); t.append(l); }); det.append(t);
  alvo.classList.toggle('guia', grade && passo >= 1); alvo.replaceChildren(area, eixo, det);
}
const diarias = (d, serie) => serie.map((v, i) => { const u = i === serie.length - 1; return {t: dBR(d.dias[i]), r: i === 0 || u ? dBR(d.dias[i]).slice(0, 5) : '', ponta: i === 0 || u, v, x: true, falta: d.faltam.includes(d.dias[i])}; });

// ---------- situação do estado ----------
async function mostrarAgora(titulo, texto, graf, lista, sel) {
  const d = await AGORA; if (!d) return;
  const ms = Object.entries(d.municipios), t = ms.reduce((s, [, m]) => s + m.ref7, 0), h = ms.reduce((s, [, m]) => s + (m.media7 || 0), 0), r = h ? t / h : 0;
  titulo.textContent = r >= 1.2 ? `${nBR(t)} focos no Pará em 7 dias, ${nBR(r)} vezes o habitual` : `${pl(t, 'foco', 'focos')} no Pará nos últimos 7 dias`;
  texto.textContent = `Nos 7 dias até ${dBR(d.ate)}. Entre 2003 e 2025, a média para estes mesmos dias foi de ${nBR(Math.round(h))}.` + (atrasado(d) ? ' Atenção: estes dados estão atrasados. Consulte o INPE para dados mais novos.' : '');
  const cp = el('figcaption', 'Focos por dia no Pará'), g = el('div'); cp.append(el('span', 'Últimos 30 dias. O satélite não cobre o estado inteiro todos os dias, por isso os saltos.')); graf.append(cp, g);
  colunas(g, diarias(d, d.dias.map((_, i) => ms.reduce((s, [, m]) => s + m.serie[i], 0))), {un: ['foco', 'focos'], alt: 'Focos por dia no Pará, últimos 30 dias', cab: 'Dia'});
  lista.replaceChildren(...ms.sort((a, b) => b[1].ref7 - a[1].ref7).slice(0, 6).filter(([, m]) => m.ref7).map(([n, m]) => { const li = el('li'), b = el('button'), v = m.media7 >= 1 ? m.ref7 / m.media7 : 0; b.type = 'button';
    b.append(el('b', n), el('span', pl(m.ref7, 'foco', 'focos'))); if (m.media7 != null) b.append(el('small', v >= 1.5 ? `${nBR(v)} vezes a média para estes dias` : `Média para estes dias: ${nBR(m.media7)}`));
    b.onclick = () => { sel.value = n; sel.dispatchEvent(new Event('change')); document.getElementById('consulta').scrollIntoView(); }; li.append(b); return li; }));
}

// ---------- histórico ----------
async function mostrarHistorico(ga, gm, sub) {
  const h = await fetch(BASE + 'resumo.json', {cache: 'no-cache'}).then(r => r.ok ? r.json() : null).catch(() => null);
  if (!h) { ga.textContent = gm.textContent = 'O histórico não carregou. Atualize a página.'; return; }
  const ano = h.anos[h.anos.length - 1][0], fim = h.ate.slice(5) === '12-31', ate = dBR(h.ate).slice(0, 5), bt = document.querySelectorAll('[data-anos]');
  const anos = k => { const mx = Math.max(...h.anos.map(a => a[k])); colunas(ga, h.anos.map(a => ({t: String(a[0]) + (k === 1 && a[0] === ano && !fim ? ` (até ${ate})` : ''), r: (a[0] - 2) % 4 === 0 && a[0] < ano - 1 || a[0] === ano ? a[0] : '', v: a[k], x: a[0] === ano, rot: a[0] === ano || a[k] === mx})), {un: ['foco', 'focos'], alt: k === 1 ? 'Focos no Pará em cada ano' : 'Focos no Pará em cada novembro', cab: 'Ano'});
    sub.textContent = k === 1 ? `De janeiro a dezembro${fim ? '' : ` (${ano} vai até ${ate})`}` : `Só o mês de novembro, de 2003 a ${ano}`; bt.forEach(b => b.setAttribute('aria-pressed', +b.dataset.anos === k)); };
  bt.forEach(b => b.onclick = () => anos(+b.dataset.anos)); anos(2);
  const M = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'];
  colunas(gm, h.meses.map(([m, v, md]) => ({r: M[m - 1].slice(0, 3), t: M[m - 1] + (m === 12 && !fim ? ` (1 a ${+h.ate.slice(8)})` : ''), v, m: md, x: true})), {un: ['foco', 'focos'], alt: 'Focos por mês em 2026 e média de 2003 a 2025', cab: 'Mês', media: 'Média'});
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
    const gr = el('figure', null, 'graf'), gd = el('div'), cp = el('figcaption', `Focos por dia em ${n}`); cp.append(el('span', `De ${dBR(d.dias[0]).slice(0, 5)} a ${dBR(d.ate)}, satélite de referência`));
    gr.append(cp, gd, el('p', 'Um dia com zero não prova que não houve fogo: o satélite de referência passa poucas vezes, deixa faixas sem cobertura e não vê através de nuvens.', 'src'));
    colunas(gd, diarias(d, m.serie), {un: ['foco', 'focos'], alt: `Focos por dia em ${n}`, cab: 'Dia'});
    f.push(gr); const inicio = f.length;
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
    const fora = f.filter(e => e.className === 'warn'), res = el('div', null, 'res'), resto = el('div', null, 'toda');
    resto.append(...f.slice(inicio)); res.append(...f.slice(0, inicio).filter(e => !fora.includes(e)), resto); alvo.replaceChildren(...fora, res);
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
  [/como.*(mapa|area|isso|site).*(feit|fez|faz|funciona)|metodo|inteligencia artificial/, 'O mapa da área queimada na Resex Tapajós-Arapiuns usou imagens Sentinel-2. Foram sorteados 400 pontos, uma IA leu cada um, e uma rede neural aprendeu com metade deles e foi testada na outra metade. Ela achou 8 dos 12 pontos queimados do teste. O resultado é preliminar: nenhuma pessoa conferiu ainda.'],
  [/recorde|outros anos|ano passado|historico|pior (ano|mes)|compara/, 'Novembro de 2026 teve 14.582 focos no Pará pelo satélite de referência, o maior número para o mês desde 2004. O ano inteiro não é recorde: 2004 teve 74.214 focos. A comparação é aproximada, porque o satélite passa mais tarde desde 2022.'],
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
