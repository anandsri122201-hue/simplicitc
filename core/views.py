from django.shortcuts import render, redirect
from django.utils import timezone
from .models import User, CustomerMaster, CustomerTransactionDetail, TrCustomerMaster, TrPaymentHistory, TrOtp, TrLoginHistory
from django.contrib.auth.hashers import check_password
import random
import requests
from django.urls import reverse
from django.http import HttpResponseRedirect, HttpResponse
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.core.mail import send_mail, BadHeaderError
import json
import csv
from io import StringIO, BytesIO
from datetime import datetime
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.utils import get_column_letter

# --- Session Management ---
def login_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.session.get('user_id'):
            return redirect('login')
        return view_func(request, *args, **kwargs)
    return wrapper

MSG91_AUTHKEY = '396866AULzTYb7YBgb646489f7P1'  # Replace with your MSG91 AuthKey
MSG91_SENDER = 'ENAGIC'  # Replace with your MSG91 sender ID

# In-memory OTP store for demo (use Redis or DB in production)
otp_store = {}

def send_otp(mobile, otp):
    # Ensure mobile is in correct format for MSG91 (e.g., '919898225583')
    # Use legacy MSG91 sendhttp.php API (as in PHP code)
    if not mobile.startswith('91'):
        mobile = '91' + mobile
    message = f"{otp} is your SECRET One Time Password (OTP), Regards - Enagic India"
    params = {
        'authkey': MSG91_AUTHKEY,
        'sender': MSG91_SENDER,
        'mobiles': mobile,
        'route': '4',
        'message': message,
        'DLT_TE_ID': '1707168447768456894',
    }
    url = 'https://api.msg91.com/api/sendhttp.php'
    try:
        print(f"MSG91 sendhttp.php URL: {url}")
        print(f"MSG91 sendhttp.php params: {params}")
        resp = requests.get(url, params=params, timeout=10)
        print(f"MSG91 response: {resp.status_code} {resp.text}")
        # Return both result and response for debugging
        result = False
        # Accept hex string as success (MSG91 returns message ID in hex on success)
        if resp.status_code == 200:
            resp_text = resp.text.strip()
            if resp_text and (resp_text.lower().find('success') != -1 or resp_text.lower().find('otp') != -1 or resp_text.lower().find('sent') != -1):
                print(f"OTP sent to {mobile}: {otp}")
                result = True
            elif resp_text and all(c in '0123456789abcdefABCDEF' for c in resp_text):
                # Looks like a hex string, treat as success
                print(f"MSG91 returned hex message ID, treating as success: {resp_text}")
                result = True
            else:
                print(f"MSG91 did not return success: {resp_text}")
        return result, resp.status_code, resp.text
    except Exception as exc:
        print(f"Failed to send OTP via MSG91: {exc}")
        return False, None, str(exc)

