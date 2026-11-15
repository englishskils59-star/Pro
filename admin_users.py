"""Administration UI. Every service operation revalidates Admin server-side."""
import sqlite3,datetime
import streamlit as st
import auth_service as service
from access_control import require,current_token,PAGES,PERMISSIONS
from auth_ui import text

def message(error):
    messages={
      'password_policy':('كلمة المرور يجب أن تكون من 12 إلى 256 حرفًا.','Password must contain 12–256 characters.'),
      'username_policy':('اسم المستخدم 3–64 حرفًا إنجليزيًا أو رقمًا أو . _ @ -','Username: 3–64 letters, numbers, or . _ @ -'),
      'last_admin':('لا يمكن تعطيل أو تغيير دور آخر Admin فعال.','The last active Admin cannot be disabled or demoted.'),
      'admin_overrides_protected':('حسابات Admin تحتفظ بصلاحيات الإدارة. استخدم دورًا مخصصًا للوصول المحدود.','Admin accounts retain administration permissions. Use a custom role for restricted access.'),
      'admin_role_protected':('دور Admin محمي للحفاظ على إمكانية إدارة النظام.','The Admin role is protected to retain system administration access.')}
    return text(*messages.get(str(error),('تعذر تنفيذ العملية. تحقق من القيم أو أن اسم الحساب غير مكرر.','Unable to complete the action. Check values or a duplicate username.')))

def role_matrix(inherited,prefix):
    selected=set()
    titles=[text('الصفحة','Page'),text('عرض','View'),text('Excel','Excel'),text('استيراد','Import'),text('تعديل وحفظ','Modify / save')]
    actions=['page.view','data.export_excel','data.import','data.modify']
    for col,title in zip(st.columns([3,1,1,1,1]),titles):col.markdown('**'+title+'**')
    from localization import tr
    for pid,(label,available) in PAGES.items():
        cols=st.columns([3,1,1,1,1]);cols[0].write(tr(label))
        for col,action in zip(cols[1:],actions):
            perm=f'{pid}:{action}'
            if action in available:
                if col.checkbox(action,value=perm in inherited,key=f'{prefix}:{perm}',label_visibility='collapsed'):selected.add(perm)
            else:col.caption('—')
    st.caption(text('— الوظيفة غير موجودة في هذه الصفحة. لا يوجد تصدير PDF حاليًا. الاستيراد يتطلب أيضًا تعديلًا وحفظًا.','— Function not present on this page. No PDF export exists. Import also requires modify/save permission.'))
    return selected

