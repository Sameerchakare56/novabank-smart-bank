from decimal import Decimal

from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from .models import BankAccount, BankProfile, BankTransaction, SavingsGoal, VirtualCard


class StyledFormMixin:
    def _apply_styles(self):
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault('class', 'form-check')
            elif isinstance(widget, forms.Select):
                widget.attrs.setdefault('class', 'form-input form-select')
            else:
                widget.attrs.setdefault('class', 'form-input')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_styles()


class BankLoginForm(StyledFormMixin, AuthenticationForm):
    username = forms.CharField(
        widget=forms.TextInput(attrs={'placeholder': 'Enter username', 'autofocus': True})
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'placeholder': 'Enter password'})
    )


class BankRegisterForm(StyledFormMixin, UserCreationForm):
    first_name = forms.CharField(max_length=50, required=True, widget=forms.TextInput(attrs={'placeholder': 'First name'}))
    last_name = forms.CharField(max_length=50, required=True, widget=forms.TextInput(attrs={'placeholder': 'Last name'}))
    email = forms.EmailField(required=True, widget=forms.EmailInput(attrs={'placeholder': 'you@example.com'}))

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email')
        widgets = {
            'username': forms.TextInput(attrs={'placeholder': 'Choose a username'}),
        }

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email


class CreateAccountForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = BankAccount
        fields = ('name', 'account_type')
        widgets = {
            'name': forms.TextInput(attrs={'placeholder': 'e.g., Travel Fund or Business Checking'}),
        }


class DepositForm(StyledFormMixin, forms.Form):
    account = forms.ModelChoiceField(queryset=BankAccount.objects.none(), label='To Account')
    amount = forms.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal('0.01'),
        widget=forms.NumberInput(attrs={'step': '0.01', 'min': '0.01', 'placeholder': '0.00'}),
    )
    category = forms.ChoiceField(
        choices=[
            ('Salary', 'Salary'),
            ('Freelance', 'Freelance'),
            ('Bonus', 'Bonus'),
            ('Refund', 'Refund'),
            ('Other', 'Other'),
        ],
        initial='Salary',
    )
    counterparty = forms.CharField(
        max_length=120,
        required=False,
        label='Source (optional)',
        widget=forms.TextInput(attrs={'placeholder': 'e.g., Employer Inc.'}),
    )
    description = forms.CharField(
        max_length=255,
        required=False,
        widget=forms.TextInput(attrs={'placeholder': 'Add a note...'}),
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields['account'].queryset = BankAccount.objects.filter(user=user)


class WithdrawForm(StyledFormMixin, forms.Form):
    account = forms.ModelChoiceField(queryset=BankAccount.objects.none(), label='From Account')
    amount = forms.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal('0.01'),
        widget=forms.NumberInput(attrs={'step': '0.01', 'min': '0.01', 'placeholder': '0.00'}),
    )
    category = forms.ChoiceField(
        choices=[
            ('Groceries', 'Groceries'),
            ('Dining', 'Dining'),
            ('Transport', 'Transport'),
            ('Utilities', 'Utilities'),
            ('Rent', 'Rent & Housing'),
            ('Shopping', 'Shopping'),
            ('Entertainment', 'Entertainment'),
            ('Health', 'Health'),
            ('Other', 'Other'),
        ],
        initial='Groceries',
    )
    counterparty = forms.CharField(
        max_length=120,
        required=False,
        label='Merchant / Recipient (optional)',
        widget=forms.TextInput(attrs={'placeholder': 'e.g., FreshMart or City ATM'}),
    )
    description = forms.CharField(
        max_length=255,
        required=False,
        widget=forms.TextInput(attrs={'placeholder': 'Add a note...'}),
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields['account'].queryset = BankAccount.objects.filter(user=user)


class TransferForm(StyledFormMixin, forms.Form):
    MODE_CHOICES = [
        ('internal', 'Between My Accounts'),
        ('external', 'To Another User (Account #)'),
    ]

    mode = forms.ChoiceField(choices=MODE_CHOICES, initial='internal', widget=forms.HiddenInput())
    source_account = forms.ModelChoiceField(queryset=BankAccount.objects.none(), label='From Account')
    dest_account = forms.ModelChoiceField(
        queryset=BankAccount.objects.none(),
        label='To My Account',
        required=False,
    )
    recipient_account_number = forms.CharField(
        max_length=20,
        required=False,
        label='Recipient Account Number',
        widget=forms.TextInput(attrs={'placeholder': 'NB-1234-5678'}),
    )
    amount = forms.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal('0.01'),
        widget=forms.NumberInput(attrs={'step': '0.01', 'min': '0.01', 'placeholder': '0.00'}),
    )
    description = forms.CharField(
        max_length=255,
        required=False,
        label='Reference Note (optional)',
        widget=forms.TextInput(attrs={'placeholder': 'e.g., Monthly savings or rent split'}),
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            qs = BankAccount.objects.filter(user=user)
            self.fields['source_account'].queryset = qs
            self.fields['dest_account'].queryset = qs

    def clean(self):
        cleaned = super().clean()
        mode = cleaned.get('mode', 'internal')
        if mode == 'internal' and not cleaned.get('dest_account'):
            self.add_error('dest_account', 'Please select a destination account.')
        if mode == 'external' and not cleaned.get('recipient_account_number', '').strip():
            self.add_error('recipient_account_number', 'Please enter a recipient account number.')
        return cleaned


class SavingsGoalForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = SavingsGoal
        fields = ('name', 'target_amount', 'target_date', 'color')
        widgets = {
            'name': forms.TextInput(attrs={'placeholder': 'e.g., Emergency Fund'}),
            'target_amount': forms.NumberInput(attrs={'step': '0.01', 'min': '1.00', 'placeholder': '5000.00'}),
            'target_date': forms.DateInput(attrs={'type': 'date'}),
        }


class VirtualCardForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = VirtualCard
        fields = ('label', 'account', 'monthly_limit', 'theme')
        widgets = {
            'label': forms.TextInput(attrs={'placeholder': 'e.g., Online Shopping Card'}),
            'monthly_limit': forms.NumberInput(attrs={'step': '10.00', 'min': '10.00'}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields['account'].queryset = BankAccount.objects.filter(user=user)


class ProfileSettingsForm(StyledFormMixin, forms.ModelForm):
    first_name = forms.CharField(max_length=50, required=False)
    last_name = forms.CharField(max_length=50, required=False)
    email = forms.EmailField(required=False)

    class Meta:
        model = BankProfile
        fields = ('currency_symbol', 'monthly_budget', 'phone')
        widgets = {
            'monthly_budget': forms.NumberInput(attrs={'step': '10.00', 'min': '1.00'}),
            'phone': forms.TextInput(attrs={'placeholder': '+1 555-0100'}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields['first_name'].initial = user.first_name
            self.fields['last_name'].initial = user.last_name
            self.fields['email'].initial = user.email