@never_cache
def login_view(request):
    if request.session.get('user_id'):
        return redirect('menu')
    error = ''
    if request.method == 'POST':
        print('DEBUG: POST data:', request.POST)
        if 'otp_username' in request.POST:
            username = request.POST['otp_username']
            otp = request.POST.get('otp')
            user = User.objects(username=username).first()
            print(f'DEBUG: User fetched for OTP: {user}')
            if not user:
                error = 'Username not registered.'
            elif otp:
                from datetime import timedelta
                now = datetime.utcnow()
                otp_doc = TrOtp.objects(username=username, otp=otp).first()
                print(f'DEBUG: OTP doc: {otp_doc}')
                if otp_doc:
                    if otp_doc.created_at and (now - otp_doc.created_at).total_seconds() <= 300:
                        print('DEBUG: About to update last_login for OTP')
                        User.objects(id=user.id).update_one(set__last_login=timezone.now())
                        print('DEBUG: last_login updated for OTP')
                        TrLoginHistory(
                            username=user.username,
                            email=getattr(user, 'email', None),
                            mobile=getattr(user, 'mobile', None),
                            login_time=timezone.now(),
                            method='otp'
                        ).save()
                        print('DEBUG: TrLoginHistory saved for OTP')
                        request.session['user_id'] = str(user.id)
                        request.session.set_expiry(1800)  # 30 minutes
                        TrOtp.objects(id=otp_doc.id).delete()  # Delete OTP after use
                        print('DEBUG: OTP doc deleted')
                        return redirect('menu')
                    else:
                        TrOtp.objects(id=otp_doc.id).delete()  # Delete expired OTP
                        error = 'OTP expired. Please request a new one.'
                else:
                    error = 'Invalid OTP.'
            else:
                error = 'Please enter OTP.'
        elif 'username' in request.POST and 'password' in request.POST:
            username = request.POST['username']
            password = request.POST['password']
            user = User.objects(username=username).first()
            print(f'DEBUG: User fetched for password: {user}')
            if user and check_password(password, user.password):
                print('DEBUG: About to update last_login for password')
                User.objects(id=user.id).update_one(set__last_login=timezone.now())
                print('DEBUG: last_login updated for password')
                TrLoginHistory(
                    username=user.username,
                    email=getattr(user, 'email', None),
                    mobile=getattr(user, 'mobile', None),
                    login_time=timezone.now(),
                    method='password'
                ).save()
                print('DEBUG: TrLoginHistory saved for password')
                request.session['user_id'] = str(user.id)
                request.session.set_expiry(1800)  # 30 minutes
                return redirect('menu')
            else:
                error = 'Invalid username or password.'
    response = render(request, 'login.html', {'error': error})
    response['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    response['Pragma'] = 'no-cache'
    response['Expires'] = '0'
    return response

@login_required
def menu_view(request):
    user_id = request.session.get('user_id')
    user = User.objects(id=user_id).first() if user_id else None
    return render(request, 'menu.html', {'user': user})

@login_required
def logout_view(request):
    request.session.flush()
    return redirect('login')

@login_required
def dashboard_view(request):
    user_id = request.session.get('user_id')
    user = User.objects(id=user_id).first() if user_id else None
    return render(request, 'dashboard.html', {'user': user})

@login_required
def customers_view(request):
    user_id = request.session.get('user_id')
    user = User.objects(id=user_id).first() if user_id else None
    return render(request, 'customers.html', {'user': user})

@login_required
def payments_view(request):
    user_id = request.session.get('user_id')
    user = User.objects(id=user_id).first() if user_id else None
    return render(request, 'payments.html', {'user': user})

@login_required
def reports_view(request):
    user_id = request.session.get('user_id')
    user = User.objects(id=user_id).first() if user_id else None
    return render(request, 'reports.html', {'user': user})

@login_required
def ai_agent_download_view(request):
    user_id = request.session.get('user_id')
    user = User.objects(id=user_id).first() if user_id else None
    from_date = to_date = None
    if request.method == 'POST':
        from_date = request.POST.get('from_date')
        to_date = request.POST.get('to_date')
    return render(request, 'ai_agent_download.html', {'user': user, 'from_date': from_date, 'to_date': to_date})

# --- Simple named page renderer ---
@login_required
def named_page_view(request, page_key):
    titles = {
        'customer_line_items_one_time_transfer': 'Customer Line Items - One time transfer',
        'customer_line_items_daily_transfer': 'Customer Line Items - Daily Transfer',
        'prepare_customer_statement': 'Prepare Customer Statement',
        'identify_missing_payments_finance_first_order_orders': 'Identify Missing Payments - Finance 1st Order Orders',
        'identify_missing_payments_renewal_orders': 'Identify Missing Payments - Renewal Orders',
        'identify_missing_payments_renewal_finance_orders': 'Identify Missing Payments - Renewal Finance Orders',
        'process_incoming_payments_at_sap': 'Process Incoming Payments at SAP',
        'ukon': 'Renewal Ordering Function - UKON',
        'beef': 'Renewal Ordering Function - Beef',
        'filters': 'Renewal Ordering Function - Filters',
        'print_invoice_and_collect_payment': 'Collection - Print Invoice and Collect Payment',
        'payment_balance': 'Collection - Payment Balance',
        'payment_history': 'Collection - Payment History',
        'collection_prepare_customer_statement': 'Collection - Prepare Customer Statement',
        'ar_and_incoming_payments_reconciliations': 'AR & Incoming Payments Reconciliations',
        'prepare_today_shipping_data_and_shipping_status': 'Logistics - Prepare Today Shipping Data & Shipping Status',
        'prepare_today_picking_data': 'Logistics - Prepare Today Picking Data',
        'prepare_carrier_tracking_number': 'Logistics - Prepare Carrier Tracking Number',
        'collect_shipped_data_and_post_inventory_reduction_at_sap_and_update_es_gws_customer': 'Logistics - Collect Shipped Data and Post Inventory Reduction at SAP and Update ES, GWS, Customer',
        'shipping_costs_analysis': 'Logistics - Shipping Costs Analysis',
        'supply_demand_situation_and_reporting': 'Stock - Supply Demand Situation & Reporting',
        'reconcile_sap_and_es_on_on_hand_stock': 'Stock - Reconcile SAP and ES on On Hand - Stock',
        'reconcile_sap_and_es_on_shipping_data': 'Stock - Reconcile SAP and ES on Shipping Data',
    }
    title = titles.get(page_key, page_key.replace('_', ' ').title())
    return render(request, 'generic_page.html', {'title': title})

@login_required
def gws_sales_view(request):
    """Display a simple form to enter a GWS order number and confirm submission."""
    user_id = request.session.get('user_id')
    user = User.objects(id=user_id).first() if user_id else None
    message = ''
    order_no = ''
    result = None
    found = False
    transactions = []
    columns = []
    if request.method == 'POST':
        order_no = (request.POST.get('gws_order_no') or '').strip()
        if order_no:
            try:
                # New local API call using increment_id
                url = 'http://localhost/enagic/getTransaction.php'
                params = {
                    'increment_id': order_no,
                }
                resp = requests.get(url, params=params, timeout=15)
                if resp.status_code == 200:
                    data = resp.json() if resp.content else {}
                    result = data if isinstance(data, dict) else {}
                    success_flag = bool(result.get('success'))
                    data_list = result.get('data') or []
                    if success_flag and isinstance(data_list, list) and len(data_list) > 0:
                        found = True
                        transactions = data_list
                        # Determine column order based on the first transaction, then append any new keys in encounter order
                        first_keys = []
                        if isinstance(transactions[0], dict):
                            first_keys = list(transactions[0].keys())
                        columns = list(first_keys)
                        for txn in transactions:
                            if isinstance(txn, dict):
                                for k in txn.keys():
                                    if k not in columns:
                                        columns.append(k)
                        message = f"Transactions found for order {order_no}."
                        # Upsert into MongoDB collection tr_pymnt_hstry by primary id using MongoEngine Document save
                        saved_count = 0
                        try:
                            from mongoengine import connection
                            db = connection.get_db()
                            print(f"MongoDB connected to: {db.name}, collection: tr_pymnt_hstry")
                        except Exception as conn_exc:
                            print(f"MongoDB connection check failed: {conn_exc}")
                        for txn in transactions:
                            if not isinstance(txn, dict):
                                continue
                            try:
                                txn_id = int(txn.get('id')) if txn.get('id') is not None else None
                            except Exception:
                                txn_id = None
                            if txn_id is None:
                                print("Skip saving txn without valid id:", txn)
                                continue
                            try:
                                doc = TrPaymentHistory.objects(id=txn_id).first()
                                if doc is None:
                                    doc = TrPaymentHistory(id=txn_id)
                                for k, v in txn.items():
                                    if k == 'id':
                                        continue
                                    setattr(doc, k, v)
                                doc.save()
                                saved_count += 1
                            except Exception as db_exc:
                                print(f"Failed to save txn id={txn_id}: {db_exc}")
                        message += f" (Saved {saved_count} record(s) to DB)"
                    else:
                        message = f"Order not found for {order_no}."
                else:
                    message = f"API error {resp.status_code}: Unable to fetch order."
            except Exception as exc:
                message = f"Failed to fetch order: {exc}"
        else:
            message = 'Please enter a valid GWS order number.'
    context = {
        'user': user,
        'message': message,
        'order_no': order_no,
        'result': result,
        'found': found,
        'transactions': transactions,
        'columns': columns,
    }
    return render(request, 'gws_sales.html', context)

@login_required
def transaction_report_view(request):
    """Display transaction report from tr_pymnt_hstry collection"""
    user_id = request.session.get('user_id')
    user = User.objects(id=user_id).first() if user_id else None
    
    # Get all transactions from MongoDB
    transactions = TrPaymentHistory.objects.all().order_by('-transaction_date')
    
    # Convert to list for template
    transaction_list = []
    for txn in transactions:
        txn_dict = {}
        for field_name in txn._fields:
            txn_dict[field_name] = getattr(txn, field_name)
        transaction_list.append(txn_dict)
    
    context = {
        'user': user,
        'transactions': transaction_list,
        'total_count': len(transaction_list)
    }
    return render(request, 'transaction_report.html', context)

@login_required
def transaction_one_time_transfer_view(request):
    """Transaction - One time transfer simple form."""
    user_id = request.session.get('user_id')
    user = User.objects(id=user_id).first() if user_id else None
    submitted = False
    values = {}
    saved_count = None
    error_msg = ''
    company_code_error = ''
    posting_date_error = ''
    if request.method == 'POST':
        fields = [
            'company_code',
            'customer_from',
            'customer_to',
            'es_customer_id_from',
            'es_customer_id_to',
            'posting_date_from',
            'posting_date_to',
        ]
        for f in fields:
            values[f] = (request.POST.get(f) or '').strip()
        # Convert posting_date_from, posting_date_to, and open_key_date to SAP format (YYYYMMDD) if provided
        def convert_to_sap_date(date_str):
            import re
            if not date_str:
                return ''
            date_str = date_str.strip()
            try:
                dt = datetime.strptime(date_str, '%Y-%m-%d')
                return dt.strftime('%Y%m%d')
            except Exception:
                pass
            try:
                dt = datetime.strptime(date_str, '%d/%m/%Y')
                return dt.strftime('%Y%m%d')
            except Exception:
                pass
            try:
                dt = datetime.strptime(date_str, '%m/%d/%Y')
                return dt.strftime('%Y%m%d')
            except Exception:
                pass
            if re.match(r'^\d{8}$', date_str):
                return date_str
            return ''

        converted_posting_date_from = convert_to_sap_date(values.get('posting_date_from', ''))
        converted_posting_date_to = convert_to_sap_date(values.get('posting_date_to', ''))
        print(f"Converted Posting Date From: {converted_posting_date_from}")
        print(f"Converted Posting Date To: {converted_posting_date_to}")
        values['posting_date_from'] = converted_posting_date_from
        values['posting_date_to'] = converted_posting_date_to

        # If open/closed AR radio is selected, handle date fields for API
        open_key_date = (request.POST.get('open_key_date') or '').strip()
        clearing_date_from = (request.POST.get('clearing_date_from') or '').strip()
        clearing_date_to = (request.POST.get('clearing_date_to') or '').strip()
        open_at_key_date = (request.POST.get('open_at_key_date') or '').strip()
        converted_open_key_date = ''
        converted_clearing_date_from = ''
        converted_clearing_date_to = ''
        converted_open_at_key_date = ''
        ar_type = request.POST.get('ar_data_type', 'both')
        if ar_type == 'open' and open_key_date:
            converted_open_key_date = convert_to_sap_date(open_key_date)
            print(f"Converted Open Key Date: {converted_open_key_date}")
        if ar_type == 'closed':
            if clearing_date_from:
                converted_clearing_date_from = convert_to_sap_date(clearing_date_from)
                print(f"Converted Clearing Date From: {converted_clearing_date_from}")
            if clearing_date_to:
                converted_clearing_date_to = convert_to_sap_date(clearing_date_to)
                print(f"Converted Clearing Date To: {converted_clearing_date_to}")
            if open_at_key_date:
                converted_open_at_key_date = convert_to_sap_date(open_at_key_date)
                print(f"Converted Open At Key Date: {converted_open_at_key_date}")
        submitted = True
        # Server-side validation
        if not values['company_code']:
            company_code_error = 'Company Code is required.'
        # No required or range validation for posting_date_from and posting_date_to
        if not company_code_error:
            try:
                # Step 1: Get x-csrf-token
                sap_auth = 'Basic Q1BJVVNFUjpFbmFnaWMyMDIw'
                token_url = 'https://sapsg.enagic.com:446/zsdi010_in_srv/Mapping?sap-client=300'
                token_headers = {
                    'Authorization': sap_auth,
                    'x-csrf-token': 'fetch',
                    'Accept': 'application/json',
                }
                token_resp = requests.get(token_url, headers=token_headers, data='', verify=False, timeout=30)
                if token_resp.status_code != 200:
                    error_msg = f"Failed to get CSRF token: {token_resp.status_code}"
                    raise Exception(error_msg)
                xcsrf_token = token_resp.headers.get('x-csrf-token')
                print(f"SAP x-csrf-token: {xcsrf_token}")

                # Step 2: Determine AR type and endpoint
                ar_type = request.POST.get('ar_data_type', 'both')
                if ar_type == 'both':
                    api_url = 'https://sapsg.enagic.com:446/zfii015_srv/AllAR?sap-client=300'
                elif ar_type == 'open':
                    api_url = 'https://sapsg.enagic.com:446/zfii015_srv/OpenAR?sap-client=300'
                elif ar_type == 'closed':
                    api_url = 'https://sapsg.enagic.com:446/zfii015_srv/ClosedAR?sap-client=300'

                headers = {
                    'Authorization': sap_auth,
                    'x-csrf-token': xcsrf_token,
                    'Accept': 'application/json',
                    'Content-Type': 'application/json',
                }
                body = {
                    'COMPANY_CODE': values.get('company_code', ''),
                    'CUSTOMER_FROM': values.get('customer_from', ''),
                    'CUSTOMER_TO': values.get('customer_to', ''),
                    'ES_CUSTOMER_ID_FROM': values.get('es_customer_id_from', ''),
                    'ES_CUSTOMER_ID_TO': values.get('es_customer_id_to', ''),
                    'POSTING_DATE_FROM': values.get('posting_date_from', ''),
                    'POSTING_DATE_TO': values.get('posting_date_to', ''),
                }
                if ar_type == 'open' and converted_open_key_date:
                    body['OPEN_KEY_DATE'] = converted_open_key_date
                if ar_type == 'closed':
                    if converted_clearing_date_from:
                        body['CLEARING_DATE_FROM'] = converted_clearing_date_from
                    if converted_clearing_date_to:
                        body['CLEARING_DATE_TO'] = converted_clearing_date_to
                    if converted_open_at_key_date:
                        body['OPEN_AT_KEY_DATE'] = converted_open_at_key_date
                resp = requests.post(
                    api_url,
                    headers=headers,
                    json=body,
                    cookies=token_resp.cookies,
                    verify=False,
                    timeout=30
                )
                if resp.status_code == 200:
                    rows = []
                    try:
                        data = None
                        ctype = (resp.headers.get('Content-Type') or '').lower()
                        raw = (resp.text or '').strip()
                        if 'application/json' in ctype:
                            data = resp.json()
                        else:
                            if raw and raw[0] in '[{':
                                data = json.loads(raw)
                        if isinstance(data, list):
                            rows = data
                        elif isinstance(data, dict):
                            rows = data.get('data') if isinstance(data.get('data'), list) else []
                        else:
                            rows = []
                    except Exception as parse_exc:
                        preview = (resp.text or '')[:300]
                        print(f"TransactionOneTimeTransfer JSON parse error: {parse_exc}. Preview: {preview}")
                        error_msg = 'API returned unexpected format.'
                        rows = []
                    if rows:
                        saved_open = 0
                        saved_close = 0
                        # Import the correct models for open/close
                        from core.tr_transaction_data_tables import TrTransactionDataOpen, TrTransactionDataClose
                        if ar_type == 'both':
                            for row in rows:
                                if not isinstance(row, dict):
                                    continue
                                docstat = row.get('DOCSTAT_SYMBOL', '').strip().lower()
                                # Unique key: COMPANY_CODE, FISCAL_YEAR, DOC_NUMBER, DOC_ITEM
                                company_code = row.get('COMPANY_CODE')
                                fiscal_year = row.get('FISCAL_YEAR')
                                doc_number = row.get('DOC_NUMBER')
                                doc_item = row.get('DOC_ITEM')
                                try:
                                    if docstat == 'open':
                                        query = {}
                                        if company_code is not None:
                                            query['COMPANY_CODE'] = company_code
                                        if fiscal_year is not None:
                                            query['FISCAL_YEAR'] = fiscal_year
                                        if doc_number is not None:
                                            query['DOC_NUMBER'] = doc_number
                                        if doc_item is not None:
                                            query['DOC_ITEM'] = doc_item
                                        existing_doc = TrTransactionDataOpen.objects(**query).first() if query else None
                                        if existing_doc:
                                            for k, v in row.items():
                                                setattr(existing_doc, k, v)
                                            existing_doc.save()
                                        else:
                                            doc = TrTransactionDataOpen(**row)
                                            doc.save()
                                        saved_open += 1
                                    elif docstat == 'cleared':
                                        query = {}
                                        if company_code is not None:
                                            query['COMPANY_CODE'] = company_code
                                        if fiscal_year is not None:
                                            query['FISCAL_YEAR'] = fiscal_year
                                        if doc_number is not None:
                                            query['DOC_NUMBER'] = doc_number
                                        if doc_item is not None:
                                            query['DOC_ITEM'] = doc_item
                                        existing_doc = TrTransactionDataClose.objects(**query).first() if query else None
                                        if existing_doc:
                                            for k, v in row.items():
                                                setattr(existing_doc, k, v)
                                            existing_doc.save()
                                        else:
                                            doc = TrTransactionDataClose(**row)
                                            doc.save()
                                        saved_close += 1
                                except Exception as save_exc:
                                    print(f"Failed saving open/close row: {save_exc}")
                                    continue
                            saved_count = f"Open: {saved_open}, Close: {saved_close}"
                        elif ar_type == 'open':
                            for row in rows:
                                if not isinstance(row, dict):
                                    continue
                                # For open AR, ensure OPEN_KEY_DATE is stored in the document
                                if ar_type == 'open' and converted_open_key_date:
                                    row['OPEN_KEY_DATE'] = converted_open_key_date
                                company_code = row.get('COMPANY_CODE')
                                fiscal_year = row.get('FISCAL_YEAR')
                                doc_number = row.get('DOC_NUMBER')
                                doc_item = row.get('DOC_ITEM')
                                try:
                                    query = {}
                                    if company_code is not None:
                                        query['COMPANY_CODE'] = company_code
                                    if fiscal_year is not None:
                                        query['FISCAL_YEAR'] = fiscal_year
                                    if doc_number is not None:
                                        query['DOC_NUMBER'] = doc_number
                                    if doc_item is not None:
                                        query['DOC_ITEM'] = doc_item
                                    existing_doc = TrTransactionDataOpen.objects(**query).first() if query else None
                                    if existing_doc:
                                        for k, v in row.items():
                                            setattr(existing_doc, k, v)
                                        existing_doc.save()
                                    else:
                                        doc = TrTransactionDataOpen(**row)
                                        doc.save()
                                    saved_open += 1
                                except Exception as save_exc:
                                    print(f"Failed saving open row: {save_exc}")
                                    continue
                            saved_count = f"Open: {saved_open}"
                        elif ar_type == 'closed':
                            for row in rows:
                                if not isinstance(row, dict):
                                    continue
                                # For closed AR, ensure date fields are stored in the document
                                if converted_clearing_date_from:
                                    row['CLEARING_DATE_FROM'] = converted_clearing_date_from
                                if converted_clearing_date_to:
                                    row['CLEARING_DATE_TO'] = converted_clearing_date_to
                                if converted_open_at_key_date:
                                    row['OPEN_AT_KEY_DATE'] = converted_open_at_key_date
                                company_code = row.get('COMPANY_CODE')
                                fiscal_year = row.get('FISCAL_YEAR')
                                doc_number = row.get('DOC_NUMBER')
                                doc_item = row.get('DOC_ITEM')
                                try:
                                    query = {}
                                    if company_code is not None:
                                        query['COMPANY_CODE'] = company_code
                                    if fiscal_year is not None:
                                        query['FISCAL_YEAR'] = fiscal_year
                                    if doc_number is not None:
                                        query['DOC_NUMBER'] = doc_number
                                    if doc_item is not None:
                                        query['DOC_ITEM'] = doc_item
                                    existing_doc = TrTransactionDataClose.objects(**query).first() if query else None
                                    if existing_doc:
                                        for k, v in row.items():
                                            setattr(existing_doc, k, v)
                                        existing_doc.save()
                                    else:
                                        doc = TrTransactionDataClose(**row)
                                        doc.save()
                                    saved_close += 1
                                except Exception as save_exc:
                                    print(f"Failed saving close row: {save_exc}")
                                    continue
                            saved_count = f"Close: {saved_close}"
                    elif not error_msg:
                        error_msg = 'API returned no rows.'
                else:
                    error_msg = f"API error {resp.status_code}"
            except Exception as exc:
                error_msg = f"Failed to call SAP API: {exc}"
    context = {
        'user': user,
        'submitted': submitted,
        'values': values,
        'saved_count': saved_count,
        'error_msg': error_msg,
        'company_code_error': company_code_error,
        'posting_date_error': posting_date_error,
    }
    return render(request, 'transaction_one_time_transfer.html', context)

@login_required
def transaction_daily_transfer_view(request):
    """Transaction - One time transfer simple form."""
    user_id = request.session.get('user_id')
    user = User.objects(id=user_id).first() if user_id else None
    submitted = False
    values = {}
    saved_count = None
    error_msg = ''
    company_code_error = ''
    if request.method == 'POST':
        fields = [
            'company_code',
            'customer_from',
            'customer_to',
            'es_customer_id_from',
            'es_customer_id_to',
            'posting_date_from',
            'posting_date_to',
        ]
        for f in fields:
            values[f] = (request.POST.get(f) or '').strip()
        submitted = True
        # Company code required validation
        if not values.get('company_code'):
            company_code_error = 'Company code is required.'
        if not company_code_error:
            # Call external API and persist results
            try:
                api_url = 'http://localhost/enagic/TransactionOneTimeTransfer.php'
                headers = {'Accept': 'application/json'}
                # Send as form-encoded to match typical PHP endpoints
                resp = requests.post(api_url, data={
                    'COMPANY_CODE': values.get('company_code', ''),
                    'CUSTOMER_FROM': values.get('customer_from', ''),
                    'CUSTOMER_TO': values.get('customer_to', ''),
                    'ES_CUSTOMER_ID_FROM': values.get('es_customer_id_from', ''),
                    'ES_CUSTOMER_ID_TO': values.get('es_customer_id_to', ''),
                    'POSTING_DATE_FROM': values.get('posting_date_from', ''),
                    'POSTING_DATE_TO': values.get('posting_date_to', ''),
                }, headers=headers, timeout=30)
                if resp.status_code == 200:
                    # Parse JSON safely, even if content-type is wrong
                    rows = []
                    try:
                        data = None
                        ctype = (resp.headers.get('Content-Type') or '').lower()
                        raw = (resp.text or '').strip()
                        if 'application/json' in ctype:
                            data = resp.json()
                        else:
                            if raw and raw[0] in '[{':
                                data = json.loads(raw)
                        if isinstance(data, list):
                            rows = data
                        elif isinstance(data, dict):
                            rows = data.get('data') if isinstance(data.get('data'), list) else []
                        else:
                            rows = []
                    except Exception as parse_exc:
                        preview = (resp.text or '')[:300]
                        print(f"TransactionOneTimeTransfer JSON parse error: {parse_exc}. Preview: {preview}")
                        error_msg = 'API returned unexpected format.'
                        rows = []
                    if rows:
                        saved = 0
                        from .models import TrTransactionData
                        for row in rows:
                            if not isinstance(row, dict):
                                continue
                            try:
                                doc = TrTransactionData(**row)
                                doc.save()
                                saved += 1
                            except Exception as save_exc:
                                print(f"Failed saving tr_transaction_data row: {save_exc}")
                                continue
                        saved_count = saved
                    elif not error_msg:
                        error_msg = 'API returned no rows.'
                else:
                    error_msg = f"API error {resp.status_code}"
            except Exception as exc:
                error_msg = f"Failed to call API: {exc}"
    context = {
        'user': user,
        'submitted': submitted,
        'values': values,
        'saved_count': saved_count,
        'error_msg': error_msg,
        'company_code_error': company_code_error,
    }
    return render(request, 'transaction_daily_transfer.html', context)

@login_required
def customer_master_one_time_transfer_form_view(request):
    """Customer Master - One time transfer form."""
    user_id = request.session.get('user_id')
    user = User.objects(id=user_id).first() if user_id else None
    submitted = False
    values = {}
    saved_count = None
    error_msg = ''
    company_code_error = ''
    if request.method == 'POST':
        fields = [
            'company_code',
            'es_id_from',
            'es_id_to',
            'bp_customer_from',
            'bp_customer_to',
            'customer_creation_date_from',
            'customer_creation_date_to',
        ]
        for f in fields:
            values[f] = (request.POST.get(f) or '').strip()
        submitted = True
        # Company code required validation
        if not values.get('company_code'):
            company_code_error = 'Company code is required.'
        if not company_code_error:
            # Call external API and persist results
            try:
                api_url = 'http://localhost/enagic/CustomerOneTimeTransfer.php'
                headers = {'Accept': 'application/json'}
                resp = requests.post(api_url, data={
                    'COMPANY_CODE': values.get('company_code', ''),
                    'ES_ID_FROM': values.get('es_id_from', ''),
                    'ES_ID_TO': values.get('es_id_to', ''),
                    'BP_CUSTOMER_FROM': values.get('bp_customer_from', ''),
                    'BP_CUSTOMER_TO': values.get('bp_customer_to', ''),
                    'CUSTOMER_CREATION_DATE_FROM': values.get('customer_creation_date_from', ''),
                    'CUSTOMER_CREATION_DATE_TO': values.get('customer_creation_date_to', ''),
                }, headers=headers, timeout=30)
                if resp.status_code == 200:
                    # Parse JSON safely, even if content-type is wrong
                    rows = []
                    try:
                        data = None
                        ctype = (resp.headers.get('Content-Type') or '').lower()
                        raw = (resp.text or '').strip()
                        if 'application/json' in ctype:
                            data = resp.json()
                        else:
                            if raw and raw[0] in '[{':
                                data = json.loads(raw)
                        if isinstance(data, list):
                            rows = data
                        elif isinstance(data, dict):
                            rows = data.get('data') if isinstance(data.get('data'), list) else []
                        else:
                            rows = []
                    except Exception as parse_exc:
                        preview = (resp.text or '')[:300]
                        print(f"CustomerOneTimeTransfer JSON parse error: {parse_exc}. Preview: {preview}")
                        error_msg = 'API returned unexpected format.'
                        rows = []
                    if rows:
                        saved = 0
                        from .models import TrCustomerMaster
                        for row in rows:
                            if not isinstance(row, dict):
                                continue
                            try:
                                doc = TrCustomerMaster(**row)
                                doc.save()
                                saved += 1
                            except Exception as save_exc:
                                print(f"Failed saving tr_customer_master row: {save_exc}")
                                continue
                        saved_count = saved
                    elif not error_msg:
                        error_msg = 'API returned no rows.'
                else:
                    error_msg = f"API error {resp.status_code}"
            except Exception as exc:
                error_msg = f"Failed to call API: {exc}"
    context = {
        'user': user,
        'submitted': submitted,
        'values': values,
        'saved_count': saved_count,
        'error_msg': error_msg,
        'company_code_error': company_code_error,
    }
    return render(request, 'customer_master_one_time_transfer_form.html', context)

@login_required
def customer_master_daily_transfer_form_view(request):
    """Customer Master - Daily transfer form."""
    user_id = request.session.get('user_id')
    user = User.objects(id=user_id).first() if user_id else None
    submitted = False
    values = {}
    saved_count = None
    error_msg = ''
    company_code_error = ''
    if request.method == 'POST':
        fields = [
            'company_code',
            'es_id_from',
            'es_id_to',
            'bp_customer_from',
            'bp_customer_to',
            'customer_creation_date_from',
            'customer_creation_date_to',
        ]
        for f in fields:
            values[f] = (request.POST.get(f) or '').strip()
        submitted = True
        # Company code required validation
        if not values.get('company_code'):
            company_code_error = 'Company code is required.'
        if not company_code_error:
            # Call external API and persist results
            try:
                api_url = 'http://localhost/enagic/CustomerOneTimeTransfer.php'
                headers = {'Accept': 'application/json'}
                resp = requests.post(api_url, data={
                    'COMPANY_CODE': values.get('company_code', ''),
                    'ES_ID_FROM': values.get('es_id_from', ''),
                    'ES_ID_TO': values.get('es_id_to', ''),
                    'BP_CUSTOMER_FROM': values.get('bp_customer_from', ''),
                    'BP_CUSTOMER_TO': values.get('bp_customer_to', ''),
                    'CUSTOMER_CREATION_DATE_FROM': values.get('customer_creation_date_from', ''),
                    'CUSTOMER_CREATION_DATE_TO': values.get('customer_creation_date_to', ''),
                }, headers=headers, timeout=30)
                if resp.status_code == 200:
                    # Parse JSON safely, even if content-type is wrong
                    rows = []
                    try:
                        data = None
                        ctype = (resp.headers.get('Content-Type') or '').lower()
                        raw = (resp.text or '').strip()
                        if 'application/json' in ctype:
                            data = resp.json()
                        else:
                            if raw and raw[0] in '[{':
                                data = json.loads(raw)
                        if isinstance(data, list):
                            rows = data
                        elif isinstance(data, dict):
                            rows = data.get('data') if isinstance(data.get('data'), list) else []
                        else:
                            rows = []
                    except Exception as parse_exc:
                        preview = (resp.text or '')[:300]
                        print(f"CustomerOneTimeTransfer JSON parse error: {parse_exc}. Preview: {preview}")
                        error_msg = 'API returned unexpected format.'
                        rows = []
                    if rows:
                        saved = 0
                        from .models import TrCustomerMaster
                        for row in rows:
                            if not isinstance(row, dict):
                                continue
                            try:
                                doc = TrCustomerMaster(**row)
                                doc.save()
                                saved += 1
                            except Exception as save_exc:
                                print(f"Failed saving tr_customer_master row: {save_exc}")
                                continue
                        saved_count = saved
                    elif not error_msg:
                        error_msg = 'API returned no rows.'
                else:
                    error_msg = f"API error {resp.status_code}"
            except Exception as exc:
                error_msg = f"Failed to call API: {exc}"
    context = {
        'user': user,
        'submitted': submitted,
        'values': values,
        'saved_count': saved_count,
        'error_msg': error_msg,
        'company_code_error': company_code_error,
    }
    return render(request, 'customer_master_daily_transfer_form.html', context)

@csrf_exempt
def send_otp_ajax(request):
    if request.method == 'POST':
        username = request.POST.get('otp_username')
        try:
            user = User.objects(username=username).first()
        except Exception:
            return JsonResponse({'success': False, 'error': 'Database unavailable. Please start MongoDB on localhost:27017.'})
        if not user:
            return JsonResponse({'success': False, 'error': 'Username not registered.'})
        generated_otp = str(random.randint(100000, 999999))
        # Store OTP in tr_otp collection
        now = datetime.utcnow()
        TrOtp.objects(username=username).delete()  # Remove any previous OTPs for this user
        TrOtp(
            username=username,
            email=getattr(user, 'email', None),
            mobile=getattr(user, 'mobile', None),
            otp=generated_otp,
            created_at=now,
            updated_at=now
        ).save()
        # Send OTP to mobile using MSG91
        mobile_result = None
        sms_debug = None
        sms_status_code = None
        sms_response_text = None
        if hasattr(user, 'mobile') and user.mobile:
            print(f"Sending OTP to mobile: {user.mobile}")
            try:
                mobile_result, sms_status_code, sms_response_text = send_otp(user.mobile, generated_otp)
            except Exception as sms_exc:
                sms_debug = str(sms_exc)
                print(f"SMS sending exception: {sms_exc}")
        else:
            print("User does not have a mobile number.")
        # Send OTP to email if available
        email_result = None
        email_debug = None
        import traceback
        if hasattr(user, 'email') and user.email:
            try:
                subject = "Your OTP Code"
                message = f"Your OTP is {generated_otp}. Regards - Enagic India"
                from_email = "noreply@enagic.co.in"  # Set your sender email
                recipient_list = [user.email]
                sent_count = send_mail(subject, message, from_email, recipient_list, fail_silently=False)
                email_result = sent_count > 0
                email_debug = f"Sent to {user.email}, count={sent_count}"
            except BadHeaderError:
                email_result = False
                email_debug = "Invalid header found."
            except Exception as exc:
                import smtplib
                email_result = False
                tb = traceback.format_exc()
                if isinstance(exc, smtplib.SMTPException):
                    email_debug = f"SMTPException: {exc}\nTraceback: {tb}"
                else:
                    email_debug = f"Exception: {exc}\nTraceback: {tb}"
        # Compose response message
        if mobile_result or email_result:
            msg = "OTP sent to "
            if mobile_result:
                msg += f"mobile ending with {user.mobile[-4:]}"
            if mobile_result and email_result:
                msg += " and "
            if email_result:
                # Mask email for privacy
                def mask_email(email):
                    if not email or '@' not in email:
                        return email
                    name, domain = email.split('@', 1)
                    if len(name) <= 2:
                        masked = name[0] + '*' * (len(name)-1)
                    else:
                        masked = name[0] + '*' * (len(name)-2) + name[-1]
                    return masked + '@' + domain
                masked_email = mask_email(user.email)
                msg += f"email {masked_email}"
            msg += ". OTP will expire in 5 minutes."
            return JsonResponse({
                'success': True,
                'msg': msg,
                'sms_debug': sms_debug,
                'sms_status_code': sms_status_code,
                'sms_response_text': sms_response_text,
                'email_debug': email_debug
            })
        else:
            return JsonResponse({
                'success': False,
                'error': 'Failed to send OTP. Please try again later.',
                'sms_debug': sms_debug,
                'sms_status_code': sms_status_code,
                'sms_response_text': sms_response_text,
                'email_debug': email_debug
            })
    return JsonResponse({'success': False, 'error': 'Invalid request.'})

@login_required
def customer_master_one_time_transfer_view(request):
    # Handle download request
    download_type = request.GET.get('download')
    if download_type == 'csv':
        return download_customer_master_csv(request)
    elif download_type == 'excel':
        return download_customer_master_excel(request)
    
    try:
        # Debug: Check database connection and collection info
        print("=== DEBUG INFO ===")
        
        # Get collection information directly
        from mongoengine import connection
        db = connection.get_db()
        collection_names = db.list_collection_names()
        print(f"Available collections: {collection_names}")
        
        # Check if customer_master collection exists and has data
        if 'customer_master' in collection_names:
            customer_collection = db['customer_master']
            doc_count = customer_collection.count_documents({})
            print(f"Documents in customer_master: {doc_count}")
            
            # Get a sample document to see the field structure
            sample_doc = customer_collection.find_one()
            if sample_doc:
                print(f"Sample document fields: {list(sample_doc.keys())}")
                # Don't print the entire document as it might be large
            else:
                print("No documents found in customer_master collection")
        else:
            print("customer_master collection not found")
        
        # Try to get data using the model
        customers = TrCustomerMaster.objects.all()
        print(f"TrCustomerMaster.objects.all() count: {customers.count()}")
        

        # Convert to list of dictionaries for JSON serialization
        customer_data = []
        for i, customer in enumerate(customers):
            try:
                print(f"Processing customer {i+1}: {customer.id}")
                # Compose customer name from available fields
                customer_name = str(getattr(customer, 'CustomerFirstName / Company Name', ''))
                if hasattr(customer, 'LastName') and getattr(customer, 'LastName'):
                    customer_name += f" {getattr(customer, 'LastName')}"
                if hasattr(customer, 'Suffix') and getattr(customer, 'Suffix'):
                    customer_name += f" {getattr(customer, 'Suffix')}"

                customer_code = str(getattr(customer, 'Account Number', ''))
                email = str(getattr(customer, 'Email', ''))
                phone1 = str(getattr(customer, 'Phone1', ''))
                phone2 = str(getattr(customer, 'Phone2', ''))
                phone = phone1
                if phone2:
                    phone += f" / {phone2}" if phone1 else phone2
                address = str(getattr(customer, 'Address', ''))
                city = str(getattr(customer, 'City', ''))
                state = str(getattr(customer, 'State', ''))
                zip_code = str(getattr(customer, 'Zip', ''))
                buyer_rank = str(getattr(customer, 'Buyer Rank', ''))
                sponsor_name = str(getattr(customer, 'Sponsor Name', ''))
                sponsor_id = str(getattr(customer, 'Sponsor ID', ''))
                sponsor_rank = str(getattr(customer, 'Sponsor Rank', ''))
                gws_slip = str(getattr(customer, 'GWS / Slip#', ''))
                social_security = str(getattr(customer, 'Social Security / Tax ID', ''))
                last_payment = str(getattr(customer, 'Last Payment', ''))

                customer_data.append({
                    'id': str(customer.id),
                    'customer_code': customer_code,
                    'customer_name': customer_name.strip(),
                    'email': email,
                    'phone': phone,
                    'address': address,
                    'city': city,
                    'state': state,
                    'zip': zip_code,
                    'buyer_rank': buyer_rank,
                    'sponsor_name': sponsor_name,
                    'sponsor_rank': sponsor_rank,
                    'sponsor_id': sponsor_id,
                    'gws_slip': gws_slip,
                    'social_security': social_security,
                    'last_payment': last_payment,
                    'status': 'Active'  # Default status
                })
                print(f"Successfully processed customer: {customer_name}")
            except Exception as field_error:
                print(f"Error processing customer {customer.id}: {field_error}")
                continue
        print(f"Total customer_data entries: {len(customer_data)}")
        print("=== END DEBUG ===")
        if not customer_data:
            customer_data = []
        return render(request, 'customer_master_one_time_transfer.html', {'data': json.dumps(customer_data)})
    
    except Exception as e:
        print(f"Error in customer_master_one_time_transfer_view: {e}")
        import traceback
        traceback.print_exc()
        # Return empty data in case of error
        return render(request, 'customer_master_one_time_transfer.html', {'data': json.dumps([])})

@login_required
def download_customer_master_csv(request):
    """Download customer master data as CSV"""
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="customer_master_data.csv"'
    
    # Get all customers from database
    customers = TrCustomerMaster.objects.all()
    
    # Create CSV writer
    writer = csv.writer(response)
    
    # Write header - using all available fields
    writer.writerow([
        'Account Number',
        'Customer Name',
        'Email',
        'Phone 1',
        'Phone 2',
        'Address',
        'City',
        'State',
        'ZIP Code',
        'Buyer Rank',
        'Sponsor ID',
        'Sponsor Name',
        'Sponsor Rank',
        'GWS / Slip#',
        'Last Payment',
        'Social Security / Tax ID',
        'Status'
    ])
    
    # Write data rows
    for customer in customers:
        try:
            # Get customer name from various possible field combinations
            customer_name = ""
            name_fields = [
                'CustomerFirstName / Company Name',
                'customer_first_name_company_name',
                'CustomerFirstName',
                'Company Name',
                'Name'
            ]
            
            for field in name_fields:
                if hasattr(customer, field) and getattr(customer, field):
                    customer_name = str(getattr(customer, field))
                    break
            
            # Add middle name and last name if they exist
            if hasattr(customer, 'MiddleName') and getattr(customer, 'MiddleName'):
                customer_name += f" {getattr(customer, 'MiddleName')}"
            if hasattr(customer, 'LastName') and getattr(customer, 'LastName'):
                customer_name += f" {getattr(customer, 'LastName')}"
            if hasattr(customer, 'Suffix') and getattr(customer, 'Suffix'):
                customer_name += f" {getattr(customer, 'Suffix')}"
            
            # Get customer code/account number
            customer_code = ""
            code_fields = ['Account Number', 'account_number', 'customer_code', 'Customer Code']
            for field in code_fields:
                if hasattr(customer, field) and getattr(customer, field):
                    customer_code = str(getattr(customer, field))
                    break
            
            # Get email
            email = ""
            email_fields = ['Email', 'email', 'email_address']
            for field in email_fields:
                if hasattr(customer, field) and getattr(customer, field):
                    email = str(getattr(customer, field))
                    break
            
            # Get phone numbers separately
            phone1 = ""
            phone2 = ""
            if hasattr(customer, 'Phone1') and getattr(customer, 'Phone1'):
                phone1 = str(getattr(customer, 'Phone1'))
            if hasattr(customer, 'Phone2') and getattr(customer, 'Phone2'):
                phone2 = str(getattr(customer, 'Phone2'))
            
            # Get address components
            address = getattr(customer, 'Address', '') or ''
            city = getattr(customer, 'City', '') or ''
            state = getattr(customer, 'State', '') or ''
            zip_code = getattr(customer, 'Zip', '') or ''
            
            # Get last payment
            last_payment = ""
            payment_fields = ['Last Payment', 'last_payment', 'LastPayment']
            for field in payment_fields:
                if hasattr(customer, field) and getattr(customer, field):
                    last_payment = str(getattr(customer, field))
                    break
            
            # Get other fields
            buyer_rank = getattr(customer, 'Buyer Rank', '') or ''
            gws_slip = getattr(customer, 'GWS / Slip#', '') or ''
            sponsor_id = getattr(customer, 'Sponsor ID', '') or ''
            sponsor_name = getattr(customer, 'Sponsor Name', '') or ''
            sponsor_rank = getattr(customer, 'Sponsor Rank', '') or ''
            social_security = getattr(customer, 'Social Security / Tax ID', '') or ''
            
            writer.writerow([
                customer_code,
                customer_name.strip(),
                email,
                phone1,
                phone2,
                address,
                city,
                state,
                zip_code,
                buyer_rank,
                sponsor_id,
                sponsor_name,
                sponsor_rank,
                gws_slip,
                last_payment,
                social_security,
                'Active'  # Default status
            ])
        except Exception as e:
            print(f"Error processing customer {customer.id} for CSV: {e}")
            continue
    
    return response

@login_required
def download_customer_master_excel(request):
    """Download customer master data as Excel file"""
    
    # Get all customers from database
    customers = TrCustomerMaster.objects.all()
    
    # Create a new workbook and worksheet
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Customer Master Data"
    
    # Define headers - all available fields
    headers = [
        'Account Number',
        'Customer Name',
        'Email',
        'Phone 1',
        'Phone 2',
        'Address',
        'City',
        'State',
        'ZIP Code',
        'Buyer Rank',
        'Sponsor ID',
        'Sponsor Name',
        'Sponsor Rank',
        'GWS / Slip#',
        'Last Payment',
        'Social Security / Tax ID',
        'Status'
    ]
    
    # Add headers to worksheet
    for col_num, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_num, value=header)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
        cell.alignment = Alignment(horizontal="center")
    
    # Add data rows
    row_num = 2
    for customer in customers:
        try:
            # Get customer name from various possible field combinations
            customer_name = ""
            name_fields = [
                'CustomerFirstName / Company Name',
                'customer_first_name_company_name',
                'CustomerFirstName',
                'Company Name',
                'Name'
            ]
            
            for field in name_fields:
                if hasattr(customer, field) and getattr(customer, field):
                    customer_name = str(getattr(customer, field))
                    break
            
            # Add middle name and last name if they exist
            if hasattr(customer, 'MiddleName') and getattr(customer, 'MiddleName'):
                customer_name += f" {getattr(customer, 'MiddleName')}"
            if hasattr(customer, 'LastName') and getattr(customer, 'LastName'):
                customer_name += f" {getattr(customer, 'LastName')}"
            if hasattr(customer, 'Suffix') and getattr(customer, 'Suffix'):
                customer_name += f" {getattr(customer, 'Suffix')}"
            
            # Get customer code/account number
            customer_code = ""
            code_fields = ['Account Number', 'account_number', 'customer_code', 'Customer Code']
            for field in code_fields:
                if hasattr(customer, field) and getattr(customer, field):
                    customer_code = str(getattr(customer, field))
                    break
            
            # Get email
            email = ""
            email_fields = ['Email', 'email', 'email_address']
            for field in email_fields:
                if hasattr(customer, field) and getattr(customer, field):
                    email = str(getattr(customer, field))
                    break
            
            # Get phone numbers separately
            phone1 = ""
            phone2 = ""
            if hasattr(customer, 'Phone1') and getattr(customer, 'Phone1'):
                phone1 = str(getattr(customer, 'Phone1'))
            if hasattr(customer, 'Phone2') and getattr(customer, 'Phone2'):
                phone2 = str(getattr(customer, 'Phone2'))
            
            # Get address components
            address = getattr(customer, 'Address', '') or ''
            city = getattr(customer, 'City', '') or ''
            state = getattr(customer, 'State', '') or ''
            zip_code = getattr(customer, 'Zip', '') or ''
            
            # Get last payment
            last_payment = ""
            payment_fields = ['Last Payment', 'last_payment', 'LastPayment']
            for field in payment_fields:
                if hasattr(customer, field) and getattr(customer, field):
                    last_payment = str(getattr(customer, field))
                    break
            
            # Get other fields
            buyer_rank = getattr(customer, 'Buyer Rank', '') or ''
            gws_slip = getattr(customer, 'GWS / Slip#', '') or ''
            sponsor_id = getattr(customer, 'Sponsor ID', '') or ''
            sponsor_name = getattr(customer, 'Sponsor Name', '') or ''
            sponsor_rank = getattr(customer, 'Sponsor Rank', '') or ''
            social_security = getattr(customer, 'Social Security / Tax ID', '') or ''
            
            # Add row data
            row_data = [
                customer_code,
                customer_name.strip(),
                email,
                phone1,
                phone2,
                address,
                city,
                state,
                zip_code,
                buyer_rank,
                sponsor_id,
                sponsor_name,
                sponsor_rank,
                gws_slip,
                last_payment,
                social_security,
                'Active'  # Default status
            ]
            
            for col_num, value in enumerate(row_data, 1):
                ws.cell(row=row_num, column=col_num, value=value)
            
            row_num += 1
            
        except Exception as e:
            print(f"Error processing customer {customer.id} for Excel: {e}")
            continue
    
    # Auto-adjust column widths
    for column in ws.columns:
        max_length = 0
        column_letter = get_column_letter(column[0].column)
        for cell in column:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = min(max_length + 2, 50)  # Cap at 50 characters
        ws.column_dimensions[column_letter].width = adjusted_width
    
    # Create response
    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename="customer_master_data.xlsx"'
    
    # Save workbook to response
    wb.save(response)
    return response


