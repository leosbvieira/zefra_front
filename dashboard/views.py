from dashboard.forms import LoginForm, RegistrationForm, FundsInfoForm, SuperUserForm, FundRegistrationForm, FundInfo, UserAccess, FundsOverviewForm, LayoutSelectionForm, TemplateUploadForm, XmlSelectionForm, XmlGeneratorForms, CotistasForm, XmlAditamentoGeneratorForms, UploadCSVForm
from dashboard.metrics import PreprocessExtratoAndCotas, RentabilityMetrics, FundsOverviewMetrics, CalculateAssetRentability, FundsOverViewPlot, FundsAggreggatedMetrics, LiquidationAcquisitionMetrics
from .data_retriver import GetAccess
from dashboard.data_transformation import GetCarteiraNome, CurrencyFormatter, JsonSerializer
from dashboard.models import UserExtended, CnabRules, XmlConversor, CotasFundo, CotistasInfo, ArquivoLiquidacao, ArquivoAquisicao, ExtratoBanco, Pagar, Receber, Disponibilidade, CotasAplicadas, Compromissada, RegistrationToken, AquisicaoManual, LiquidacaoManual, EstoqueManual, Fundos
from dashboard.cnab_conversor import CnabGenerator, GenerateTemplate, FormattingCnabTemplate
from dashboard.plots import ChartPlot, PieChart
from dashboard.data_retriver import GetCarteirasInfo
from dashboard.external_apis import GetFundoDataHistory
from dashboard.upload_data import UploadCotasData, UploadExtratoBancoData, UserActivityLogger, UploadTransactions
from django.contrib.auth.models import User
from django.views.generic import View, FormView
from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate
from dashboard.xlsx_csv_files_handler import download_data_from_table, format_files_to_upload
from django.template import loader
from django.http import HttpResponse, JsonResponse, HttpResponseNotFound, HttpResponseRedirect, JsonResponse, HttpResponseForbidden
from django.db.models.functions import ExtractYear
import pandas as pd
from datetime import datetime
from django.contrib import messages
from django.views.generic import TemplateView
from django.db.models import Max, Min
from django.http import FileResponse
import os
import json
import numpy as np
from .constants import FILE_PATH
from django.urls import reverse_lazy
from django.core.files.storage import default_storage
from .conversor_xml import LiquidacaoXmlGenerator, AquisicaoXmlGenerator, AditamentoXmlGenerator, XmlInputChecker, XmlAditamentoInputChecker
import io
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse
from django.db.models import Q
import csv

# Create your views here.


class HomeView(View):
    template_name = 'home.html'

    def get(self, request):
        return render(request, self.template_name)

    def post(self, request):
        username = request.POST["username"]
        password = request.POST["password"]
        user = authenticate(request, username=username, password=password)
        
        if user is not None:
            login(request, user)
            return redirect('register_assets_movimentation')  # Replace 'home' with your desired redirect URL
        else:
            return render(request, self.template_name, {"error": "Invalid username or password"})

class RegistrationView(LoginRequiredMixin, FormView):
    template_name = 'registration.html'
    form_class = RegistrationForm
    success_url = '/funds_info/'

    def form_valid(self, form):
        username = form.cleaned_data['username']
        password = form.cleaned_data['password1']
        email = form.cleaned_data['email']

        if User.objects.filter(email=email).exists():
            form.add_error('email', 'This email is already registered.')
            return self.form_invalid(form)

        if User.objects.filter(username=username).exists():
            form.add_error('username', 'This username is already registered.')
            return self.form_invalid(form)

        # Create an User
        user = User.objects.create_user(username=username, password=password, email=email)

        UserExtended.objects.create(user=user, created_by=self.request.user)

        return super().form_valid(form)

class FundView(LoginRequiredMixin, View):

    def get(self, request):
        form = FundsInfoForm(user=request.user)
        return render(request, 'funds_info.html', {'form': form})

    def post(self, request):

        form = FundsInfoForm(request.POST, user=request.user)

        if form.is_valid():
            nome_carteira_full = form.cleaned_data['carteira']
            carteira = nome_carteira_full.split('-')[-1].strip()
            start_date = form.cleaned_data['start_date']
            end_date = form.cleaned_data['end_date']

            request.session['carteira'] = carteira

            if start_date > end_date:
                return render(request, 'funds_info.html', {'form': form, 'message': f'Data de início está maior que a data final.'})

            amortization_df = PreprocessExtratoAndCotas(carteira, start_date=start_date, end_date=end_date).merge_extrato_and_cotas()
            
            if amortization_df.empty:
                last_date = CotasFundo.objects.filter(carteira=carteira).values('carteira').annotate(max_date=Max('data'))[0]['max_date']
                return render(request, 'funds_info.html', {'form': form, 'message': f'Última data para os cotistas pesquisados é: {last_date}.'})

            amortization_df = RentabilityMetrics().calculate_acumulate_rentability(amortization_df)
            amortization_start_date = amortization_df['data'].min()
            amortization_end_date = amortization_df['data'].max()
            
            x_values_fundo = amortization_df['data'].values
            y_values_fundo = amortization_df['rentabilidade_acumulada_periodo'].values
            nome_fundo = amortization_df['nome'].unique().tolist()[0]
            request.session['nome_fundo'] = nome_fundo
    
            try:
                cdi_df = CalculateAssetRentability(amortization_start_date, amortization_end_date, 'cdi').calculate_acummulated_rentability()
                x_values_cdi = cdi_df.index.values
                y_values_cdi = cdi_df['cdi'].values

                x_values = [x_values_fundo, x_values_cdi]
                y_values = [y_values_fundo, y_values_cdi]
                nomes = ['Fundo', 'CDI']
            
            except:
                x_values = [x_values_fundo]
                y_values = [y_values_fundo]
                nomes = ['Fundo']

            
            chart_metadata = {'fund': nome_carteira_full, 'start_date': start_date.strftime(r'%Y-%m-%d'), 'end_date': end_date.strftime('%Y-%m-%d')}
            UserActivityLogger(request.user, 'Analytics', 'Rentability', chart_metadata).populate_table()

            fig = ChartPlot(
                x_values=x_values,
                y_values=y_values,
                title=f"Rentabilidade acumulada por dia de {amortization_start_date} até {amortization_end_date} para o fundo {nome_fundo}.",
                x_label="Data",
                y_label="Rentabilidade Acumulada Fundo (%)",
                names=nomes,
                kind=['line', 'line'],
                type='percent'
            )

            json_fig = fig.plot_to_json()
            # print(json_fig)
            return render(request, 'funds_info.html', {'form': form, 'plot_image': json_fig})

        return render(request, 'funds_info.html', {'form': form})
    
