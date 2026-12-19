from collections import defaultdict
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from .models import (
    BankAccount,
    BankProfile,
    BankTransaction,
    SavingsGoal,
    VirtualCard,
    generate_reference,
)


class BankingError(Exception):
    """Domain error raised for invalid banking operations."""


def ensure_user_profile(user):
    profile, _ = BankProfile.objects.get_or_create(user=user)
    return profile


@transaction.atomic
def provision_new_user(user, welcome_bonus=Decimal('500.00')):
    """Create initial profile, Checking account, Smart Savings account, and virtual card."""
    profile = ensure_user_profile(user)
    checking = BankAccount.objects.create(
        user=user,
        name='Smart Checking',
        account_type=BankAccount.CHECKING,
        balance=Decimal('0.00'),
        apy=Decimal('0.50'),
    )
    savings = BankAccount.objects.create(
        user=user,
        name='High-Yield Savings',
        account_type=BankAccount.SAVINGS,
        balance=Decimal('0.00'),
        apy=Decimal('4.25'),
    )
    VirtualCard.objects.create(
        user=user,
        account=checking,
        label='Nova Debit Card',
        monthly_limit=Decimal('2500.00'),
        theme='obsidian',
    )
    if welcome_bonus and welcome_bonus > Decimal('0.00'):
        deposit_money(
            account_id=checking.id,
            user=user,
            amount=welcome_bonus,
            category='Bonus',
            description='Welcome starter bonus (demo funds)',
            counterparty='NovaBank Rewards',
        )
    return profile, checking, savings


@transaction.atomic
def deposit_money(account_id, user, amount, category='Salary', description='', counterparty=''):
    amount = Decimal(str(amount)).quantize(Decimal('0.01'))
    if amount <= Decimal('0.00'):
        raise BankingError('Deposit amount must be greater than zero.')

    account = BankAccount.objects.select_for_update().filter(id=account_id, user=user).first()
    if not account:
        raise BankingError('Account not found.')

    account.balance += amount
    account.save(update_fields=['balance'])

    return BankTransaction.objects.create(
        account=account,
        transaction_type=BankTransaction.DEPOSIT,
        amount=amount,
        balance_after=account.balance,
        category=category or 'Other',
        description=description.strip() or f'Deposit to {account.name}',
        counterparty=counterparty.strip() or 'External Deposit',
    )


@transaction.atomic
def withdraw_money(account_id, user, amount, category='Other', description='', counterparty=''):
    amount = Decimal(str(amount)).quantize(Decimal('0.01'))
    if amount <= Decimal('0.00'):
        raise BankingError('Withdrawal amount must be greater than zero.')

    account = BankAccount.objects.select_for_update().filter(id=account_id, user=user).first()
    if not account:
        raise BankingError('Account not found.')
    if account.is_frozen:
        raise BankingError(f'Account "{account.name}" is currently frozen. Unfreeze it before withdrawing.')
    if account.balance < amount:
        raise BankingError(f'Insufficient balance. Available balance is {account.balance:,.2f}.')

    account.balance -= amount
    account.save(update_fields=['balance'])

    return BankTransaction.objects.create(
        account=account,
        transaction_type=BankTransaction.WITHDRAWAL,
        amount=amount,
        balance_after=account.balance,
        category=category or 'Other',
        description=description.strip() or f'Withdrawal from {account.name}',
        counterparty=counterparty.strip() or 'Cash / ATM',
    )


