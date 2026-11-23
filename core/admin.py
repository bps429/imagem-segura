"""
Área administrativa do Django — Autorizei.

É o que permite cadastrar projetos, turmas, canais e estudantes desde o primeiro dia,
sem depender de nenhuma tela pronta. Acesso em /admin.
"""

from django.contrib import admin

from .models import (Canal, Estudante, Parceiro, PerfilUsuario, Projeto, Publicacao,
                     Responsavel, RespostaChecklist, Revogacao, Termo, TipoAtividade,
                     Turma, Unidade)


@admin.register(Unidade)
class UnidadeAdmin(admin.ModelAdmin):
    list_display = ("nome", "secretaria", "encarregado_dados")


class EstudanteInline(admin.TabularInline):
    """Lista das crianças dentro da página da turma."""
    model = Estudante
    fields = ("nome", "data_nascimento", "ativo", "data_saida")
    extra = 0
    can_delete = False
    show_change_link = True


@admin.register(Turma)
class TurmaAdmin(admin.ModelAdmin):
    list_display = ("nome", "ano_letivo", "unidade", "total_estudantes")
    list_filter = ("ano_letivo", "unidade")
    search_fields = ("nome",)
    inlines = [EstudanteInline]

    @admin.display(description="matriculados")
    def total_estudantes(self, obj):
        return obj.estudantes.filter(ativo=True).count()


@admin.register(Canal)
class CanalAdmin(admin.ModelAdmin):
    list_display = ("nome", "tipo", "endereco", "exige_termo", "ativo", "administrado_por")
    list_filter = ("tipo", "exige_termo", "ativo")
    search_fields = ("nome", "endereco")


@admin.register(Projeto)
class ProjetoAdmin(admin.ModelAdmin):
    """É aqui que se cadastra um projeto novo. Nenhuma linha de código envolvida."""
    list_display = ("nome", "tipo", "situacao", "inicio", "validade", "total_termos")
    list_filter = ("situacao", "tipo", "unidade", "validade")
    search_fields = ("nome", "finalidade", "descricao")
    filter_horizontal = ("canais", "turmas", "parceiros")
    date_hierarchy = "inicio"

    @admin.display(description="termos emitidos")
    def total_termos(self, obj):
        return obj.termos.count()


@admin.register(Estudante)
class EstudanteAdmin(admin.ModelAdmin):
    list_display = ("nome", "turma", "data_nascimento", "ativo", "data_saida")
    list_filter = ("ativo", "turma")
    search_fields = ("nome",)
    filter_horizontal = ("responsaveis",)


@admin.register(Responsavel)
class ResponsavelAdmin(admin.ModelAdmin):
    list_display = ("nome", "telefone", "email")
    search_fields = ("nome",)


class SemExclusao:
    """
    Impede a exclusão do registro pela área administrativa.

    Aplicado a termo, revogação e publicação — os três registros que servem de prova.
    Apagar um termo destrói a evidência de que a autorização existiu; apagar uma
    revogação faria o estudante voltar a constar como autorizado e apagaria o pedido
    da família; apagar uma publicação eliminaria o registro de diligência que o art. 18
    e o Anexo I exigem. O art. 17 ainda obriga a unidade a preservar evidências em caso
    de publicação indevida.

    Correção de erro continua possível: os registros podem ser editados, apenas não
    podem ser removidos. Revogar segue livre a qualquer tempo (art. 3º, § 4º) — o que
    está bloqueado é fazer o registro da revogação desaparecer.
    """

    def has_delete_permission(self, request, obj=None):
        return False


class RevogacaoInline(SemExclusao, admin.StackedInline):
    model = Revogacao
    extra = 0
    can_delete = False


@admin.register(Termo)
class TermoAdmin(SemExclusao, admin.ModelAdmin):
    list_display = ("codigo", "estudante", "projeto", "validade", "devolvido_em")
    list_filter = ("projeto", "validade", "estudante__turma")
    search_fields = ("codigo", "estudante__nome")
    filter_horizontal = ("canais",)
    inlines = [RevogacaoInline]


class RespostaChecklistInline(SemExclusao, admin.TabularInline):
    model = RespostaChecklist
    extra = 0
    can_delete = False


@admin.register(Publicacao)
class PublicacaoAdmin(SemExclusao, admin.ModelAdmin):
    list_display = ("projeto", "canal", "data", "servidor", "checklist_respondido")
    list_filter = ("canal", "data")
    filter_horizontal = ("estudantes",)
    inlines = [RespostaChecklistInline]


@admin.register(PerfilUsuario)
class PerfilUsuarioAdmin(admin.ModelAdmin):
    list_display = ("usuario", "tipo", "unidade")
    list_filter = ("tipo",)
    filter_horizontal = ("turmas",)


@admin.register(TipoAtividade)
class TipoAtividadeAdmin(admin.ModelAdmin):
    """Cadastre aqui categorias novas de atividade, sem mexer em código."""
    list_display = ("nome",)
    search_fields = ("nome",)


@admin.register(Parceiro)
class ParceiroAdmin(admin.ModelAdmin):
    list_display = ("nome",)
    search_fields = ("nome",)