class MonthlyRentabilityChart(View):

    def __init__(self):
        pass
        # self.carteira = carteira

    def get(self, request, *args, **kwargs):

        year = request.GET.get('year', None)

        if year is None:
            year = datetime.today().year

        carteira = request.session.get('carteira', None)
        nome_fundo = request.session.get('nome_fundo', None)
        amortization_df = PreprocessExtratoAndCotas(carteira, year=year).merge_extrato_and_cotas()
        monthly_rentability_df = RentabilityMetrics().calculate_year_monthly_rentability(amortization_df)
        baseline_asset_rentability = CalculateAssetRentability(f'{year}-01-01', f'{year}-12-31').calculate_monthly_rentability()
        
        if not monthly_rentability_df.empty:
            
            x_values_fundo = monthly_rentability_df['year_month'].values
            y_values_fundo = monthly_rentability_df['rentabilidade_acumulada_mes'].values
            
            x_values_cdi = baseline_asset_rentability[baseline_asset_rentability['year_month'].isin(x_values_fundo)]['year_month'].values
            y_values_cdi = baseline_asset_rentability[baseline_asset_rentability['year_month'].isin(x_values_fundo)]['rentabilidade_acumulada_mes'].values

            json_fig = ChartPlot(
                x_values=[x_values_fundo, x_values_cdi],
                y_values=[y_values_fundo, y_values_cdi],
                title=f'Rentabilidade Acumulada por Mês para o fundo {nome_fundo} no ano de {year}',
                x_label='Ano/Mês',
                y_label='Rentabilidade Acumulada Fundo (%)',
                names=['Fundo', 'CDI'],
                kind=['bar', 'bar'],
                type='percent'
            ).plot_to_json()
            return JsonResponse(json_fig, safe=False)
        else:
            return JsonResponse({}, safe=False)

class AvailableYearsView(View):

    def get(self, request, *args, **kwargs):
        
        carteira = request.session.get('carteira', None)
        years_available = CotasFundo.objects.filter(carteira=carteira).annotate(year=ExtractYear('data')).values_list('year', flat=True).distinct()
        years_available = sorted([year for year in years_available])
        return JsonResponse(list(years_available), safe=False)

class RegisterSuperUserView(View):
    form_class = SuperUserForm
    template_name = 'register_superuser.html'

    def get(self, request):
        token_str = request.GET.get('token')
        if not self.is_valid_token(token_str):
            return HttpResponseForbidden("Invalid or expired token.")

        form = self.form_class()
        return render(request, self.template_name, {'form': form})

    def post(self, request):
        token_str = request.GET.get('token')
        if not self.is_valid_token(token_str):
            return HttpResponseForbidden("Invalid or expired token.")
        
        form = self.form_class(request.POST)
        if form.is_valid():
            form.save()
            # Mark the token as used
            token = RegistrationToken.objects.get(token='')
            token.is_used = True
            token.save()
            return self.render_success_page()

        return render(request, self.template_name, {'form': form})

    def is_valid_token(self, token_str):
        if token_str:
            try:
                token = RegistrationToken.objects.get(token=token_str, is_used=False)
                return True
            except RegistrationToken.DoesNotExist:
                return False
        return False

    def render_success_page(self):
        template = loader.get_template('home.html')
        response = HttpResponse(template.render())
        response['Content-Disposition'] = 'inline'
        return response

class RegisterFundView(LoginRequiredMixin, FormView):
    form_class = FundRegistrationForm
    template_name = 'register_fund.html'
    
    def get(self, request):
        if not request.user.is_superuser:
            return redirect('/funds_info/')
        form = self.form_class()
        return render(request, self.template_name, {'form': form})

    def post(self, request):
        if not request.user.is_superuser:
            return redirect('/register_cotistas/')
        form = self.form_class(request.POST)

        if form.is_valid():
            cnpj = form.cleaned_data['cnpj_fundo'].replace('.', '').replace('-', '').replace('/', '')
            request.session['token'] = form.cleaned_data['token']
            request.session['login'] = form.cleaned_data['login']
            request.session['data_fim_operacao'] = form.cleaned_data['data_fim_operacao']
            request.session['cnpj'] = cnpj
            start_date = form.cleaned_data['data_inicio_operacao']

            print(request.session.get('data_fim_operacao'), type(request.session.get('data_fim_operacao')))

            if FundInfo.objects.filter(cnpj_fundo=cnpj).exists():
                form.add_error('cnpj_fundo', 'Esse CNPJ já está cadastrado.')
                return self.form_invalid(form)
            
            else:
                try:
                    fund = form.save(commit=False)
                    fund.user = request.user
                    fund.save()
                    return redirect('/register_cotistas')
                except:
                    error_message = 'Confira os dados inputados e tente novamente.'
                    return render(request, self.template_name, {'form': form, 'error_message': error_message})

        return render(request, self.template_name, {'form': form})
    
