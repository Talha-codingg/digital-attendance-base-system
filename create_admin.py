"""Usage:  python create_admin.py <username> <password> "<Full Name>" """
import sys
from werkzeug.security import generate_password_hash
from db import run_query

if len(sys.argv) != 4:
    sys.exit('Usage: python create_admin.py <username> <password> "<Full Name>"')

username, password, full_name = sys.argv[1:4]
run_query(
    "INSERT INTO users (username, password_hash, full_name, role) VALUES (%s, %s, %s, 'admin')",
    (username, generate_password_hash(password), full_name))
print("Admin created:", username)
