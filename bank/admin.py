from django.contrib import admin
from .models import BankAccount, BankProfile, BankTransaction, SavingsGoal, VirtualCard


@admin.register(BankProfile)
class BankProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'currency_symbol', 'monthly_budget', 'created_at')
    search_fields = ('user__username', 'user__email')


@admin.register(BankAccount)
class BankAccountAdmin(admin.ModelAdmin):
    list_display = ('name', 'account_number', 'user', 'account_type', 'balance', 'apy', 'is_frozen')
    list_filter = ('account_type', 'is_frozen')
    search_fields = ('name', 'account_number', 'user__username')


@admin.register(BankTransaction)
class BankTransactionAdmin(admin.ModelAdmin):
    list_display = ('reference_code', 'account', 'transaction_type', 'amount', 'category', 'created_at')
    list_filter = ('transaction_type', 'category', 'created_at')
    search_fields = ('reference_code', 'description', 'counterparty', 'account__account_number')


@admin.register(SavingsGoal)
class SavingsGoalAdmin(admin.ModelAdmin):
    list_display = ('name', 'user', 'current_amount', 'target_amount', 'target_date')
    search_fields = ('name', 'user__username')


@admin.register(VirtualCard)
class VirtualCardAdmin(admin.ModelAdmin):
    list_display = ('label', 'last_four', 'user', 'account', 'monthly_limit', 'is_frozen')
    list_filter = ('is_frozen', 'theme')
    search_fields = ('label', 'user__username')
