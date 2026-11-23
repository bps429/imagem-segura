"""
Autorizei — modelo de dados
Projeto Integrador 2 (PJI240) · Grupo 10 · UNIVESP
Sistema de gestão de autorizações de uso de imagem de estudantes

Base normativa: portaria municipal (2026) sobre captação e publicação de imagens de estudantes.
Decisão de projeto: o sistema NÃO armazena fotos, vídeos nem digitalizações
do termo assinado. Registra apenas os dados da autorização; o papel assinado
permanece arquivado fisicamente na unidade (art. 5º — minimização de dados).
"""

from django.conf import settings
from django.db import models
from django.utils import timezone


def ano_atual():
    return timezone.localdate().year


class Unidade(models.Model):
    nome = models.CharField("nome da unidade", max_length=120)
    secretaria = models.CharField("secretaria", max_length=120, default="Secretaria Municipal de Educação")
    encarregado_dados = models.CharField(
        "encarregado pelo tratamento de dados (DPO)", max_length=120, blank=True,
        help_text="Art. 3º, § 4º: o termo deve indicar o encarregado e seu canal de contato.")
    contato_encarregado = models.CharField("canal de contato do encarregado", max_length=120, blank=True)

    class Meta:
        verbose_name = "unidade"
        verbose_name_plural = "unidades"

    def __str__(self):
        return self.nome


class Turma(models.Model):
    unidade = models.ForeignKey(Unidade, on_delete=models.PROTECT, related_name="turmas")
    nome = models.CharField("nome da turma", max_length=60)
    ano_letivo = models.PositiveSmallIntegerField("ano letivo", default=ano_atual)

    class Meta:
        verbose_name = "turma"
        verbose_name_plural = "turmas"
        unique_together = [("unidade", "nome", "ano_letivo")]
        ordering = ["nome"]

    def __str__(self):
        return f"{self.nome} ({self.ano_letivo})"


class Responsavel(models.Model):
    nome = models.CharField("nome do responsável legal", max_length=140)
    telefone = models.CharField("telefone", max_length=20, blank=True)
    email = models.EmailField("e-mail", blank=True)

    class Meta:
        verbose_name = "responsável"
        verbose_name_plural = "responsáveis"
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Estudante(models.Model):
    nome = models.CharField("nome do estudante", max_length=140)
    data_nascimento = models.DateField("data de nascimento", null=True, blank=True)
    turma = models.ForeignKey(Turma, on_delete=models.PROTECT, related_name="estudantes")
    responsaveis = models.ManyToManyField(Responsavel, related_name="estudantes",
                                          verbose_name="responsáveis legais")
    ativo = models.BooleanField(
        "matriculado", default=True,
        help_text="Desmarcar quando o estudante sair da unidade. Não se apaga o estudante: "
                  "termos e revogações dele são prova e ficam preservados (art. 17).")
    data_saida = models.DateField("data de saída", null=True, blank=True)

    class Meta:
        verbose_name = "estudante"
        verbose_name_plural = "estudantes"
        ordering = ["turma", "nome"]

    def __str__(self):
        return self.nome


