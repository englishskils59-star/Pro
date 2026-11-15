"""Local, interactive recovery/first-Admin setup. No passwords in CLI args."""
from pathlib import Path
import sys,getpass
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import auth_service as service
name=input('First Admin username: ').strip()
password=getpass.getpass('Temporary password (12+ chars): ')
confirm=getpass.getpass('Confirm temporary password: ')
if password!=confirm:raise SystemExit('Passwords do not match. No account created.')
service.bootstrap(name,password)
print('Admin created; password change will be required at first login.')
