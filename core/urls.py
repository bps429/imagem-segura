from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path("", views.painel, name="painel"),
    path("entrar/", auth_views.LoginView.as_view(template_name="core/login.html",
                                                 redirect_authenticated_user=True,
                                                 next_page="painel"), name="entrar"),
    path("sair/", auth_views.LogoutView.as_view(next_page="entrar"), name="sair"),
    path("estudantes/", views.estudantes, name="estudantes"),
    path("estudantes/<int:pk>/saida/", views.dar_saida, name="dar_saida"),
    path("estudantes/<int:pk>/reativar/", views.reativar, name="reativar"),
    path("devolucao/", views.devolucao, name="devolucao"),
    path("revogacao/", views.revogacao, name="revogacao"),
    path("antes-de-postar/", views.antes_de_postar, name="antes_de_postar"),
    path("antes-de-postar/registrar/", views.registrar_publicacao, name="registrar_publicacao"),
    path("api/", views.api_documentacao, name="api_documentacao"),
    path("api/painel/", views.api_painel, name="api_painel"),
    path("api/estudantes/", views.api_estudantes, name="api_estudantes"),
    path("api/estudantes/<int:pk>/", views.api_estudante, name="api_estudante"),
    path("api/termos/", views.api_termos, name="api_termos"),
    path("api/termos/<str:codigo>/devolucao/", views.api_devolucao, name="api_devolucao"),
    path("api/projetos/", views.api_projetos, name="api_projetos"),
    path("api/turmas/<int:pk>/estudantes/", views.api_estudantes_turma, name="api_estudantes_turma"),
    path("api/verificar/", views.api_verificar, name="api_verificar"),
    path("projetos/", views.projetos, name="projetos"),
    path("projetos/<int:pk>/", views.projeto, name="projeto"),
    path("projetos/<int:pk>/imprimir/", views.imprimir_termos, name="imprimir_termos"),
]
