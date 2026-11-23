from django import forms

from .models import Turma


class NovoEstudanteForm(forms.Form):
    nome = forms.CharField(label="Nome da criança", max_length=140)
    data_nascimento = forms.DateField(
        label="Data de nascimento", required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    turma = forms.ModelChoiceField(label="Turma", queryset=Turma.objects.none(),
                                   empty_label="Escolha a turma")
    responsavel_nome = forms.CharField(label="Nome do responsável legal", max_length=140)
    responsavel_telefone = forms.CharField(label="Telefone do responsável", max_length=20,
                                           required=False)
    responsavel_email = forms.EmailField(label="E-mail do responsável", required=False)

    def __init__(self, *args, turmas=None, **kwargs):
        super().__init__(*args, **kwargs)
        if turmas is not None:
            self.fields["turma"].queryset = turmas