@transaction.atomic
def transfer_money(source_account_id, user, amount, dest_account_id=None, recipient_account_number=None, description=''):
    amount = Decimal(str(amount)).quantize(Decimal('0.01'))
    if amount <= Decimal('0.00'):
        raise BankingError('Transfer amount must be greater than zero.')

    source_preview = BankAccount.objects.filter(id=source_account_id, user=user).first()
    if not source_preview:
        raise BankingError('Source account not found.')

    if dest_account_id:
        dest_preview = BankAccount.objects.filter(id=dest_account_id, user=user).first()
        if not dest_preview:
            raise BankingError('Destination account not found.')
    elif recipient_account_number:
        clean_num = recipient_account_number.strip().upper()
        dest_preview = (
            BankAccount.objects.select_related('user')
            .filter(account_number__iexact=clean_num)
            .first()
        )
        if not dest_preview:
            raise BankingError(f'No account found with number "{clean_num}".')
    else:
        raise BankingError('Please select a destination account or enter a recipient account number.')

    if source_preview.id == dest_preview.id:
        raise BankingError('Source and destination accounts must be different.')

    # Lock both rows in deterministic PK order to avoid deadlocks
    locked_ids = sorted([source_preview.id, dest_preview.id])
    locked_map = {
        acc.id: acc
        for acc in BankAccount.objects.select_for_update().select_related('user').filter(id__in=locked_ids)
    }
    source = locked_map[source_preview.id]
    dest = locked_map[dest_preview.id]

    if source.is_frozen:
        raise BankingError(f'Source account "{source.name}" is frozen.')
    if dest.is_frozen:
        raise BankingError('The destination account is currently frozen and cannot receive transfers.')
    if source.balance < amount:
        raise BankingError(f'Insufficient funds in "{source.name}". Available: {source.balance:,.2f}.')

    source.balance -= amount
    dest.balance += amount
    source.save(update_fields=['balance'])
    dest.save(update_fields=['balance'])

    ref = generate_reference()
    is_internal = source.user_id == dest.user_id
    dest_label = dest.name if is_internal else f"{dest.user.get_full_name() or dest.user.username} ({dest.account_number})"
    source_label = source.name if is_internal else f"{source.user.get_full_name() or source.user.username} ({source.account_number})"
    note = description.strip() or (f'Transfer to {dest_label}' if not is_internal else f'Internal transfer: {source.name} → {dest.name}')

    out_txn = BankTransaction.objects.create(
        account=source,
        transaction_type=BankTransaction.TRANSFER_OUT,
        amount=amount,
        balance_after=source.balance,
        category='Transfer',
        description=note,
        counterparty=dest_label,
        reference_code=ref,
    )
    BankTransaction.objects.create(
        account=dest,
        transaction_type=BankTransaction.TRANSFER_IN,
        amount=amount,
        balance_after=dest.balance,
        category='Transfer',
        description=description.strip() or f'Transfer from {source_label}',
        counterparty=source_label,
        reference_code=ref,
    )
    return out_txn


@transaction.atomic
def contribute_to_goal(goal_id, account_id, user, amount):
    amount = Decimal(str(amount)).quantize(Decimal('0.01'))
    if amount <= Decimal('0.00'):
        raise BankingError('Contribution amount must be greater than zero.')

    goal = SavingsGoal.objects.select_for_update().filter(id=goal_id, user=user).first()
    if not goal:
        raise BankingError('Savings goal not found.')

    account = BankAccount.objects.select_for_update().filter(id=account_id, user=user).first()
    if not account:
        raise BankingError('Account not found.')
    if account.is_frozen:
        raise BankingError(f'Account "{account.name}" is frozen.')
    if account.balance < amount:
        raise BankingError(f'Insufficient balance in "{account.name}". Available: {account.balance:,.2f}.')

    account.balance -= amount
    account.save(update_fields=['balance'])

    goal.current_amount += amount
    goal.save(update_fields=['current_amount'])

    return BankTransaction.objects.create(
        account=account,
        transaction_type=BankTransaction.GOAL_SAVE,
        amount=amount,
        balance_after=account.balance,
        category='Savings',
        description=f'Saved toward "{goal.name}"',
        counterparty=goal.name,
    )


@transaction.atomic
def withdraw_from_goal(goal_id, account_id, user, amount):
    amount = Decimal(str(amount)).quantize(Decimal('0.01'))
    if amount <= Decimal('0.00'):
        raise BankingError('Withdrawal amount must be greater than zero.')

    goal = SavingsGoal.objects.select_for_update().filter(id=goal_id, user=user).first()
    if not goal:
        raise BankingError('Savings goal not found.')
    if goal.current_amount < amount:
        raise BankingError(f'Goal only has {goal.current_amount:,.2f} saved.')

    account = BankAccount.objects.select_for_update().filter(id=account_id, user=user).first()
    if not account:
        raise BankingError('Account not found.')

    goal.current_amount -= amount
    goal.save(update_fields=['current_amount'])

    account.balance += amount
    account.save(update_fields=['balance'])

    return BankTransaction.objects.create(
        account=account,
        transaction_type=BankTransaction.GOAL_WITHDRAW,
        amount=amount,
        balance_after=account.balance,
        category='Savings',
        description=f'Withdrawn from goal "{goal.name}"',
        counterparty=goal.name,
    )


def _month_start(dt, months_ago=0):
    year = dt.year
    month = dt.month - months_ago
    while month <= 0:
        month += 12
        year -= 1
    return dt.replace(year=year, month=month, day=1, hour=0, minute=0, second=0, microsecond=0)


