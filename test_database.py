#!/usr/bin/env python3
"""
Simple script to test MongoDB connection and check customer_master collection
"""

import os
import sys
import django
from datetime import datetime

# Add the project directory to the Python path
sys.path.append('/var/www/html/simplicity')

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
django.setup()

def test_database_connection():
    """Test MongoDB connection and check collection structure"""
    
    try:
        # Test direct MongoDB connection
        from mongoengine import connection
        db = connection.get_db()
        
        print("=== MongoDB Connection Test ===")
        print(f"Database name: {db.name}")
        
        # List all collections
        collections = db.list_collection_names()
        print(f"Available collections: {collections}")
        
        # Check customer_master collection specifically
        if 'customer_master' in collections:
            customer_collection = db['customer_master']
            doc_count = customer_collection.count_documents({})
            print(f"\ncustomer_master collection:")
            print(f"  - Document count: {doc_count}")
            
            if doc_count > 0:
                # Get first few documents to see structure
                sample_docs = list(customer_collection.find().limit(2))
                for i, doc in enumerate(sample_docs):
                    print(f"\n  Sample document {i+1}:")
                    print(f"    Fields: {list(doc.keys())}")
                    # Print a few key fields for verification
                    for key in ['Account Number', 'CustomerFirstName / Company Name', 'Email', 'Phone1']:
                        if key in doc:
                            print(f"    {key}: {doc[key]}")
            else:
                print("  - Collection is empty")
        else:
            print("\ncustomer_master collection not found!")
            
        # Test using Django ORM/MongoEngine
        print("\n=== MongoEngine Model Test ===")
        from core.models import CustomerMaster
        
        try:
            customers = CustomerMaster.objects.all()
            customer_count = customers.count()
            print(f"CustomerMaster.objects.all().count(): {customer_count}")
            
            if customer_count > 0:
                first_customer = customers.first()
                print(f"First customer ID: {first_customer.id}")
                print(f"First customer fields available:")
                for field_name in dir(first_customer):
                    if not field_name.startswith('_') and not callable(getattr(first_customer, field_name)):
                        try:
                            value = getattr(first_customer, field_name)
                            if value is not None:
                                print(f"  {field_name}: {value}")
                        except:
                            print(f"  {field_name}: <error accessing field>")
            else:
                print("No customers found using MongoEngine model")
                
        except Exception as model_error:
            print(f"Error using MongoEngine model: {model_error}")
            
    except Exception as e:
        print(f"Database connection error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_database_connection()
