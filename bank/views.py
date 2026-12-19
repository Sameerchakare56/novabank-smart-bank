import csv
import json
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import (
    BankLoginForm,
    BankRegisterForm,
    CreateAccountForm,
    DepositForm,
    ProfileSettingsForm,
    SavingsGoalForm,
    TransferForm,
    VirtualCardForm,
    WithdrawForm,
)
from .models import BankAccount, BankTransaction, SavingsGoal, VirtualCard
from .services import (
    BankingError,
    build_financial_analytics,
    contribute_to_goal,
    deposit_money,
    ensure_user_profile,
    get_account_monthly_spending,
    provision_new_user,
    transfer_money,
    withdraw_from_goal,
    withdraw_money,
)


def health_check(request):
    """Lightweight health check endpoint for cloud hosts (Render, Railway, Docker)."""
    return JsonResponse({'status': 'ok', 'app': 'NovaBank'})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    form = BankLoginForm(request, data=request.POST or None)
    if request.method == 'POST' and form.is_valid():
        login(request, form.get_user())
        ensure_user_profile(form.get_user())
        messages.success(request, f"Welcome back, {form.get_user().first_name or form.get_user().username}!")
        return redirect(request.GET.get('next') or 'dashboard')
    demo_exists = User.objects.filter(username='demo').exists()
    return render(request, 'bank/auth_login.html', {'form': form, 'demo_exists': demo_exists})


def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    form = BankRegisterForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        provision_new_user(user, welcome_bonus=Decimal('500.00'))
        login(request, user)
        messages.success(
            request,
            'Your NovaBank accounts are ready! We credited a $500.00 demo welcome bonus to your Smart Checking account.',
        )
        return redirect('dashboard')
    return render(request, 'bank/auth_register.html', {'form': form})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, 'You have been signed out safely.')
    return redirect('login')


@login_required
def dashboard_view(request):
    analytics = build_financial_analytics(request.user)
    # Also attach spend progress for up to 2 cards preview
    primary_card = VirtualCard.objects.filter(user=request.user).select_related('account').first()
    context = {
        **analytics,
        'primary_card': primary_card,
        'cashflow_labels_json': json.dumps(analytics['cashflow_labels']),
        'cashflow_income_json': json.dumps(analytics['cashflow_income']),
        'cashflow_spending_json': json.dumps(analytics['cashflow_spending']),
        'cat_labels_json': json.dumps(analytics['cat_labels']),
        'cat_values_json': json.dumps(analytics['cat_values']),
        'active_nav': 'dashboard',
    }
    return render(request, 'bank/dashboard.html', context)


@login_required
def accounts_view(request):
    if request.method == 'POST':
        form = CreateAccountForm(request.POST)
        if form.is_valid():
            acc = form.save(commit=False)
            acc.user = request.user
            acc.balance = Decimal('0.00')
            acc.apy = {
                BankAccount.CHECKING: Decimal('0.50'),
                BankAccount.SAVINGS: Decimal('4.25'),
                BankAccount.INVESTMENT: Decimal('5.10'),
            }.get(acc.account_type, Decimal('0.50'))
            acc.save()
            messages.success(request, f'New account "{acc.name}" ({acc.account_number}) opened successfully.')
            return redirect('accounts')
    else:
        form = CreateAccountForm()

    accounts = list(BankAccount.objects.filter(user=request.user))
    for acc in accounts:
        acc.monthly_spent = get_account_monthly_spending(acc)
        acc.txn_count = acc.transactions.count()

    total_balance = sum((a.balance for a in accounts), Decimal('0.00'))
    return render(
        request,
        'bank/accounts.html',
        {
            'accounts': accounts,
            'total_balance': total_balance,
            'form': form,
            'active_nav': 'accounts',
        },
    )


@login_required
@require_POST
def account_toggle_freeze(request, pk):
    account = get_object_or_404(BankAccount, pk=pk, user=request.user)
    account.is_frozen = not account.is_frozen
    account.save(update_fields=['is_frozen'])
    state = 'frozen' if account.is_frozen else 'unfrozen'
    messages.success(request, f'Account "{account.name}" has been {state}.')
    return redirect('accounts')


