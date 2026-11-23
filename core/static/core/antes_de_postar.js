/* Tela "Antes de postar": conversa com a API JSON do próprio sistema (/api/...). */
(function () {
  const el = id => document.getElementById(id);
  const csrf = document.querySelector('#formRegistro [name=csrfmiddlewaretoken]').value;
  const app = el('appPostar');
  const URL_PROJETOS = app.dataset.urlProjetos;
  const URL_VERIFICAR = app.dataset.urlVerificar;
  let projetos = [];

  function esc(s) { const d = document.createElement('div'); d.textContent = s; return d.innerHTML; }
  function opcoes(sel, itens, vazio) {
    sel.innerHTML = (vazio ? `<option value="">${vazio}</option>` : '') +
      itens.map(i => `<option value="${i.id}">${esc(i.rotulo)}</option>`).join('');
  }
  function limparResultado() { el('areaResultado').innerHTML = ''; el('formRegistro').hidden = true; }

  async function api(url, opts) {
    const r = await fetch(url, Object.assign({credentials: 'same-origin'}, opts || {}));
    if (!r.ok) throw new Error('Erro ' + r.status);
    return r.json();
  }

  async function carregarProjetos() {
    try {
      projetos = (await api(URL_PROJETOS)).projetos;
      opcoes(el('fProjeto'), projetos.map(p => ({id: p.id, rotulo: p.nome})), projetos.length ? 'Escolha o projeto' : 'Nenhum projeto em andamento');
    } catch (e) { el('aviso').textContent = 'Não foi possível carregar os projetos.'; }
  }

  el('fProjeto').addEventListener('change', () => {
    limparResultado();
    const p = projetos.find(x => String(x.id) === el('fProjeto').value);
    el('caixaCriancas').hidden = true; el('btVerificar').disabled = true;
    if (!p) { el('fCanal').disabled = el('fTurma').disabled = true; return; }
    opcoes(el('fCanal'), p.canais.map(c => ({id: c.id, rotulo: c.nome + (c.ativo ? '' : ' (desativado)') + (c.exige_termo ? '' : ' (uso interno)')})), 'Escolha o canal');
    opcoes(el('fTurma'), p.turmas.map(t => ({id: t.id, rotulo: t.nome})), 'Escolha a turma');
    el('fCanal').disabled = el('fTurma').disabled = false;
  });

  el('fTurma').addEventListener('change', async () => {
    limparResultado();
    const id = el('fTurma').value;
    if (!id) { el('caixaCriancas').hidden = true; el('btVerificar').disabled = true; return; }
    const dados = await api(`/api/turmas/${id}/estudantes/`);
    el('grade').innerHTML = dados.estudantes.map(e =>
      `<label><input type="checkbox" value="${e.id}" data-nome="${esc(e.nome)}"> ${esc(e.nome)}</label>`).join('')
      || '<p>Nenhuma criança matriculada nesta turma.</p>';
    el('caixaCriancas').hidden = false; el('btVerificar').disabled = false;
  });

  ['fCanal', 'fData'].forEach(id => el(id).addEventListener('change', limparResultado));
  el('grade').addEventListener('change', limparResultado);
  el('btTodas').addEventListener('click', () => { el('grade').querySelectorAll('input').forEach(i => i.checked = true); limparResultado(); });
  el('btNenhuma').addEventListener('click', () => { el('grade').querySelectorAll('input').forEach(i => i.checked = false); limparResultado(); });

  el('btVerificar').addEventListener('click', async () => {
    const marcadas = [...el('grade').querySelectorAll('input:checked')].map(i => Number(i.value));
    if (!el('fCanal').value) { el('aviso').textContent = 'Escolha o canal.'; el('fCanal').focus(); return; }
    if (!el('fData').value) { el('aviso').textContent = 'Informe a data da publicação.'; el('fData').focus(); return; }
    if (!marcadas.length) { el('aviso').textContent = 'Marque quem aparece na foto.'; return; }
    el('aviso').textContent = 'Verificando…';
    try {
      const r = await api(URL_VERIFICAR, {
        method: 'POST', headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrf},
        body: JSON.stringify({projeto: el('fProjeto').value, canal: el('fCanal').value, data: el('fData').value, estudantes: marcadas})
      });
      el('aviso').textContent = '';
      mostrar(r);
    } catch (e) { el('aviso').textContent = 'Não foi possível verificar agora. Tente de novo.'; }
  });

  function mostrar(r) {
    const lib = r.liberados, blo = r.bloqueados;
    const titulo = blo.length === 0 ? `Todas as ${lib.length} crianças podem aparecer.`
                 : lib.length === 0 ? 'Nenhuma das crianças marcadas pode aparecer nesta publicação.'
                 : `${lib.length} liberada(s) e ${blo.length} bloqueada(s).`;
    el('areaResultado').innerHTML = `
      <div class="cartao"><h3 tabindex="-1" id="tituloResultado">${titulo}</h3>
      ${r.canal_exige_termo ? '' : '<p class="nota" style="margin-top:0">Canal de uso interno: não exige termo (art. 2º, § 1º), mas as vedações do art. 9º e a minimização do art. 5º continuam valendo.</p>'}
      <div class="resultado">
        <section class="lista liberado"><h3>Pode aparecer (${lib.length})</h3>
          <ul>${lib.map(e => `<li>${esc(e.nome)}</li>`).join('') || '<li>—</li>'}</ul></section>
        <section class="lista bloqueado"><h3>Não pode aparecer (${blo.length})</h3>
          <ul>${blo.map(e => `<li>${esc(e.nome)}<span class="motivo">${esc(e.motivo)}</span></li>`).join('') || '<li>—</li>'}</ul></section>
      </div></div>`;
    el('tituloResultado').focus();
    document.querySelectorAll('#formRegistro li[data-cond]').forEach(li => {
      const motivo = (r.nao_se_aplica || {})[li.dataset.cond];
      const cx = li.querySelector('input');
      cx.disabled = !!motivo; cx.required = !motivo; if (motivo) cx.checked = false;
      li.querySelector('.nsa').textContent = motivo ? '(' + motivo + ')' : '';
    });
    if (lib.length) {
      el('rProjeto').value = el('fProjeto').value; el('rCanal').value = el('fCanal').value; el('rData').value = el('fData').value;
      el('rEstudantes').innerHTML = lib.map(e => `<input type="hidden" name="estudante" value="${e.id}">`).join('');
      const p = projetos.find(x => String(x.id) === el('fProjeto').value);
      if (!el('rFinalidade').value && p) el('rFinalidade').value = p.finalidade;
      el('formRegistro').hidden = false;
    }
  }

  carregarProjetos();
})();
