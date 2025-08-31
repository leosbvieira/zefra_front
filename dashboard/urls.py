from .views import (
    RegistrationView,
    HomeView,
    FundView,
    RegisterFundView,
    RegisterSuperUserView,
    MonthlyRentabilityChart,
    AvailableYearsView,
    FundsOverview,
    LayoutSelectionView,
    TemplateUploadView,
    DownloadTemplateView,
    DownloadCnabView,
    CNABConversorView,
    XmlSelectionView,
    DownloadXmlTemplateView,
    XmlFormsView,
    XmlConversorView,
    XMLDownloadView,
    UserConfigView,
    UpdateDatabaseView,
    RegisterCotistasView,
    mock_view,
    result_view,
    DownloadDataView,
    AssetsMovimentationView,
    DownloadMovimentationsView,
    UploadMovimentationsView,
)
from .api_views import (
    APILoginView,
    UploadMovimentationsAPI,
    DownloadMovimentationsAPI,
    DownloadEstoqueAPI,
    FundosListAPI,
    download_template
)
from django.contrib.auth import views as auth_views

from django.urls import path, include
from django.http import JsonResponse

def cors_test(request):
    return JsonResponse({"ok": True})

urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("register_user/", RegistrationView.as_view(), name="register_user"),
    path("funds_info/", FundView.as_view(), name="fund_view"),
    path("register_fund/", RegisterFundView.as_view(), name="register_fund"),
    path(
        "register_superuser/",
        RegisterSuperUserView.as_view(),
        name="register_superuser",
    ),
    path(
        "monthly_rentability/",
        MonthlyRentabilityChart.as_view(),
        name="monthly_rentability",
    ),
    path("available_years/", AvailableYearsView.as_view(), name="available_years"),
    path("funds_overview/", FundsOverview.as_view(), name="funds_overview"),
    path(
        "change_password/",
        auth_views.PasswordChangeView.as_view(),
        name="change_password",
    ),
    path("cnab_conversor-1/", LayoutSelectionView.as_view(), name="cnab_conversor-1"),
    path("cnab_conversor-2/", TemplateUploadView.as_view(), name="cnab_conversor-2"),
    path(
        "download_template/", DownloadTemplateView.as_view(), name="download_template"
    ),
    path("download_cnab/", DownloadCnabView.as_view(), name="download_cnab"),
    path("cnab_conversor-3/", CNABConversorView.as_view(), name="cnab_conversor-3"),
    path("xml_conversor-1/", XmlSelectionView.as_view(), name="xml_conversor-1"),
    path(
        "xml_template_download/",
        DownloadXmlTemplateView.as_view(),
        name="xml_template_download",
    ),
    path("xml_conversor-2/", XmlFormsView.as_view(), name="xml_conversor-2"),
    path("xml_conversor-3/", XmlConversorView.as_view(), name="xml_conversor-3"),
    path("xml_file_download/", XMLDownloadView.as_view(), name="xml_file_download"),
    path("settings/", UserConfigView.as_view(), name="settings"),
    path("update_database", UpdateDatabaseView.as_view(), name="update_database"),
    path("register_cotistas", RegisterCotistasView.as_view(), name="register_cotistas"),
    path("send_files/", mock_view, name="send_files"),
    path("send_files-2/", result_view, name="send_files-2"),
    path("download_data/", DownloadDataView.as_view(), name="download_data"),
    path(
        "register_assets_movimentation/",
        AssetsMovimentationView.as_view(),
        name="register_assets_movimentation",
    ),
    path(
        "download_movimentations/",
        DownloadMovimentationsView.as_view(),
        name="download_movimentations",
    ),
    path(
        "upload_movimentations/",
        UploadMovimentationsView.as_view(),
        name="upload_movimentations",
    ),
    path("api/login/", APILoginView.as_view(), name="api_login"),
    path(
        "api/upload_movimentations/",
        UploadMovimentationsAPI.as_view(),
        name="api_upload_movimentations",
    ),
    path(
        "api/download_movimentations/",
        DownloadMovimentationsAPI.as_view(),
        name="api_download_movimentations",
    ),
    path(
        "api/downloadestoque/", DownloadEstoqueAPI.as_view(), name="api_downloadestoque"
    ),

    path("api/fundos/", FundosListAPI.as_view(), name="api_fundos"),
    path("api/download_template/", download_template),
    path("cors-test/", cors_test)

]
