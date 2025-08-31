from django import forms
from .models import CotasFundo
from django.contrib.auth.models import Group, User
from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import FundInfo, UserExtended, CnabRules, XmlConversor
from django.core.validators import FileExtensionValidator
from django.core.exceptions import ValidationError


class UserForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        fields = UserCreationForm.Meta.fields + ("email",)

class FundRegistrationForm(forms.ModelForm):
    class Meta:
        model = FundInfo
        exclude = ('user', 'data_registro')

class LoginForm(forms.Form):
    username = forms.CharField(label='Username')
    password = forms.CharField(label='Password', widget=forms.PasswordInput)

class RegistrationForm(UserCreationForm):
    email = forms.EmailField(max_length=200, help_text='Obrigatório.')

    class Meta:
        model = User
        fields = ("username", "email", "password1", "password2")

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']

        if commit:
            user.save()
        return user
    
    def clean_email(self):
        email = self.cleaned_data.get('email')
        username = self.cleaned_data.get('username')
        if email and User.objects.filter(email=email).exclude(username=username).exists():
            raise forms.ValidationError('Email addresses must be unique.')
        return email

class UserAccess:

    def __init__(self, user):

        self.user = user

    def get_user_access(self):

        try:
            user_extended = UserExtended.objects.get(user=self.user)
            superuser = user_extended.created_by
            funds_created_by_superuser = FundInfo.objects.filter(user_id=superuser).values_list('cnpj_fundo', flat=True).distinct()
            funds_name = FundInfo.objects.filter(user_id=superuser).values_list('nome_fundo', flat=True).distinct()
            nomes_carteiras = CotasFundo.objects.filter(cnpj_fundo__in=funds_created_by_superuser).values_list('nome', 'carteira').distinct()

        except UserExtended.DoesNotExist:
            funds_created_by_superuser = FundInfo.objects.filter(user_id=self.user).values_list('cnpj_fundo', flat=True).distinct()
            funds_name = FundInfo.objects.filter(user_id=self.user).values_list('nome_fundo', flat=True).distinct()
            nomes_carteiras = CotasFundo.objects.filter(cnpj_fundo__in=funds_created_by_superuser).values_list('nome', 'carteira').distinct()

        return list(nomes_carteiras), list(funds_created_by_superuser), list(funds_name)

class FundsInfoForm(forms.Form):
    carteira = forms.CharField(label='Carteira')
    start_date = forms.DateField(label='Data Inicial', widget=forms.DateInput(attrs={'type': 'date'}), input_formats=[r'%Y-%m-%d'])
    end_date = forms.DateField(label='Data Final', widget=forms.DateInput(attrs={'type': 'date'}), input_formats=[r'%Y-%m-%d'])

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)  # Get the logged in user
        super().__init__(*args, **kwargs)

        nomes_carteiras, funds_available, _ = UserAccess(self.user).get_user_access()

        nomes_carteiras_list = [(nome, carteira) for nome, carteira in nomes_carteiras]
        carteiras_full_list = [(f'{nome} - {carteira}', f'{nome} - {carteira}') for nome, carteira in nomes_carteiras_list]

        self.fields['carteira'].widget = forms.Select(choices=carteiras_full_list)

class FundsOverviewForm(forms.Form):

    fundo = forms.CharField(label='Fundo')
    date = forms.DateField(label='Data', widget=forms.DateInput(attrs={'type': 'date'}), input_formats=[r'%Y-%m-%d'])
    
    GRANULARITY_CHOICES = (
        ('daily', 'Diário'),    # The first value is what gets stored, the second is what the user sees
        ('weekly', 'Semanal'),
        ('monthly', 'Mensal'),
    )
    
    chart_granularity = forms.ChoiceField(
        label='Granularidade do Gráfico',
        choices=GRANULARITY_CHOICES,
        initial='daily'  # Set the default selected value
    )

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)

        _, _, funds_available = UserAccess(self.user).get_user_access()

        funds_list = [(val, val) for val in funds_available]

        self.fields['fundo'].widget = forms.Select(choices=funds_list)

class SuperUserForm(RegistrationForm):
    class Meta(RegistrationForm.Meta):
        model = User

    def save(self, commit=True):
        user = super().save(commit=False)
        user.is_superuser = True
        if commit:
            user.save()
        return user
    
