"""Central registry and server-side checks for existing modules/actions."""
import functools
PAGES={
 'upload':('استيراد بيانات الزيارات',{'page.view','data.import','data.modify'}),
 'classify':('تصنيف العملاء',{'page.view','data.export_excel','data.import','data.modify'}),
 'analytics':('تحليلات العملاء',{'page.view','data.export_excel'}),
 'reps':('أداء المندوبين',{'page.view','data.export_excel'}),
 'executive':('لوحة التحكم التنفيذية',{'page.view','data.export_excel'}),
 'followup':('خطة المتابعة',{'page.view','data.export_excel'}),
 'competitors':('المنافسون',{'page.view','data.export_excel'}),
 'customer360':('عميل 360',{'page.view','data.export_excel'}),
 'quality':('جودة البيانات والمحرك',{'page.view','data.export_excel','data.modify'}),
 'settings':('الإعدادات',{'page.view','data.modify'})}
PERMISSIONS={f'{p}:{a}' for p,(_,actions) in PAGES.items() for a in actions}|{'admin.manage'}
DEFAULT_ROLES={
 'Admin':PERMISSIONS,
 'CRM':{p for p in PERMISSIONS if p.split(':')[0] in {'upload','classify','analytics','reps','followup','competitors','customer360'}},
 'Manager':{p for p in PERMISSIONS if p.split(':')[0] in {'classify','analytics','reps','executive','followup','competitors','customer360'} and (p.endswith(':page.view') or p.endswith(':data.export_excel'))}}

def current_token():
    import streamlit as st
    return st.session_state.get('_auth_token','')
def principal():
    from auth_service import resolve_session
    return resolve_session(current_token())
def can(permission,page=None):
    import auth_store
    if not auth_store.enabled():return True
    from auth_service import permitted
    if permission=='admin.manage':return permitted(current_token(),permission)
    if ':' not in permission:
        import streamlit as st
        page=page or st.session_state.get('_auth_page','')
        permission=f'{page}:{permission}'
    return permitted(current_token(),permission)
def require(permission,page=None):
    if not can(permission,page):
        from auth_service import record_denial
        record_denial(current_token(),permission,page)
        raise PermissionError('Access denied / لا توجد صلاحية لتنفيذ هذه العملية')
def guarded(function,permission=None,admin=False):
    @functools.wraps(function)
    def invoke(*args,**kwargs):
        if admin:require('admin.manage')
        if permission:require(permission)
        return function(*args,**kwargs)
    return invoke

def wrap_business_functions(namespace):
    # Only functions imported into this app, not a process-global monkeypatch.
    admin={'save_config','set_data_dir','save_custom_rules','save_name_merges','save_rep_merges','save_gov_merges','set_auto_dedup','clear_overrides','clear_all_data','remove_duplicate_visits','restore_removed_duplicates'}
    for name in admin:
        namespace[name]=guarded(namespace[name],'data.modify',admin=True)
    for name in ['save_session']:
        namespace[name]=guarded(namespace[name],'data.modify')
    original=namespace['import_overrides']
    @functools.wraps(original)
    def import_approved(*a,**k):
        require('data.import');require('data.modify');return original(*a,**k)
    namespace['import_overrides']=import_approved
