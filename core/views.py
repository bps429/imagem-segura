"""
Telas do Autorizei.

Estudantes: lista por turma, cadastro rápido e registro de saída.
Estudante que sai da unidade não é apagado: é marcado como não matriculado, com a data
de saída. Termos e revogações dele são prova e continuam no banco (art. 17).
"""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import NovoEstudanteForm
from .models import Estudante, Responsavel, Turma, ano_atual

LOGIN = "/entrar/"


def _perfil(user):
    return getattr(user, "perfil", None)


def _pode_gerenciar(user):
    perfil = _perfil(user)
    return user.is_superuser or (perfil is not None and perfil.pode_gerenciar)


def _turmas_visiveis(user):
    """Professora vê só as turmas dela (art. 5º, minimização). Os demais veem todas."""
    turmas = Turma.objects.filter(ano_letivo=ano_atual())
    perfil = _perfil(user)
    if not user.is_superuser:
        if perfil is None:
            return turmas.none()
        if perfil.tipo == perfil.Tipo.PROFESSORA:
            turmas = turmas.filter(professoras=perfil)
    return turmas.order_by("nome")


def _voltar(request):
    destino = request.POST.get("voltar", "")
    if url_has_allowed_host_and_scheme(destino, allowed_hosts={request.get_host()}):
        return redirect(destino)
    return redirect("estudantes")


@login_required(login_url=LOGIN)
def estudantes(request):
    turmas = _turmas_visiveis(request.user)
    pode_gerenciar = _pode_gerenciar(request.user)

    turma_id = request.GET.get("turma", "")
    situacao = request.GET.get("situacao", "matriculados")

    lista = (Estudante.objects.filter(turma__in=turmas)
             .select_related("turma").prefetch_related("responsaveis"))
    if turma_id:
        lista = lista.filter(turma_id=turma_id)
    if situacao == "matriculados":
        lista = lista.filter(ativo=True)
    elif situacao == "saidas":
        lista = lista.filter(ativo=False)

    if request.method == "POST":
        if not pode_gerenciar:
            raise PermissionDenied
        form = NovoEstudanteForm(request.POST, turmas=turmas)
        if form.is_valid():
            d = form.cleaned_data
            with transaction.atomic():
                responsavel, _ = Responsavel.objects.get_or_create(
                    nome=d["responsavel_nome"].strip(),
                    telefone=d["responsavel_telefone"].strip(),
                    defaults={"email": d["responsavel_email"]})
                estudante = Estudante.objects.create(
                    nome=d["nome"].strip(), data_nascimento=d["data_nascimento"],
                    turma=d["turma"])
                estudante.responsaveis.add(responsavel)
            messages.success(request, f"{estudante.nome} cadastrado(a) em {estudante.turma.nome}.")
            return redirect(f"{request.path}?turma={estudante.turma_id}")
        abrir_cadastro = True
        for nome in form.errors:  # leitor de tela anuncia o erro junto do campo
            if nome in form.fields:
                form.fields[nome].widget.attrs.update(
                    {"aria-invalid": "true", "aria-describedby": f"erro-{nome}"})
    else:
        form = NovoEstudanteForm(turmas=turmas, initial={"turma": turma_id or None})
        abrir_cadastro = False

    contagem = {t.id: t.estudantes.filter(ativo=True).count() for t in turmas}
    return render(request, "core/estudantes.html", {
        "turmas": [(t, contagem[t.id]) for t in turmas],
        "turma_id": turma_id,
        "situacao": situacao,
        "lista": lista,
        "form": form,
        "abrir_cadastro": abrir_cadastro,
        "pode_gerenciar": pode_gerenciar,
        "hoje": timezone.localdate(),
        "total_matriculados": sum(contagem.values()),
        "aba": "estudantes",
    })


@login_required(login_url=LOGIN)
@require_POST
def dar_saida(request, pk):
    if not _pode_gerenciar(request.user):
        raise PermissionDenied
    estudante = get_object_or_404(Estudante, pk=pk, turma__in=_turmas_visiveis(request.user))
    data = request.POST.get("data_saida") or timezone.localdate().isoformat()
    estudante.ativo = False
    estudante.data_saida = data
    estudante.save(update_fields=["ativo", "data_saida"])
    messages.success(request, f"Saída de {estudante.nome} registrada. O histórico dele(a) foi mantido.")
    return _voltar(request)


