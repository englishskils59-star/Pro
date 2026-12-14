"""Branded login portal with server-only session credentials."""
from pathlib import Path
import secrets,time
import streamlit as st
import streamlit.components.v1 as components
import auth_store,auth_service
from localization import language,language_switcher,document_locale
login_component=components.declare_component('wdi_secure_login',path=str(Path(__file__).parent/'static/auth_login'))
def text(ar,en):return en if language()=='en' else ar

def clear_session():
    lang=st.session_state.get('_ui_language','ar')
    for key in list(st.session_state.keys()):del st.session_state[key]
    st.session_state['_ui_language']=lang

def _change_password(token):
    from branding import sidebar_brand
    st.title(text('تغيير كلمة المرور','Change your password'))
    language_switcher();document_locale()
    st.info(text('لأمان حسابك، غيّر كلمة المرور المؤقتة قبل الدخول. كلمة المرور الجديدة 12 حرفًا على الأقل.','For your account security, replace your temporary password before continuing. Use at least 12 characters.'))
    with st.form('auth_password_change'):
        old=st.text_input(text('كلمة المرور الحالية','Current password'),type='password',key='auth_change_old')
        new=st.text_input(text('كلمة المرور الجديدة','New password'),type='password',key='auth_change_new')
        confirm=st.text_input(text('تأكيد كلمة المرور','Confirm password'),type='password',key='auth_change_confirm')
        submit=st.form_submit_button(text('حفظ كلمة المرور','Save password'))
    if submit:
        try:
            if new!=confirm:raise ValueError('password_mismatch')
            auth_service.change_password(token,old,new)
            clear_session();st.session_state['_auth_password_changed']=True;st.rerun()
        except (ValueError,PermissionError) as e:
            messages={'password_policy':('استخدم كلمة مرور بين 12 و256 حرفًا.','Use a password between 12 and 256 characters.'),'password_mismatch':('كلمتا المرور غير متطابقتين.','Passwords do not match.'),'current_password_wrong':('كلمة المرور الحالية غير صحيحة.','Current password is incorrect.'),'password_must_differ':('اختر كلمة مرور مختلفة عن المؤقتة.','Choose a password different from the temporary password.')}
            st.error(text(*messages.get(str(e),('انتهت الجلسة. سجّل الدخول مجددًا.','Session expired. Please sign in again.'))))
    if st.button(text('تسجيل الخروج','Sign out'),key='auth_change_logout'):
        auth_service.logout(token);clear_session();st.rerun()
    st.stop()

def authenticate():
    if not auth_store.enabled():return
    token=st.session_state.get('_auth_token','')
    user=auth_service.resolve_session(token,touch=True)
    if user:
        if user['must_change']:_change_password(token)
        st.session_state['_auth_user']=user
        return user
    if token:clear_session()
    st.markdown('<style>[data-testid="stHeader"],[data-testid="stSidebar"]{display:none!important}.block-container{padding:0!important;max-width:none!important}.stApp{background:#0c1116}</style>',unsafe_allow_html=True)
    if st.session_state.pop('_auth_password_changed',False):st.success(text('تم تغيير كلمة المرور. سجّل الدخول بكلمة المرور الجديدة.','Password updated. Sign in with your new password.'))
    nonce=st.session_state.setdefault('_auth_login_nonce',secrets.token_urlsafe(24))
    result=login_component(nonce=nonce,error=st.session_state.get('_auth_login_error',False),default=None,key='auth_login_widget')
    if isinstance(result,dict) and result.get('nonce')==nonce and result.get('event_id')!=st.session_state.get('_auth_last_event'):
        st.session_state['_auth_last_event']=result.get('event_id')
        if result.get('language') in ('ar','en'):st.session_state['_ui_language']=result['language']
        if result.get('action')=='login':
            token,error=auth_service.login(result.get('username',''),result.get('password',''))
            if token:
                clear_session();st.session_state['_auth_token']=token;st.rerun()
            else:
                st.session_state['_auth_login_error']=True;st.rerun()
    st.stop()

@st.fragment(run_every='30s')
def session_watch():
    from access_control import can
    page=st.session_state.get('_auth_page')
    if auth_store.enabled() and page and not can('admin.manage' if page=='admin' else 'page.view',None if page=='admin' else page):
        st.rerun(scope='app')
    if auth_store.enabled() and not auth_service.resolve_session(st.session_state.get('_auth_token','')):
        clear_session();st.rerun(scope='app')

def account_sidebar():
    if not auth_store.enabled():return
    u=auth_service.resolve_session(st.session_state.get('_auth_token',''))
    if not u:st.rerun()
    with st.sidebar:
        st.caption(f"{u['username']} · {u['role']}")
        if st.button(text('تسجيل الخروج','Sign out'),key='auth_logout'):
            auth_service.logout(st.session_state['_auth_token']);clear_session();st.rerun()