class RegisterCotistasView(LoginRequiredMixin, FormView):

    template_name = 'register_cotistas.html'
    form_class = CotistasForm

    def __init__(self, **kwargs):
        pass 

    def get_cotas_name(self, request):

        cnpj = request.session.get('cnpj')
        token = request.session.get('token')
        login = request.session.get('login')
        ultima_data = request.session.get('data_fim_operacao')

        if ultima_data is None:
            last_working_day = np.busday_offset(datetime.today().strftime(r"%Y-%m-%d"), offsets=-1, roll='backward').astype('M8[D]').astype(datetime)
        elif not np.is_busday(ultima_data):
            last_working_day = np.busday_offset(ultima_data, offsets=-1, roll='backward').astype('M8[D]').astype(datetime)

        last_working_day = last_working_day.strftime("%Y-%m-%d")

        data_link = GetFundoDataHistory(last_working_day, cnpj, token, login).get_xlsx_link()
        data_dict = UploadCotasData().handle_response(data_link)
        unique_cotistas = data_dict['InfoGerais'].groupby('nome')['carteira'].unique().str[0].to_dict()
        return unique_cotistas
    
    def create_cotistas_dict(self, request):

        source_page = request.GET.get('from')

        if 'from_register_fund' in request.GET:

            cnpj = request.session.get('cnpj')
            token = request.session.get('token')
            login = request.session.get('login')
            ultima_data = request.session.get('data_fim_operacao')

            cotistas_dict = GetCarteirasInfo().get_cotas_from_api(cnpj, token, login, ultima_data)

        elif source_page == 'funds_overview':

            cotistas_dict = GetCarteirasInfo().get_unregistered_cotistas_info(request) 

        else:

            cotistas_dict = GetCarteirasInfo().get_registered_cotistas_info(request)

        return cotistas_dict

    def get(self, request, *args, **kwargs):
        
        source_page = request.GET.get('from')

        cotistas_dict = self.create_cotistas_dict(request)
            
        if not request.user.is_superuser:
            print('Não é superusuário')
            return redirect('/funds_info/')

        form = self.form_class(values_list=list(cotistas_dict.keys()))

        if source_page == 'settings':
            print(f'Cotistas dict is: {cotistas_dict}')
            form = self.form_class(values_list=list(cotistas_dict.keys()), initial=cotistas_dict)

        return render(request, self.template_name, {'form': form})
    
    def post(self, request, *args, **kwargs):
        
        cotistas_dict = self.create_cotistas_dict(request)

        form = self.form_class(values_list=list(cotistas_dict.keys()), data=request.POST)
        
        if form.is_valid():
            for field_name, value in form.cleaned_data.items():
                print(f"Field name is {field_name} and value is {value}")
                if field_name.startswith('choice_'):
                    cotista_name = form.fields[field_name].label  
                    tipo_cotista = value  
                    
                    cnpj_fundo = cotistas_dict[cotista_name][0]  
                    carteira = cotistas_dict[cotista_name][-1]  

                    CotistasInfo.objects.update_or_create(
                        cnpj_fundo=cnpj_fundo,
                        carteira=carteira,
                        tipo_cotista=tipo_cotista,
                        nome=cotista_name
                    )

            return redirect('/funds_info/')     
        else:
            print("O forms não é válido, seu bosta")
        # If the form is not valid, re-render the page with form errors
        cotistas = self.get_cotas_name(request)
        return render(request, self.template_name, {'form': form, 'cotistas': cotistas})

