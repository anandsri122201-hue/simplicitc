
import mongoengine as me
from datetime import datetime

class TrOtp(me.Document):
    username = me.StringField(required=True)
    email = me.StringField()
    mobile = me.StringField()
    otp = me.StringField(required=True)
    created_at = me.DateTimeField(default=datetime.utcnow)
    updated_at = me.DateTimeField(default=datetime.utcnow)

    meta = {
        'collection': 'tr_otp',
        'indexes': [
            {'fields': ['created_at'], 'expireAfterSeconds': 300}  # 5 minutes
        ]
    }

class User(me.Document):
    username = me.StringField(required=True, unique=True)
    password = me.StringField(required=True)
    mobile = me.StringField(required=True, unique=True)
    email = me.StringField()  # New field for email address
    last_login = me.DateTimeField()

    meta = {'collection': 'users'}

class TrLoginHistory(me.Document):
    username = me.StringField(required=True)
    email = me.StringField()
    mobile = me.StringField()
    login_time = me.DateTimeField(required=True)
    method = me.StringField(required=True, choices=["otp", "password"])

    meta = {'collection': 'tr_login_history'}

class CustomerMaster(me.DynamicDocument):
    """
    DynamicDocument allows us to access any fields that exist in the MongoDB collection
    without having to define them explicitly in the model
    """
    meta = {'collection': 'customer_master'}

class CustomerTransactionDetail(me.DynamicDocument):
    """
    DynamicDocument allows us to access any fields that exist in the MongoDB collection
    without having to define them explicitly in the model
    """
    meta = {'collection': 'customer_transaction_detail'}

class TrCustomerMaster(me.DynamicDocument):
    """
    DynamicDocument for tr_customer_master collection
    """
    meta = {'collection': 'tr_customer_master'}

class TrPaymentHistory(me.DynamicDocument):
    """Payment history transactions stored in tr_pymnt_hstry collection.

    Primary key is the API-provided numeric id field.
    """
    id = me.IntField(primary_key=True)

    meta = {
        'collection': 'tr_pymnt_hstry'
    }

class TrTransactionData(me.DynamicDocument):
    """Generic transaction rows saved from one-time transfer API.
    Using DynamicDocument to accept arbitrary fields.
    """
    meta = {
        'collection': 'tr_transaction_data'
    }