def get_account_monthly_spending(account):
    """Return total debits for an account in the current calendar month."""
    start = _month_start(timezone.now(), 0)
    total = (
        BankTransaction.objects.filter(
            account=account,
            created_at__gte=start,
            transaction_type__in=[BankTransaction.WITHDRAWAL, BankTransaction.TRANSFER_OUT],
        ).aggregate(total=Sum('amount'))['total']
        or Decimal('0.00')
    )
    return total


def build_financial_analytics(user):
    """Compute dashboard metrics, chart datasets, and rule-based smart banking insights."""
    profile = ensure_user_profile(user)
    currency = profile.currency_symbol
    now = timezone.now()
    current_month_start = _month_start(now, 0)

    accounts = list(BankAccount.objects.filter(user=user))
    account_ids = [acc.id for acc in accounts]
    total_balance = sum((acc.balance for acc in accounts), Decimal('0.00'))

    goals = list(SavingsGoal.objects.filter(user=user))
    total_goal_saved = sum((g.current_amount for g in goals), Decimal('0.00'))
    total_goal_target = sum((g.target_amount for g in goals), Decimal('0.00'))
    overall_goal_pct = (
        min(int(round((total_goal_saved / total_goal_target) * 100)), 100)
        if total_goal_target > 0
        else 0
    )

    all_txns = list(
        BankTransaction.objects.filter(account_id__in=account_ids).select_related('account')
    )

    # Current month metrics (exclude internal savings moves from spending alerts)
    monthly_income = Decimal('0.00')
    monthly_spending = Decimal('0.00')
    category_totals = defaultdict(Decimal)
    monthly_expense_amounts = []

    for txn in all_txns:
        if txn.created_at >= current_month_start:
            if txn.transaction_type in (BankTransaction.DEPOSIT, BankTransaction.TRANSFER_IN):
                monthly_income += txn.amount
            elif txn.transaction_type in (BankTransaction.WITHDRAWAL, BankTransaction.TRANSFER_OUT):
                monthly_spending += txn.amount
                category_totals[txn.category] += txn.amount
                monthly_expense_amounts.append(txn.amount)

    net_monthly = monthly_income - monthly_spending
    savings_rate = (
        round(float((net_monthly / monthly_income) * 100), 1)
        if monthly_income > Decimal('0.00')
        else 0.0
    )

    # Budget utilization
    budget = profile.monthly_budget or Decimal('2500.00')
    budget_pct = min(int(round((monthly_spending / budget) * 100)), 100) if budget > 0 else 0
    budget_remaining = max(budget - monthly_spending, Decimal('0.00'))

    # 6-month cash flow series
    months = [_month_start(now, i) for i in range(5, -1, -1)]
    month_buckets = {
        m.strftime('%Y-%m'): {'label': m.strftime('%b'), 'income': Decimal('0.00'), 'spending': Decimal('0.00')}
        for m in months
    }
    oldest_month = months[0]
    for txn in all_txns:
        if txn.created_at >= oldest_month:
            key = txn.created_at.strftime('%Y-%m')
            if key in month_buckets:
                if txn.transaction_type in (BankTransaction.DEPOSIT, BankTransaction.TRANSFER_IN):
                    month_buckets[key]['income'] += txn.amount
                elif txn.transaction_type in (BankTransaction.WITHDRAWAL, BankTransaction.TRANSFER_OUT):
                    month_buckets[key]['spending'] += txn.amount

    cashflow_labels = [v['label'] for v in month_buckets.values()]
    cashflow_income = [float(v['income']) for v in month_buckets.values()]
    cashflow_spending = [float(v['spending']) for v in month_buckets.values()]

    # Category breakdown sorted descending
    sorted_categories = sorted(category_totals.items(), key=lambda x: x[1], reverse=True)
    category_breakdown = [
        {
            'name': name,
            'amount': amt,
            'percent': round(float((amt / monthly_spending) * 100), 1) if monthly_spending > 0 else 0,
        }
        for name, amt in sorted_categories
    ]
    cat_labels = [c['name'] for c in category_breakdown]
    cat_values = [float(c['amount']) for c in category_breakdown]

    # Smart Rule-Based Insights Engine
    insights = []

    if monthly_income > Decimal('0.00'):
        if savings_rate >= 25:
            insights.append({
                'level': 'positive',
                'title': 'Strong Savings Momentum',
                'message': f'You are saving {savings_rate}% of your income this month ({currency}{net_monthly:,.2f} net). Great financial discipline!',
            })
        elif savings_rate >= 10:
            insights.append({
                'level': 'info',
                'title': 'Healthy Cash Flow',
                'message': f'Your current savings rate is {savings_rate}%. Aim for 20%+ by trimming your top discretionary category.',
            })
        else:
            insights.append({
                'level': 'warning',
                'title': 'Low Monthly Savings Rate',
                'message': f'Your savings rate is {savings_rate}% this month. Consider setting aside a small auto-transfer to Savings.',
            })

    if budget > Decimal('0.00') and monthly_spending > Decimal('0.00'):
        if monthly_spending > budget:
            over = monthly_spending - budget
            insights.append({
                'level': 'alert',
                'title': 'Monthly Budget Exceeded',
                'message': f'You have spent {currency}{over:,.2f} over your {currency}{budget:,.2f} monthly budget.',
            })
        elif budget_pct >= 80:
            insights.append({
                'level': 'warning',
                'title': 'Approaching Budget Limit',
                'message': f'You have used {budget_pct}% of your monthly budget with {currency}{budget_remaining:,.2f} remaining.',
            })

    if sorted_categories:
        top_cat, top_amt = sorted_categories[0]
        top_pct = round(float((top_amt / monthly_spending) * 100), 1)
        insights.append({
            'level': 'info',
            'title': f'Top Spending: {top_cat}',
            'message': f'{top_cat} accounts for {top_pct}% ({currency}{top_amt:,.2f}) of your spending this month.',
        })

    # Detect unusually large transaction (> 2x average expense, at least 3 expenses)
    if len(monthly_expense_amounts) >= 3:
        avg_exp = sum(monthly_expense_amounts, Decimal('0.00')) / Decimal(len(monthly_expense_amounts))
        largest = max(monthly_expense_amounts)
        if largest > avg_exp * Decimal('2.0') and largest >= Decimal('100.00'):
            insights.append({
                'level': 'warning',
                'title': 'Unusually Large Transaction',
                'message': f'A charge of {currency}{largest:,.2f} is more than 2× your average expense ({currency}{avg_exp:,.2f}) this month.',
            })

    # High-yield opportunity if checking holds much more than savings
    checking_total = sum((a.balance for a in accounts if a.account_type == BankAccount.CHECKING), Decimal('0.00'))
    savings_total = sum((a.balance for a in accounts if a.account_type == BankAccount.SAVINGS), Decimal('0.00'))
    if checking_total >= Decimal('2000.00') and checking_total > savings_total * Decimal('2'):
        est_annual = (checking_total * Decimal('0.5') * Decimal('0.0425')).quantize(Decimal('0.01'))
        insights.append({
            'level': 'positive',
            'title': 'Earn More Interest',
            'message': f'Moving half your Checking balance to High-Yield Savings (4.25% APY) could earn ~{currency}{est_annual:,.2f}/year.',
        })

    # Active goal ETA insight
    if goals and net_monthly > Decimal('0.00'):
        nearest = min((g for g in goals if not g.is_completed), key=lambda g: g.remaining_amount, default=None)
        if nearest:
            months_est = int((nearest.remaining_amount / net_monthly) + Decimal('0.99'))
            insights.append({
                'level': 'positive',
                'title': f'Goal Forecast: {nearest.name}',
                'message': f'At your current monthly savings pace, you could complete "{nearest.name}" in ~{months_est} month(s).',
            })

    if not insights:
        insights.append({
            'level': 'info',
            'title': 'Welcome to Smart Insights',
            'message': 'Record a few deposits, expenses, or savings goals to unlock personalized financial tips.',
        })

    return {
        'profile': profile,
        'accounts': accounts,
        'total_balance': total_balance,
        'total_wealth': total_balance + total_goal_saved,
        'monthly_income': monthly_income,
        'monthly_spending': monthly_spending,
        'net_monthly': net_monthly,
        'savings_rate': savings_rate,
        'budget': budget,
        'budget_pct': budget_pct,
        'budget_remaining': budget_remaining,
        'goals': goals,
        'total_goal_saved': total_goal_saved,
        'total_goal_target': total_goal_target,
        'overall_goal_pct': overall_goal_pct,
        'recent_transactions': all_txns[:8],
        'category_breakdown': category_breakdown,
        'cashflow_labels': cashflow_labels,
        'cashflow_income': cashflow_income,
        'cashflow_spending': cashflow_spending,
        'cat_labels': cat_labels,
        'cat_values': cat_values,
        'insights': insights,
    }