@login_required(login_url=LOGIN)
@require_POST
def reativar(request, pk):
    if not _pode_gerenciar(request.user):
        raise PermissionDenied
    estudante = get_object_or_404(Estudante, pk=pk, turma__in=_turmas_visiveis(request.user))
    estudante.ativo = True
    estudante.data_saida = None
    estudante.save(update_fields=["ativo", "data_saida"])
    messages.success(request, f"{estudante.nome} voltou a constar como matriculado(a).")
    return _voltar(request)


# ---------------------------------------------------------------- projetos e termos
import re
import unicodedata

from django.db.models import Count, Max, Q

from .models import Projeto, Termo

_PALAVRAS_VAZIAS = {"de", "da", "do", "das", "dos", "e", "a", "o", "ao", "aos", "em", "na", "no"}


def _prefixo(nome):
    """'Semana da Criança 2026' -> 'SC26' (mesma regra do protótipo)."""
    sem_acento = unicodedata.normalize("NFD", nome).encode("ascii", "ignore").decode()
    palavras = [p for p in sem_acento.split() if p[:1].isalpha() and p.lower() not in _PALAVRAS_VAZIAS]
    ano = re.search(r"\b(20\d{2})\b", nome)
    return "".join(p[0].upper() for p in palavras)[:3] + (ano.group(1)[2:] if ano else f"{ano_atual() % 100:02d}")


def _canais_do_termo(projeto):
    """Só entram no termo os canais que exigem consentimento e estão ativos."""
    return projeto.canais.filter(exige_termo=True, ativo=True)


def _exigir_gestao(user):
    if not _pode_gerenciar(user):
        raise PermissionDenied


@login_required(login_url=LOGIN)
def projetos(request):
    _exigir_gestao(request.user)
    lista = (Projeto.objects.annotate(total=Count("termos", distinct=True),
                                      devolvidos=Count("termos", filter=Q(termos__devolvido_em__isnull=False), distinct=True))
             .prefetch_related("canais", "turmas"))
    return render(request, "core/projetos.html", {"lista": lista, "aba": "projetos"})


@login_required(login_url=LOGIN)
def projeto(request, pk):
    _exigir_gestao(request.user)
    proj = get_object_or_404(Projeto.objects.prefetch_related("canais", "turmas", "parceiros"), pk=pk)
    canais_termo = list(_canais_do_termo(proj))

    if request.method == "POST":
        if not canais_termo:
            messages.error(request, "Este projeto não tem canal ativo que exija termo. Nada a gerar.")
            return redirect("projeto", pk=pk)
        ja_tem = Termo.objects.filter(projeto=proj).values_list("estudante_id", flat=True)
        alvo = (Estudante.objects.filter(turma__in=proj.turmas.all(), ativo=True)
                .exclude(id__in=ja_tem).order_by("turma__nome", "nome"))
        prefixo = _prefixo(proj.nome)
        with transaction.atomic():
            ultimo = 0
            for cod in Termo.objects.filter(codigo__startswith=prefixo + "-").values_list("codigo", flat=True):
                sufixo = cod.rsplit("-", 1)[-1]
                if sufixo.isdigit():
                    ultimo = max(ultimo, int(sufixo))
            criados = []
            for est in alvo:
                ultimo += 1
                termo = Termo.objects.create(codigo=f"{prefixo}-{ultimo:04d}", projeto=proj,
                                             estudante=est, validade=proj.validade)
                termo.canais.set(canais_termo)
                criados.append(termo)
        if criados:
            messages.success(request, f"{len(criados)} termos gerados, de {criados[0].codigo} a {criados[-1].codigo}.")
        else:
            messages.success(request, "Todas as crianças matriculadas nas turmas do projeto já têm termo.")
        return redirect("projeto", pk=pk)

    turmas = []
    for t in proj.turmas.order_by("nome"):
        matriculados = t.estudantes.filter(ativo=True).count()
        termos = Termo.objects.filter(projeto=proj, estudante__turma=t)
        turmas.append({"turma": t, "matriculados": matriculados, "termos": termos.count(),
                       "devolvidos": termos.filter(devolvido_em__isnull=False).count()})
    pendentes_de_gerar = sum(max(x["matriculados"] - x["termos"], 0) for x in turmas)
    return render(request, "core/projeto.html", {
        "p": proj, "canais_termo": canais_termo, "turmas": turmas,
        "pendentes_de_gerar": pendentes_de_gerar, "aba": "projetos"})


