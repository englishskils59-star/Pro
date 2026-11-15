"""Presentation-only portal preview. No authentication or business-data access."""
from pathlib import Path
import base64
from branding import mark_svg_animated, MOTION_CSS

def render_portal_preview():
    import streamlit as st
    import streamlit.components.v1 as components
    root=Path(__file__).parent
    html=(root/'static/portal/index.html').read_text(encoding='utf-8')
    for key,name in [('__AR_FONT__','ibmplex-400-arabic.woff2'),('__EN_FONT__','ibmplex-400-latin.woff2')]:
        html=html.replace(key,base64.b64encode((root/'static/fonts'/name).read_bytes()).decode())
    html=html.replace('__LOGO__',mark_svg_animated(46,stops=True)).replace('__MOTION__',MOTION_CSS.split('/*')[0])
    st.markdown('<style>[data-testid="stHeader"], [data-testid="stSidebar"]{display:none!important}.block-container{padding:0!important;max-width:none!important}.stApp{background:#0c1116}</style>',unsafe_allow_html=True)
    components.html(html,height=1250,scrolling=True)
