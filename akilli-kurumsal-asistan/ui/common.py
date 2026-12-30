import os
import streamlit as st
from core.security import safe_html

_APP_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_KVKK_PATH = os.path.join(_APP_ROOT, "docs", "KVKK_AYDINLATMA_TASLAGI.md")
_KVKK_FALLBACK = (
    "Bu sisteme yüklediğiniz hata metinleri ve görseller, çözüm üretmek amacıyla yapay zeka servisine "
    "(Google Gemini; yurt dışı aktarım içerir) iletilebilir. Kişisel verilerinizi yüklemeden önce gizleyiniz."
)

_ALLOWED_TONES = ("guide", "ai", "err", "warn", "info", "neutral")


def flash(kind: str, message: str, scope: str = "global"):
    """Bir sonraki çalıştırmada ilgili sekmede/alanda gösterilecek tek seferlik bildirim bırakır."""
    st.session_state[f"_flash_{scope}"] = (kind, message)


def show_flash(scope: str = "global"):
    item = st.session_state.pop(f"_flash_{scope}", None)
    if item:
        kind, msg = item
        getattr(st, kind if kind in ("success", "warning", "error", "info") else "info")(msg)


def load_kvkk_text() -> str:
    try:
        with open(_KVKK_PATH, "r", encoding="utf-8") as f:
            return f.read()
    except OSError:
        return _KVKK_FALLBACK


def badge(label: str, tone: str = "neutral") -> str:
    """Tema duyarlı, XSS güvenli satır içi rozet HTML'i döner."""
    cls = tone if tone in _ALLOWED_TONES else "neutral"
    return f'<span class="badge badge-{cls}">{safe_html(label)}</span>'


def guide_ref_badge(ref_text: str, is_fallback: bool = False, no_match: bool = False) -> str:
    """Kılavuz kaynağına göre renkli rozet üretir (resmi kılavuz / genel YZ / eşleşme yok)."""
    raw = (ref_text or "").strip() or "Kaynak Belirtilmedi"
    low = raw.lower()
    if no_match or "eşleşme bulunamadı" in low or "bulunamadi" in low:
        return badge(f"⚠ {raw}", "err")
    if "genel yapay zeka" in low or "kılavuzunda yok" in low:
        return badge(f"✨ {raw}", "ai")
    if is_fallback:
        return badge(f"📄 {raw}", "warn")
    return badge(f"📘 {raw}", "guide")


def section_heading(title: str, subtitle: str = ""):
    sub_html = f'<p class="sec-head-sub">{safe_html(subtitle)}</p>' if subtitle else ""
    st.markdown(
        f'<div class="sec-head"><p class="sec-head-title">{safe_html(title)}</p>{sub_html}</div>',
        unsafe_allow_html=True,
    )


def empty_state(icon: str, title: str, description: str):
    st.markdown(
        f"""
        <div class="empty-state">
            <div class="empty-state-icon">{safe_html(icon)}</div>
            <div class="empty-state-title">{safe_html(title)}</div>
            <p class="empty-state-desc">{safe_html(description)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def card(title: str, body_html: str):
    """body_html çağıran tarafından safe_html ile temizlenmiş olmalıdır."""
    st.markdown(
        f'<div class="clean-card"><h4>{safe_html(title)}</h4>{body_html}</div>',
        unsafe_allow_html=True,
    )
