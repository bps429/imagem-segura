"""
Testes automatizados do Autorizei.

Rodar:  python manage.py test --settings=config.settings_teste

Cada teste confere uma regra da portaria municipal ou uma regra de acesso.
Os dados são criados do zero em cada execução, num banco temporário.
"""
import json
from datetime import date, timedelta

from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import (Canal, Estudante, PerfilUsuario, Projeto, Publicacao, Responsavel,
                     Revogacao, Termo, Turma, Unidade)
from .views import CHECKLIST, _prefixo, verificar_publicacao

HOJE = timezone.localdate()


class Base(TestCase):
    """Cenário comum: uma unidade, duas turmas, um projeto com Instagram, mural e Facebook."""

    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser("gestao", "g@x.com", "senha-forte-1")
        cls.unidade = Unidade.objects.create(nome="CEMEI Teste")
        cls.t1 = Turma.objects.create(unidade=cls.unidade, nome="Berçário 1A")
        cls.t2 = Turma.objects.create(unidade=cls.unidade, nome="Maternal A")
        cls.ana = Estudante.objects.create(nome="Ana", turma=cls.t1, data_nascimento=date(2025, 5, 1))
        cls.bia = Estudante.objects.create(nome="Bia", turma=cls.t1, data_nascimento=date(2025, 6, 1))
        cls.caio = Estudante.objects.create(nome="Caio", turma=cls.t2, data_nascimento=date(2023, 7, 1))
        cls.insta = Canal.objects.create(nome="Instagram", tipo="externo", exige_termo=True, ativo=True)
        cls.mural = Canal.objects.create(nome="Mural", tipo="interno", exige_termo=False, ativo=True)
        cls.face = Canal.objects.create(nome="Facebook", tipo="externo", exige_termo=True, ativo=False)
        cls.proj = Projeto.objects.create(unidade=cls.unidade, nome="Semana da Criança 2026",
                                          finalidade="Divulgação", validade=HOJE + timedelta(days=90),
                                          criado_por=cls.admin)
        cls.proj.turmas.set([cls.t1, cls.t2])
        cls.proj.canais.set([cls.insta, cls.mural, cls.face])

        cls.prof = User.objects.create_user("prof", password="senha-forte-2")
        perfil = PerfilUsuario.objects.create(usuario=cls.prof, unidade=cls.unidade, tipo="professora")
        perfil.turmas.set([cls.t1])

    def entrar_gestao(self):
        self.client.force_login(self.admin)

    def entrar_professora(self):
        self.client.force_login(self.prof)

    def gerar_termos(self):
        self.entrar_gestao()
        self.client.post(reverse("projeto", args=[self.proj.pk]))
        return {t.estudante_id: t for t in Termo.objects.all()}


class CodigoDoTermoTest(TestCase):
    def test_prefixo_ignora_preposicoes_e_usa_o_ano(self):
        self.assertEqual(_prefixo("Semana da Criança 2026"), "SC26")
        self.assertEqual(_prefixo("Comer e Brincar na Escola 2026"), "CBE26")


class ModeloTest(Base):
    def test_termo_generico_nao_existe_um_termo_por_projeto_e_estudante(self):
        """Art. 3º, § 1º: o banco recusa um segundo termo da mesma criança no mesmo projeto."""
        Termo.objects.create(codigo="X-1", projeto=self.proj, estudante=self.ana, validade=HOJE)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Termo.objects.create(codigo="X-2", projeto=self.proj, estudante=self.ana, validade=HOJE)

    def test_estudante_com_termo_nao_pode_ser_apagado(self):
        """Art. 17: o termo é prova; apagar a criança levaria o termo junto."""
        Termo.objects.create(codigo="X-1", projeto=self.proj, estudante=self.ana, validade=HOJE)
        with self.assertRaises(ProtectedError):
            self.ana.delete()


