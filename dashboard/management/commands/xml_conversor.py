from django.core.management.base import BaseCommand
import pandas as pd
import datetime
from dashboard.models import XmlConversor

class CreateXmlTemplate:

    def xml_template(self, template):
        xml_template = pd.read_excel(template)
        print(f"Return: {xml_template.columns.to_list()}")
        return xml_template.columns.to_list()

class Command(BaseCommand):

    def handle(self, *options, **args): 
        templates = [r'dashboard/files/template_xml_aditamento.xlsx',
                     r'dashboard/files/template_xml_liquidacao.xlsx',
                     r'dashboard/files/template_xml_aquisicao.xlsx'] 
        
        file_type = ['Aditamento', 'Liquidacao', 'Aquisicao']
        templates_dict = dict(zip(file_type, templates))
        
        for type in file_type:

            xml_template = CreateXmlTemplate().xml_template(templates_dict[type])
    
            print(f"Uploading {type}...")
            xml_conversor_tb = XmlConversor(
                nome='XML - Vortx',
                administradora='Vortx',
                template=xml_template,
                tipo=type
            )

            xml_conversor_tb.save()