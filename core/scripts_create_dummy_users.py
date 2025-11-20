import os
import django
import mongoengine as me

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
django.setup()

from core.models import User
from django.contrib.auth.hashers import make_password

me.connect('simplicity_db', host='localhost', port=27017)

def create_dummy_users():
    users = [
        {'username': 'alice', 'password': 'alice123', 'mobile': '9999990001'},
        {'username': 'bob', 'password': 'bob123', 'mobile': '9999990002'},
        {'username': 'carol', 'password': 'carol123', 'mobile': '9999990003'},
    ]
    for u in users:
        if not User.objects(username=u['username']).first():
            User(
                username=u['username'],
                password=make_password(u['password']),
                # Ensure mobile is stored as string for MongoEngine validation
                mobile=str(u['mobile'])
            ).save()
            print(f"Created user: {u['username']}")
        else:
            print(f"User already exists: {u['username']}")

if __name__ == '__main__':
    create_dummy_users()