class Canal(models.Model):
    """
    Canal institucional de divulgação.

    O art. 3º, § 2º exige que o termo indique os canais de divulgação — e de forma
    identificada. "Blog" ou "rede social" em abstrato não cumpre a exigência: o canal
    precisa ser nomeado, com endereço. Por isso `endereco` existe.

    `exige_termo` separa os canais de divulgação externa (art. 2º, § 2º) do uso interno
    pedagógico e administrativo, que independe de consentimento (art. 2º, § 1º). O mural
    interno é o caso de fronteira: fica cadastrado, entra na verificação e puxa as
    vedações do art. 9º e a minimização do art. 5º, mas não bloqueia por falta de termo.
    Caso omisso a ser confirmado junto à supervisão de ensino (art. 21).
    """

    class Tipo(models.TextChoices):
        EXTERNO = "externo", "Divulgação externa (internet, público aberto)"
        INTERNO = "interno", "Uso interno da comunidade escolar"

    nome = models.CharField("canal de divulgação", max_length=80, unique=True)
    tipo = models.CharField("tipo de canal", max_length=10, choices=Tipo.choices,
                            default=Tipo.EXTERNO)
    endereco = models.CharField(
        "endereço ou identificação do canal", max_length=200, blank=True,
        help_text="URL do blog, @ do perfil, local do mural. Art. 3º, § 2º: o canal deve "
                  "ser identificado no termo, não descrito genericamente.")
    exige_termo = models.BooleanField(
        "exige termo de autorização", default=True,
        help_text="Falso apenas para uso interno amparado pelo art. 2º, § 1º.")
    administrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="canais_administrados",
        help_text="Art. 13: conta institucional administrada exclusivamente por servidor "
                  "designado pela gestão, vedada a administração compartilhada.")
    ativo = models.BooleanField("canal ativo", default=True,
                                help_text="Desmarcar quando o canal for desativado.")

    class Meta:
        verbose_name = "canal"
        verbose_name_plural = "canais"
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class TipoAtividade(models.Model):
    """
    Categoria da atividade pedagógica — cadastrável, nunca fixa em código.

    A unidade não dispõe de lista institucional de projetos: as atividades são nomeadas
    pelas próprias professoras e variam a cada semestre. Por isso o tipo é uma tabela e
    não uma lista de opções no código: qualquer categoria nova é cadastrada pela gestão,
    sem alteração no sistema.
    """
    nome = models.CharField("tipo de atividade", max_length=80, unique=True)
    descricao = models.TextField("descrição", blank=True)

    class Meta:
        verbose_name = "tipo de atividade"
        verbose_name_plural = "tipos de atividade"
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Parceiro(models.Model):
    """
    Instituição parceira que participa de um projeto e pode divulgá-lo em canais próprios.

    Existe porque um termo que autoriza o canal da unidade não alcança publicação no canal
    de um parceiro: o art. 3º, § 2º exige que os canais sejam indicados, e o art. 20 exige
    termo novo a cada mudança de canal.
    """
    nome = models.CharField("instituição parceira", max_length=140, unique=True)
    observacoes = models.TextField("observações", blank=True)

    class Meta:
        verbose_name = "parceiro"
        verbose_name_plural = "parceiros"
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Projeto(models.Model):
    """
    Projeto ou atividade pedagógica determinada (art. 20).
    Exige novo termo sempre que houver alteração de finalidade ou de canal.
    """
    unidade = models.ForeignKey(Unidade, on_delete=models.PROTECT, related_name="projetos")
    class Situacao(models.TextChoices):
        PLANEJADO = "planejado", "Em planejamento"
        ATIVO = "ativo", "Em andamento"
        ENCERRADO = "encerrado", "Encerrado"

    nome = models.CharField("nome do projeto ou atividade", max_length=140)
    tipo = models.ForeignKey(TipoAtividade, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="projetos", verbose_name="tipo de atividade")
    finalidade = models.TextField(
        "finalidade específica do uso",
        help_text="Art. 3º, § 2º: vai impressa no termo. Descreva para que a imagem será usada.")
    descricao = models.TextField(
        "descrição da atividade", blank=True,
        help_text="Campo livre. O que é a atividade, como acontece, quem conduz. "
                  "Pode ser preenchido depois, à medida que a informação aparecer.")
    responsavel_pedagogico = models.CharField(
        "responsável pedagógico", max_length=140, blank=True,
        help_text="Cargo ou função de quem conduz a atividade. Opcional.")
    parceiros = models.ManyToManyField(Parceiro, blank=True, related_name="projetos",
                                       verbose_name="instituições parceiras")
    turmas = models.ManyToManyField(Turma, blank=True, related_name="projetos",
                                    verbose_name="turmas participantes")
    canais = models.ManyToManyField(Canal, related_name="projetos",
                                    verbose_name="canais de divulgação permitidos")
    situacao = models.CharField("situação", max_length=12, choices=Situacao.choices,
                                default=Situacao.PLANEJADO)
    inicio = models.DateField("início da vigência", default=timezone.localdate)
    validade = models.DateField("prazo de validade da autorização")
    local_arquivo = models.CharField("local de arquivamento do papel assinado", max_length=140,
                                     blank=True)
    observacoes = models.TextField(
        "observações", blank=True,
        help_text="Anotações internas. Não vai impresso no termo.")
    criado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                   related_name="projetos_criados")
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "projeto"
        verbose_name_plural = "projetos"
        ordering = ["-inicio"]

    def __str__(self):
        return self.nome


class Termo(models.Model):
    """
    Termo de autorização específico, por estudante e por projeto (art. 3º).
    Nunca genérico e nunca vinculado à matrícula (art. 3º, § 1º).
    """
    codigo = models.CharField("código impresso no rodapé", max_length=20, unique=True)
    projeto = models.ForeignKey(Projeto, on_delete=models.CASCADE, related_name="termos")
    estudante = models.ForeignKey(Estudante, on_delete=models.PROTECT, related_name="termos")
    canais = models.ManyToManyField(Canal, related_name="termos",
                                    verbose_name="canais autorizados neste termo")
    validade = models.DateField("prazo de validade")
    emitido_em = models.DateField("data de emissão", default=timezone.localdate)
    devolvido_em = models.DateField("data de devolução assinado", null=True, blank=True)
    devolucao_registrada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="devolucoes_registradas")

    class Meta:
        verbose_name = "termo"
        verbose_name_plural = "termos"
        unique_together = [("projeto", "estudante")]
        ordering = ["codigo"]

    def __str__(self):
        return f"{self.codigo} — {self.estudante}"

    @property
    def assinado(self):
        return self.devolvido_em is not None


