"""
Importa a massa de dados fictícios (turmas, responsáveis e estudantes) a partir do CSV.
Uso:  python manage.py importar_ficticios autorizei-dados-ficticios.csv
Pode rodar mais de uma vez: o que já existe não é duplicado.
"""
import csv
from datetime import datetime

from django.core.management.base import BaseCommand
from django.db import transaction

from ...models import Estudante, Responsavel, Turma, Unidade

NOME_UNIDADE = "Unidade de Educação Infantil Modelo"


class Command(BaseCommand):
    help = "Importa estudantes e responsáveis fictícios de um CSV separado por ponto e vírgula."

    def add_arguments(self, parser):
        parser.add_argument("arquivo", help="caminho do CSV")

    @transaction.atomic
    def handle(self, *args, **opcoes):
        unidade, _ = Unidade.objects.get_or_create(nome=NOME_UNIDADE)
        novos = 0
        with open(opcoes["arquivo"], encoding="utf-8-sig", newline="") as f:
            for linha in csv.DictReader(f, delimiter=";"):
                turma, _ = Turma.objects.get_or_create(unidade=unidade, nome=linha["turma"])
                responsavel, _ = Responsavel.objects.get_or_create(
                    nome=linha["responsavel"], telefone=linha["telefone"],
                    defaults={"email": linha["email"]})
                nascimento = datetime.strptime(linha["data_nascimento"], "%d/%m/%Y").date()
                estudante, criado = Estudante.objects.get_or_create(
                    nome=linha["estudante"], turma=turma,
                    defaults={"data_nascimento": nascimento})
                estudante.responsaveis.add(responsavel)
                novos += criado
        self.stdout.write(self.style.SUCCESS(
            f"Pronto: {novos} estudantes novos. Total na unidade: "
            f"{Estudante.objects.filter(turma__unidade=unidade).count()}."))