def render_admin():
    require('admin.manage');token=current_token()
    st.title(text('إدارة المستخدمين والصلاحيات','Users & permissions'))
    st.caption(text('حسابات مركزية · بيانات أعمال مشتركة · جلسات مستقلة','Central accounts · Shared business data · Independent sessions'))
    all_users=service.users(token);all_roles=service.roles(token)
    tabs=st.tabs([text('الحسابات','Accounts'),text('الأدوار ومصفوفة الصلاحيات','Roles & permission matrix'),text('تجاوزات المستخدم','User overrides'),text('سجل التدقيق','Audit log')],key='auth_admin_tabs')
    with tabs[0]:
        st.dataframe([{text('الحساب','Account'):u['username'],text('الدور','Role'):u['role'],text('نشط','Active'):bool(u['active']),text('تغيير كلمة المرور مطلوب','Password change required'):bool(u['must_change'])} for u in all_users],hide_index=True,use_container_width=True)
        with st.expander(text('إضافة حساب','Create account')):
            with st.form('admin_create_user',clear_on_submit=True):
                username=st.text_input(text('اسم المستخدم','Username'),key='auth_create_username');password=st.text_input(text('كلمة مرور مؤقتة','Temporary password'),type='password',key='auth_create_password');role=st.selectbox(text('الدور','Role'),all_roles,key='auth_create_role')
                if st.form_submit_button(text('إنشاء الحساب','Create account')):
                    try:service.create_user(token,username,password,role);st.success(text('تم الإنشاء. تغيير كلمة المرور مطلوب عند أول دخول.','Created. Password change is required on first login.'));st.rerun()
                    except (ValueError,PermissionError,sqlite3.IntegrityError) as e:st.error(message(e))
        if all_users:
            uid=st.selectbox(text('اختر الحساب','Select account'),[u['id'] for u in all_users],format_func=lambda i:next(u['username'] for u in all_users if u['id']==i),key='admin_edit_uid')
            u=next(u for u in all_users if u['id']==uid)
            with st.form(f'admin_update_{uid}'):
                role=st.selectbox(text('الدور الجديد','Role'),all_roles,index=all_roles.index(u['role']),key=f'auth_edit_role_{uid}')
                active=st.checkbox(text('الحساب فعال','Account enabled'),value=bool(u['active']),key=f'auth_edit_active_{uid}')
                st.caption(text('تغيير الدور أو تعطيل الحساب يُنهي جميع جلساته الحالية.','Changing a role or disabling an account revokes all its current sessions.'))
                if st.form_submit_button(text('حفظ الحساب','Save account')):
                    try:service.update_user(token,uid,role,active);st.rerun()
                    except (ValueError,PermissionError) as e:st.error(message(e))
            with st.form(f'admin_reset_{uid}',clear_on_submit=True):
                password=st.text_input(text('كلمة مرور مؤقتة جديدة','New temporary password'),type='password',key=f'auth_reset_password_{uid}')
                if st.form_submit_button(text('إعادة تعيين كلمة المرور وإلغاء الجلسات','Reset password and revoke sessions')):
                    try:service.reset_password(token,uid,password);st.success(text('تمت إعادة التعيين وإلغاء الجلسات.','Password reset and sessions revoked.'))
                    except (ValueError,PermissionError) as e:st.error(message(e))
    with tabs[1]:
        role=st.selectbox(text('الدور المطلوب تعديله','Role to edit'),all_roles+[text('دور جديد','New role')],key='role_edit_select')
        new_role=role not in all_roles
        if new_role:role=st.text_input(text('اسم الدور المخصص','Custom role name'),key='custom_role_name')
        inherited,_=service.get_permission_rows(token,role=role)
        if role=='Admin':st.info(text('Admin محمي ويحتفظ بكامل الصلاحيات. يمكنك إنشاء دور مخصص بأذونات أقل.','Admin is protected and retains full permissions. Create a custom role for limited permissions.'))
        else:
            with st.form(f'role_matrix_{role}'):
                permissions=role_matrix(inherited,'role:'+role)
                if st.form_submit_button(text('حفظ صلاحيات الدور','Save role permissions')):
                    try:service.save_role(token,role,permissions);st.rerun()
                    except (ValueError,PermissionError) as e:st.error(message(e))
    with tabs[2]:
        if all_users:
            uid=st.selectbox(text('حساب التجاوزات','Account overrides'),[u['id'] for u in all_users],format_func=lambda i:next(u['username'] for u in all_users if u['id']==i),key='override_select_uid')
            u=next(u for u in all_users if u['id']==uid);inherited,overrides=service.get_permission_rows(token,uid=uid)
            st.info(text('المنع أو المنح الفردي يتقدم على الدور. عرض الصفحة شرط لكل عملية. لا يُقسّم ذلك بيانات العملاء.','User overrides take precedence over the role. Page access is required for every action. Customer data is not partitioned.'))
            if u['role']=='Admin':st.caption(text('لا توجد تجاوزات لحساب Admin المحمي.','Protected Admin accounts do not have overrides.'))
            else:
                from localization import tr
                values={}
                with st.form(f'override_matrix_{uid}'):
                    for pid,(label,actions) in PAGES.items():
                        st.markdown('**'+tr(label)+'**')
                        cols=st.columns(len(actions))
                        for col,action in zip(cols,[a for a in ['page.view','data.modify','data.import','data.export_excel'] if a in actions]):
                            perm=f'{pid}:{action}';v=overrides.get(perm);v=None if v is None else bool(v)
                            labels={'page.view':text('عرض','View'),'data.export_excel':text('Excel','Excel'),'data.import':text('استيراد','Import'),'data.modify':text('تعديل وحفظ','Modify / save')}
                            val=col.selectbox(labels[action],[None,True,False],index=[None,True,False].index(v),format_func=lambda x:text('وراثة من الدور','Inherit role') if x is None else text('منح صريح','Explicit allow') if x else text('منع صريح','Explicit deny'),key=f'override:{uid}:{perm}')
                            values[perm]=val
                            effective=(perm in inherited if val is None else val)
                            view=f'{pid}:page.view';view_value=values.get(view,overrides.get(view));view_allowed=(view in inherited if view_value is None else view_value)
                            if action=='data.import':
                                modify=f'{pid}:data.modify';mv=values.get(modify,overrides.get(modify));effective=effective and (modify in inherited if mv is None else mv)
                            col.caption(('✓ '+text('مسموح فعليًا','Effectively allowed')) if effective and view_allowed else ('— '+text('غير مسموح فعليًا','Effectively denied')))
                    if st.form_submit_button(text('حفظ تجاوزات المستخدم','Save user overrides')):
                        try:service.save_overrides(token,uid,values);st.rerun()
                        except (ValueError,PermissionError) as e:st.error(message(e))
    with tabs[3]:
        logs=service.audit_rows(token)
        for r in logs:r['at']=datetime.datetime.fromtimestamp(r['at'],datetime.timezone.utc).isoformat()
        st.caption(text('آخر 500 حدث، دون كلمات مرور أو رموز جلسات. التوقيت UTC.','Latest 500 events, without passwords or session tokens. Times are UTC.'))
        if logs:
            # Translate owned column names/event labels only; stored records remain unchanged.
            event_names={'verification_accounts_removed':('إزالة حسابات التحقق','Verification accounts removed'),'bootstrap':('تهيئة المسؤول','Administrator setup'),'login_success':('دخول ناجح','Successful sign-in'),'login_failed':('فشل الدخول','Failed sign-in'),'login_throttled':('تقييد المحاولات','Sign-in rate limited'),'logout':('خروج','Sign-out'),'password_changed':('تغيير كلمة المرور','Password changed'),'user_created':('إنشاء حساب','Account created'),'user_updated':('تحديث حساب','Account updated'),'password_reset':('إعادة تعيين كلمة المرور','Password reset'),'overrides_updated':('تعديل التجاوزات','Overrides updated'),'role_updated':('تعديل دور','Role updated'),'denied':('رفض وصول','Access denied')}
            shown=[{text('التوقيت UTC','Time UTC'):r['at'],text('المسؤول أو المستخدم','Actor'):r['actor'],text('الحدث','Event'):text(*event_names.get(r['event'],(r['event'],r['event']))),text('الحساب أو الصفحة','Target'):r['target'],text('التفاصيل','Details'):r['details']} for r in logs]
            st.dataframe(shown,use_container_width=True,hide_index=True)
