/* Autorizei — botão "Experimentar" da documentação da API: consulta o endereço e mostra o JSON. */
document.querySelectorAll('.experimentar').forEach(bt => bt.addEventListener('click', async () => {
  const saida = bt.nextElementSibling;
  saida.hidden = false; saida.textContent = 'Consultando…';
  try {
    const r = await fetch(bt.dataset.url, {credentials: 'same-origin'});
    const dados = await r.json();
    saida.textContent = `HTTP ${r.status}\n` + JSON.stringify(dados, null, 2);
  } catch (e) { saida.textContent = 'Não foi possível consultar.'; }
}));