@login_required(login_url=LOGIN)
def imprimir_termos(request, pk):
    _exigir_gestao(request.user)
    proj = get_object_or_404(Projeto.objects.select_related("unidade"), pk=pk)
    termos = (Termo.objects.filter(projeto=proj).select_related("estudante__turma")
              .prefetch_related("canais").order_by("estudante__turma__nome", "estudante__nome"))
    turma_id = request.GET.get("turma", "")
    if turma_id:
        termos = termos.filter(estudante__turma_id=turma_id)
    if request.GET.get("pendentes"):
        termos = termos.filter(devolvido_em__isnull=True)
    grupos = {}
    for t in termos:
        grupos.setdefault(t.estudante.turma.nome, []).append(t)
    return render(request, "core/imprimir_termos.html", {
        "p": proj, "termos": termos, "grupos": grupos, "unidade": proj.unidade,
        "ano": timezone.localdate().year})


# ---------------------------------------------------------------- devolução de termos
@login_required(login_url=LOGIN)
def devolucao(request):
    """
    Baixa dos termos devolvidos assinados. Aberta também à professora (só nas turmas dela):
    registrar devolução é atestar o recebimento de um papel, não decidir quem aparece.
    """
    turmas = _turmas_visiveis(request.user)
    termos_visiveis = Termo.objects.filter(estudante__turma__in=turmas)
    projetos_lista = Projeto.objects.filter(termos__in=termos_visiveis).distinct().order_by("-inicio")

    pode_gerenciar = _pode_gerenciar(request.user)
    if request.method == "POST":
        if not pode_gerenciar:
            raise PermissionDenied
        hoje = timezone.localdate()
        if request.POST.get("modo") == "codigo":
            codigo = request.POST.get("codigo", "").strip().upper()
            termo = termos_visiveis.select_related("estudante", "projeto").filter(codigo=codigo).first()
            if termo is None:
                messages.error(request, f"Nenhum termo com o código {codigo or '(vazio)'}. Confira o rodapé do papel.")
            elif termo.devolvido_em:
                messages.error(request, f"{termo.codigo} ({termo.estudante}) já tinha baixa em "
                                        f"{termo.devolvido_em:%d/%m/%Y}. Nada foi alterado.")
            else:
                termo.devolvido_em = hoje
                termo.devolucao_registrada_por = request.user
                termo.save(update_fields=["devolvido_em", "devolucao_registrada_por"])
                aviso = " Atenção: este termo tem revogação registrada." if hasattr(termo, "revogacao") else ""
                messages.success(request, f"Baixa registrada: {termo.codigo}, {termo.estudante}, "
                                          f"{termo.projeto}.{aviso}")
            return redirect(f"{request.path}?{request.POST.get('filtro', '')}")

        ids = request.POST.getlist("termo")
        marcados = termos_visiveis.filter(id__in=ids, devolvido_em__isnull=True)
        n = marcados.update(devolvido_em=hoje, devolucao_registrada_por=request.user)
        if n:
            messages.success(request, f"{n} devoluç{'ão registrada' if n == 1 else 'ões registradas'}.")
        else:
            messages.error(request, "Nenhum termo novo marcado.")
        return redirect(f"{request.path}?{request.POST.get('filtro', '')}")

    projeto_id = request.GET.get("projeto") or (str(projetos_lista[0].pk) if projetos_lista else "")
    turma_id = request.GET.get("turma", "")
    lista = []
    if projeto_id:
        lista = (termos_visiveis.filter(projeto_id=projeto_id).select_related("estudante__turma", "revogacao")
                 .order_by("estudante__turma__nome", "estudante__nome"))
        if turma_id:
            lista = lista.filter(estudante__turma_id=turma_id)
    total = len(lista)
    devolvidos = sum(1 for t in lista if t.devolvido_em)
    return render(request, "core/devolucao.html", {
        "projetos": projetos_lista, "turmas": turmas, "projeto_id": projeto_id, "turma_id": turma_id,
        "lista": lista, "total": total, "devolvidos": devolvidos,
        "filtro": request.GET.urlencode(), "aba": "devolucao", "pode_gerenciar": pode_gerenciar})


# ---------------------------------------------------------------- painel
from datetime import timedelta


def _termos_validos(qs, hoje):
    """Válido = devolvido assinado, sem revogação, dentro do prazo, criança matriculada."""
    return qs.filter(devolvido_em__isnull=False, revogacao__isnull=True,
                     validade__gte=hoje, estudante__ativo=True)


