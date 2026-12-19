from django.shortcuts import render, get_object_or_404, redirect
from django.db.models import Sum
from .models import Transaction, Category
from .forms import TransactionForm, CategoryForm
from datetime import date

def dashboard(request):
    """Display total income, expenses, net balance for current month, and recent transactions."""
    today = date.today()
    start_of_month = today.replace(day=1)
    # all transactions for this month
    transactions = Transaction.objects.filter(date__gte=start_of_month, date__lte=today)
    income = transactions.filter(type=Transaction.INCOME).aggregate(total=Sum('amount'))['total'] or 0
    expenses = transactions.filter(type=Transaction.EXPENSE).aggregate(total=Sum('amount'))['total'] or 0
    # recent 5 transactions (any date)
    recent_transactions = Transaction.objects.all().order_by('-date')[:5]
    context = {
        'income': income,
        'expenses': expenses,
        'net_balance': income - expenses,
        'today': today,
        'recent_transactions': recent_transactions,
    }
    return render(request, 'transactions/dashboard.html', context)

def transaction_list(request):
    """List all transactions with optional filtering via GET params."""
    qs = Transaction.objects.all().order_by('-date')
    # Simple filters
    start = request.GET.get('start')
    end = request.GET.get('end')
    category_id = request.GET.get('category')
    if start:
        qs = qs.filter(date__gte=start)
    if end:
        qs = qs.filter(date__lte=end)
    if category_id:
        qs = qs.filter(category_id=category_id)
    return render(request, 'transactions/transaction_list.html', {'transactions': qs, 'categories': Category.objects.all()})

def transaction_add(request):
    if request.method == 'POST':
        form = TransactionForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('transaction_list')
    else:
        form = TransactionForm()
    return render(request, 'transactions/transaction_form.html', {'form': form})

def transaction_edit(request, pk):
    txn = get_object_or_404(Transaction, pk=pk)
    if request.method == 'POST':
        form = TransactionForm(request.POST, instance=txn)
        if form.is_valid():
            form.save()
            return redirect('transaction_list')
    else:
        form = TransactionForm(instance=txn)
    return render(request, 'transactions/transaction_form.html', {'form': form, 'transaction': txn})

def transaction_delete(request, pk):
    txn = get_object_or_404(Transaction, pk=pk)
    if request.method == 'POST':
        txn.delete()
        return redirect('transaction_list')
    return render(request, 'transactions/transaction_confirm_delete.html', {'transaction': txn})
