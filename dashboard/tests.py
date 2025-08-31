from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from .forms import RegistrationForm, FundsInfoForm 
from unittest.mock import patch, MagicMock

# Create your tests here.

class HomeViewTestCase(TestCase):

    def setUp(self):
        self.client = Client()
        self.url = reverse('home')  # Replace 'home' with the URL name for HomeView

    def test_home_view_get(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'home.html')

    def test_home_view_post_success(self):
        User.objects.create_user('testuser', 'test@example.com', 'testpassword')
        response = self.client.post(self.url, {'username': 'testuser', 'password': 'testpassword'})
        self.assertRedirects(response, reverse('funds_overview'))  # Replace 'funds_overview' with the actual URL name

    def test_home_view_post_failure(self):
        response = self.client.post(self.url, {'username': 'testuser', 'password': 'wrongpassword'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Invalid username or password')

# class RegistrationViewTestCase(TestCase):

#     def setUp(self):
#         self.client = Client()
#         self.url = reverse('register_user')  # Replace 'registration' with the URL name for RegistrationView

#     def test_registration_view_get(self):
#         response = self.client.get(self.url)
#         self.assertEqual(response.status_code, 200)
#         self.assertTemplateUsed(response, 'registration.html')

#     def test_registration_view_post_success(self):
#         data = {
#             'username': 'newuser',
#             'password1': 'newpassword',
#             'password2': 'newpassword',
#             'email': 'new@example.com'
#         }
#         response = self.client.post(self.url, data)
#         self.assertRedirects(response, '/fund_view/')

# class FundViewTestCase(TestCase):

#     def setUp(self):
#         self.client = Client()
#         self.user = User.objects.create_user('testuser', 'test@example.com', 'testpassword')
#         self.client.login(username='testuser', password='testpassword')
#         self.url = reverse('fund_view')  # Replace 'funds_info' with the URL name for FundView

#     def test_fund_view_get(self):
#         response = self.client.get(self.url)
#         self.assertEqual(response.status_code, 200)
#         self.assertTemplateUsed(response, 'funds_info.html')

#     @patch('dashboard.views.PreprocessExtratoAndCotas')  # Replace 'dashboard' with the actual name of your Django app
#     @patch('dashboard.views.CalculateAssetRentability')  # Replace 'dashboard' with the actual name of your Django app
#     def test_fund_view_post_success(self, MockCalculateAssetRentability, MockPreprocessExtratoAndCotas):
#         # Setup your mock objects and values
#         mock_preprocess = MockPreprocessExtratoAndCotas.return_value
#         mock_preprocess.merge_extrato_and_cotas.return_value = MagicMock()

#         mock_calculate = MockCalculateAssetRentability.return_value
#         mock_calculate.calculate_acummulated_rentability.return_value = MagicMock()
        
#         data = {
#             # Your form data here, e.g.
#             'carteira': 'some_value',
#             'start_date': '2022-01-01',
#             'end_date': '2022-12-31'
#         }
#         response = self.client.post(self.url, data)
#         self.assertEqual(response.status_code, 200)
#         self.assertTemplateUsed(response, 'funds_info.html')