@login_required
def customer_master_daily_transfer_view(request):
    """Customer Master - Daily Transfer view showing transaction details"""
    
    # Handle download request
    download_type = request.GET.get('download')
    if download_type == 'csv':
        return download_customer_transaction_csv(request)
    elif download_type == 'excel':
        return download_customer_transaction_excel(request)
    
    try:
        # Debug: Check database connection and collection info
        print("=== DEBUG INFO - Daily Transfer ===")
        
        # Get collection information directly
        from mongoengine import connection
        db = connection.get_db()
        collection_names = db.list_collection_names()
        print(f"Available collections: {collection_names}")
        
        # Check if customer_transaction_detail collection exists and has data
        if 'customer_transaction_detail' in collection_names:
            transaction_collection = db['customer_transaction_detail']
            doc_count = transaction_collection.count_documents({})
            print(f"Documents in customer_transaction_detail: {doc_count}")
            
            # Get a sample document to see the field structure
            sample_doc = transaction_collection.find_one()
            if sample_doc:
                print(f"Sample transaction document fields: {list(sample_doc.keys())}")
            else:
                print("No documents found in customer_transaction_detail collection")
        else:
            print("customer_transaction_detail collection not found")
        
        # Try to get data using the model
        transactions = CustomerTransactionDetail.objects.all()
        print(f"CustomerTransactionDetail.objects.all() count: {transactions.count()}")
        
        # Convert to list of dictionaries for JSON serialization
        transaction_data = []
        for i, transaction in enumerate(transactions):
            try:
                print(f"Processing transaction {i+1}: {transaction.id}")
                
                # Get account number
                account_number = ""
                account_fields = ['Account Number', 'account_number', 'Account_Number']
                for field in account_fields:
                    if hasattr(transaction, field) and getattr(transaction, field):
                        account_number = str(getattr(transaction, field))
                        break
                
                # Get transaction date
                transaction_date = ""
                date_fields = ['Transaction Date', 'transaction_date', 'Transaction_Date']
                for field in date_fields:
                    if hasattr(transaction, field) and getattr(transaction, field):
                        transaction_date = str(getattr(transaction, field))
                        break
                
                # Get transaction amount
                transaction_amount = ""
                amount_fields = ['Transaction Amount', 'transaction_amount', 'Transaction_Amount']
                for field in amount_fields:
                    if hasattr(transaction, field) and getattr(transaction, field):
                        transaction_amount = str(getattr(transaction, field))
                        break
                
                # Get transaction type
                transaction_type = ""
                type_fields = ['Transaction Type', 'transaction_type', 'Transaction_Type']
                for field in type_fields:
                    if hasattr(transaction, field) and getattr(transaction, field):
                        transaction_type = str(getattr(transaction, field))
                        break
                
                # Get transaction description
                transaction_description = ""
                desc_fields = ['Transaction Description', 'transaction_description', 'Transaction_Description']
                for field in desc_fields:
                    if hasattr(transaction, field) and getattr(transaction, field):
                        transaction_description = str(getattr(transaction, field))
                        break
                
                # Get transaction ID
                transaction_id = ""
                id_fields = ['Transaction ID', 'transaction_id', 'Transaction_ID']
                for field in id_fields:
                    if hasattr(transaction, field) and getattr(transaction, field):
                        value = getattr(transaction, field)
                        # Handle binary data if present
                        if isinstance(value, bytes):
                            transaction_id = value.hex()  # Convert bytes to hex string
                        else:
                            transaction_id = str(value)
                        break
                
                # Get GWS/Slip#
                gws_slip = ""
                gws_fields = ['GWS / Slip#', 'gws_slip', 'GWS_Slip']
                for field in gws_fields:
                    if hasattr(transaction, field) and getattr(transaction, field):
                        gws_slip = str(getattr(transaction, field))
                        break
                
                # Get SAP Account
                sap_acc = ""
                sap_fields = ['SAP Acc', 'sap_acc', 'SAP_Acc']
                for field in sap_fields:
                    if hasattr(transaction, field) and getattr(transaction, field):
                        value = getattr(transaction, field)
                        # Handle complex SAP account structure
                        if isinstance(value, dict):
                            # Try to extract meaningful data from nested dict
                            if 'Doc' in value and isinstance(value['Doc'], dict):
                                if '# / Fisc' in value['Doc'] and isinstance(value['Doc']['# / Fisc'], dict):
                                    if ' Year' in value['Doc']['# / Fisc']:
                                        sap_acc = str(value['Doc']['# / Fisc'][' Year'])
                            if not sap_acc:
                                sap_acc = str(value)
                        else:
                            sap_acc = str(value)
                        break
                
                transaction_data.append({
                    'id': str(transaction.id),
                    'account_number': account_number,
                    'transaction_date': transaction_date,
                    'transaction_amount': transaction_amount,
                    'transaction_type': transaction_type,
                    'transaction_description': transaction_description,
                    'transaction_id': transaction_id,
                    'gws_slip': gws_slip,
                    'sap_acc': sap_acc,
                    'status': 'Active'  # Default status
                })
                print(f"Successfully processed transaction: {account_number}")
                
            except Exception as field_error:
                print(f"Error processing transaction {transaction.id}: {field_error}")
                continue
        
        print(f"Total transaction records processed: {len(transaction_data)}")
        
    except Exception as e:
        print(f"Error in customer_master_daily_transfer_view: {e}")
        import traceback
        traceback.print_exc()
        transaction_data = []
    
    context = {
        'data': json.dumps(transaction_data)
    }
    
    return render(request, 'customer_master_daily_transfer.html', context)


