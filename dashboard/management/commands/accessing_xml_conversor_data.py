from django.core.management.base import BaseCommand
import pandas as pd
import datetime
from dashboard.models import XmlConversor
import io

class CreateXmlTemplate:

    def get_file(self):
        file = XmlConversor.objects.get(nome="XML - Vortx", tipo="Aditamento")
        return file 
         
class Command(BaseCommand):

    def handle(self, *options, **args): 

        xml_template = CreateXmlTemplate().get_file()
        print(type(xml_template))
        print(type(xml_template.template))
        fuck_all = xml_template.template
        cols  = fuck_all.split(',') 
        print(cols), print(type(cols))
        df = pd.DataFrame(columns=cols)
        print(df)
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
            df.to_excel(writer, sheet_name='Input', index=False)

        output.seek(0)
        return "Foi até o final."