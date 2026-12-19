from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from bank.models import BankAccount, BankProfile, BankTransaction, SavingsGoal, VirtualCard
from bank.services import _month_start


class Command(BaseCommand):
    help = 'Seed realistic demo banking data (safe to run multiple times).'

    def add_arguments(self, parser):
        parser.add_argument(
            '--if-empty',
            action='store_true',
            help='Only seed if the demo user does not already exist.',
        )

    def handle(self, *args, **options):
        if options['if_empty'] and User.objects.filter(username='demo').exists():
            self.stdout.write(self.style.NOTICE('Demo user already exists; skipping seed.'))
            return

        demo_user, created = User.objects.get_or_create(
            username='demo',
            defaults={
                'first_name': 'Jordan',
                'last_name': 'Taylor',
                'email': 'jordan@novabank.demo',
            },
        )
        demo_user.set_password('DemoBank@2026')
        demo_user.save()

        BankProfile.objects.update_or_create(
            user=demo_user,
            defaults={
                'currency_symbol': '$',
                'monthly_budget': Decimal('2800.00'),
                'phone': '+1 555-0148',
            },
        )

        # Recipient user for instant P2P transfer testing
        alex, _ = User.objects.get_or_create(
            username='alex',
            defaults={
                'first_name': 'Alex',
                'last_name': 'Rivera',
                'email': 'alex@novabank.demo',
            },
        )
        alex.set_password('AlexDemo@2026')
        alex.save()
        BankProfile.objects.get_or_create(user=alex)
        if not BankAccount.objects.filter(user=alex).exists():
            BankAccount.objects.create(
                user=alex,
                name='Alex Checking',
                account_number='NB-7720-4109',
                account_type=BankAccount.CHECKING,
                balance=Decimal('1850.00'),
                apy=Decimal('0.50'),
            )

        if not created and BankAccount.objects.filter(user=demo_user).exists():
            self.stdout.write(self.style.SUCCESS('Demo user password verified. Existing demo data preserved.'))
            return

        checking = BankAccount.objects.create(
            user=demo_user,
            name='Smart Checking',
            account_number='NB-4821-9034',
            account_type=BankAccount.CHECKING,
            balance=Decimal('0.00'),
            apy=Decimal('0.50'),
        )
        savings = BankAccount.objects.create(
            user=demo_user,
            name='High-Yield Savings',
            account_number='NB-9104-6621',
            account_type=BankAccount.SAVINGS,
            balance=Decimal('0.00'),
            apy=Decimal('4.25'),
        )
        reserve = BankAccount.objects.create(
            user=demo_user,
            name='Growth Reserve',
            account_number='NB-3309-1287',
            account_type=BankAccount.INVESTMENT,
            balance=Decimal('0.00'),
            apy=Decimal('5.10'),
        )

        # Populate 6 months of realistic cashflow history
        now = timezone.now()
        running_checking = Decimal('0.00')
        running_savings = Decimal('0.00')
        running_reserve = Decimal('2400.00')

        historical = [
            (5, 'DEPOSIT', '4200.00', 'Salary', 'Acme Tech Payroll', 'Monthly salary'),
            (5, 'WITHDRAWAL', '1150.00', 'Rent', 'Oakwood Properties', 'Apartment rent'),
            (5, 'WITHDRAWAL', '420.00', 'Groceries', 'FreshMart', 'Groceries & household'),
            (5, 'WITHDRAWAL', '210.00', 'Utilities', 'City Power & Fiber', 'Electricity & internet'),
            (5, 'TRANSFER_SAVE', '600.00', 'Transfer', 'High-Yield Savings', 'Auto savings'),

            (4, 'DEPOSIT', '4200.00', 'Salary', 'Acme Tech Payroll', 'Monthly salary'),
            (4, 'DEPOSIT', '550.00', 'Freelance', 'Bright Studio', 'UI review project'),
            (4, 'WITHDRAWAL', '1150.00', 'Rent', 'Oakwood Properties', 'Apartment rent'),
            (4, 'WITHDRAWAL', '480.00', 'Groceries', 'FreshMart', 'Monthly groceries'),
            (4, 'WITHDRAWAL', '310.00', 'Dining', 'Local Restaurants', 'Dining out'),
            (4, 'WITHDRAWAL', '165.00', 'Transport', 'Metro & Rideshare', 'Commuting'),
            (4, 'TRANSFER_SAVE', '750.00', 'Transfer', 'High-Yield Savings', 'Auto savings'),

            (3, 'DEPOSIT', '4200.00', 'Salary', 'Acme Tech Payroll', 'Monthly salary'),
            (3, 'WITHDRAWAL', '1150.00', 'Rent', 'Oakwood Properties', 'Apartment rent'),
            (3, 'WITHDRAWAL', '390.00', 'Groceries', 'Trader Market', 'Groceries'),
            (3, 'WITHDRAWAL', '290.00', 'Shopping', 'Nordic Apparel', 'Autumn wardrobe'),
            (3, 'WITHDRAWAL', '145.00', 'Entertainment', 'Stream & Events', 'Subscriptions'),
            (3, 'TRANSFER_SAVE', '650.00', 'Transfer', 'High-Yield Savings', 'Auto savings'),

            (2, 'DEPOSIT', '4350.00', 'Salary', 'Acme Tech Payroll', 'Monthly salary'),
            (2, 'WITHDRAWAL', '1150.00', 'Rent', 'Oakwood Properties', 'Apartment rent'),
            (2, 'WITHDRAWAL', '460.00', 'Groceries', 'FreshMart', 'Groceries'),
            (2, 'WITHDRAWAL', '220.00', 'Utilities', 'City Power & Fiber', 'Utilities & internet'),
            (2, 'WITHDRAWAL', '195.00', 'Health', 'Pulse Fitness', 'Gym & wellness'),
            (2, 'TRANSFER_SAVE', '800.00', 'Transfer', 'High-Yield Savings', 'Auto savings'),

            (1, 'DEPOSIT', '4350.00', 'Salary', 'Acme Tech Payroll', 'Monthly salary'),
            (1, 'DEPOSIT', '820.00', 'Freelance', 'Vertex Labs', 'Consulting sprint'),
            (1, 'WITHDRAWAL', '1150.00', 'Rent', 'Oakwood Properties', 'Apartment rent'),
            (1, 'WITHDRAWAL', '410.00', 'Groceries', 'FreshMart', 'Groceries'),
            (1, 'WITHDRAWAL', '275.00', 'Dining', 'Bistro & Coffee', 'Restaurants'),
            (1, 'WITHDRAWAL', '185.00', 'Transport', 'Fuel & Transit', 'Travel pass'),
            (1, 'TRANSFER_SAVE', '900.00', 'Transfer', 'High-Yield Savings', 'Auto savings'),
        ]

        for months_ago, kind, amt_str, category, counterparty, desc in historical:
            base_dt = _month_start(now, months_ago) + timedelta(days=2)
            amt = Decimal(amt_str)
            if kind == 'DEPOSIT':
                running_checking += amt
                BankTransaction.objects.create(
                    account=checking,
                    transaction_type=BankTransaction.DEPOSIT,
                    amount=amt,
                    balance_after=running_checking,
                    category=category,
                    counterparty=counterparty,
                    description=desc,
                    created_at=base_dt,
                )
            elif kind == 'WITHDRAWAL':
                running_checking -= amt
                BankTransaction.objects.create(
                    account=checking,
                    transaction_type=BankTransaction.WITHDRAWAL,
                    amount=amt,
                    balance_after=running_checking,
                    category=category,
                    counterparty=counterparty,
                    description=desc,
                    created_at=base_dt + timedelta(days=3),
                )
            elif kind == 'TRANSFER_SAVE':
                running_checking -= amt
                running_savings += amt
                BankTransaction.objects.create(
                    account=checking,
                    transaction_type=BankTransaction.TRANSFER_OUT,
                    amount=amt,
                    balance_after=running_checking,
                    category='Transfer',
                    counterparty=savings.name,
                    description=desc,
                    created_at=base_dt + timedelta(days=6),
                )
                BankTransaction.objects.create(
                    account=savings,
                    transaction_type=BankTransaction.TRANSFER_IN,
                    amount=amt,
                    balance_after=running_savings,
                    category='Transfer',
                    counterparty=checking.name,
                    description=desc,
                    created_at=base_dt + timedelta(days=6),
                )

        # Current month transactions (ensuring dates are never in the future)
        current_start = _month_start(now, 0)
        day_offset = lambda d: min(current_start + timedelta(days=d), now - timedelta(hours=1))

        current_txns = [
            (0, 'DEPOSIT', '4350.00', 'Salary', 'Acme Tech Payroll', 'December salary deposit'),
            (1, 'WITHDRAWAL', '1150.00', 'Rent', 'Oakwood Properties', 'Monthly apartment rent'),
            (2, 'WITHDRAWAL', '248.60', 'Groceries', 'FreshMart Organic', 'Weekly grocery run'),
            (3, 'DEPOSIT', '640.00', 'Freelance', 'PixelCraft Co.', 'Dashboard design project'),
            (4, 'WITHDRAWAL', '142.30', 'Utilities', 'City Power & Fiber', 'Electric + Gigabit fiber'),
            (5, 'WITHDRAWAL', '94.50', 'Dining', 'Harbor Bistro', 'Team dinner'),
            (6, 'WITHDRAWAL', '118.00', 'Transport', 'Metro Pass', 'Monthly transit & fuel'),
            (7, 'WITHDRAWAL', '312.40', 'Shopping', 'TechZone Store', 'Headphones & desk gear'),
            (8, 'WITHDRAWAL', '64.99', 'Entertainment', 'CloudStream', 'Annual media bundle'),
        ]

        for d, kind, amt_str, category, counterparty, desc in current_txns:
            amt = Decimal(amt_str)
            if kind == 'DEPOSIT':
                running_checking += amt
                ttype = BankTransaction.DEPOSIT
            else:
                running_checking -= amt
                ttype = BankTransaction.WITHDRAWAL
            BankTransaction.objects.create(
                account=checking,
                transaction_type=ttype,
                amount=amt,
                balance_after=running_checking,
                category=category,
                counterparty=counterparty,
                description=desc,
                created_at=day_offset(d),
            )

        # Reserve initial deposit record
        BankTransaction.objects.create(
            account=reserve,
            transaction_type=BankTransaction.DEPOSIT,
            amount=running_reserve,
            balance_after=running_reserve,
            category='Bonus',
            counterparty='Investment Allocation',
            description='Growth reserve initial balance',
            created_at=_month_start(now, 4),
        )

        # Keep balances crisp and consistent
        checking.balance = running_checking
        checking.save(update_fields=['balance'])
        savings.balance = running_savings
        savings.save(update_fields=['balance'])
        reserve.balance = running_reserve
        reserve.save(update_fields=['balance'])

        # Smart Savings Goals
        SavingsGoal.objects.create(
            user=demo_user,
            name='Emergency Fund',
            target_amount=Decimal('10000.00'),
            current_amount=Decimal('6250.00'),
            target_date=(now + timedelta(days=180)).date(),
            color='#10b981',
        )
        SavingsGoal.objects.create(
            user=demo_user,
            name='Summer Vacation',
            target_amount=Decimal('3500.00'),
            current_amount=Decimal('2100.00'),
            target_date=(now + timedelta(days=120)).date(),
            color='#2563eb',
        )
        SavingsGoal.objects.create(
            user=demo_user,
            name='New Workstation',
            target_amount=Decimal('2400.00'),
            current_amount=Decimal('980.00'),
            target_date=(now + timedelta(days=90)).date(),
            color='#8b5cf6',
        )

        # Virtual Debit Cards
        VirtualCard.objects.create(
            user=demo_user,
            account=checking,
            label='Primary Smart Card',
            monthly_limit=Decimal('3000.00'),
            theme='obsidian',
        )
        VirtualCard.objects.create(
            user=demo_user,
            account=checking,
            label='Online Subscriptions',
            monthly_limit=Decimal('600.00'),
            theme='royal',
        )

        self.stdout.write(
            self.style.SUCCESS(
                'Demo data seeded! Login with username "demo" / password "DemoBank@2026" '
                '(Transfer recipient account: NB-7720-4109).'
            )
        )
