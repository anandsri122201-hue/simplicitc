from django.urls import path
from .views import login_view, menu_view, logout_view, dashboard_view, customers_view, payments_view, reports_view, send_otp_ajax, ai_agent_download_view, customer_master_one_time_transfer_view, download_customer_master_csv, customer_master_daily_transfer_view, named_page_view, gws_sales_view, transaction_report_view, transaction_one_time_transfer_view, transaction_daily_transfer_view, customer_master_one_time_transfer_form_view, customer_master_daily_transfer_form_view

urlpatterns = [
    path('login/', login_view, name='login'),
    path('menu/', menu_view, name='menu'),
    path('logout/', logout_view, name='logout'),
    path('dashboard/', dashboard_view, name='dashboard'),
    path('customers/', customers_view, name='customers'),
    path('payments/', payments_view, name='payments'),
    path('reports/', reports_view, name='reports'),
    path('send-otp/', send_otp_ajax, name='send_otp_ajax'),
    path('ai-agent-download/', ai_agent_download_view, name='ai_agent_download'),
    path('customer-master/one-time-transfer/', customer_master_one_time_transfer_view, name='customer_master_one_time_transfer'),
    path('customer-master/daily-transfer/', customer_master_daily_transfer_view, name='customer_master_daily_transfer'),
    path('customer-master/download-csv/', download_customer_master_csv, name='download_customer_master_csv'),
    path('page/<str:page_key>/', named_page_view, name='named_page'),
    path('gws/sales/', gws_sales_view, name='gws_sales'),
    path('transaction-report/', transaction_report_view, name='transaction_report'),
    path('transaction/one-time-transfer/', transaction_one_time_transfer_view, name='transaction_one_time_transfer'),
    path('transaction/daily-transfer/', transaction_daily_transfer_view, name='transaction_daily_transfer'),
    path('customer-master/one-time-transfer-form/', customer_master_one_time_transfer_form_view, name='customer_master_one_time_transfer_form'),
    path('customer-master/daily-transfer-form/', customer_master_daily_transfer_form_view, name='customer_master_daily_transfer_form'),
] 