@login_required(login_url=LOGIN)
def painel(request):
    hoje = timezone.localdate()
    limite = hoje + timedelta(days=30)
    turmas = _turmas_visiveis(request.user)
    termos = (Termo.objects.filter(estudante__turma__in=turmas)
              .exclude(projeto__situacao=Projeto.Situacao.ENCERRADO))
    em_andamento = termos.filter(estudante__ativo=True, revogacao__isnull=True, validade__gte=hoje)
    validos = _termos_validos(termos, hoje)

    vencendo = (validos.filter(validade__lte=limite)
                .select_related("estudante__turma", "projeto").order_by("validade", "codigo"))

    projetos_lista = list(Projeto.objects.filter(termos__in=termos).distinct().order_by("-inicio"))
    projeto_id = request.GET.get("projeto") or (str(projetos_lista[0].pk) if projetos_lista else "")
    projeto_sel = next((p for p in projetos_lista if str(p.pk) == projeto_id), None)

    cobertura = []
    if projeto_sel:
        do_projeto = termos.filter(projeto=projeto_sel)
        for t in projeto_sel.turmas.filter(id__in=turmas).order_by("nome"):
            matriculados = t.estudantes.filter(ativo=True).count()
            da_turma = do_projeto.filter(estudante__turma=t, estudante__ativo=True)
            ok = _termos_validos(da_turma, hoje).count()
            aguardando = da_turma.filter(devolvido_em__isnull=True, revogacao__isnull=True).count()
            revogados = da_turma.filter(revogacao__isnull=False).count()
            sem_termo = matriculados - da_turma.count()
            cobertura.append({
                "turma": t, "matriculados": matriculados, "validos": ok,
                "pct": round(100 * ok / matriculados) if matriculados else 0,
                "aguardando": aguardando, "revogados": revogados, "sem_termo": max(sem_termo, 0)})

    ind = indicadores(turmas, hoje)
    return render(request, "core/painel.html", {
        "aba": "painel", "hoje": hoje,
        "matriculados": ind["matriculados"],
        "n_validos": ind["termos_validos"],
        "n_aguardando": ind["aguardando_devolucao"],
        "n_vencendo": ind["vencem_em_30_dias"],
        "n_revogados": ind["revogacoes"],
        "vencendo": vencendo[:50],
        "projetos": projetos_lista, "projeto_id": projeto_id, "projeto_sel": projeto_sel,
        "cobertura": cobertura})


# ---------------------------------------------------------------- revogação
from .models import Revogacao


@login_required(login_url=LOGIN)
def revogacao(request):
    """
    Registro da revogação do consentimento (art. 3º, § 4º; LGPD art. 8º, § 5º).
    Revogar é livre e gratuito para a família; o registro nunca é apagado.
    """
    _exigir_gestao(request.user)
    turmas = _turmas_visiveis(request.user)
    hoje = timezone.localdate()
    estudante_id = request.GET.get("estudante") or request.POST.get("estudante", "")
    estudante = None
    termos_abertos = []
    if estudante_id:
        estudante = get_object_or_404(Estudante.objects.select_related("turma"),
                                      pk=estudante_id, turma__in=turmas)
        termos_abertos = list(Termo.objects.filter(estudante=estudante, revogacao__isnull=True)
                              .select_related("projeto").order_by("-validade"))

    if request.method == "POST" and estudante:
        ids = request.POST.getlist("termo")
        meio = request.POST.get("meio", "")
        data = request.POST.get("data") or hoje.isoformat()
        obs = request.POST.get("observacao", "").strip()[:200]
        escolhidos = [t for t in termos_abertos if str(t.pk) in ids]
        if not escolhidos:
            messages.error(request, "Marque pelo menos um termo.")
        elif meio not in Revogacao.Meio.values:
            messages.error(request, "Informe como o aviso chegou.")
        else:
            with transaction.atomic():
                for t in escolhidos:
                    Revogacao.objects.create(termo=t, data=data, meio=meio,
                                             recebida_por=request.user, observacao=obs)
            messages.success(request, f"Revogação registrada para {estudante.nome}: "
                                      + ", ".join(t.codigo for t in escolhidos)
                                      + ". A partir de agora, a imagem dela(e) não pode ser publicada nesses projetos.")
            return redirect(f"{request.path}?estudante={estudante.pk}")

    grupos = []
    for t in turmas:
        grupos.append((t.nome, list(t.estudantes.order_by("nome").values("pk", "nome", "ativo"))))
    historico = (Revogacao.objects.filter(termo__estudante__turma__in=turmas)
                 .select_related("termo__estudante__turma", "termo__projeto", "recebida_por")
                 .order_by("-data", "-id")[:100])
    return render(request, "core/revogacao.html", {
        "aba": "revogacao", "hoje": hoje, "grupos": grupos, "estudante": estudante,
        "termos_abertos": termos_abertos, "meios": Revogacao.Meio.choices, "historico": historico})


