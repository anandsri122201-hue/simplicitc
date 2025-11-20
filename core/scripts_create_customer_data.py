#!/usr/bin/env python3
"""
Script to create sample customer master data in MongoDB
Run this script from the Django project root directory:
python manage.py shell < core/scripts_create_customer_data.py
"""

import os
import sys
import django
from datetime import datetime, timedelta
import random

# Add the project directory to the Python path
sys.path.append('/var/www/html/simplicity')

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
django.setup()

from core.models import CustomerMaster

def create_sample_customers():
    """Create sample customer data"""
    
    # Clear existing data
    CustomerMaster.objects.all().delete()
    print("Cleared existing customer data")
    
    sample_customers = [
        {
            'customer_code': 'CUST001',
            'customer_name': 'John Doe Enterprises',
            'email': 'john@example.com',
            'phone': '+1-555-0123',
            'address': '123 Main St, New York, NY 10001',
            'status': 'Active',
            'credit_limit': 50000.00,
            'balance': 12500.00,
            'created_date': datetime.now() - timedelta(days=200),
            'last_transaction': datetime.now() - timedelta(days=7)
        },
        {
            'customer_code': 'CUST002',
            'customer_name': 'ABC Corporation',
            'email': 'contact@abc.com',
            'phone': '+1-555-0456',
            'address': '456 Business Ave, Los Angeles, CA 90210',
            'status': 'Active',
            'credit_limit': 75000.00,
            'balance': 25800.00,
            'created_date': datetime.now() - timedelta(days=180),
            'last_transaction': datetime.now() - timedelta(days=11)
        },
        {
            'customer_code': 'CUST003',
            'customer_name': 'XYZ Limited',
            'email': 'info@xyz.com',
            'phone': '+1-555-0789',
            'address': '789 Corporate Blvd, Chicago, IL 60601',
            'status': 'Inactive',
            'credit_limit': 30000.00,
            'balance': 5200.00,
            'created_date': datetime.now() - timedelta(days=150),
            'last_transaction': datetime.now() - timedelta(days=54)
        },
        {
            'customer_code': 'CUST004',
            'customer_name': 'Global Services Inc',
            'email': 'global@services.com',
            'phone': '+1-555-0321',
            'address': '321 Service St, Houston, TX 77001',
            'status': 'Active',
            'credit_limit': 100000.00,
            'balance': 45600.00,
            'created_date': datetime.now() - timedelta(days=125),
            'last_transaction': datetime.now() - timedelta(days=3)
        },
        {
            'customer_code': 'CUST005',
            'customer_name': 'Tech Solutions LLC',
            'email': 'tech@solutions.com',
            'phone': '+1-555-0654',
            'address': '654 Tech Park, Seattle, WA 98101',
            'status': 'Active',
            'credit_limit': 60000.00,
            'balance': 18900.00,
            'created_date': datetime.now() - timedelta(days=100),
            'last_transaction': datetime.now() - timedelta(days=9)
        },
        {
            'customer_code': 'CUST006',
            'customer_name': 'Phoenix Manufacturing',
            'email': 'contact@phoenix.com',
            'phone': '+1-555-0987',
            'address': '987 Industrial Way, Phoenix, AZ 85001',
            'status': 'Active',
            'credit_limit': 80000.00,
            'balance': 32100.00,
            'created_date': datetime.now() - timedelta(days=90),
            'last_transaction': datetime.now() - timedelta(days=5)
        },
        {
            'customer_code': 'CUST007',
            'customer_name': 'Miami Retail Group',
            'email': 'info@miamiretail.com',
            'phone': '+1-555-0147',
            'address': '147 Ocean Drive, Miami, FL 33101',
            'status': 'Active',
            'credit_limit': 45000.00,
            'balance': 15600.00,
            'created_date': datetime.now() - timedelta(days=80),
            'last_transaction': datetime.now() - timedelta(days=12)
        },
        {
            'customer_code': 'CUST008',
            'customer_name': 'Boston Consulting',
            'email': 'contact@bostonconsult.com',
            'phone': '+1-555-0258',
            'address': '258 Harbor St, Boston, MA 02101',
            'status': 'Inactive',
            'credit_limit': 35000.00,
            'balance': 8500.00,
            'created_date': datetime.now() - timedelta(days=70),
            'last_transaction': datetime.now() - timedelta(days=45)
        },
        {
            'customer_code': 'CUST009',
            'customer_name': 'Denver Mountain Co',
            'email': 'sales@denvermountain.com',
            'phone': '+1-555-0369',
            'address': '369 Mountain View, Denver, CO 80201',
            'status': 'Active',
            'credit_limit': 55000.00,
            'balance': 22300.00,
            'created_date': datetime.now() - timedelta(days=60),
            'last_transaction': datetime.now() - timedelta(days=8)
        },
        {
            'customer_code': 'CUST010',
            'customer_name': 'Atlantic Shipping',
            'email': 'logistics@atlantic.com',
            'phone': '+1-555-0741',
            'address': '741 Port Authority, Norfolk, VA 23501',
            'status': 'Active',
            'credit_limit': 90000.00,
            'balance': 41200.00,
            'created_date': datetime.now() - timedelta(days=50),
            'last_transaction': datetime.now() - timedelta(days=2)
        }
    ]
    
    created_count = 0
    for customer_data in sample_customers:
        try:
            customer = CustomerMaster(**customer_data)
            customer.save()
            created_count += 1
            print(f"Created customer: {customer.customer_code} - {customer.customer_name}")
        except Exception as e:
            print(f"Error creating customer {customer_data['customer_code']}: {e}")
    
    print(f"\nSuccessfully created {created_count} customers in the database")
    return created_count

if __name__ == "__main__":
    create_sample_customers()