@login_required
def download_customer_transaction_csv(request):
    """Download customer transaction data as CSV"""
    
    # Get all transactions from database
    transactions = CustomerTransactionDetail.objects.all()
    
    # Create CSV response
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="customer_transaction_data.csv"'
    
    writer = csv.writer(response)
    
    # Write header
    writer.writerow([
        'Account Number',
        'Transaction Date',
        'Transaction Amount',
        'Transaction Type',
        'Transaction Description',
        'Transaction ID',
        'GWS / Slip#',
        'SAP Account',
        'Status'
    ])
    
    # Write data rows
    for transaction in transactions:
        try:
            # Get account number
            account_number = ""
            account_fields = ['Account Number', 'account_number', 'Account_Number']
            for field in account_fields:
                if hasattr(transaction, field) and getattr(transaction, field):
                    account_number = str(getattr(transaction, field))
                    break
            
            # Get transaction date
            transaction_date = ""
            date_fields = ['Transaction Date', 'transaction_date', 'Transaction_Date']
            for field in date_fields:
                if hasattr(transaction, field) and getattr(transaction, field):
                    transaction_date = str(getattr(transaction, field))
                    break
            
            # Get transaction amount
            transaction_amount = ""
            amount_fields = ['Transaction Amount', 'transaction_amount', 'Transaction_Amount']
            for field in amount_fields:
                if hasattr(transaction, field) and getattr(transaction, field):
                    transaction_amount = str(getattr(transaction, field))
                    break
            
            # Get transaction type
            transaction_type = ""
            type_fields = ['Transaction Type', 'transaction_type', 'Transaction_Type']
            for field in type_fields:
                if hasattr(transaction, field) and getattr(transaction, field):
                    transaction_type = str(getattr(transaction, field))
                    break
            
            # Get transaction description
            transaction_description = ""
            desc_fields = ['Transaction Description', 'transaction_description', 'Transaction_Description']
            for field in desc_fields:
                if hasattr(transaction, field) and getattr(transaction, field):
                    transaction_description = str(getattr(transaction, field))
                    break
            
            # Get transaction ID
            transaction_id = ""
            id_fields = ['Transaction ID', 'transaction_id', 'Transaction_ID']
            for field in id_fields:
                if hasattr(transaction, field) and getattr(transaction, field):
                    value = getattr(transaction, field)
                    if isinstance(value, bytes):
                        transaction_id = value.hex()
                    else:
                        transaction_id = str(value)
                    break
            
            # Get GWS/Slip#
            gws_slip = ""
            gws_fields = ['GWS / Slip#', 'gws_slip', 'GWS_Slip']
            for field in gws_fields:
                if hasattr(transaction, field) and getattr(transaction, field):
                    gws_slip = str(getattr(transaction, field))
                    break
            
            # Get SAP Account
            sap_acc = ""
            sap_fields = ['SAP Acc', 'sap_acc', 'SAP_Acc']
            for field in sap_fields:
                if hasattr(transaction, field) and getattr(transaction, field):
                    value = getattr(transaction, field)
                    if isinstance(value, dict):
                        if 'Doc' in value and isinstance(value['Doc'], dict):
                            if '# / Fisc' in value['Doc'] and isinstance(value['Doc']['# / Fisc'], dict):
                                if ' Year' in value['Doc']['# / Fisc']:
                                    sap_acc = str(value['Doc']['# / Fisc'][' Year'])
                        if not sap_acc:
                            sap_acc = str(value)
                    else:
                        sap_acc = str(value)
                    break
            
            writer.writerow([
                account_number,
                transaction_date,
                transaction_amount,
                transaction_type,
                transaction_description,
                transaction_id,
                gws_slip,
                sap_acc,
                'Active'  # Default status
            ])
        except Exception as e:
            print(f"Error processing transaction {transaction.id} for CSV: {e}")
            continue
    
    return response