# ---------------------------------------------------------------- antes de postar + API
"""
Verificação antes de publicar (art. 18 e Anexo I).

A tela usa JavaScript para consultar a API JSON abaixo sem recarregar a página.
A mesma regra de verificação roda de novo no servidor na hora de registrar a
publicação: o navegador nunca é a fonte da verdade.
"""
import json
from datetime import date as _date

from django.http import JsonResponse

from .models import Canal, Publicacao, RespostaChecklist

# Texto literal do Anexo I da portaria municipal.
# (número, pergunta, condição). Condição "termo": não se aplica a canal de uso interno, que
# independe de consentimento (art. 2º, § 1º). Condição "16anos": só se aplica se alguma
# criança liberada tiver 16 anos ou mais na data da publicação (art. 3º, § 3º).
CHECKLIST = [
    (1, "A imagem é estritamente necessária?", None),
    (2, "A finalidade é pedagógica e/ou institucional?", None),
    (3, "Há autorização válida e não genérica?", "termo"),
    (4, "A exposição é proporcional e isenta de riscos para o estudante?", None),
    (5, "Respeita o melhor interesse da criança?", None),
    (6, "A publicação evita nome completo, turma, endereço e rotina?", None),
    (7, "Não há nenhum estudante sem autorização visível na imagem?", None),
    (8, "A imagem NÃO envolve situação de vulnerabilidade, conflito, saúde ou violência?", None),
    (9, "O canal de divulgação é institucional e gerido por servidor responsável?", None),
    (10, "A postagem não gera dupla interpretação fora de contexto?", None),
    (11, "A imagem será armazenada com segurança e poderá ser removida rapidamente se necessário?", None),
    (12, "Existe termo de autorização específico, vigente e arquivado para este projeto ou atividade?", "termo"),
    (13, "Há registro do servidor responsável, da data, do canal e da finalidade da publicação?", None),
    (14, "Em caso de adolescente com dezesseis anos ou mais, houve sua manifestação, assistido pelo responsável legal?", "16anos"),
]
NAO_SE_APLICA = {"termo": "não se aplica: canal de uso interno (art. 2º, § 1º)",
                 "16anos": "não se aplica: nenhuma criança com 16 anos ou mais"}


def _idade(nascimento, em):
    if not nascimento:
        return 0
    return em.year - nascimento.year - ((em.month, em.day) < (nascimento.month, nascimento.day))


def _condicoes_nao_aplicaveis(canal, estudantes, data_pub):
    fora = set()
    if not canal.exige_termo:
        fora.add("termo")
    if not any(_idade(e.data_nascimento, data_pub) >= 16 for e in estudantes):
        fora.add("16anos")
    return fora



def verificar_publicacao(projeto, canal, data_pub, estudantes):
    """
    Devolve (liberados, bloqueados). Cada bloqueado leva o motivo em linguagem simples.
    Regra: canal ativo; se o canal exige termo, a criança precisa de termo do projeto,
    devolvido assinado, sem revogação, com validade até a data e com esse canal autorizado.
    """
    liberados, bloqueados = [], []
    termos = {t.estudante_id: t for t in Termo.objects.filter(projeto=projeto, estudante__in=estudantes)
              .select_related("revogacao").prefetch_related("canais")}
    for e in estudantes:
        motivo = None
        if not canal.ativo:
            motivo = "canal desativado"
        elif not e.ativo:
            motivo = "criança não está mais matriculada"
        elif canal.exige_termo:
            t = termos.get(e.pk)
            if t is None:
                motivo = "sem termo para este projeto"
            elif hasattr(t, "revogacao"):
                motivo = f"autorização revogada em {t.revogacao.data:%d/%m/%Y}"
            elif t.devolvido_em is None:
                motivo = f"termo {t.codigo} ainda não foi devolvido assinado"
            elif t.validade < data_pub:
                motivo = f"termo {t.codigo} venceu em {t.validade:%d/%m/%Y}"
            elif canal not in t.canais.all():
                motivo = f"o termo {t.codigo} não autoriza {canal.nome}"
        if motivo:
            bloqueados.append({"id": e.pk, "nome": e.nome, "motivo": motivo})
        else:
            liberados.append({"id": e.pk, "nome": e.nome})
    return liberados, bloqueados


