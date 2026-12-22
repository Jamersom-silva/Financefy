from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status


class FinanceAPITests(APITestCase):
    def setUp(self):
        # 🔹 URLs corrigidas (batem com seu urls.py)
        self.register_url = reverse("auth-register")

        self.accounts_url = "/api/v1/accounts/"
        self.categories_url = "/api/v1/categories/"
        self.transactions_url = "/api/v1/transactions/"
        self.report_monthly_url = "/api/v1/reports/monthly/"

        # 🔹 cria usuário (senha válida para validação do Django)
        payload = {
            "username": "jamersom",
            "email": "j@j.com",
            "password": "Test@12345"
        }

        res = self.client.post(self.register_url, payload, format="json")

        # debug útil caso falhe novamente
        if res.status_code != status.HTTP_201_CREATED:
            print("REGISTER ERROR RESPONSE:", res.data)

        # garante que o registro funcionou
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

        # token retornado pelo backend
        self.access = res.data.get("access")
        self.assertIsNotNone(self.access)

    def auth(self):
        # autenticação com JWT
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.access}")

    def test_full_flow(self):
        self.auth()

        # cria conta
        res = self.client.post(
            self.accounts_url,
            {"name": "Banco Inter", "initial_balance": 3000},
            format="json"
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        account_id = res.data["id"]

        # cria categoria
        res = self.client.post(
            self.categories_url,
            {"name": "Salário", "type": "income"},
            format="json"
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        category_id = res.data["id"]

        # cria transação
        res = self.client.post(
            self.transactions_url,
            {
                "description": "Recebimento",
                "amount": 3000,
                "type": "income",
                "account": account_id,
                "category": category_id,
                "date": "2025-10-29"
            },
            format="json"
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

        # relatório mensal
        res = self.client.get(self.report_monthly_url + "?month=10&year=2025")

        self.assertEqual(res.status_code, status.HTTP_200_OK)

        # aceita float ou int do backend
        self.assertEqual(float(res.data["total_income"]), 3000.0)

class RegressionTests(APITestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model
        user_model = get_user_model()
        self.user = user_model.objects.create_user(username="owner", password="ExampleStrong!827")
        self.other = user_model.objects.create_user(username="other", password="ExampleStrong!827")
        self.client.force_authenticate(self.user)
        self.account = self.client.post('/api/v1/accounts/', {'name': 'Conta', 'initial_balance': '100.00'}, format='json').data['id']
        self.income = self.client.post('/api/v1/categories/', {'name': 'Receita', 'type': 'income'}, format='json').data['id']
        self.expense = self.client.post('/api/v1/categories/', {'name': 'Despesa', 'type': 'expense'}, format='json').data['id']

    def get_balance(self, account=None):
        return float(self.client.get(f'/api/v1/accounts/{account or self.account}/').data['current_balance'])

    def create_transaction(self, **overrides):
        data = {'account': self.account, 'category': self.income, 'type': 'income', 'amount': '25.50', 'description': 'Teste', 'date': '2026-01-01'}
        return self.client.post('/api/v1/transactions/', {**data, **overrides}, format='json')

    def test_balance_create_patch_move_delete(self):
        self.assertEqual(self.get_balance(), 100)
        created = self.create_transaction()
        self.assertEqual(created.status_code, 201)
        self.assertEqual(self.get_balance(), 125.5)
        url = f'/api/v1/transactions/{created.data["id"]}/'
        self.assertEqual(self.client.patch(url, {'amount': '15.00'}, format='json').status_code, 200)
        self.assertEqual(self.get_balance(), 115)
        second = self.client.post('/api/v1/accounts/', {'name': 'Outra', 'initial_balance': '10.00'}, format='json').data['id']
        self.assertEqual(self.client.patch(url, {'account': second, 'type': 'expense', 'category': self.expense}, format='json').status_code, 200)
        self.assertEqual(self.get_balance(), 100)
        self.assertEqual(self.get_balance(second), -5)
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertEqual(self.get_balance(second), 10)

    def test_transactions_cannot_reference_other_user(self):
        from .models import Account, Category
        other_account = Account.objects.create(owner=self.other, name='Outra')
        other_category = Category.objects.create(owner=self.other, name='Receita', type='income')
        self.assertEqual(self.create_transaction(account=other_account.pk).status_code, 400)
        self.assertEqual(self.create_transaction(category=other_category.pk).status_code, 400)
        self.assertEqual(self.client.get(f'/api/v1/accounts/{other_account.pk}/').status_code, 404)

    def test_category_duplicates_and_protected_delete(self):
        self.assertEqual(self.client.post('/api/v1/categories/', {'name': 'Receita', 'type': 'income'}, format='json').status_code, 400)
        self.assertEqual(self.create_transaction().status_code, 201)
        self.assertEqual(self.client.delete(f'/api/v1/categories/{self.income}/').status_code, 400)
        self.assertEqual(self.client.patch(f'/api/v1/categories/{self.income}/', {'type': 'expense'}, format='json').status_code, 400)

    def test_invalid_reports_and_expense_only(self):
        self.assertEqual(self.client.get('/api/v1/reports/monthly/?month=abc').status_code, 400)
        self.assertEqual(self.client.get('/api/v1/reports/categories/?month=13').status_code, 400)
        self.create_transaction()
        self.create_transaction(type='expense', category=self.expense, amount='3.50')
        report = self.client.get('/api/v1/reports/categories/?month=1&year=2026')
        self.assertEqual(report.status_code, 200)
        self.assertEqual(set(report.data['categories']), {'Despesa'})
        self.assertEqual(float(report.data['categories']['Despesa']), 3.5)

    def test_attachment_routes_validation_and_private_download(self):
        from tempfile import TemporaryDirectory
        from django.test import override_settings
        from django.core.files.uploadedfile import SimpleUploadedFile
        from .models import AttachmentGroup
        foreign = AttachmentGroup.objects.create(owner=self.other, name='Privado')
        self.assertEqual(self.client.post('/api/v1/attachment-records/', {'group': foreign.pk, 'month': 1, 'year': 2026}, format='json').status_code, 400)
        group = self.client.post('/api/v1/attachment-groups/', {'name': 'Luz'}, format='json')
        self.assertEqual(group.status_code, 201)
        record = self.client.post('/api/v1/attachment-records/', {'group': group.data['id'], 'month': 1, 'year': 2026}, format='json')
        self.assertEqual(record.status_code, 201)
        self.assertEqual(self.client.patch(f'/api/v1/attachment-records/{record.data["id"]}/', {'group': foreign.pk}, format='json').status_code, 400)
        data = {'record': record.data['id'], 'type': 'invoice'}
        with TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media):
            invalid = self.client.post('/api/v1/attachments/', {**data, 'file': SimpleUploadedFile('x.pdf', b'not pdf', content_type='application/pdf')}, format='multipart')
            self.assertEqual(invalid.status_code, 400)
            valid = self.client.post('/api/v1/attachments/', {**data, 'file': SimpleUploadedFile('x.pdf', b'%PDF-1.4\n%%EOF', content_type='application/pdf')}, format='multipart')
            self.assertEqual(valid.status_code, 201, valid.data)
            url = f'/api/v1/attachments/{valid.data["id"]}/download/'
            self.assertNotIn('file', valid.data)
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertTrue(b''.join(response.streaming_content).startswith(b'%PDF-'))
            response.close()
            self.client.force_authenticate(self.other)
            self.assertEqual(self.client.get(url).status_code, 404)

    def test_refresh_restores_user_and_logout_revokes_cookie(self):
        self.client.force_authenticate(None)
        login = self.client.post('/api/v1/auth/login/', {'username': self.user.username, 'password': 'ExampleStrong!827'}, format='json')
        self.assertEqual(login.status_code, 200)
        self.assertTrue(login.cookies['financefy_refresh']['httponly'])
        self.assertEqual(self.client.post('/api/v1/auth/refresh/', HTTP_ORIGIN='https://untrusted.example').status_code, 403)
        refresh = self.client.post('/api/v1/auth/refresh/')
        self.assertEqual(refresh.status_code, 200, refresh.data)
        self.assertEqual(refresh.data['user']['id'], self.user.pk)
        raw = refresh.cookies['financefy_refresh'].value
        self.assertEqual(self.client.post('/api/v1/auth/logout/').status_code, 200)
        self.client.cookies['financefy_refresh'] = raw
        self.assertEqual(self.client.post('/api/v1/auth/refresh/').status_code, 401)

    def test_password_policy_and_profile(self):
        self.assertEqual(self.client.get('/api/v1/auth/profile/').data['id'], self.user.pk)
        self.assertEqual(self.client.put('/api/v1/auth/profile/', {'username': 'new_owner'}, format='json').status_code, 200)
        self.assertEqual(self.client.put('/api/v1/auth/change-password/', {'old_password': 'ExampleStrong!827', 'new_password': '123456'}, format='json').status_code, 400)