class EstudantesTest(Base):
    def test_cadastrar_crianca_com_responsavel(self):
        self.entrar_gestao()
        self.client.post(reverse("estudantes"), {
            "nome": "Davi", "data_nascimento": "2024-01-10", "turma": self.t1.pk,
            "responsavel_nome": "Mãe do Davi", "responsavel_telefone": "", "responsavel_email": ""})
        davi = Estudante.objects.get(nome="Davi")
        self.assertEqual(davi.turma, self.t1)
        self.assertEqual(davi.responsaveis.get().nome, "Mãe do Davi")

    def test_dar_saida_nao_apaga_e_reativar_desfaz(self):
        self.entrar_gestao()
        self.client.post(reverse("dar_saida", args=[self.ana.pk]), {"data_saida": "2026-09-01"})
        self.ana.refresh_from_db()
        self.assertFalse(self.ana.ativo)
        self.assertEqual(self.ana.data_saida, date(2026, 9, 1))
        self.client.post(reverse("reativar", args=[self.ana.pk]))
        self.ana.refresh_from_db()
        self.assertTrue(self.ana.ativo)
        self.assertIsNone(self.ana.data_saida)


class TermosTest(Base):
    def test_gera_um_termo_por_crianca_com_codigos_em_sequencia(self):
        termos = self.gerar_termos()
        self.assertEqual(len(termos), 3)
        self.assertEqual(sorted(t.codigo for t in termos.values()), ["SC26-0001", "SC26-0002", "SC26-0003"])

    def test_termo_so_autoriza_canal_externo_e_ativo(self):
        """Mural não exige termo (art. 2º, § 1º) e Facebook está desativado."""
        termo = self.gerar_termos()[self.ana.pk]
        self.assertEqual(list(termo.canais.all()), [self.insta])

    def test_gerar_de_novo_nao_duplica_e_cobre_quem_entrou_depois(self):
        self.gerar_termos()
        Estudante.objects.create(nome="Nova", turma=self.t1)
        self.client.post(reverse("projeto", args=[self.proj.pk]))
        self.assertEqual(Termo.objects.count(), 4)
        self.assertTrue(Termo.objects.filter(estudante__nome="Nova", codigo="SC26-0004").exists())

    def test_impressao_usa_o_modelo_do_anexo_iii(self):
        self.gerar_termos()
        html = self.client.get(reverse("imprimir_termos", args=[self.proj.pk])).content.decode()
        self.assertIn("Anexo III", html)
        self.assertIn("CLÁUSULA QUARTA", html)
        self.assertIn("SC26-0001", html)


class DevolucaoERevogacaoTest(Base):
    def test_baixa_pelo_codigo_aceita_minusculas_e_nao_repete(self):
        self.gerar_termos()
        self.client.post(reverse("devolucao"), {"modo": "codigo", "codigo": " sc26-0001 "})
        termo = Termo.objects.get(codigo="SC26-0001")
        self.assertEqual(termo.devolvido_em, HOJE)
        self.assertEqual(termo.devolucao_registrada_por, self.admin)
        resposta = self.client.post(reverse("devolucao"), {"modo": "codigo", "codigo": "SC26-0001"}, follow=True)
        self.assertContains(resposta, "já tinha baixa")

    def test_revogacao_registra_quem_recebeu_e_como(self):
        termo = self.gerar_termos()[self.ana.pk]
        self.client.post(reverse("revogacao"), {"estudante": self.ana.pk, "termo": [termo.pk],
                                                "meio": "telefone", "data": HOJE.isoformat()})
        rev = Revogacao.objects.get(termo=termo)
        self.assertEqual((rev.meio, rev.recebida_por), ("telefone", self.admin))


class PainelTest(Base):
    def test_valido_exige_assinado_no_prazo_sem_revogacao(self):
        termos = self.gerar_termos()
        Termo.objects.filter(pk__in=[termos[self.ana.pk].pk, termos[self.bia.pk].pk]).update(devolvido_em=HOJE)
        Revogacao.objects.create(termo=termos[self.bia.pk], meio="telefone", recebida_por=self.admin)
        ctx = self.client.get(reverse("painel")).context
        self.assertEqual(ctx["n_validos"], 1)      # só a Ana
        self.assertEqual(ctx["n_aguardando"], 1)   # o Caio
        self.assertEqual(ctx["n_revogados"], 1)    # a Bia

    def test_crianca_que_saiu_deixa_de_contar(self):
        termos = self.gerar_termos()
        Termo.objects.filter(pk=termos[self.ana.pk].pk).update(devolvido_em=HOJE)
        self.ana.ativo = False
        self.ana.save()
        self.assertEqual(self.client.get(reverse("painel")).context["n_validos"], 0)