@login_required
def deposit_view(request):
    initial = {}
    if request.GET.get('account'):
        initial['account'] = request.GET.get('account')
    form = DepositForm(request.POST or None, user=request.user, initial=initial)
    if request.method == 'POST' and form.is_valid():
        try:
            txn = deposit_money(
                account_id=form.cleaned_data['account'].id,
                user=request.user,
                amount=form.cleaned_data['amount'],
                category=form.cleaned_data['category'],
                description=form.cleaned_data['description'],
                counterparty=form.cleaned_data['counterparty'],
            )
            messages.success(
                request,
                f'Deposited {txn.amount:,.2f} into {txn.account.name}. Ref: {txn.reference_code}',
            )
            return redirect('dashboard')
        except BankingError as exc:
            messages.error(request, str(exc))

    accounts = BankAccount.objects.filter(user=request.user)
    return render(
        request,
        'bank/money_action.html',
        {
            'form': form,
            'accounts': accounts,
            'action_title': 'Deposit Money',
            'action_subtitle': 'Add funds instantly to any of your NovaBank accounts.',
            'button_label': 'Confirm Deposit',
            'action_kind': 'deposit',
            'active_nav': 'deposit',
        },
    )


@login_required
def withdraw_view(request):
    initial = {}
    if request.GET.get('account'):
        initial['account'] = request.GET.get('account')
    form = WithdrawForm(request.POST or None, user=request.user, initial=initial)
    if request.method == 'POST' and form.is_valid():
        try:
            txn = withdraw_money(
                account_id=form.cleaned_data['account'].id,
                user=request.user,
                amount=form.cleaned_data['amount'],
                category=form.cleaned_data['category'],
                description=form.cleaned_data['description'],
                counterparty=form.cleaned_data['counterparty'],
            )
            messages.success(
                request,
                f'Withdrew {txn.amount:,.2f} from {txn.account.name}. Ref: {txn.reference_code}',
            )
            return redirect('dashboard')
        except BankingError as exc:
            messages.error(request, str(exc))

    accounts = BankAccount.objects.filter(user=request.user)
    return render(
        request,
        'bank/money_action.html',
        {
            'form': form,
            'accounts': accounts,
            'action_title': 'Withdraw / Record Expense',
            'action_subtitle': 'Withdraw cash or log a categorized expense with overdraft protection.',
            'button_label': 'Confirm Withdrawal',
            'action_kind': 'withdraw',
            'active_nav': 'withdraw',
        },
    )


@login_required
def transfer_view(request):
    initial = {'mode': request.GET.get('mode', 'internal')}
    if request.GET.get('source'):
        initial['source_account'] = request.GET.get('source')
    form = TransferForm(request.POST or None, user=request.user, initial=initial)
    if request.method == 'POST' and form.is_valid():
        mode = form.cleaned_data['mode']
        try:
            txn = transfer_money(
                source_account_id=form.cleaned_data['source_account'].id,
                user=request.user,
                amount=form.cleaned_data['amount'],
                dest_account_id=form.cleaned_data['dest_account'].id if mode == 'internal' else None,
                recipient_account_number=(
                    form.cleaned_data['recipient_account_number'] if mode == 'external' else None
                ),
                description=form.cleaned_data['description'],
            )
            messages.success(
                request,
                f'Transferred {txn.amount:,.2f} to {txn.counterparty}. Ref: {txn.reference_code}',
            )
            return redirect('dashboard')
        except BankingError as exc:
            messages.error(request, str(exc))

    accounts = BankAccount.objects.filter(user=request.user)
    other_accounts = (
        BankAccount.objects.exclude(user=request.user)
        .select_related('user')
        .filter(is_frozen=False)[:5]
    )
    return render(
        request,
        'bank/transfer.html',
        {
            'form': form,
            'accounts': accounts,
            'other_accounts': other_accounts,
            'active_nav': 'transfer',
        },
    )