class FundsOverview(LoginRequiredMixin, TemplateView):
    template_name = 'funds_overview.html'
    form_class = FundsOverviewForm

    def __init__(self, **kwargs):
        pass

    def get(self, request, *args, **kwargs):
        form = self.form_class(user=request.user)
        return self.render_to_response(self.get_context_data(form=form))
    
    def post(self, request, *args, **kwargs):
        form = self.form_class(request.POST, user=request.user)
        error_message = None

        if form.is_valid():
            
            fundo = form.cleaned_data['fundo']
            date = form.cleaned_data['date']
            granularity = form.cleaned_data['chart_granularity']
            print(f"Granularidade: {granularity}")
            fundo_carteira_dict = GetCarteiraNome().transform_nome_to_cnpj()
            cnpj = fundo_carteira_dict[fundo]
            
            max_date = CotasFundo.objects.filter(cnpj_fundo=cnpj).aggregate(max_date=Max('data'))['max_date']
            min_date = CotasFundo.objects.filter(cnpj_fundo=cnpj).aggregate(min_date=Min('data'))['min_date']
            
            chart_granularity_title = {
                'monthly': 'Ano/Mês',
                'weekly': 'Semana',
                'daily': 'Dia'
            }
            
            print(f'Selected date is: {date}')
            print(f'Max date is: {max_date}')
            print(f'Min date is: {min_date}')

            if date > max_date:
                error_message = f'Última data para esse fundo é {max_date}. Por favor selecione uma data anterior.'
            elif date < min_date:
                error_message = f'Última data para esse fundo é {min_date}. Por favor selecione uma data anterior.'
            elif not CotasFundo.objects.filter(cnpj_fundo=cnpj, data=date).exists():
                error_message = f'Não há dados disponíveis para esse dia. Por favor, selecione outra data.'
                
            else:
                metrics_table = FundsOverviewMetrics(cnpj=cnpj, date=date).create_table()
                
                total_pl = FundsAggreggatedMetrics().calculate_aggreggated_metrics(metrics_table)
                total_pl = CurrencyFormatter().format_values_to_million([total_pl])[0]
                
                liquid_assets = FundsAggreggatedMetrics().calculate_active_assets(date, cnpj)
                liquid_assets = CurrencyFormatter().format_values_to_million([liquid_assets])[0]
                
                credit_right = FundsAggreggatedMetrics().calculate_credit_right(date, cnpj)
                credit_right = CurrencyFormatter().format_values_to_million([credit_right])[0]
                
                provisions = FundsAggreggatedMetrics().calculate_provisions(date, cnpj)
                provisions = CurrencyFormatter().format_values_to_million([provisions])[0]

                liquidation_x_values, liquidation_y_values, total_complience, min_liq_date, max_liq_date = LiquidationAcquisitionMetrics(ArquivoLiquidacao, cnpj, granularity).calculate_transactions()     
                
                liquidacao_json = ChartPlot(
                    x_values=[liquidation_x_values, liquidation_x_values],
                    y_values=[liquidation_y_values, total_complience],
                    title=f'Pagamento Mensal Histórico do fundo {fundo}',
                    x_label=chart_granularity_title[granularity],
                    y_label='Valor Nominal de Liquidação',
                    names=['Liquidação', 'Adimplência'],
                    kind=['bar', 'line'],
                    secondary_y=True,
                    secondary_title='Taxa de Adimplência',
                    legend_position=1.15
                ).plot_to_json()
                
                acquisition_x_values, acquisition_y_values, min_acq_date, max_acq_date = LiquidationAcquisitionMetrics(ArquivoAquisicao, cnpj, granularity).calculate_transactions()
                
                print(f'Dates: {min_liq_date, max_liq_date}')
                acquisition_json = ChartPlot(
                    x_values=[acquisition_x_values],
                    y_values=[acquisition_y_values],
                    title=f'Compra Mensal Histórica do fundo {fundo}',
                    x_label=chart_granularity_title[granularity],
                    y_label='Valor Nominal de Aquisição',
                    names=['Aquisição'],
                    kind=['bar']
                ).plot_to_json()
                
                total_paid = CurrencyFormatter().format_values_to_million([sum(liquidation_y_values)])[0]
                total_acquired = CurrencyFormatter().format_values_to_million([sum(acquisition_y_values)])[0]
                
                pie_chart_values, pie_chart_label, pie_chart_pl  = FundsOverViewPlot(cnpj=cnpj, data=date).calculate_cotas_proportion()
                pie_chart_json = PieChart(pie_chart_values, pie_chart_label, pie_chart_pl, f"Distribuição de Classes no dia {date}").plot_to_json()
            
                overview_metadata = {'fund': fundo, 'date': date.strftime("%Y-%m-%d"), 'granularity': granularity}
                UserActivityLogger(request.user, 'Analytics', 'Overview', overview_metadata).populate_table()
            
                return self.render_to_response(self.get_context_data(form=form, 
                                                                     plot_image=pie_chart_json, 
                                                                     patrimonio_liquido=total_pl,
                                                                     liquid_assets=liquid_assets, 
                                                                     credit_right=credit_right,
                                                                         provisions=provisions,
                                                                     liquidation_image=liquidacao_json, 
                                                                     acquisition_image=acquisition_json,
                                                                     total_paid=total_paid,
                                                                     min_acq_date=min_acq_date,
                                                                     max_acq_date=max_acq_date,
                                                                     total_acquired=total_acquired,
                                                                     min_liq_date=min_liq_date,
                                                                     max_liq_date=max_liq_date)) 

        return self.render_to_response(self.get_context_data(form=form, error_message=error_message))

    def get_context_data(self, **kwargs):

        context = super().get_context_data(**kwargs)
        _, funds_available, _ = UserAccess(self.request.user).get_user_access()
        # print(f"Fundos disponíveis: {funds_available}")
        
        if CotasFundo.objects.filter(cnpj_fundo__in=funds_available).exists():
            table = FundsOverviewMetrics(funds_available).create_table()
            print(pd.to_datetime(table['Data']))
            table['Data'] = table['Data'].apply(lambda x: str(x)[:10])
            sum_line = table[table['Data'] == table['Data'].max()].drop('Data', axis=1).sum().to_frame().T
            sum_line['Data'] = table['Data'].max()
            sum_line['Fundo'] = 'Total'
            table = pd.concat([table, sum_line], axis=0, ignore_index=True)
            table.set_index("Fundo", inplace=True)
            table.index.name = None
            # print(f"Table is: {table.head()}")
            table = table.map(CurrencyFormatter().format_currency)

            styler = (table.style
                      .set_table_attributes('class="table table-hover table-striped"')
                      .set_properties(**{'text-align': 'center', 'min-width': '50px'})
                     )
            
            df_html = styler.to_html(index=False)
            context['table'] = df_html
        
        else:
            empty_df = pd.DataFrame()
            
            styler = (empty_df.style
                      .set_table_attributes('class="table table-hover table-striped"')
                      .set_properties(**{'text-align': 'center', 'min-width': '50px'})
                     )
            
            df_html = styler.to_html(index=False)
            context['table'] = df_html
        
        return context

class CnabRuleSelector:

    def __init__(self, layout):
        self.layout = layout
    
    def get_cnab_rules(self):

        cnab_layout = CnabRules.objects.get(layout=self.layout)

        header_rule = json.loads(cnab_layout.header_rules.tobytes().decode('utf-8'))
        body_rule = json.loads(cnab_layout.body_rules.tobytes().decode('utf-8'))
        trailer_rule = json.loads(cnab_layout.trailler_rules.tobytes().decode('utf-8'))

        return header_rule, body_rule, trailer_rule

class LayoutSelectionView(LoginRequiredMixin, View):
    def get(self, request):
        form = LayoutSelectionForm()
        return render(request, 'cnab_conversor-1.html', {'form': form})

    def post(self, request):
        form = LayoutSelectionForm(request.POST)
        if form.is_valid():
            layout = form.cleaned_data.get('layout')
            
            header_rule, body_rule, trailer_rule = CnabRuleSelector(layout).get_cnab_rules()
            header_rule_df, body_rule_df = pd.DataFrame.from_records(header_rule), pd.DataFrame.from_records(body_rule)

            generator = GenerateTemplate()
            generator.create_xlsx_template(header_rules_df=header_rule_df, body_rules_df=body_rule_df)
            
            request.session['template_filename'] = generator.filename
            request.session['header_rule'] = header_rule
            request.session['body_rule'] = body_rule
            request.session['trailer_rule'] = trailer_rule
            
            # Redirect to the template upload view.
            return redirect('cnab_conversor-2') 
        else:
            return render(request, 'cnab_conversor-1.html', {'form': form})

