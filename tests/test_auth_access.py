import unittest,tempfile,os,time,json,sqlite3
from pathlib import Path
from unittest.mock import patch,Mock
import auth_service as a
import auth_store as store
from access_control import PERMISSIONS,PAGES

class AuthenticationTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.env=patch.dict(os.environ,{'WDI_AUTH_DIR':self.tmp.name});self.env.start()
  a.bootstrap('admin','Temporary!12345');self.admin=self.finish_setup('admin','Temporary!12345','Permanent!12345')
 def tearDown(self):self.env.stop();self.tmp.cleanup()
 def finish_setup(self,name,old,new):
  token,error=a.login(name,old);self.assertIsNone(error);self.assertIsNotNone(token)
  self.assertFalse(a.permitted(token,'admin.manage'))
  a.change_password(token,old,new);self.assertIsNone(a.resolve_session(token))
  return a.login(name,new)[0]
 def add(self,name='manager',role='Manager'):
  a.create_user(self.admin,name,'Temporary!12345',role)
  token=self.finish_setup(name,'Temporary!12345','Permanent!12345')
  uid=next(u['id'] for u in a.users(self.admin) if u['username']==name)
  return token,uid
 def test_no_default_or_plaintext_password(self):
  with store.database() as c:r=c.execute('SELECT password_hash FROM users').fetchone()[0]
  self.assertTrue(r.startswith('scrypt$'));self.assertNotIn('Permanent!',r)
 def test_salted_passwords(self):self.assertNotEqual(a.password_hash('Permanent!12345'),a.password_hash('Permanent!12345'))
 def test_unknown_and_wrong_password(self):
  self.assertIsNone(a.login('no-user','Permanent!12345')[0]);self.assertIsNone(a.login('admin','wrong-password')[0])
 def test_rate_limited(self):
  for _ in range(8):a.login('admin','wrong-password')
  self.assertIsNone(a.login('admin','Permanent!12345')[0])
 def test_password_policy(self):
  for p in ['', 'short', 'x'*257]:
   with self.assertRaises(ValueError):a.password_hash(p)
 def test_all_supported_permissions_admin(self):
  for p in PERMISSIONS:self.assertTrue(a.permitted(self.admin,p),p)
  self.assertFalse(a.permitted(self.admin,'anything:unknown'));self.assertFalse(a.permitted('', 'classify:page.view'))
 def test_manager_view_export_only(self):
  token,_=self.add()
  self.assertTrue(a.permitted(token,'classify:page.view'));self.assertTrue(a.permitted(token,'classify:data.export_excel'))
  for p in ['classify:data.modify','classify:data.import','settings:page.view','upload:page.view','admin.manage']:
   self.assertFalse(a.permitted(token,p),p)
 def test_crm_no_administration_or_settings(self):
  token,_=self.add('crm','CRM')
  self.assertTrue(a.permitted(token,'classify:data.modify'));self.assertTrue(a.permitted(token,'upload:data.import'));self.assertFalse(a.permitted(token,'admin.manage'));self.assertFalse(a.permitted(token,'settings:page.view'))
 def test_override_deny_precedes_role(self):
  token,uid=self.add();a.save_overrides(self.admin,uid,{'classify:data.export_excel':False})
  self.assertFalse(a.permitted(token,'classify:data.export_excel'));self.assertTrue(a.permitted(token,'classify:page.view'))
 def test_override_grant_and_inherit(self):
  token,uid=self.add();a.save_overrides(self.admin,uid,{'classify:data.modify':True})
  self.assertTrue(a.permitted(token,'classify:data.modify'));a.save_overrides(self.admin,uid,{})
  self.assertFalse(a.permitted(token,'classify:data.modify'))
 def test_page_deny_blocks_export_even_with_explicit_grant(self):
  token,uid=self.add();a.save_overrides(self.admin,uid,{'classify:page.view':False,'classify:data.export_excel':True})
  self.assertFalse(a.permitted(token,'classify:data.export_excel'))
 def test_ordinary_user_cannot_call_admin_service_directly(self):
  token,uid=self.add()
  operations=[lambda:a.users(token),lambda:a.audit_rows(token),lambda:a.create_user(token,'hacker','Temporary!12345','Admin'),lambda:a.save_role(token,'hacker',PERMISSIONS),lambda:a.update_user(token,uid,'Admin',True),lambda:a.save_overrides(token,uid,{'admin.manage':True}),lambda:a.reset_password(token,1,'Temporary!12345')]
  for op in operations:
   with self.assertRaises(PermissionError):op()
 def test_deactivation_revokes_every_session(self):
  token,uid=self.add();second=a.login('manager','Permanent!12345')[0];a.update_user(self.admin,uid,'Manager',False)
  self.assertIsNone(a.resolve_session(token));self.assertIsNone(a.resolve_session(second));self.assertIsNone(a.login('manager','Permanent!12345')[0])
 def test_role_change_revokes_sessions(self):
  token,uid=self.add();a.update_user(self.admin,uid,'CRM',True);self.assertIsNone(a.resolve_session(token))
 def test_reset_revokes_and_requires_password_change(self):
  token,uid=self.add();a.reset_password(self.admin,uid,'NewTemporary!12345');self.assertIsNone(a.resolve_session(token));new=a.login('manager','NewTemporary!12345')[0];self.assertTrue(a.resolve_session(new)['must_change']);self.assertFalse(a.permitted(new,'classify:page.view'))
 def test_logout(self):
  token,_=self.add();a.logout(token);self.assertIsNone(a.resolve_session(token));self.assertFalse(a.permitted(token,'classify:page.view'))
 def test_session_expiry_and_idle(self):
  token,_=self.add()
  with store.database() as c:c.execute('UPDATE sessions SET expires=? WHERE digest=?',(time.time()-1,a.token_digest(token)))
  self.assertIsNone(a.resolve_session(token))
  token=a.login('manager','Permanent!12345')[0]
  with store.database() as c:c.execute('UPDATE sessions SET last_seen=? WHERE digest=?',(time.time()-1801,a.token_digest(token)))
  self.assertIsNone(a.resolve_session(token))
 def test_no_raw_token_in_database(self):
  token,_=self.add()
  with store.database() as c:digests=[r[0] for r in c.execute('SELECT digest FROM sessions')]
  self.assertNotIn(token,digests);self.assertIn(a.token_digest(token),digests)
 def test_two_users_and_sessions_independent(self):
  t1,u1=self.add('manager1');t2,u2=self.add('manager2');a.save_overrides(self.admin,u1,{'classify:data.export_excel':False})
  self.assertFalse(a.permitted(t1,'classify:data.export_excel'));self.assertTrue(a.permitted(t2,'classify:data.export_excel'));a.logout(t1);self.assertIsNotNone(a.resolve_session(t2))
 def test_custom_roles(self):
  a.save_role(self.admin,'Viewer',{'classify:page.view'});token,_=self.add('viewer','Viewer')
  self.assertTrue(a.permitted(token,'classify:page.view'));self.assertFalse(a.permitted(token,'classify:data.export_excel'))
 def test_role_changes_immediate(self):
  token,_=self.add();a.save_role(self.admin,'Manager',{'classify:page.view'});self.assertFalse(a.permitted(token,'classify:data.export_excel'))
 def test_admin_recovery_protection(self):
  with self.assertRaises(ValueError):a.update_user(self.admin,1,'Manager',True)
  with self.assertRaises(ValueError):a.update_user(self.admin,1,'Admin',False)
  with self.assertRaises(ValueError):a.save_role(self.admin,'Admin',set())
  with self.assertRaises(ValueError):a.save_overrides(self.admin,1,{'admin.manage':False})
 def test_audit_without_secrets(self):
  a.login('admin','wrong-secret');rows=a.audit_rows(self.admin);encoded=json.dumps(rows)
  self.assertNotIn('wrong-secret',encoded);self.assertNotIn(self.admin,encoded);self.assertNotIn('Permanent!12345',encoded)
  self.assertIn('login_failed',encoded)
 def test_no_pdf_permission(self):self.assertFalse(any('pdf' in p for p in PERMISSIONS))
 def test_secure_download_checks_before_exposing_bytes(self):
  import secure_downloads
  target=Mock()
  with patch('access_control.can',return_value=False):
   self.assertFalse(secure_downloads.download_button(target,'Export',b'confidential'))
   target.button.assert_not_called()
 def test_secure_download_rechecks_on_click(self):
  import secure_downloads
  target=Mock();target.button.return_value=True
  with patch('access_control.can',return_value=True),patch('access_control.require',side_effect=PermissionError),patch('streamlit.components.v1.html') as component:
   with self.assertRaises(PermissionError):secure_downloads.download_button(target,'Export',b'confidential')
   component.assert_not_called()
 def test_download_has_no_public_media_route(self):
  import secure_downloads
  target=Mock();target.button.return_value=True
  with patch('access_control.can',return_value=True),patch('access_control.require'),patch('streamlit.components.v1.html') as component:
   secure_downloads.download_button(target,'Export',b'workbook-original-bytes',file_name='report.xlsx')
   payload=component.call_args.args[0];self.assertIn('d29ya2Jvb2stb3JpZ2luYWwtYnl0ZXM=',payload);self.assertNotIn('/media/',payload)
 def test_rollback_on_invalid_role_update(self):
  with self.assertRaises(ValueError):a.save_role(self.admin,'Bad',{'missing:permission'})
  self.assertNotIn('Bad',a.roles(self.admin))

if __name__=='__main__':unittest.main()