@login_required
def download_customer_transaction_excel(request):
    """Download customer transaction data as Excel file"""
    
    # Get all transactions from database
    transactions = CustomerTransactionDetail.objects.all()
    
    # Create a new workbook and worksheet
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Customer Transaction Data"
    
    # Define headers - all available fields
    headers = [
        'Account Number',
        'Transaction Date',
        'Transaction Amount',
        'Transaction Type',
        'Transaction Description',
        'Transaction ID',
        'GWS / Slip#',
        'SAP Account',
        'Status'
    ]
    
    # Add headers to worksheet
    for col_num, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_num, value=header)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
        cell.alignment = Alignment(horizontal="center")
    
    # Add data rows
    row_num = 2
    for transaction in transactions:
        try:
            # Get account number
            account_number = ""
            account_fields = ['Account Number', 'account_number', 'Account_Number']
            for field in account_fields:
                if hasattr(transaction, field) and getattr(transaction, field):
                    account_number = str(getattr(transaction, field))
                    break
            
            # Get transaction date
            transaction_date = ""
            date_fields = ['Transaction Date', 'transaction_date', 'Transaction_Date']
            for field in date_fields:
                if hasattr(transaction, field) and getattr(transaction, field):
                    transaction_date = str(getattr(transaction, field))
                    break
            
            # Get transaction amount
            transaction_amount = ""
            amount_fields = ['Transaction Amount', 'transaction_amount', 'Transaction_Amount']
            for field in amount_fields:
                if hasattr(transaction, field) and getattr(transaction, field):
                    transaction_amount = str(getattr(transaction, field))
                    break
            
            # Get transaction type
            transaction_type = ""
            type_fields = ['Transaction Type', 'transaction_type', 'Transaction_Type']
            for field in type_fields:
                if hasattr(transaction, field) and getattr(transaction, field):
                    transaction_type = str(getattr(transaction, field))
                    break
            
            # Get transaction description
            transaction_description = ""
            desc_fields = ['Transaction Description', 'transaction_description', 'Transaction_Description']
            for field in desc_fields:
                if hasattr(transaction, field) and getattr(transaction, field):
                    transaction_description = str(getattr(transaction, field))
                    break
            
            # Get transaction ID
            transaction_id = ""
            id_fields = ['Transaction ID', 'transaction_id', 'Transaction_ID']
            for field in id_fields:
                if hasattr(transaction, field) and getattr(transaction, field):
                    value = getattr(transaction, field)
                    if isinstance(value, bytes):
                        transaction_id = value.hex()
                    else:
                        transaction_id = str(value)
                    break
            
            # Get GWS/Slip#
            gws_slip = ""
            gws_fields = ['GWS / Slip#', 'gws_slip', 'GWS_Slip']
            for field in gws_fields:
                if hasattr(transaction, field) and getattr(transaction, field):
                    gws_slip = str(getattr(transaction, field))
                    break
            
            # Get SAP Account
            sap_acc = ""
            sap_fields = ['SAP Acc', 'sap_acc', 'SAP_Acc']
            for field in sap_fields:
                if hasattr(transaction, field) and getattr(transaction, field):
                    value = getattr(transaction, field)
                    if isinstance(value, dict):
                        if 'Doc' in value and isinstance(value['Doc'], dict):
                            if '# / Fisc' in value['Doc'] and isinstance(value['Doc']['# / Fisc'], dict):
                                if ' Year' in value['Doc']['# / Fisc']:
                                    sap_acc = str(value['Doc']['# / Fisc'][' Year'])
                        if not sap_acc:
                            sap_acc = str(value)
                    else:
                        sap_acc = str(value)
                    break
            
            # Add row data
            row_data = [
                account_number,
                transaction_date,
                transaction_amount,
                transaction_type,
                transaction_description,
                transaction_id,
                gws_slip,
                sap_acc,
                'Active'  # Default status
            ]
            
            for col_num, value in enumerate(row_data, 1):
                ws.cell(row=row_num, column=col_num, value=value)
            
            row_num += 1
            
        except Exception as e:
            print(f"Error processing transaction {transaction.id} for Excel: {e}")
            continue
    
    # Auto-adjust column widths
    for column in ws.columns:
        max_length = 0
        column_letter = get_column_letter(column[0].column)
        for cell in column:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = min(max_length + 2, 50)  # Cap at 50 characters
        ws.column_dimensions[column_letter].width = adjusted_width
    
    # Create response
    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename="customer_transaction_data.xlsx"'
    
    # Save workbook to response
    wb.save(response)
    return response