def _api_exigir_gestao(request):
    if not request.user.is_authenticated:
        return JsonResponse({"erro": "não autenticado"}, status=401)
    if not _pode_gerenciar(request.user):
        return JsonResponse({"erro": "sem permissão"}, status=403)
    return None


def api_projetos(request):
    """GET /api/projetos/ — projetos não encerrados, com canais e turmas."""
    if (negado := _api_exigir_gestao(request)):
        return negado
    visiveis = _turmas_visiveis(request.user)
    dados = []
    for p in (Projeto.objects.exclude(situacao=Projeto.Situacao.ENCERRADO)
              .prefetch_related("canais", "turmas").order_by("-inicio")):
        dados.append({
            "id": p.pk, "nome": p.nome, "finalidade": p.finalidade,
            "validade": p.validade.isoformat(),
            "canais": [{"id": c.pk, "nome": c.nome, "ativo": c.ativo, "exige_termo": c.exige_termo}
                       for c in p.canais.all()],
            "turmas": [{"id": t.pk, "nome": t.nome} for t in p.turmas.all() if t in visiveis],
        })
    return JsonResponse({"projetos": dados})


def api_estudantes_turma(request, pk):
    """GET /api/turmas/<id>/estudantes/ — crianças matriculadas na turma."""
    if (negado := _api_exigir_gestao(request)):
        return negado
    turma = get_object_or_404(_turmas_visiveis(request.user), pk=pk)
    return JsonResponse({"turma": turma.nome, "estudantes": [
        {"id": e.pk, "nome": e.nome} for e in turma.estudantes.filter(ativo=True).order_by("nome")]})


@require_POST
def api_verificar(request):
    """
    POST /api/verificar/  corpo JSON: {"projeto": id, "canal": id, "data": "AAAA-MM-DD", "estudantes": [ids]}
    Resposta: {"liberados": [...], "bloqueados": [{"id", "nome", "motivo"}]}
    """
    if (negado := _api_exigir_gestao(request)):
        return negado
    try:
        corpo = json.loads(request.body)
        projeto = Projeto.objects.get(pk=corpo["projeto"])
        canal = projeto.canais.get(pk=corpo["canal"])
        data_pub = _date.fromisoformat(corpo["data"])
        ids = [int(i) for i in corpo["estudantes"]]
    except (KeyError, ValueError, TypeError, json.JSONDecodeError, Projeto.DoesNotExist, Canal.DoesNotExist):
        return JsonResponse({"erro": "dados inválidos"}, status=400)
    estudantes = list(Estudante.objects.filter(pk__in=ids, turma__in=_turmas_visiveis(request.user))
                      .order_by("nome"))
    liberados, bloqueados = verificar_publicacao(projeto, canal, data_pub, estudantes)
    ids_lib = {x["id"] for x in liberados}
    fora = _condicoes_nao_aplicaveis(canal, [e for e in estudantes if e.pk in ids_lib], data_pub)
    return JsonResponse({"canal_exige_termo": canal.exige_termo,
                         "nao_se_aplica": {c: NAO_SE_APLICA[c] for c in fora},
                         "liberados": liberados, "bloqueados": bloqueados})


@login_required(login_url=LOGIN)
def antes_de_postar(request):
    _exigir_gestao(request.user)
    return render(request, "core/antes_de_postar.html", {
        "aba": "postar", "hoje": timezone.localdate(), "checklist": CHECKLIST,
        "publicacoes": (Publicacao.objects.select_related("projeto", "canal", "servidor")
                        .prefetch_related("estudantes").order_by("-data", "-id")[:30])})


