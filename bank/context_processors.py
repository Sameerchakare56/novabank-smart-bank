from .models import BankProfile


def banking_context(request):
    """Expose currency symbol and active user bank profile to all templates."""
    if request.user.is_authenticated:
        profile, _ = BankProfile.objects.get_or_create(user=request.user)
        return {
            'bank_profile': profile,
            'currency': profile.currency_symbol,
        }
    return {
        'bank_profile': None,
        'currency': '$',
    }
