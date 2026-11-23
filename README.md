# Autorizei

**Projeto Imagem Segura: gestão escolar de autorizações de uso de imagem**

Sistema web para controlar as autorizações de uso de imagem de crianças numa unidade de educação
infantil, seguindo uma portaria municipal de 2026 que proibiu a autorização genérica assinada na
matrícula e passou a exigir um termo específico por projeto.

Projeto Integrador em Computação II · Engenharia de Computação · UNIVESP · 2º semestre de 2026
Desenvolvimento do sistema: Brenda Spironello. O projeto integrador foi realizado em grupo, com uma
unidade de educação infantil da rede pública como comunidade externa.

> Este repositório é a versão pública do código. Nomes da instituição, do município e da norma
> foram trocados por genéricos, e as telas abaixo usam apenas dados fictícios.

![Painel da unidade](docs/painel.png)

---

## O problema

A portaria municipal passou a exigir, para a divulgação institucional de imagens de estudantes, **consentimento prévio, específico e em destaque** do responsável legal. O termo genérico assinado no ato da matrícula ficou expressamente vedado, e cada termo precisa indicar finalidade, canais de divulgação, prazo de validade e possibilidade de revogação — com termo novo sempre que a finalidade ou o canal mudar.

Na unidade, esse controle é feito em papel, em pastas organizadas por turma. Disso decorrem quatro problemas:

- **Um termo vencido conserva a aparência de um termo válido** dentro da pasta. Nada avisa.
- **Não há visibilidade de cobertura por turma** — quantas crianças de cada sala estão efetivamente autorizadas para determinado projeto.
- **A revogação não deixa rastro** quando é comunicada verbalmente ou por mensagem, embora a norma a assegure a qualquer tempo, por qualquer meio e de forma gratuita.
- **O Checklist Institucional do art. 18 é impossível de responder com honestidade.** Dois dos itens perguntam se existe termo específico, vigente e arquivado para aquele projeto, e se há registro do servidor responsável, da data, do canal e da finalidade da publicação. No papel, ninguém consegue afirmar isso com segurança.

Diante disso, a unidade **desativou seus canais institucionais** — a solução por abstenção. O sistema não pretende aumentar a publicação: pretende torná-la auditável, para que os canais possam voltar com segurança jurídica.

## O que o sistema faz

| Tela | Função | Base na Portaria |
|---|---|---|
| **Painel** | Termos válidos, aguardando devolução, vencendo em 30 dias e revogados; cobertura por turma | art. 3º, § 2º |
| **Estudantes** | Cadastro rápido; saída da unidade sem apagar o histórico | art. 5º e art. 17 |
| **Projetos e termos** | Geração em lote do termo do **Anexo III** por criança, com código no rodapé, e folha de entrega por turma | art. 3º e art. 20 |
| **Devolução de termos** | Baixa pelo código impresso ou pela lista da turma | art. 3º |
| **Registrar revogação** | Registro gratuito e facilitado, com data, meio do aviso e quem recebeu | art. 3º, § 4º |
| **Antes de postar** | Diz quem pode e quem não pode aparecer numa foto, e por quê; checklist oficial do **Anexo I**; registro da publicação | art. 18 e Anexo I |

### Antes de postar

A tela central do sistema: escolhe-se o projeto, o canal e a turma, marcam-se as crianças que
aparecem na foto, e o sistema responde quem pode e quem não pode aparecer, com o motivo. Depois vem
o checklist oficial e o registro da publicação, que fica guardado como prova.

![Verificação antes de publicar](docs/antes-de-postar.png)

### Projeto e termos

![Página de um projeto, com termos por turma](docs/projeto.png)

**Perfis de acesso**

- **Gestão e secretaria:** acesso completo.
- **Professora:** somente consulta, limitada às turmas dela (minimização de dados, art. 5º).
- As contas são criadas pela gestão na área administrativa; não há autocadastro. Senha esquecida
  é redefinida pela gestão.

O sistema **não armazena fotos, vídeos nem digitalizações**: registra apenas os dados da
autorização. O termo assinado permanece arquivado em papel na unidade.

## Modelo de dados

