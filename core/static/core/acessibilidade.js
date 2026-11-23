/*
 * Autorizei — barra de acessibilidade e VLibras.
 * Tamanho do texto (90% a 130%) e alto contraste, guardados no navegador (localStorage).
 */
(function () {
  const raiz = document.documentElement;
  const niveis = [0.9, 1, 1.15, 1.3];           // índices -1..2 → 90% a 130%
  let nivel = 0;
  function aplicar() {
    raiz.style.setProperty('--zoom', niveis[nivel + 1]);
    try { localStorage.setItem('acess-fonte', nivel); } catch (e) {}
  }
  function contraste(ligado) {
    raiz.classList.toggle('alto-contraste', ligado);
    const bt = document.getElementById('btContraste');
    if (bt) bt.setAttribute('aria-pressed', ligado ? 'true' : 'false');
    try { localStorage.setItem('acess-contraste', ligado ? '1' : '0'); } catch (e) {}
  }
  try {
    nivel = Math.max(-1, Math.min(2, parseInt(localStorage.getItem('acess-fonte') || '0', 10)));
    contraste(localStorage.getItem('acess-contraste') === '1');
  } catch (e) {}
  aplicar();
  document.querySelectorAll('.barra-acess [data-fonte]').forEach(bt => bt.addEventListener('click', () => {
    const d = parseInt(bt.dataset.fonte, 10);
    nivel = d === 0 ? 0 : Math.max(-1, Math.min(2, nivel + d));
    aplicar();
  }));
  document.getElementById('btContraste').addEventListener('click', () =>
    contraste(!raiz.classList.contains('alto-contraste')));
})();

/* VLibras: tradutor de português para Libras do Governo Federal (vlibras.gov.br). */
try { if (window.VLibras) new window.VLibras.Widget('https://vlibras.gov.br/app'); } catch (e) {}