@login_required(login_url=LOGIN)
@require_POST
def registrar_publicacao(request):
    _exigir_gestao(request.user)
    try:
        projeto = Projeto.objects.get(pk=request.POST["projeto"])
        canal = projeto.canais.get(pk=request.POST["canal"])
        data_pub = _date.fromisoformat(request.POST["data"])
        ids = [int(i) for i in request.POST.getlist("estudante")]
    except (KeyError, ValueError, Projeto.DoesNotExist, Canal.DoesNotExist):
        messages.error(request, "Dados da publicação incompletos. Faça a verificação de novo.")
        return redirect("antes_de_postar")
    finalidade = request.POST.get("finalidade", "").strip()
    estudantes = list(Estudante.objects.filter(pk__in=ids, turma__in=_turmas_visiveis(request.user)))
    liberados, bloqueados = verificar_publicacao(projeto, canal, data_pub, estudantes)
    fora = _condicoes_nao_aplicaveis(canal, estudantes, data_pub)
    respostas = {n: (cond in fora) or request.POST.get(f"item{n}") == "sim" for n, _, cond in CHECKLIST}

    if bloqueados:
        messages.error(request, "Alguma criança deixou de estar liberada desde a verificação. Verifique de novo.")
    elif not liberados:
        messages.error(request, "Nenhuma criança liberada para registrar.")
    elif not finalidade:
        messages.error(request, "Informe a finalidade da publicação.")
    elif not all(respostas.values()):
        messages.error(request, "Todos os itens do checklist precisam estar confirmados. "
                                "Se algum não se aplica à publicação, ela não deve ser feita.")
    else:
        with transaction.atomic():
            pub = Publicacao.objects.create(projeto=projeto, canal=canal, data=data_pub,
                                            finalidade=finalidade, servidor=request.user,
                                            checklist_respondido=True)
            pub.estudantes.set([e["id"] for e in liberados])
            RespostaChecklist.objects.bulk_create([
                RespostaChecklist(publicacao=pub, item=n, resposta=respostas[n],
                                  pergunta=(f"{p} [{NAO_SE_APLICA[cond]}]" if cond in fora else p)[:200])
                for n, p, cond in CHECKLIST])
        messages.success(request, f"Publicação registrada: {projeto.nome}, {canal.nome}, "
                                  f"{data_pub:%d/%m/%Y}, {len(liberados)} criança(s).")
    return redirect("antes_de_postar")


# ---------------------------------------------------------------- API de consulta
"""
API JSON do Autorizei. Documentação navegável em /api/.

Regras de acesso iguais às das telas:
- sem login: 401;
- leitura: gestão, secretaria e professora (esta só enxerga as turmas dela);
- escrita (baixa de termo): só gestão e secretaria, senão 403.
"""
from django.views.decorators.http import require_GET


def _api_exigir_login(request):
    if not request.user.is_authenticated:
        return JsonResponse({"erro": "não autenticado"}, status=401)
    if not (request.user.is_superuser or _perfil(request.user)):
        return JsonResponse({"erro": "usuário sem perfil de acesso"}, status=403)
    return None


def _situacao_termo(t, hoje):
    if hasattr(t, "revogacao"):
        return "revogado"
    if t.validade < hoje:
        return "vencido"
    if t.devolvido_em is None:
        return "aguardando"
    return "valido"


def _termo_json(t, hoje):
    return {"codigo": t.codigo, "projeto": {"id": t.projeto_id, "nome": t.projeto.nome},
            "estudante": {"id": t.estudante_id, "nome": t.estudante.nome, "turma": t.estudante.turma.nome},
            "validade": t.validade.isoformat(),
            "devolvido_em": t.devolvido_em.isoformat() if t.devolvido_em else None,
            "canais": [c.nome for c in t.canais.all()],
            "situacao": _situacao_termo(t, hoje)}


def indicadores(turmas, hoje):
    """Os cinco números do Painel. Usado pela tela e pela API."""
    termos = (Termo.objects.filter(estudante__turma__in=turmas)
              .exclude(projeto__situacao=Projeto.Situacao.ENCERRADO))
    em_andamento = termos.filter(estudante__ativo=True, revogacao__isnull=True, validade__gte=hoje)
    validos = _termos_validos(termos, hoje)
    return {
        "matriculados": Estudante.objects.filter(turma__in=turmas, ativo=True).count(),
        "termos_validos": validos.count(),
        "aguardando_devolucao": em_andamento.filter(devolvido_em__isnull=True).count(),
        "vencem_em_30_dias": validos.filter(validade__lte=hoje + timedelta(days=30)).count(),
        "revogacoes": termos.filter(revogacao__isnull=False).count(),
    }