```mermaid
erDiagram
    UNIDADE ||--o{ TURMA : possui
    UNIDADE ||--o{ PROJETO : realiza
    UNIDADE ||--o{ PERFILUSUARIO : autoriza
    TURMA }o--o{ PERFILUSUARIO : "visível para"
    TURMA ||--o{ ESTUDANTE : agrupa
    TURMA }o--o{ PROJETO : "participa de"
    TIPOATIVIDADE ||--o{ PROJETO : classifica
    PARCEIRO }o--o{ PROJETO : "participa de"
    CANAL }o--o{ PROJETO : "divulgação permitida"
    ESTUDANTE }o--o{ RESPONSAVEL : "representado por"
    PROJETO ||--o{ TERMO : gera
    ESTUDANTE ||--o{ TERMO : "titular de"
    CANAL }o--o{ TERMO : autoriza
    TERMO ||--o| REVOGACAO : "pode ter"
    PROJETO ||--o{ PUBLICACAO : origina
    CANAL ||--o{ PUBLICACAO : recebe
    PUBLICACAO }o--o{ ESTUDANTE : libera
    PUBLICACAO ||--o{ RESPOSTACHECKLIST : registra
```

Cada tabela existe por causa de um dispositivo da Portaria. As justificativas estão comentadas em `core/models.py`.

### Restrições que traduzem a norma em código

- `Termo` tem chave única por **(projeto, estudante)** — é o art. 3º, § 1º convertido em restrição de banco: termo genérico não existe no modelo.
- `Termo`, `Revogacao`, `Publicacao` e `RespostaChecklist` **não podem ser excluídos**. São prova. Apagar uma revogação faria o estudante voltar a constar como autorizado e eliminaria o pedido da família; o art. 17 obriga a unidade a preservar evidências. Editar continua permitido.
- Estudante que sai da unidade **não é apagado**: é marcado como não matriculado, com a data de saída, e os termos dele continuam guardados.
- `Canal` distingue divulgação externa de uso interno pelo campo `exige_termo`, porque o art. 2º, § 1º dispensa consentimento para o uso pedagógico e administrativo interno.
- `TipoAtividade` e `Parceiro` são tabelas cadastráveis, não listas fixas no código: as atividades pedagógicas variam a cada semestre e são nomeadas pelas próprias professoras.

## Tecnologias

| Item do tema norteador | Como foi atendido |
|---|---|
| Framework web | Django 5.2 (Python 3.11), arquitetura MVT |
| Banco de dados | PostgreSQL gerenciado em nuvem, com bancos separados para demonstração e uso real |
| Script web (JavaScript) | Tela "Antes de postar" consulta a API sem recarregar a página; barra de acessibilidade |
| Nuvem | Aplicação em serviço de hospedagem em nuvem (gunicorn + whitenoise), com deploy automático |
| API | API JSON própria com 8 endereços, documentação navegável em `/api/` e as mesmas regras de acesso das telas |
| Acessibilidade | WCAG 2.2 AA verificada com axe-core (0 violações); tamanho do texto, alto contraste e VLibras. Ver [ACESSIBILIDADE.md](ACESSIBILIDADE.md) |
| Controle de versão | Git. O histórico completo, desde a modelagem do banco, fica no repositório privado; esta versão pública começa num único commit |
| Testes | 35 testes automatizados das regras da Portaria e das permissões |

## Como rodar no computador

Pré-requisitos: Python 3.11 e Git.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Crie um arquivo `.env` na pasta do projeto a partir do `.env.example`, com `SECRET_KEY`,
`DEBUG=True` e `DATABASE_URL`. **O `.env` nunca vai para o Git.**

```powershell
python manage.py migrate
python manage.py runserver
```

Para testar sem PostgreSQL, use `DATABASE_URL=sqlite:///db.sqlite3` no `.env`.

Depois, abra no navegador o endereço `127.0.0.1:8000/entrar/`.

## Testes

```powershell
python manage.py test --settings=config.settings_teste
```

Os testes rodam num banco SQLite temporário, na memória; não tocam no banco de produção.

## Publicação

Cada `git push` na branch `main` é publicado automaticamente pelo serviço de hospedagem. Variáveis
de ambiente no servidor: `PYTHON_VERSION`, `DEBUG=False`, `SECRET_KEY` e `DATABASE_URL`. Em produção,
o sistema exige HTTPS, usa cookies seguros e expira a sessão em 8 horas.

## Base normativa

Portaria de uma secretaria municipal de educação (2026) que regula a captação, o tratamento e a
publicação de imagens e dados pessoais de estudantes da rede. A referência completa foi omitida
nesta versão pública. Os artigos citados no código (art. 3º, art. 5º, art. 17, art. 18, Anexos I
e III) são os dessa portaria.

Legislação federal relacionada: Lei nº 15.211/2025 (ECA Digital); Lei nº 13.709/2018 (LGPD);
Lei nº 8.069/1990 (ECA); Lei nº 9.610/1998 (Direitos autorais).

## Dados

Todos os dados de estudantes e responsáveis do ambiente de demonstração são **fictícios**.
Nenhum dado real de criança é versionado ou exibido em prints, no vídeo de apresentação ou nos
relatórios do projeto.
