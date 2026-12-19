from django.urls import path

from . import views

urlpatterns = [
    path('health/', views.health_check, name='health_check'),
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),

    path('', views.dashboard_view, name='dashboard'),
    path('accounts/', views.accounts_view, name='accounts'),
    path('accounts/<int:pk>/toggle-freeze/', views.account_toggle_freeze, name='account_toggle_freeze'),

    path('deposit/', views.deposit_view, name='deposit'),
    path('withdraw/', views.withdraw_view, name='withdraw'),
    path('transfer/', views.transfer_view, name='transfer'),

    path('transactions/', views.transactions_view, name='transactions'),
    path('transactions/export/', views.transactions_export_csv, name='transactions_export'),
    path('transactions/<int:pk>/receipt/', views.transaction_receipt_view, name='transaction_receipt'),

    path('goals/', views.goals_view, name='goals'),
    path('goals/<int:pk>/action/', views.goal_action_view, name='goal_action'),
    path('goals/<int:pk>/delete/', views.goal_delete_view, name='goal_delete'),

    path('cards/', views.cards_view, name='cards'),
    path('cards/<int:pk>/toggle-freeze/', views.card_toggle_freeze, name='card_toggle_freeze'),
    path('cards/<int:pk>/update-limit/', views.card_update_limit, name='card_update_limit'),

    path('insights/', views.insights_view, name='insights'),
    path('settings/', views.settings_view, name='settings'),
]
