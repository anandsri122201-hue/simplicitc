import mongoengine as me

class TrTransactionDataOpen(me.DynamicDocument):
    meta = {
        'collection': 'tr_transaction_data_open'
    }

class TrTransactionDataClose(me.DynamicDocument):
    meta = {
        'collection': 'tr_transaction_data_close'
    }