class ProcessFileView(LoginRequiredMixin, View):
    """
    Gets the template that the user uploaded and create some descriptive statistics of it.
    """
    def __init__(self, columns: list, aggregation: list, body_rules: pd.DataFrame):

        if len(columns) != len(aggregation):
            raise ValueError("Both lists must have the same length")
        
        self.columns = columns
        self.aggregation = aggregation
        self.body_rules = body_rules

    def get(self, request):

        body_template_df = pd.read_excel(request.FILES['template'], sheet_name='CnabBody')
        body_template_df = FormattingCnabTemplate(body_template_df).formatting_numbers(self.body_rules)

        agg_dict = dict(zip(self.columns, self.aggregation))

        total_face_value, total_present_value = body_template_df.agg(agg_dict)
        total_installments = int(body_template_df.shape[0])

        return total_face_value, total_present_value, total_installments

class CnabLayoutHandler:

    def __init__(self, template_file, header_rule, body_rule, trailer_rule):
        self.template = pd.read_excel(template_file, sheet_name=None)
        self.header_rule = header_rule
        self.body_rule = body_rule
        self.trailer_rule = trailer_rule
    
    def create_dataframes(self):

        header_rule_df, body_rule_df, trailer_rule_df = pd.DataFrame.from_records(self.header_rule), pd.DataFrame.from_records(self.body_rule), pd.DataFrame.from_records(self.trailer_rule)
        return header_rule_df, body_rule_df, trailer_rule_df
        
    def get_templates(self):

        header_template_df = self.template['CnabHeader']
        body_template_df = self.template['CnabBody']

        return header_template_df, body_template_df

class TemplateUploadView(LoginRequiredMixin, View):
    def get(self, request):
        # Retrieve the filename from the session
        filename = request.session.get('template_filename')
        form = TemplateUploadForm()
        
        # Check if the file exists
        filename_path = f"{FILE_PATH}/{filename}"
        
        if filename and os.path.exists(filename_path.replace("\\", "/")):
            return render(request, 'cnab_conversor-2.html', {'form': form, 'filename': filename})
        else:
            return HttpResponseNotFound('<h1>File not found</h1>')

    def post(self, request):
        form = TemplateUploadForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                
                layout_handler = CnabLayoutHandler(request.FILES['template'], request.session.get('header_rule'), request.session.get('body_rule'), request.session.get('trailer_rule'))

                header_rule_df, body_rule_df, trailer_rule = layout_handler.create_dataframes()
                total_face_value, total_present_value, total_installments = ProcessFileView(['29 - Valor do título (face) (Valor nominal)', '40 - Valor presente da parcela (Valor de aquisição)'], ['sum', 'sum'], body_rule_df).get(request)
                request.session['total_face_value'], request.session['total_present_value'], request.session['total_installments'] = total_face_value, total_present_value, total_installments

                header_template_df, body_template_df = layout_handler.get_templates()
                
                if header_template_df.empty:
                    messages.error(request, 'Você precisa preencher o header.')
                    return redirect(request.path_info) 
                elif body_template_df.empty:
                    messages.error(request, "Você precisa preencher o body.")
                    return redirect(request.path_info)

                cnab_filename = CnabGenerator(header_rule_df, body_rule_df, trailer_rule, header_template_df, body_template_df).create_cnab()
                
                request.session['cnab_filename'] = cnab_filename
                
                request.session['header_template'] = header_template_df.to_json()
                request.session['body_template'] = body_template_df.to_json()

                return redirect('cnab_conversor-3')
            except ValueError as e:
                # Add the error to the form so it can be displayed in the template
                form.add_error(None, str(e))
                print('Forms not valid')
        else:
            print('Forms not valid')

        return render(request, 'cnab_conversor-2.html', {'form': form})

class CNABConversorView(LoginRequiredMixin, View):
    def get(self, request):
        cnab_filename = request.session.get('cnab_filename')

        # Retrieve statistics from the session
        total_face_value = request.session.get('total_face_value')
        total_present_value = request.session.get('total_present_value')
        total_installments = request.session.get('total_installments')

        if cnab_filename:
            del request.session['total_face_value']
            del request.session['total_present_value']
            del request.session['total_installments']

            return render(request, 'cnab_conversor-3.html', {
                'cnab_filename': cnab_filename, 
                'total_face_value': CurrencyFormatter().format_currency(total_face_value),
                'total_present_value': CurrencyFormatter().format_currency(total_present_value),
                'total_installments': total_installments,
            })
        else:
            return HttpResponseNotFound('<h1>File not found</h1>')
        
    def post(self, request):
        return redirect('download_cnab')
        
class DownloadTemplateView(LoginRequiredMixin, View):

    def get(self, request):
        # Get the filename from the session.
        filename = request.session.get('template_filename')
        
        if filename is not None:
            # Delete the filename from the session.
            del request.session['template_filename']
            
            # Open the file in binary mode and return it as a response.
            response = FileResponse(open(f"{FILE_PATH}/{filename}", 'rb'), as_attachment=True, filename=filename)
            return response
        else:
            return HttpResponseNotFound("No file found.")
        
class DownloadCnabView(LoginRequiredMixin, View):

    def get(self, request):
        # Get the filename from the session.
        filename = request.session.get('cnab_filename')
        print(f"CNAB Filename is {filename}")

        if filename is not None:
            # Delete the filename from the session.
            del request.session['cnab_filename']
            
            # Open the file in binary mode and return it as a response.
            
            cnab_metadata = {'header': request.session['header_template'], 'body': request.session['body_template']}
            UserActivityLogger(request.user, 'Operations', 'CNAB', cnab_metadata).populate_table()
            del request.session['header_template']
            del request.session['body_template']
            response = FileResponse(open(f"{FILE_PATH}/{filename}", 'rb'), as_attachment=True, filename=filename)
            return response
        else:
            return HttpResponseNotFound("No CNAB file found.")

class XmlSelector:
    """
    Gets the structure of the XML in the database and creates a XLSX for the user to download.
    """
    def __init__(self, nome_xml, tipo):
        print("Constructing XmlSelector...")
        print(f"Nome XML: {nome_xml} dtype is {type(nome_xml)}")
        print(f"Tipo: {tipo} dtype is {type(tipo)}")
        self.nome_xml = nome_xml
        self.tipo = tipo
        

    def _get_dataframe(self):

        xml_template = XmlConversor.objects.get(nome=self.nome_xml, tipo=self.tipo)

        columns = list(map(lambda x: x.replace('{', '').replace('}', ''), xml_template.template))
        
        df = pd.DataFrame(columns=columns)
        return df

    def get_xlsx_bytes(self):
        df = self._get_dataframe()

        output = io.BytesIO()

        with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
            df.to_excel(writer, sheet_name='Input', index=False)

        output.seek(0)
        return output.read()
    
