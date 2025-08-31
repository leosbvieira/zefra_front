from django.contrib import admin
from .models import CotasFundo, ExtratoBanco, BancoFundo, CotasAplicadas, Compromissada, Pagar, Receber, Disponibilidade, FundInfo, RegistrationToken, User
from django.urls import reverse
from django.utils.html import format_html


class RegistrationTokenAdmin(admin.ModelAdmin):
    list_display = ('token', 'is_used', 'registration_link')

    def registration_link(self, obj):
        if not obj.is_used:
            path = reverse('register_superuser')  # Update with your actual view's name and URL conf
            return format_html(f"<a href='{path}?token={obj.token}'>Register Superuser</a>")
        return "Token used"
    registration_link.short_description = "Registration Link"

admin.site.register(RegistrationToken, RegistrationTokenAdmin)

# Register your models here.
admin.site.register(CotasFundo)
admin.site.register(ExtratoBanco)
admin.site.register(BancoFundo)
# admin.site.register(CotasAplicadas)
# admin.site.register(Compromissada)
# admin.site.register(Compromissada)
# admin.site.register(Pagar)
# admin.site.register(Receber)
# admin.site.register(Disponibilidade)
# admin.site.register(FundInfo)