class VerificacaoAntesDePostarTest(Base):
    def motivos(self, canal, data_pub=None):
        lib, blo = verificar_publicacao(self.proj, canal, data_pub or HOJE, [self.ana, self.bia, self.caio])
        return [e["nome"] for e in lib], {e["nome"]: e["motivo"] for e in blo}

    def test_cada_motivo_de_bloqueio(self):
        termos = self.gerar_termos()
        Termo.objects.filter(pk=termos[self.ana.pk].pk).update(devolvido_em=HOJE)
        Termo.objects.filter(pk=termos[self.bia.pk].pk).update(devolvido_em=HOJE)
        Revogacao.objects.create(termo=termos[self.bia.pk], meio="email", recebida_por=self.admin)
        liberados, bloqueados = self.motivos(self.insta)
        self.assertEqual(liberados, ["Ana"])
        self.assertIn("revogada", bloqueados["Bia"])
        self.assertIn("não foi devolvido", bloqueados["Caio"])

    def test_termo_vencido_bloqueia(self):
        termo = self.gerar_termos()[self.ana.pk]
        Termo.objects.filter(pk=termo.pk).update(devolvido_em=HOJE, validade=HOJE)
        _, bloqueados = self.motivos(self.insta, HOJE + timedelta(days=1))
        self.assertIn("venceu", bloqueados["Ana"])

    def test_canal_desativado_bloqueia_todos(self):
        self.gerar_termos()
        liberados, bloqueados = self.motivos(self.face)
        self.assertEqual(liberados, [])
        self.assertEqual(set(bloqueados.values()), {"canal desativado"})

    def test_mural_interno_nao_exige_termo(self):
        liberados, _ = self.motivos(self.mural)
        self.assertEqual(len(liberados), 3)