def _filter_user_transactions(request):
    user_accounts = BankAccount.objects.filter(user=request.user)
    qs = BankTransaction.objects.filter(account__in=user_accounts).select_related('account')

    q = request.GET.get('q', '').strip()
    account_id = request.GET.get('account', '').strip()
    txn_type = request.GET.get('type', '').strip()
    category = request.GET.get('category', '').strip()
    start = request.GET.get('start', '').strip()
    end = request.GET.get('end', '').strip()

    if q:
        qs = qs.filter(
            Q(description__icontains=q)
            | Q(counterparty__icontains=q)
            | Q(reference_code__icontains=q)
            | Q(category__icontains=q)
        )
    if account_id.isdigit():
        qs = qs.filter(account_id=int(account_id))
    if txn_type:
        qs = qs.filter(transaction_type=txn_type)
    if category:
        qs = qs.filter(category=category)
    if start:
        qs = qs.filter(created_at__date__gte=start)
    if end:
        qs = qs.filter(created_at__date__lte=end)

    return qs, user_accounts


@login_required
def transactions_view(request):
    qs, accounts = _filter_user_transactions(request)
    txns = list(qs[:250])
    total_in = sum((t.amount for t in txns if t.is_credit), Decimal('0.00'))
    total_out = sum((t.amount for t in txns if not t.is_credit), Decimal('0.00'))

    return render(
        request,
        'bank/transactions.html',
        {
            'transactions': txns,
            'accounts': accounts,
            'type_choices': BankTransaction.TYPE_CHOICES,
            'category_choices': BankTransaction.CATEGORY_CHOICES,
            'total_in': total_in,
            'total_out': total_out,
            'net_total': total_in - total_out,
            'active_nav': 'transactions',
        },
    )


@login_required
def transactions_export_csv(request):
    qs, _ = _filter_user_transactions(request)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="novabank_statement.csv"'
    writer = csv.writer(response)
    writer.writerow(['Date', 'Reference', 'Account', 'Type', 'Category', 'Counterparty', 'Description', 'Amount', 'Balance After'])
    for txn in qs:
        writer.writerow([
            txn.created_at.strftime('%Y-%m-%d %H:%M'),
            txn.reference_code,
            txn.account.account_number,
            txn.get_transaction_type_display(),
            txn.category,
            txn.counterparty,
            txn.description,
            f"{txn.signed_amount:.2f}",
            f"{txn.balance_after:.2f}",
        ])
    return response


@login_required
def transaction_receipt_view(request, pk):
    txn = get_object_or_404(BankTransaction.objects.select_related('account'), pk=pk, account__user=request.user)
    return render(
        request,
        'bank/receipt.html',
        {'txn': txn, 'active_nav': 'transactions'},
    )


@login_required
def goals_view(request):
    if request.method == 'POST':
        form = SavingsGoalForm(request.POST)
        if form.is_valid():
            goal = form.save(commit=False)
            goal.user = request.user
            goal.save()
            messages.success(request, f'Savings goal "{goal.name}" created!')
            return redirect('goals')
    else:
        form = SavingsGoalForm()

    goals = list(SavingsGoal.objects.filter(user=request.user))
    accounts = list(BankAccount.objects.filter(user=request.user))
    total_saved = sum((g.current_amount for g in goals), Decimal('0.00'))
    total_target = sum((g.target_amount for g in goals), Decimal('0.00'))
    overall_pct = min(int(round((total_saved / total_target) * 100)), 100) if total_target > 0 else 0

    return render(
        request,
        'bank/goals.html',
        {
            'goals': goals,
            'accounts': accounts,
            'form': form,
            'total_saved': total_saved,
            'total_target': total_target,
            'overall_pct': overall_pct,
            'active_nav': 'goals',
        },
    )


@login_required
@require_POST
def goal_action_view(request, pk):
    action = request.POST.get('action', 'contribute')
    account_id = request.POST.get('account_id')
    raw_amount = request.POST.get('amount', '0')
    try:
        amount = Decimal(raw_amount)
    except InvalidOperation:
        messages.error(request, 'Please enter a valid dollar amount.')
        return redirect('goals')

    try:
        if action == 'withdraw':
            txn = withdraw_from_goal(goal_id=pk, account_id=account_id, user=request.user, amount=amount)
            messages.success(request, f'Moved {txn.amount:,.2f} back to {txn.account.name}.')
        else:
            txn = contribute_to_goal(goal_id=pk, account_id=account_id, user=request.user, amount=amount)
            messages.success(request, f'Saved {txn.amount:,.2f} from {txn.account.name} into your goal!')
    except BankingError as exc:
        messages.error(request, str(exc))
    return redirect('goals')


