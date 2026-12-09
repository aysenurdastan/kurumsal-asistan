import os
import streamlit as st
from core.security import safe_html

_KVKK_PATH = os.path.join("docs", "KVKK_AYDINLATMA_TASLAGI.md")
_KVKK_FALLBACK = (
    "Bu sisteme yüklediğiniz hata metinleri ve görseller, çözüm üretmek amacıyla yapay zeka servisine "
    "(Google Gemini; yurt dışı aktarım içerir) iletilebilir. Kişisel verilerinizi yüklemeden önce gizleyiniz."
)


def flash(kind: str, message: str):
    """Bir sonraki çalıştırmada gösterilecek tek seferlik bildirim bırakır (kind: success|warning|error|info)."""
    st.session_state["_flash"] = (kind, message)


def show_flash():
    item = st.session_state.pop("_flash", None)
    if item:
        kind, msg = item
        getattr(st, kind if kind in ("success", "warning", "error", "info") else "info")(msg)


def load_kvkk_text() -> str:
    try:
        with open(_KVKK_PATH, "r", encoding="utf-8") as f:
            return f.read()
    except OSError:
        return _KVKK_FALLBACK


def card(title: str, body_html: str):
    """body_html çağıran tarafından safe_html ile temizlenmiş olmalıdır."""
    st.markdown(
        f'<div class="clean-card"><h4 style="margin-top:0; color:#136F63;">{safe_html(title)}</h4>{body_html}</div>',
        unsafe_allow_html=True,
    )
