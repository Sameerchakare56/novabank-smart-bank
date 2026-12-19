from decimal import Decimal

from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse

from .models import BankAccount, BankTransaction, SavingsGoal, VirtualCard
from .services import (
    BankingError,
    build_financial_analytics,
    contribute_to_goal,
    deposit_money,
    provision_new_user,
    transfer_money,
    withdraw_from_goal,
    withdraw_money,
)


class SmartBankTests(TestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(username='alice', password='Password@123', first_name='Alice')
        self.user_b = User.objects.create_user(username='bob', password='Password@123', first_name='Bob')
        _, self.checking_a, self.savings_a = provision_new_user(self.user_a, welcome_bonus=Decimal('1000.00'))
        _, self.checking_b, _ = provision_new_user(self.user_b, welcome_bonus=Decimal('200.00'))
        self.client = Client()

    def test_provision_creates_accounts_card_and_bonus(self):
        self.checking_a.refresh_from_db()
        self.assertEqual(self.checking_a.balance, Decimal('1000.00'))
        self.assertEqual(self.savings_a.balance, Decimal('0.00'))
        self.assertTrue(VirtualCard.objects.filter(user=self.user_a).exists())

    def test_deposit_and_withdraw_atomic(self):
        deposit_money(self.checking_a.id, self.user_a, Decimal('250.50'), category='Salary')
        self.checking_a.refresh_from_db()
        self.assertEqual(self.checking_a.balance, Decimal('1250.50'))

        withdraw_money(self.checking_a.id, self.user_a, Decimal('50.50'), category='Groceries')
        self.checking_a.refresh_from_db()
        self.assertEqual(self.checking_a.balance, Decimal('1200.00'))

    def test_overdraft_prevented(self):
        with self.assertRaises(BankingError):
            withdraw_money(self.checking_a.id, self.user_a, Decimal('5000.00'))
        self.checking_a.refresh_from_db()
        self.assertEqual(self.checking_a.balance, Decimal('1000.00'))

    def test_frozen_account_blocks_withdrawal_and_transfer(self):
        self.checking_a.is_frozen = True
        self.checking_a.save()

        with self.assertRaises(BankingError):
            withdraw_money(self.checking_a.id, self.user_a, Decimal('10.00'))

        with self.assertRaises(BankingError):
            transfer_money(self.checking_a.id, self.user_a, Decimal('10.00'), dest_account_id=self.savings_a.id)

    def test_internal_and_p2p_transfers(self):
        out_txn = transfer_money(
            self.checking_a.id,
            self.user_a,
            Decimal('300.00'),
            dest_account_id=self.savings_a.id,
        )
        self.checking_a.refresh_from_db()
        self.savings_a.refresh_from_db()
        self.assertEqual(self.checking_a.balance, Decimal('700.00'))
        self.assertEqual(self.savings_a.balance, Decimal('300.00'))
        self.assertEqual(BankTransaction.objects.filter(reference_code=out_txn.reference_code).count(), 2)

        p2p_txn = transfer_money(
            self.checking_a.id,
            self.user_a,
            Decimal('150.00'),
            recipient_account_number=self.checking_b.account_number,
        )
        self.checking_a.refresh_from_db()
        self.checking_b.refresh_from_db()
        self.assertEqual(self.checking_a.balance, Decimal('550.00'))
        self.assertEqual(self.checking_b.balance, Decimal('350.00'))
        self.assertEqual(BankTransaction.objects.filter(reference_code=p2p_txn.reference_code).count(), 2)

    def test_savings_goal_contribute_and_withdraw(self):
        goal = SavingsGoal.objects.create(
            user=self.user_a,
            name='Laptop',
            target_amount=Decimal('1000.00'),
        )
        contribute_to_goal(goal.id, self.checking_a.id, self.user_a, Decimal('400.00'))
        goal.refresh_from_db()
        self.checking_a.refresh_from_db()
        self.assertEqual(goal.current_amount, Decimal('400.00'))
        self.assertEqual(goal.progress_percent, 40)
        self.assertEqual(self.checking_a.balance, Decimal('600.00'))

        withdraw_from_goal(goal.id, self.checking_a.id, self.user_a, Decimal('100.00'))
        goal.refresh_from_db()
        self.checking_a.refresh_from_db()
        self.assertEqual(goal.current_amount, Decimal('300.00'))
        self.assertEqual(self.checking_a.balance, Decimal('700.00'))

    def test_idor_receipt_protection(self):
        bob_txn = BankTransaction.objects.filter(account__user=self.user_b).first()
        self.client.force_login(self.user_a)
        resp = self.client.get(reverse('transaction_receipt', args=[bob_txn.pk]))
        self.assertEqual(resp.status_code, 404)

    def test_all_pages_render_and_csv_export(self):
        # Unauthenticated redirects to login
        self.assertEqual(self.client.get(reverse('dashboard')).status_code, 302)
        self.assertEqual(self.client.get(reverse('health_check')).json()['status'], 'ok')
        self.assertEqual(self.client.get(reverse('login')).status_code, 200)
        self.assertEqual(self.client.get(reverse('register')).status_code, 200)

        self.client.force_login(self.user_a)
        for name in ('dashboard', 'accounts', 'deposit', 'withdraw', 'transfer', 'transactions', 'goals', 'cards', 'insights', 'settings'):
            resp = self.client.get(reverse(name))
            self.assertEqual(resp.status_code, 200, f'Page {name} failed with {resp.status_code}')

        csv_resp = self.client.get(reverse('transactions_export'))
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn('text/csv', csv_resp['Content-Type'])
        self.assertIn('Reference', csv_resp.content.decode())

    def test_smart_analytics_insights(self):
        withdraw_money(self.checking_a.id, self.user_a, Decimal('200.00'), category='Dining')
        analytics = build_financial_analytics(self.user_a)
        self.assertEqual(analytics['monthly_income'], Decimal('1000.00'))
        self.assertEqual(analytics['monthly_spending'], Decimal('200.00'))
        self.assertEqual(analytics['savings_rate'], 80.0)
        self.assertTrue(len(analytics['insights']) >= 1)
