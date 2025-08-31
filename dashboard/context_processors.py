from django.urls import reverse
from .views import GetAccess
from .models import CotasFundo, CotistasInfo
from .data_retriver import GetCarteirasInfo

def carteiras_context_processor(request):
    context = {}
    if request.user.is_authenticated:
        missing_carteiras = GetCarteirasInfo().get_unregistered_cotistas(request)
        
        if missing_carteiras:
            context['missing_carteiras_link'] = reverse('register_cotistas')  # URL name for 'RegisterCotistasView'

    return context