@login_required
@require_POST
def goal_delete_view(request, pk):
    goal = get_object_or_404(SavingsGoal, pk=pk, user=request.user)
    if goal.current_amount > Decimal('0.00'):
        target_account = BankAccount.objects.filter(user=request.user).first()
        if target_account:
            try:
                withdraw_from_goal(goal.id, target_account.id, request.user, goal.current_amount)
            except BankingError as exc:
                messages.error(request, str(exc))
                return redirect('goals')
    name = goal.name
    goal.delete()
    messages.info(request, f'Goal "{name}" removed. Any saved funds were returned to your account.')
    return redirect('goals')


@login_required
def cards_view(request):
    if request.method == 'POST':
        form = VirtualCardForm(request.POST, user=request.user)
        if form.is_valid():
            card = form.save(commit=False)
            card.user = request.user
            card.save()
            messages.success(request, f'Virtual card "{card.label}" issued and ready to use!')
            return redirect('cards')
    else:
        form = VirtualCardForm(user=request.user)

    cards = list(VirtualCard.objects.filter(user=request.user).select_related('account'))
    for card in cards:
        spent = get_account_monthly_spending(card.account)
        card.spent_this_month = spent
        card.limit_pct = min(int(round((spent / card.monthly_limit) * 100)), 100) if card.monthly_limit > 0 else 0

    return render(
        request,
        'bank/cards.html',
        {
            'cards': cards,
            'form': form,
            'active_nav': 'cards',
        },
    )


@login_required
@require_POST
def card_toggle_freeze(request, pk):
    card = get_object_or_404(VirtualCard, pk=pk, user=request.user)
    card.is_frozen = not card.is_frozen
    card.save(update_fields=['is_frozen'])
    state = 'frozen' if card.is_frozen else 'active'
    messages.success(request, f'Card "{card.label}" is now {state}.')
    return redirect('cards')


@login_required
@require_POST
def card_update_limit(request, pk):
    card = get_object_or_404(VirtualCard, pk=pk, user=request.user)
    try:
        new_limit = Decimal(request.POST.get('monthly_limit', '0')).quantize(Decimal('0.01'))
        if new_limit < Decimal('10.00'):
            raise InvalidOperation
    except InvalidOperation:
        messages.error(request, 'Monthly limit must be at least 10.00.')
        return redirect('cards')

    card.monthly_limit = new_limit
    card.save(update_fields=['monthly_limit'])
    messages.success(request, f'Updated spending limit for "{card.label}" to {new_limit:,.2f}.')
    return redirect('cards')


@login_required
def insights_view(request):
    analytics = build_financial_analytics(request.user)
    context = {
        **analytics,
        'cashflow_labels_json': json.dumps(analytics['cashflow_labels']),
        'cashflow_income_json': json.dumps(analytics['cashflow_income']),
        'cashflow_spending_json': json.dumps(analytics['cashflow_spending']),
        'cat_labels_json': json.dumps(analytics['cat_labels']),
        'cat_values_json': json.dumps(analytics['cat_values']),
        'active_nav': 'insights',
    }
    return render(request, 'bank/insights.html', context)


@login_required
def settings_view(request):
    profile = ensure_user_profile(request.user)
    form = ProfileSettingsForm(request.POST or None, instance=profile, user=request.user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        request.user.first_name = form.cleaned_data['first_name']
        request.user.last_name = form.cleaned_data['last_name']
        if form.cleaned_data['email']:
            request.user.email = form.cleaned_data['email']
        request.user.save(update_fields=['first_name', 'last_name', 'email'])
        messages.success(request, 'Settings saved successfully.')
        return redirect('settings')

    return render(
        request,
        'bank/settings.html',
        {'form': form, 'active_nav': 'settings'},
    )