class LayoutSelectionForm(forms.Form):
    layout = forms.CharField(label='Cnab Layout')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        layouts = CnabRules.objects.values_list("layout", flat=True).distinct()
        
        layouts = [(layout, layout) for layout in layouts]
        print(f'layout list: {layouts}')
        
        self.fields['layout'].widget = forms.Select(choices=layouts)

class TemplateUploadForm(forms.Form):
    template = forms.FileField(label='Template Excel', validators=[FileExtensionValidator(allowed_extensions=['xlsx'])], help_text='Apenas arquivos Excel (.xlsx)')

class XmlSelectionForm(forms.Form):

    TIPO_ARQUIVO_CHOICES = [
        ('Liquidacao', 'Liquidação'),
        ('Aquisicao', 'Aquisição'),
        ('Aditamento', 'Aditamento')
    ]

    nome_xml = forms.CharField(label='Nome XML')
    tipo_arquivo = forms.ChoiceField(choices=TIPO_ARQUIVO_CHOICES, label='Tipo Arquivo')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        xmls = XmlConversor.objects.values_list("nome", flat=True).distinct()
        xmls_list = [(xml, xml) for xml in xmls]

        self.fields['nome_xml'].widget = forms.Select(choices=xmls_list)

    def clean(self):
        cleaned_data = super().clean()
        nome_xml = cleaned_data.get('nome_xml')
        tipo_arquivo = cleaned_data.get('tipo_arquivo')
        
        if nome_xml and tipo_arquivo:
            exists = XmlConversor.objects.filter(nome=nome_xml, tipo=tipo_arquivo).exists()
            if not exists:
                raise ValidationError("Não há informação para o Nome e Tipo selecionado.")

        return cleaned_data

class XmlGeneratorForms(forms.Form):
    TIPO_PESSOA_CHOICES = [
        ('J', 'J'),
        ('F', 'F')
    ]

    cnpj_fundo = forms.CharField(label='CNPJ Fundo', widget=forms.TextInput(attrs={'placeholder': 'Preencha formatado'}))
    nome_fundo = forms.CharField(label='Nome Fundo')
    cnpj_custodiante = forms.CharField(label='CNPJ Custodiante', widget=forms.TextInput(attrs={'placeholder': 'Preencha formatado'}))
    tipo_pessoa_cedente = forms.ChoiceField(choices=TIPO_PESSOA_CHOICES, label='Tipo Pessoa Cedente')
    cpf_cnpj_cedente = forms.CharField(label='CPF/CNPJ Cedente', widget=forms.TextInput(attrs={'placeholder': 'Preencha formatado'}))
    nome_cedente = forms.CharField(label='Nome Cedente')
    coobrigacao = forms.CharField(label='Coobrigacao', widget=forms.TextInput(attrs={'placeholder': 'Apenas para aquisição'}), required=False)
    template = forms.FileField(label='Template Excel', validators=[FileExtensionValidator(allowed_extensions=['xlsx'])], help_text='Apenas arquivos Excel (.xlsx)')

class XmlAditamentoGeneratorForms(forms.Form):
    
    cnpj_fundo = forms.CharField(label='CNPJ Fundo', widget=forms.TextInput(attrs={'placeholder': 'Preencha formatado'}))
    template = forms.FileField(label='Template Excel', validators=[FileExtensionValidator(allowed_extensions=['xlsx'])], help_text='Apenas arquivos Excel (.xlsx)')

class CotistasForm(forms.Form):
    def __init__(self, values_list, *args, **kwargs):
        super(CotistasForm, self).__init__(*args, **kwargs)
        initial = kwargs.pop('initial', {})
        
        CHOICES = [
            ('Senior', 'Senior'),
            ('Mezanino', 'Mezanino'),
            ('Subordinada', 'Subordinada')
        ]

        for i, value in enumerate(values_list):
           field_name = f"choice_{i}"  # Create a unique name for each field
           self.fields[field_name] = forms.ChoiceField(
               choices=CHOICES,
               label=value,
               required=False,
               initial=initial.get(value)
           )

class UploadCSVForm(forms.Form):
    
    table_choices = [
        ('Aquisicao', 'Aquisição'),
        ('Liquidacao', 'Liquidação'),
    ]
    table_type = forms.ChoiceField(choices=table_choices, label="Tipo de Tabela")
    csv_file = forms.FileField(label="Arquivo CSV")