class ApiTest(Base):
    def corpo(self, **extra):
        dados = {"projeto": self.proj.pk, "canal": self.insta.pk, "data": HOJE.isoformat(),
                 "estudantes": [self.ana.pk]}
        dados.update(extra)
        return json.dumps(dados)

    def test_sem_login_recebe_401(self):
        self.assertEqual(self.client.get(reverse("api_projetos")).status_code, 401)

    def test_professora_recebe_403(self):
        self.entrar_professora()
        self.assertEqual(self.client.get(reverse("api_projetos")).status_code, 403)

    def test_json_invalido_recebe_400(self):
        self.entrar_gestao()
        r = self.client.post(reverse("api_verificar"), "isso não é json", content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_verificar_responde_em_json(self):
        self.entrar_gestao()
        r = self.client.post(reverse("api_verificar"), self.corpo(), content_type="application/json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["bloqueados"][0]["motivo"], "sem termo para este projeto")

    def test_lista_de_estudantes_da_turma(self):
        self.entrar_gestao()
        r = self.client.get(reverse("api_estudantes_turma", args=[self.t1.pk])).json()
        self.assertEqual([e["nome"] for e in r["estudantes"]], ["Ana", "Bia"])


class RegistroDePublicacaoTest(Base):
    def form(self, canal, itens):
        dados = {"projeto": self.proj.pk, "canal": canal.pk, "data": HOJE.isoformat(),
                 "estudante": [self.ana.pk], "finalidade": "Post da semana"}
        dados.update({f"item{n}": "sim" for n in itens})
        return dados

    def test_checklist_incompleto_nao_registra(self):
        self.entrar_gestao()
        self.client.post(reverse("registrar_publicacao"), self.form(self.mural, range(1, 10)))
        self.assertEqual(Publicacao.objects.count(), 0)

    def test_checklist_completo_registra_os_14_itens_do_anexo_i(self):
        self.entrar_gestao()
        itens = [n for n, _, cond in CHECKLIST if cond is None]  # mural: itens de termo e de 16 anos não se aplicam
        self.client.post(reverse("registrar_publicacao"), self.form(self.mural, itens))
        pub = Publicacao.objects.get()
        self.assertEqual(pub.respostas.count(), 14)
        self.assertIn("não se aplica", pub.respostas.get(item=12).pergunta)
        self.assertEqual(pub.servidor, self.admin)

    def test_crianca_bloqueada_nao_entra_mesmo_forjando_o_formulario(self):
        """O navegador não é a fonte da verdade: o servidor verifica de novo."""
        self.entrar_gestao()
        self.client.post(reverse("registrar_publicacao"), self.form(self.insta, range(1, 15)))
        self.assertEqual(Publicacao.objects.count(), 0)


class PermissoesTest(Base):
    def test_sem_login_vai_para_a_tela_de_entrada(self):
        r = self.client.get(reverse("painel"))
        self.assertRedirects(r, "/entrar/?next=/", fetch_redirect_response=False)

    def test_login_leva_ao_painel(self):
        r = self.client.post(reverse("entrar"), {"username": "prof", "password": "senha-forte-2"})
        self.assertRedirects(r, reverse("painel"), fetch_redirect_response=False)

    def test_professora_so_ve_as_turmas_dela(self):
        """Art. 5º, minimização: a professora da Berçário 1A não vê o Maternal A."""
        self.entrar_professora()
        html = self.client.get(reverse("estudantes")).content.decode()
        self.assertIn("Ana", html)
        self.assertNotIn("Caio", html)

    def test_professora_nao_altera_nada(self):
        self.gerar_termos()
        self.entrar_professora()
        rotas = [("devolucao", [], {"modo": "codigo", "codigo": "SC26-0001"}),
                 ("dar_saida", [self.ana.pk], {}),
                 ("revogacao", [], {}),
                 ("projeto", [self.proj.pk], {}),
                 ("registrar_publicacao", [], {})]
        for nome, args, dados in rotas:
            with self.subTest(rota=nome):
                self.assertEqual(self.client.post(reverse(nome, args=args), dados).status_code, 403)
        self.assertIsNone(Termo.objects.get(codigo="SC26-0001").devolvido_em)


class ApiConsultaTest(Base):
    def test_painel_em_json_bate_com_a_tela(self):
        termos = self.gerar_termos()
        Termo.objects.filter(pk=termos[self.ana.pk].pk).update(devolvido_em=HOJE)
        api = self.client.get(reverse("api_painel")).json()["indicadores"]
        tela = self.client.get(reverse("painel")).context
        self.assertEqual(api["termos_validos"], tela["n_validos"])
        self.assertEqual(api["matriculados"], 3)

    def test_situacao_dos_termos(self):
        termos = self.gerar_termos()
        Termo.objects.filter(pk=termos[self.ana.pk].pk).update(devolvido_em=HOJE)
        Revogacao.objects.create(termo=termos[self.bia.pk], meio="email", recebida_por=self.admin)
        situacoes = {t["estudante"]["nome"]: t["situacao"]
                     for t in self.client.get(reverse("api_termos")).json()["termos"]}
        self.assertEqual(situacoes, {"Ana": "valido", "Bia": "revogado", "Caio": "aguardando"})
        so_validos = self.client.get(reverse("api_termos"), {"situacao": "valido"}).json()
        self.assertEqual(so_validos["total"], 1)

    def test_professora_le_so_a_turma_dela_e_sem_contato_dos_responsaveis(self):
        self.ana.responsaveis.add(Responsavel.objects.create(nome="Mãe", telefone="(17) 90000-0000"))
        self.entrar_professora()
        nomes = [e["nome"] for e in self.client.get(reverse("api_estudantes")).json()["estudantes"]]
        self.assertEqual(nomes, ["Ana", "Bia"])
        self.assertNotIn("responsaveis", self.client.get(reverse("api_estudante", args=[self.ana.pk])).json())
        self.assertEqual(self.client.get(reverse("api_estudante", args=[self.caio.pk])).status_code, 404)

    def test_devolucao_pela_api(self):
        self.gerar_termos()
        url = reverse("api_devolucao", args=["sc26-0001"])
        r = self.client.post(url)
        self.assertEqual((r.status_code, r.json()["situacao"]), (200, "valido"))
        self.assertEqual(self.client.post(url).status_code, 409)
        self.entrar_professora()
        self.assertEqual(self.client.post(reverse("api_devolucao", args=["SC26-0002"])).status_code, 403)

    def test_documentacao_da_api(self):
        self.entrar_professora()
        self.assertContains(self.client.get(reverse("api_documentacao")), "/api/termos/")


class RecursosVisiveisDeAcessibilidadeTest(Base):
    def test_barra_e_vlibras_em_todas_as_telas_inclusive_login(self):
        self.assertContains(self.client.get(reverse("entrar")), "vlibras.gov.br")
        self.entrar_gestao()
        for rota in ["painel", "estudantes", "devolucao", "api_documentacao"]:
            with self.subTest(rota=rota):
                html = self.client.get(reverse(rota)).content.decode()
                self.assertIn("Alto contraste", html)
                self.assertIn("Aumentar o tamanho do texto", html)
                self.assertIn("vlibras-plugin.js", html)
