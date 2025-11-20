# Simplicity Project - Collection System

# Description
 ECS, Collection, Incoming Payments, Logistics
 This is a lightweight ERP system to manage customer installment purchases of water ionizers. It tracks customer payments, collections, skipped payments, and overdue invoices.

 ## Features
 Login screen- login with otp and login with username password
 Menus
 Unpaid customers - Customer Master, Customer Line Items, Download simplicity Data
 Collection - Print invoice and collect payment, Payment Balance, Payment History
 Dunning - send level 1 letter (Polite Letter), send level 2 letter (Impolite Letter), send level 3 letter (Arrogant / Warning Letter)
 ECS - Identify missing payments- finance orders, Identify missing payments- Renewal orders, Identify missing payments- Renewal finance orders

logic-
- Customer Master Data
- Installment Plans (6/12/18/24 months)
- Incoming Payment Tracking
- Late Fee & Skip Fee Calculation
- Overdue Invoice Reporting
- Collection Team Dashboard
- Exportable Customer Statements

 ## Tech Stack
 Frontend: Django
 Backend: Django, Python
 Database: Mongo


## 🧪 Sample Use Case
1. Add customer with installment plan
2. Record monthly payments
3. System checks for:
   - Overdue invoices > 90 days
   - No payments in last 90 days
   - Automatically flag customer for collection

## 📊 Reports Needed
- Customers with 90+ day overdue invoices and no recent payments
- Payment history for each customer
- Late fee and skip fee reports

## ✅ Goals
- First version to be ready for internal finance team
- Export customer data to Excel/CSV

## 🚀 Setup Instructions

1. Install dependencies:
   ```bash
   python3.13 -m pip install -r requirements.txt
   ```
2. Make sure MongoDB is running locally (default port 27017).
3. Start the Django development server:
   ```bash
   python3.13 manage.py runserver
   ```

The backend uses MongoDB via mongoengine. Default DB: `simplicity_db` on localhost.
