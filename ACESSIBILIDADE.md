# Acessibilidade — Autorizei

Referência adotada: **WCAG 2.2, nível AA** (Diretrizes de Acessibilidade para Conteúdo Web, W3C),
base também do eMAG (Modelo de Acessibilidade em Governo Eletrônico).

## Como foi verificado (26/09/2026)

1. **Auditoria automática** com o **axe-core 4.13** (Deque Systems), regras WCAG 2.0, 2.1 e 2.2
   níveis A e AA, mais boas práticas. Rodada em todas as telas, nos perfis Gestão e Professora,
   incluindo a tela de impressão dos termos, a tela "Antes de postar" com resultado na tela e o
   formulário de cadastro com erro de preenchimento.
   **Resultado final: 0 violações em todas as telas**, inclusive com o alto contraste ligado.
2. **Navegação só por teclado:** login, troca de filtros, envio de formulários e o link
   "Pular para o conteúdo", que é o primeiro item alcançado pela tecla Tab.
3. **Tela estreita (320 px, equivalente a celular ou zoom de 400%):** nenhuma tela exige
   rolagem horizontal da página; tabelas largas rolam dentro do próprio quadro.

## Problemas encontrados e corrigidos

| Problema | Critério WCAG | Correção |
|---|---|---|
| Filtros recarregavam a página ao mudar a opção (inclusive ao navegar com as setas do teclado) | 3.2.2 Em entrada | Filtro só é aplicado ao apertar o botão "Filtrar"/"Ver" |
| Erro de preenchimento não era ligado ao campo | 3.3.1 Identificação do erro; 4.1.2 Nome, função, valor | `aria-invalid` e `aria-describedby` apontando para a mensagem de erro |
| Mensagem de erro anunciada com a mesma prioridade de um aviso comum | 4.1.3 Mensagens de status | Erros usam `role="alert"`; confirmações, `role="status"` |
| Página de impressão sem região principal e sem título de nível 1 | 1.3.1 Informações e relações; 2.4.6 Cabeçalhos | `<main>`, `<h1>` e hierarquia de títulos corrigida |
| Rolagem lateral no celular causada por texto oculto de leitor de tela | 1.4.10 Refluxo | Texto oculto contido no quadro da tabela |

## Recursos de acessibilidade presentes

**Visíveis na tela (barra no topo de todas as páginas, inclusive o login):**

- **Tamanho do texto:** botões A−, A e A+ (de 90% a 130%). A escolha fica guardada no navegador.
- **Alto contraste:** fundo preto, texto branco e destaques em amarelo; o botão informa se está
  ligado (`aria-pressed`). A escolha fica guardada no navegador.
- **VLibras:** tradutor automático de português para Libras do Governo Federal
  (vlibras.gov.br), acionado pelo ícone no canto da tela; o usuário seleciona um texto e o avatar
  sinaliza em Libras. Atende pessoas surdas que têm a Libras como primeira língua
  (Lei nº 10.436/2002 e Decreto nº 5.626/2005).

**Estruturais (percebidos por quem usa teclado ou leitor de tela):**

- Idioma da página declarado (`lang="pt-BR"`), para a pronúncia correta em leitores de tela.
- Link "Pular para o conteúdo" no início de cada página.
- Indicador de foco visível e reforçado (contorno azul de 3 px).
- Todos os campos com rótulo (`<label>`) associado; campos obrigatórios marcados.
- Contraste de cores aprovado na auditoria (mínimo 4,5:1 para texto).
- Situações nunca indicadas só por cor: os selos trazem o texto ("Matriculado", "Aguardando",
  "Revogado"); a barra de cobertura traz o percentual escrito.
- Tabelas com cabeçalhos de coluna (`<th scope="col">`).
- Aba atual do menu marcada com `aria-current="page"`.
- Tela "Antes de postar": grupo de crianças em `<fieldset>`/`<legend>`; resultado anunciado por
  `aria-live` e com o foco levado ao título do resultado; itens do checklist que não se aplicam
  aparecem desabilitados e com o motivo escrito.
- Ações irreversíveis (dar saída, registrar revogação) pedem confirmação.
- Layout responsivo, utilizável de 320 px de largura em diante.

## Limites conhecidos

- Não houve teste com usuários de leitor de tela (NVDA, por exemplo); a verificação foi
  automática e manual pela equipe.
- A auditoria automática cobre parte dos critérios da WCAG; os demais foram conferidos
  manualmente nos itens listados acima.
