import random
import string
import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


def generate_account_number():
    """Generate a unique human-readable bank account number like NB-4821-9034."""
    while True:
        part1 = ''.join(random.choices(string.digits, k=4))
        part2 = ''.join(random.choices(string.digits, k=4))
        number = f"NB-{part1}-{part2}"
        if not BankAccount.objects.filter(account_number=number).exists():
            return number


def generate_reference():
    """Generate a unique transaction reference code."""
    return f"TXN-{uuid.uuid4().hex[:10].upper()}"


def generate_card_number():
    """Generate a realistic-looking demo virtual Visa-style card number (4532...)."""
    while True:
        groups = ['4532'] + [''.join(random.choices(string.digits, k=4)) for _ in range(3)]
        number = ' '.join(groups)
        if not VirtualCard.objects.filter(card_number=number).exists():
            return number


def generate_cvv():
    return ''.join(random.choices(string.digits, k=3))


def default_card_expiry():
    now = timezone.now()
    return f"{now.month:02d}/{(now.year + 4) % 100:02d}"


class BankProfile(models.Model):
    CURRENCY_CHOICES = [
        ('$', 'USD ($)'),
        ('€', 'EUR (€)'),
        ('£', 'GBP (£)'),
        ('₹', 'INR (₹)'),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='bank_profile',
    )
    currency_symbol = models.CharField(max_length=4, choices=CURRENCY_CHOICES, default='$')
    monthly_budget = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('2500.00'),
        validators=[MinValueValidator(Decimal('1.00'))],
    )
    phone = models.CharField(max_length=30, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Profile({self.user.username})"


class BankAccount(models.Model):
    CHECKING = 'CHECKING'
    SAVINGS = 'SAVINGS'
    INVESTMENT = 'INVESTMENT'
    TYPE_CHOICES = [
        (CHECKING, 'Checking'),
        (SAVINGS, 'Savings'),
        (INVESTMENT, 'Reserve'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='bank_accounts',
    )
    name = models.CharField(max_length=80)
    account_number = models.CharField(max_length=20, unique=True, default=generate_account_number)
    account_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default=CHECKING)
    balance = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    apy = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.50'))
    is_frozen = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"{self.name} ({self.account_number})"

    @property
    def masked_number(self):
        return f"•••• {self.account_number[-4:]}"


class BankTransaction(models.Model):
    DEPOSIT = 'DEPOSIT'
    WITHDRAWAL = 'WITHDRAWAL'
    TRANSFER_IN = 'TRANSFER_IN'
    TRANSFER_OUT = 'TRANSFER_OUT'
    GOAL_SAVE = 'GOAL_SAVE'
    GOAL_WITHDRAW = 'GOAL_WITHDRAW'

    TYPE_CHOICES = [
        (DEPOSIT, 'Deposit'),
        (WITHDRAWAL, 'Withdrawal'),
        (TRANSFER_IN, 'Transfer In'),
        (TRANSFER_OUT, 'Transfer Out'),
        (GOAL_SAVE, 'Goal Contribution'),
        (GOAL_WITHDRAW, 'Goal Withdrawal'),
    ]

    CREDIT_TYPES = {DEPOSIT, TRANSFER_IN, GOAL_WITHDRAW}
    DEBIT_TYPES = {WITHDRAWAL, TRANSFER_OUT, GOAL_SAVE}

    CATEGORY_CHOICES = [
        ('Salary', 'Salary'),
        ('Freelance', 'Freelance'),
        ('Transfer', 'Transfer'),
        ('Refund', 'Refund'),
        ('Bonus', 'Bonus'),
        ('Groceries', 'Groceries'),
        ('Dining', 'Dining'),
        ('Transport', 'Transport'),
        ('Utilities', 'Utilities'),
        ('Rent', 'Rent & Housing'),
        ('Shopping', 'Shopping'),
        ('Entertainment', 'Entertainment'),
        ('Health', 'Health'),
        ('Savings', 'Savings Goal'),
        ('Other', 'Other'),
    ]

    account = models.ForeignKey(
        BankAccount,
        on_delete=models.CASCADE,
        related_name='transactions',
    )
    transaction_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    balance_after = models.DecimalField(max_digits=14, decimal_places=2)
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default='Other')
    description = models.CharField(max_length=255, blank=True)
    counterparty = models.CharField(max_length=120, blank=True)
    reference_code = models.CharField(max_length=32, default=generate_reference, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f"{self.reference_code} | {self.transaction_type} | {self.amount}"

    @property
    def is_credit(self):
        return self.transaction_type in self.CREDIT_TYPES

    @property
    def signed_amount(self):
        return self.amount if self.is_credit else -self.amount


class SavingsGoal(models.Model):
    COLOR_CHOICES = [
        ('#2563eb', 'Ocean Blue'),
        ('#10b981', 'Emerald'),
        ('#8b5cf6', 'Violet'),
        ('#f59e0b', 'Amber'),
        ('#ec4899', 'Rose'),
        ('#06b6d4', 'Cyan'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='savings_goals',
    )
    name = models.CharField(max_length=100)
    target_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('1.00'))],
    )
    current_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    target_date = models.DateField(null=True, blank=True)
    color = models.CharField(max_length=10, choices=COLOR_CHOICES, default='#2563eb')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"{self.name} ({self.current_amount}/{self.target_amount})"

    @property
    def progress_percent(self):
        if self.target_amount <= 0:
            return 0
        pct = (self.current_amount / self.target_amount) * Decimal('100')
        return min(int(round(pct)), 100)

    @property
    def remaining_amount(self):
        rem = self.target_amount - self.current_amount
        return max(rem, Decimal('0.00'))

    @property
    def is_completed(self):
        return self.current_amount >= self.target_amount


class VirtualCard(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='virtual_cards',
    )
    account = models.ForeignKey(
        BankAccount,
        on_delete=models.CASCADE,
        related_name='cards',
    )
    label = models.CharField(max_length=60, default='Nova Smart Card')
    card_number = models.CharField(max_length=25, unique=True, default=generate_card_number)
    expiry = models.CharField(max_length=5, default=default_card_expiry)
    cvv = models.CharField(max_length=4, default=generate_cvv)
    monthly_limit = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('2000.00'),
        validators=[MinValueValidator(Decimal('10.00'))],
    )
    is_frozen = models.BooleanField(default=False)
    theme = models.CharField(
        max_length=20,
        choices=[
            ('obsidian', 'Obsidian'),
            ('royal', 'Royal Blue'),
            ('emerald', 'Emerald'),
            ('sunset', 'Sunset'),
        ],
        default='obsidian',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"{self.label} ({self.last_four})"

    @property
    def last_four(self):
        return self.card_number.replace(' ', '')[-4:]

    @property
    def masked_number(self):
        return f"••••  ••••  ••••  {self.last_four}"