class Revogacao(models.Model):
    """
    Revogação do consentimento — a qualquer tempo, por qualquer meio,
    de forma gratuita e facilitada (art. 3º, § 4º, e art. 8º, § 5º da LGPD).
    """
    class Meio(models.TextChoices):
        PRESENCIAL = "presencial", "Presencial, na unidade"
        TELEFONE = "telefone", "Telefone"
        MENSAGEM = "mensagem", "Mensagem para a professora"
        EMAIL = "email", "E-mail"
        BILHETE = "bilhete", "Bilhete na agenda"

    termo = models.OneToOneField(Termo, on_delete=models.CASCADE, related_name="revogacao")
    data = models.DateField("data do aviso", default=timezone.localdate)
    meio = models.CharField("como o aviso chegou", max_length=20, choices=Meio.choices)
    recebida_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                     related_name="revogacoes_recebidas")
    observacao = models.CharField("observação", max_length=200, blank=True)

    class Meta:
        verbose_name = "revogação"
        verbose_name_plural = "revogações"
        ordering = ["-data"]

    def __str__(self):
        return f"revogação de {self.termo.codigo} em {self.data}"


class Publicacao(models.Model):
    """
    Registro exigido pelo item 8 do Checklist Institucional (art. 18 e Anexo I):
    servidor responsável, data, canal e finalidade de cada publicação.
    """
    projeto = models.ForeignKey(Projeto, on_delete=models.PROTECT, related_name="publicacoes")
    canal = models.ForeignKey(Canal, on_delete=models.PROTECT, related_name="publicacoes")
    data = models.DateField("data da publicação", default=timezone.localdate)
    finalidade = models.TextField("finalidade da publicação")
    servidor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                 related_name="publicacoes")
    estudantes = models.ManyToManyField(Estudante, related_name="publicacoes",
                                        verbose_name="estudantes liberados na verificação")
    checklist_respondido = models.BooleanField("checklist do Anexo I respondido", default=False)
    registrada_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "publicação"
        verbose_name_plural = "publicações"
        ordering = ["-data"]

    def __str__(self):
        return f"{self.projeto} em {self.canal} ({self.data})"


class RespostaChecklist(models.Model):
    """Uma linha por item do Checklist do Anexo I, para cada publicação."""
    publicacao = models.ForeignKey(Publicacao, on_delete=models.CASCADE, related_name="respostas")
    item = models.PositiveSmallIntegerField("número do item no Anexo I")
    pergunta = models.CharField("pergunta", max_length=200)
    resposta = models.BooleanField("respondida positivamente")

    class Meta:
        verbose_name = "resposta do checklist"
        verbose_name_plural = "respostas do checklist"
        unique_together = [("publicacao", "item")]
        ordering = ["item"]

    def __str__(self):
        return f"item {self.item} — {'sim' if self.resposta else 'não'}"


class PerfilUsuario(models.Model):
    """
    Perfil de acesso. Define o que cada pessoa pode fazer no sistema.

    Gestão e secretaria (e-mail institucional da unidade): acesso completo.
    Professora: somente consulta — painel, estudantes e situação dos termos das turmas
    dela (art. 5º, minimização). Os termos devolvidos na sala são entregues à secretaria,
    que registra a baixa. Nenhuma professora altera dados no sistema.
    """

    class Tipo(models.TextChoices):
        GESTAO = "gestao", "Gestão"
        SECRETARIA = "secretaria", "Secretaria"
        PROFESSORA = "professora", "Professora"

    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                   related_name="perfil")
    unidade = models.ForeignKey(Unidade, on_delete=models.PROTECT, related_name="perfis")
    tipo = models.CharField("perfil de acesso", max_length=12, choices=Tipo.choices)
    turmas = models.ManyToManyField(
        Turma, blank=True, related_name="professoras",
        verbose_name="turmas sob responsabilidade",
        help_text="Usado apenas no perfil Professora: limita a consulta às turmas dela, "
                  "em coerência com a minimização de dados do art. 5º.")

    class Meta:
        verbose_name = "perfil de usuário"
        verbose_name_plural = "perfis de usuário"

    def __str__(self):
        return f"{self.usuario} — {self.get_tipo_display()}"

    @property
    def pode_gerenciar(self):
        """Criar projeto, gerar termos, revogar e registrar publicação."""
        return self.tipo in {self.Tipo.GESTAO, self.Tipo.SECRETARIA}

    @property
    def pode_registrar_devolucao(self):
        """Só gestão e secretaria. A professora consulta, não registra."""
        return self.pode_gerenciar

    # NOTA DE FRONTEIRA — para o Pedro (back-end):
    # a filtragem das turmas que cada perfil enxerga é regra de permissão, não estrutura
    # de dados. Fica na camada de views/API, usando `turmas` quando o tipo for PROFESSORA
    # e todas as turmas da unidade nos demais casos.