@require_GET
def api_painel(request):
    """GET /api/painel/ — indicadores do Painel."""
    if (negado := _api_exigir_login(request)):
        return negado
    hoje = timezone.localdate()
    return JsonResponse({"data": hoje.isoformat(),
                         "indicadores": indicadores(_turmas_visiveis(request.user), hoje)})


@require_GET
def api_estudantes(request):
    """GET /api/estudantes/?turma=<id>&situacao=matriculados|saidas|todos"""
    if (negado := _api_exigir_login(request)):
        return negado
    qs = Estudante.objects.filter(turma__in=_turmas_visiveis(request.user)).select_related("turma")
    if request.GET.get("turma"):
        qs = qs.filter(turma_id=request.GET["turma"])
    situacao = request.GET.get("situacao", "matriculados")
    if situacao == "matriculados":
        qs = qs.filter(ativo=True)
    elif situacao == "saidas":
        qs = qs.filter(ativo=False)
    return JsonResponse({"estudantes": [
        {"id": e.pk, "nome": e.nome, "turma": {"id": e.turma_id, "nome": e.turma.nome},
         "data_nascimento": e.data_nascimento.isoformat() if e.data_nascimento else None,
         "matriculado": e.ativo, "data_saida": e.data_saida.isoformat() if e.data_saida else None}
        for e in qs.order_by("turma__nome", "nome")]})


@require_GET
def api_estudante(request, pk):
    """GET /api/estudantes/<id>/ — dados da criança e situação de cada termo dela."""
    if (negado := _api_exigir_login(request)):
        return negado
    e = get_object_or_404(Estudante.objects.select_related("turma"),
                          pk=pk, turma__in=_turmas_visiveis(request.user))
    hoje = timezone.localdate()
    termos = (e.termos.select_related("projeto", "estudante__turma", "revogacao")
              .prefetch_related("canais").order_by("-validade"))
    dados = {"id": e.pk, "nome": e.nome, "turma": {"id": e.turma_id, "nome": e.turma.nome},
             "data_nascimento": e.data_nascimento.isoformat() if e.data_nascimento else None,
             "matriculado": e.ativo, "termos": [_termo_json(t, hoje) for t in termos]}
    if _pode_gerenciar(request.user):  # contato dos responsáveis: só gestão e secretaria (art. 5º)
        dados["responsaveis"] = [{"nome": r.nome, "telefone": r.telefone, "email": r.email}
                                 for r in e.responsaveis.all()]
    return JsonResponse(dados)


@require_GET
def api_termos(request):
    """GET /api/termos/?projeto=<id>&turma=<id>&situacao=valido|aguardando|vencido|revogado"""
    if (negado := _api_exigir_login(request)):
        return negado
    hoje = timezone.localdate()
    qs = (Termo.objects.filter(estudante__turma__in=_turmas_visiveis(request.user))
          .select_related("projeto", "estudante__turma", "revogacao").prefetch_related("canais")
          .order_by("codigo"))
    if request.GET.get("projeto"):
        qs = qs.filter(projeto_id=request.GET["projeto"])
    if request.GET.get("turma"):
        qs = qs.filter(estudante__turma_id=request.GET["turma"])
    lista = [_termo_json(t, hoje) for t in qs]
    if request.GET.get("situacao"):
        lista = [t for t in lista if t["situacao"] == request.GET["situacao"]]
    return JsonResponse({"total": len(lista), "termos": lista})


@require_POST
def api_devolucao(request, codigo):
    """POST /api/termos/<codigo>/devolucao/ — registra a devolução do termo assinado."""
    if (negado := _api_exigir_gestao(request)):
        return negado
    termo = get_object_or_404(Termo.objects.select_related("projeto", "estudante__turma"),
                              codigo=codigo.strip().upper(),
                              estudante__turma__in=_turmas_visiveis(request.user))
    if termo.devolvido_em:
        return JsonResponse({"erro": f"termo já devolvido em {termo.devolvido_em:%d/%m/%Y}"}, status=409)
    termo.devolvido_em = timezone.localdate()
    termo.devolucao_registrada_por = request.user
    termo.save(update_fields=["devolvido_em", "devolucao_registrada_por"])
    return JsonResponse(_termo_json(termo, timezone.localdate()), status=200)


@login_required(login_url=LOGIN)
def api_documentacao(request):
    return render(request, "core/api.html", {"aba": "api"})