class XmlSelectionView(LoginRequiredMixin, View):
    def get(self, request):
        form = XmlSelectionForm()
        return render(request, 'xml_conversor-1.html', {'form': form})

    def post(self, request):
        form = XmlSelectionForm(request.POST)
        if form.is_valid():
            nome_xml = form.cleaned_data.get('nome_xml')
            tipo = form.cleaned_data.get('tipo_arquivo')
            print(f'forms inputs: {nome_xml, tipo}')

            request.session['nome_xml'] = nome_xml
            request.session['tipo_arquivo'] = tipo

            # Redirect to the template upload view.
            return redirect('xml_conversor-2') 
        else:
            return render(request, 'xml_conversor-1.html', {'form': form})

class DownloadXmlTemplateView(LoginRequiredMixin, View):
    def get(self, request):
        print("Calling DownloadXmlTemplateView...")
        # Get the byte data from the session.
        nome = request.session.get('nome_xml')
        tipo = request.session.get('tipo_arquivo')
        
        if nome is not None:
            # Delete the byte data from the session.
            del request.session['nome_xml']
            template_byte = XmlSelector(nome, tipo).get_xlsx_bytes()

            # Create an HTTP response with the byte data as content and set the content type to xlsx.
            response = HttpResponse(template_byte, content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            response['Content-Disposition'] = f'attachment; filename="xml_{tipo.lower()}_template.xlsx"'
            
            return response
        else:
            return HttpResponseNotFound("No XML template found.")

class XmlStatistics(LoginRequiredMixin, View):

    def __init__(self, columns: list, aggregation: list, filename, is_aditamento):

        if len(columns) != len(aggregation):
            raise ValueError("Both lists must have the same length")
        
        self.columns = columns
        self.aggregation = aggregation
        self.filename = filename
        self.is_aditamento = is_aditamento

    def get(self):
        
        xml_template = pd.read_excel(os.path.join(FILE_PATH, self.filename).replace("\\", "/"))
        
        if self.is_aditamento:
            print('It is aditamento.')
            grouped = xml_template.groupby('TipoRemessa').agg({'ValorPresente':'sum', 'ValorNominal':'sum', 'CPFCNPJ':'count'}).sort_index()
            columns = grouped.index.tolist()
            columns = list(map(lambda x: x.capitalize(), columns))
            total_face_value = grouped['ValorNominal'].tolist()
            total_final_value = grouped['ValorPresente'].tolist()
            total_installments = grouped['CPFCNPJ'].tolist()
            
        else:
            print('It is not aditamento')
            columns = ['']
            agg_dict = dict(zip(self.columns, self.aggregation))

            total_face_value, total_final_value = xml_template.agg(agg_dict)
            total_installments = len(xml_template)
            total_face_value, total_final_value, total_installments = [total_face_value], [total_final_value], [total_installments]

        print(total_face_value, total_final_value, total_installments, columns)
        return total_face_value, total_final_value, total_installments, columns

class XmlFormsView(LoginRequiredMixin, FormView):
    template_name = 'xml_conversor-2.html'
    #form_class = XmlGeneratorForms # XmlAditamentoGeneratorForms if request.session.get('tipo_arquivo') == 'Aditamento' else 
    success_url = reverse_lazy('xml_conversor-3') 
            
    def get_form_class(self):
        tipo_arquivo = self.request.session.get('tipo_arquivo')
        if tipo_arquivo == 'Aditamento':
            return XmlAditamentoGeneratorForms
        else:
            return XmlGeneratorForms

    def form_valid(self, form):
        # Save form data (excluding the file) in the session
        form_data = form.cleaned_data
        uploaded_file = form_data.pop('template')
        
        # Save the file to a server location and save the file name in the session
        filename = self.request.FILES['template'].name

        with default_storage.open(f'{FILE_PATH}/' + filename, 'wb+') as destination:
            for chunk in uploaded_file.chunks():
                destination.write(chunk)

        if self.request.session.get('tipo_arquivo') == 'Aditamento':
            is_aditamento = True
        else:
            is_aditamento = False

        if self.request.session.get('tipo_arquivo') in ('Aquisicao', 'Aditamento'):
            cols = ['ValorNominal', 'ValorPresente']
        elif self.request.session.get('tipo_arquivo') == 'Liquidacao':
            cols = ['ValorNominal', 'ValorLiquidacao']

        filename = self.request.FILES['template'].name
        print(f"Filename is: {filename}\n")

        error_message = XmlInputChecker(filename, self.request.session.get('tipo_arquivo')).call_input_checker()

        if error_message:
            messages.error(self.request, error_message)
            return redirect(self.request.path_info)

        self.request.session['form_data'] = form_data
        self.request.session['uploaded_file_name'] = filename
        
        self.request.session['total_face_value_xml'], self.request.session['total_final_value_xml'], self.request.session['total_installments_xml'], self.request.session['columns'] = XmlStatistics(cols, ['sum', 'sum'], filename, is_aditamento).get()

        return super().form_valid(form)
    
class XmlConversorView(LoginRequiredMixin, View):
    template_name = 'xml_conversor-3.html'

    def get(self, request):
        # Retrieve the form data and uploaded filename from the session
        form_data = request.session.get('form_data', {})
        filename = request.session.get('uploaded_file_name')
        total_face_value = request.session.get('total_face_value_xml')
        total_final_value = request.session.get('total_final_value_xml')
        total_installments = request.session.get('total_installments_xml')
        columns = request.session.get('columns')
        tipo = request.session.get('tipo_arquivo')

        if self.request.session.get('tipo_arquivo') != 'Aditamento':
            del request.session['total_face_value_xml'], request.session['total_final_value_xml'], request.session['total_installments_xml']

        xml_conversor_dict = {
            'Aquisicao': AquisicaoXmlGenerator,
            'Liquidacao': LiquidacaoXmlGenerator,
            'Aditamento': AditamentoXmlGenerator
        }

        if form_data and filename:
            # print(f'Filepath and filename joined is: {os.path.join(FILE_PATH, filename).replace("\\", "/")}')
            generator = xml_conversor_dict[tipo](os.path.join(FILE_PATH, filename).replace("\\", "/"))
            output_filename = f"{tipo.lower()}_output.xml"
            generator.create_xml(form_data, output_filename)

            request.session['xml_file'] = pd.read_excel(f'{FILE_PATH}/{filename}').to_json()
            request.session['filename'] = output_filename

            print(type(CurrencyFormatter().format_currency_list(total_face_value)))
            print(type(CurrencyFormatter().format_currency_list(total_final_value)))
            print(type(total_installments))

            return render(request, 'xml_conversor-3.html', {
                'cnab_filename': filename, 
                'total_face_value_xml': CurrencyFormatter().format_currency_list(total_face_value),
                'total_final_value_xml': CurrencyFormatter().format_currency_list(total_final_value),
                'total_installments_xml': total_installments,
                'columns': columns
            })
        
        else:
            return print("Invalid request. Expected form data and filename.")
        
class XMLDownloadView(LoginRequiredMixin, View):

    def get(self, request, *args, **kwargs):
        
        tipo_arquivo = request.session.get('tipo_arquivo')
        filename = request.session.get('filename')  
        print(f"filename to download is: {filename}")
        del request.session['tipo_arquivo'], request.session['filename']

        xml_file_path = f'{FILE_PATH}/{filename}'
        print(f"XML Path: {xml_file_path}")
        
        xml_metadata = {'xml_template': request.session['xml_file']}
        UserActivityLogger(request.user, 'Operations', f"XML_{tipo_arquivo}", xml_metadata).populate_table()
        
        response = FileResponse(open(f"{xml_file_path}", "rb"), as_attachment=True, filename='xml_file.xml')
        return response
   
class UserConfigView(LoginRequiredMixin, View):

    def get(self, request, *args, **kwargs):
        return render(request, 'configs.html')

class UpdateDatabaseView(LoginRequiredMixin, View):

    def get(self, request, *args, **kwargs):

        user_id = request.user.id
        
        access_data = GetAccess(user_id).get_api_access()
        # Talvez vire adicionar uma lógica aqui para pegar as datas de cada fundo para passar para o UploadExtratoBancoData
        for _, row in access_data.iterrows():
            cnpj_fundo, token, login, handshake = row['cnpj_fundo'], row['token'], row['login'], row['handshake']
            UploadCotasData().handle(cnpj_fundo, token, login)
            UploadTransactions().handle(cnpj_fundo, handshake)

            for cnpj in cnpj_fundo:
                
                UploadExtratoBancoData().handle(cnpj, token, login)

        return HttpResponseRedirect(reverse('funds_overview'))

class DownloadDataView(LoginRequiredMixin, View):
    template_name = 'download_data.html'

    def get(self, request):
        # This method will show the form
        return render(request, self.template_name)

    def post(self, request):
        tables = request.POST.getlist('tables')  
        start_date = request.POST.get('startDate')
        end_date = request.POST.get('endDate')

        if start_date > datetime.today().date().strftime("%Y-%m-%d"):
            return render(request, self.template_name, {'error_message': 'Por favor, selecione uma data válida.'})
        if end_date > datetime.today().date().strftime("%Y-%m-%d"):
            end_date = datetime.today().date().strftime("%Y-%m-%d")

        # Dictionary mapping table names to model classes and their date fields
        table_date_map = {
            'CotasFundo': (CotasFundo, 'data'),
            'ExtratoBanco': (ExtratoBanco, 'data'),
            'Pagar': (Pagar, 'data'),
            'Receber': (Receber, 'data'),
            'Disponibilidade': (Disponibilidade, 'data'),
            'CotasAplicadas': (CotasAplicadas, 'data'),
            'Compromissada': (Compromissada, 'data'),
            'ArquivoAquisicao': (ArquivoAquisicao, 'data_aquisicao'),
            'ArquivoLiquidacao': (ArquivoLiquidacao, 'data_liquidacao')
        }

        response = download_data_from_table(tables, table_date_map, start_date, end_date)

        return response

class AssetsMovimentationView(LoginRequiredMixin, TemplateView):
    template_name = 'register_assets_movimentation.html'

class DownloadMovimentationsView(LoginRequiredMixin, View):
    template_name = 'download_movimentations.html'
    
    def get(self, request):
        # This method will show the form
        fundos = list(Fundos.objects.all().order_by('nome_abreviado').values_list('nome_abreviado', flat=True))
        return render(request, self.template_name, {'fundos': fundos})

    def post(self, request):
        tables = request.POST.getlist('tables')  
        start_date = request.POST.get('startDate')
        end_date = request.POST.get('endDate')
        fundo = request.POST.get('fundo')
        
        print(f'Fundo is: {fundo}')
        
        fundos_dict = {f.nome_abreviado: f.cnpj_fundo for f in Fundos.objects.all()}
        cnpj_fundo = fundos_dict.get(fundo, None)
        
        print(cnpj_fundo)
        print(fundos_dict)
        if start_date > datetime.today().date().strftime("%Y-%m-%d"):
            return render(request, self.template_name, {'error_message': 'Por favor, selecione uma data válida.'})
        if end_date > datetime.today().date().strftime("%Y-%m-%d"):
            end_date = datetime.today().date().strftime("%Y-%m-%d")

        # Dictionary mapping table names to model classes and their date fields
        table_date_map = {
            'ArquivoAquisicao': (AquisicaoManual, 'data_aquisicao'),
            'ArquivoLiquidacao': (LiquidacaoManual, 'data_baixa_custod'),
            'ArquivoEstoque': (EstoqueManual, 'data_estoque')
        }

        response = download_data_from_table(tables, table_date_map, start_date, end_date, cnpj_fundo, fundo, file_type='csv')

        return response
    
class UploadMovimentationsView(LoginRequiredMixin, View):
    template_name = 'upload_movimentations.html'

    def get(self, request):
        form = UploadCSVForm()
        return render(request, self.template_name, {'form': form})

    def format_duplicates(self, duplicates, duplicated_df):
        """
        Merge:
          - duplicated_df: internal CSV duplicates (already tagged by formatter)
          - duplicates: rows that collided with DB
        """
        if not duplicated_df.empty:
            duplicated_df = duplicated_df.copy()
            duplicated_df['duplicate_origin'] = 'duplicated_on_upload'

        if duplicates:
            # duplicates is a list of pandas Series; convert to dict rows
            dup_db_df = pd.DataFrame([row.to_dict() for row in duplicates])
            dup_db_df['duplicate_origin'] = 'already_on_database'
            duplicated_df = (
                pd.concat([duplicated_df, dup_db_df], ignore_index=True)
                if not duplicated_df.empty else dup_db_df
            )

        return duplicated_df if not duplicated_df.empty else pd.DataFrame()

    # --------- Core classifier: per-chunk, no full-table scan, normalized types ---------

    def classify_upload_duplicate_rows(self, chunk, table_type, model, unique_field='campo_chave'):
        
        LIQ_KEYS = ['campo_chave', 'cnpj_fundo', 'valor_pagamento', 'data_pagamento', 'movimento']
        
        duplicates = []            # rows from CSV that we will NOT insert due to DB collisions
        to_insert = []             # rows (Series) that we will insert
        duplicated_df = pd.DataFrame()  # duplicates that came from the same CSV (formatter)

        for df in chunk:
            # 1) Format & split intra-file duplicates
            df, duplicates_df = format_files_to_upload(df, table_type)

            # 2) Branch per table type
            if table_type == 'Aquisicao':
                # Acquisition: uniqueness by a single field (string compare)
                # Narrow DB to only incoming keys (no full scan)
                incoming_keys = (
                    df[unique_field]
                    .dropna()
                    .astype(str)
                    .str.strip()
                    .unique()
                    .tolist()
                )
                if incoming_keys:
                    existing_values = set(
                        model.objects
                             .filter(**{f"{unique_field}__in": incoming_keys})
                             .values_list(unique_field, flat=True)
                    )
                    existing_values = set(map(lambda x: str(x).strip(), existing_values))
                else:
                    existing_values = set()

                for _, row in df.iterrows():
                    chave = str(row[unique_field]).strip()
                    if chave in existing_values:
                        duplicates.append(row)
                    else:
                        to_insert.append(row)

            elif table_type == 'Liquidacao':
                # Liquidation: composite 5-key uniqueness
                # Normalize DF to exact tuples
                df = df.copy()
                df['__tuple_key__'] = df.apply(_norm_df_liq_tuple, axis=1)

                # Query DB only for candidate tuples (batched OR)
                df_unique_tuples = df['__tuple_key__'].drop_duplicates().tolist()

                existing_liq = set()
                for batch in _batched(df_unique_tuples, 1000):
                    q = Q()
                    for t in batch:
                        q |= Q(**dict(zip(LIQ_KEYS, t)))
                    if q:  # guard in case of empty
                        existing_liq |= {
                            _norm_db_liq_tuple(tpl)
                            for tpl in model.objects.filter(q).values_list(*LIQ_KEYS)
                        }

                in_db_mask = df['__tuple_key__'].isin(existing_liq)

                if in_db_mask.any():
                    duplicates.extend(
                        [row for _, row in df.loc[in_db_mask].drop(columns='__tuple_key__').iterrows()]
                    )

                if (~in_db_mask).any():
                    to_insert.extend(
                        [row for _, row in df.loc[~in_db_mask].drop(columns='__tuple_key__').iterrows()]
                    )

            # 3) Merge intra-file duplicates (if any)
            if len(duplicates_df) > 0:
                duplicated_df = pd.concat([duplicated_df, duplicates_df], ignore_index=True)

        # 4) Consolidate duplicates with origins
        duplicated_df = self.format_duplicates(duplicates, duplicated_df)
        return to_insert, duplicated_df

    def post(self, request):
        form = UploadCSVForm(request.POST, request.FILES)
        if not form.is_valid():
            return render(request, self.template_name, {'form': form})

        table_type = form.cleaned_data['table_type']
        csv_file = request.FILES['csv_file']
        chunk = pd.read_csv(csv_file, sep=';', chunksize=5000)

        model_map = {
            'Aquisicao': AquisicaoManual,
            'Liquidacao': LiquidacaoManual,
        }
        model = model_map.get(table_type)
        if model is None:
            messages.error(request, "Tabela inválida.")
            return redirect('upload_movimentations')

        to_insert, dup_df = self.classify_upload_duplicate_rows(
            chunk=chunk,
            table_type=table_type,
            model=model,
            unique_field='campo_chave'
        )

        try:
            objs = [model(**row.to_dict()) for row in to_insert]
            model.objects.bulk_create(objs, batch_size=1000)
            messages.success(request, f'{len(to_insert)} registros importados com sucesso!')
            UserActivityLogger(request.user, 'Operations', f'Upload {table_type}', {}).populate_table()
        except Exception as e:
            messages.error(request, f"Erro ao importar dados: {str(e)}")
            return redirect('upload_movimentations')

        # Return duplicates as CSV if any
        if len(dup_df) > 0:
            csv_buffer = dup_df.to_csv(index=False)
            response = HttpResponse(csv_buffer, content_type='text/csv')
            response['Content-Disposition'] = 'attachment; filename="duplicados.csv"'
            return response

        return redirect('upload_movimentations')
    
def mock_view(request):
    return render(request, 'send_files.html')

def result_view(request):
    # Mock data
    data = {
        'total_values': 'R$ 50.000',
        'quantity': 200
    }
    return render(request, 'send_files-2.html', data)