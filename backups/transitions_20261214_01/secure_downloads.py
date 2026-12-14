"""Send exports only over the authenticated Streamlit session.

No media URL or HTTP download endpoint is created. An export is delivered once
its authorized button is pressed. Already received bytes cannot be recalled.
"""
import base64,json,html

def download_button(target,label,data,file_name=None,mime=None,key=None,**kwargs):
    from access_control import can,require
    import streamlit.components.v1 as components
    if not can('data.export_excel'):return False
    # Use the existing container and translated label. Check again at click time.
    clicked=target.button(label,key=key,disabled=kwargs.get('disabled',False),
                          use_container_width=kwargs.get('use_container_width',False),help=kwargs.get('help'))
    if clicked:
        require('data.export_excel')
        if callable(data):data=data()
        if hasattr(data,'getvalue'):data=data.getvalue()
        elif hasattr(data,'read'):data=data.read()
        if isinstance(data,str):data=data.encode('utf-8')
        if not isinstance(data,(bytes,bytearray)):raise TypeError('Unsupported export payload')
        payload=base64.b64encode(data).decode()
        name=str(file_name or 'report.xlsx');kind=mime or 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        # JSON values are encoded and cannot inject a closing script tag.
        name_js=json.dumps(name).replace('<','\\u003c');mime_js=json.dumps(kind).replace('<','\\u003c')
        components.html('<!doctype html><meta charset="utf-8"><body><script>'+f'const raw=atob("{payload}");const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([Uint8Array.from(raw,c=>c.charCodeAt(0))],{{type:{mime_js}}}));a.download={name_js};document.body.append(a);a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);'+'</script>',height=0)
    return clicked
