"""Modern kurumsal arayüz teması (Açık / Koyu mod), yüksek kontrast ve dengeli tipografi."""
import streamlit as st

APP_TITLE = "Kurumsal Destek Portalı"
APP_SUBTITLE = "Akıllı BT & Operasyonel Arıza Çözüm Merkezi"

_LIGHT = {
    "bg": "#F4F6FA",
    "surface": "#FFFFFF",
    "surface_alt": "#EEF2F7",
    "surface_tint": "#EFF6FF",
    "border": "#D5DCE6",
    "border_soft": "#E5EAF1",
    "text": "#0F172A",
    "text_muted": "#475569",
    "placeholder": "#64748B",
    "primary": "#2563EB",
    "primary_hover": "#1D4ED8",
    "accent": "#1E40AF",
    "hero_grad": "linear-gradient(135deg, #0F172A 0%, #1E3A8A 58%, #2563EB 100%)",
    "logo_grad": "linear-gradient(135deg, #1E3A8A 0%, #2563EB 100%)",
    "code_bg": "#EEF2F7",
    "code_text": "#1E3A8A",
    "shadow": "0 1px 3px rgba(15, 23, 42, 0.05), 0 4px 12px rgba(15, 23, 42, 0.03)",
    "input_bg": "#FFFFFF",
    "tab_bg": "#E9EEF5",
    "tab_active_bg": "#FFFFFF",
    "hover_bg": "#E8F0FE",
    "control_border": "#64748B",
    "strip_bg": "#EEF2F7",
    "strip_border": "#D5DCE6",
    "scrollbar_thumb": "#B8C4D4",
    # Uyarı kutuları
    "alert_info_bg": "#EFF6FF",
    "alert_info_border": "#93C5FD",
    "alert_info_icon": "#2563EB",
    "alert_warn_bg": "#FFFBEB",
    "alert_warn_border": "#FCD34D",
    "alert_warn_icon": "#D97706",
    "alert_ok_bg": "#ECFDF5",
    "alert_ok_border": "#6EE7B7",
    "alert_ok_icon": "#059669",
    "alert_err_bg": "#FEF2F2",
    "alert_err_border": "#FCA5A5",
    "alert_err_icon": "#DC2626",
    # Durum / kılavuz rozetleri
    "badge_guide_bg": "#DCFCE7",
    "badge_guide_fg": "#166534",
    "badge_guide_bd": "#86EFAC",
    "badge_ai_bg": "#FEF3C7",
    "badge_ai_fg": "#92400E",
    "badge_ai_bd": "#FCD34D",
    "badge_err_bg": "#FEE2E2",
    "badge_err_fg": "#991B1B",
    "badge_err_bd": "#FCA5A5",
    "badge_info_bg": "#DBEAFE",
    "badge_info_fg": "#1E40AF",
    "badge_info_bd": "#93C5FD",
    "badge_neutral_bg": "#E2E8F0",
    "badge_neutral_fg": "#334155",
    "badge_neutral_bd": "#CBD5E1",
}

_DARK = {
    "bg": "#0B1120",
    "surface": "#111B2E",
    "surface_alt": "#1A2640",
    "surface_tint": "#172554",
    "border": "#2B3B57",
    "border_soft": "#202E47",
    "text": "#CBD5E1",
    "text_muted": "#94A3B8",
    "placeholder": "#64748B",
    "primary": "#3B82F6",
    "primary_hover": "#2563EB",
    "accent": "#93C5FD",
    "hero_grad": "linear-gradient(135deg, #0F172A 0%, #1E3A8A 58%, #2563EB 100%)",
    "logo_grad": "linear-gradient(135deg, #1D4ED8 0%, #3B82F6 100%)",
    "code_bg": "#0D1627",
    "code_text": "#93C5FD",
    "shadow": "0 4px 16px rgba(0, 0, 0, 0.35)",
    "input_bg": "#0D1627",
    "tab_bg": "#111B2E",
    "tab_active_bg": "#2563EB",
    "hover_bg": "#22324F",
    "control_border": "#64748B",
    "strip_bg": "#111B2E",
    "strip_border": "#2B3B57",
    "scrollbar_thumb": "#334155",
    # Uyarı kutuları
    "alert_info_bg": "#132347",
    "alert_info_border": "#2563EB",
    "alert_info_icon": "#60A5FA",
    "alert_warn_bg": "#362208",
    "alert_warn_border": "#D97706",
    "alert_warn_icon": "#FBBF24",
    "alert_ok_bg": "#0A2E20",
    "alert_ok_border": "#059669",
    "alert_ok_icon": "#34D399",
    "alert_err_bg": "#381216",
    "alert_err_border": "#DC2626",
    "alert_err_icon": "#F87171",
    # Durum / kılavuz rozetleri
    "badge_guide_bg": "#0A2E20",
    "badge_guide_fg": "#6EE7B7",
    "badge_guide_bd": "#047857",
    "badge_ai_bg": "#3A2508",
    "badge_ai_fg": "#FCD34D",
    "badge_ai_bd": "#B45309",
    "badge_err_bg": "#3F1216",
    "badge_err_fg": "#FCA5A5",
    "badge_err_bd": "#B91C1C",
    "badge_info_bg": "#15284E",
    "badge_info_fg": "#93C5FD",
    "badge_info_bd": "#1D4ED8",
    "badge_neutral_bg": "#1E293B",
    "badge_neutral_fg": "#CBD5E1",
    "badge_neutral_bd": "#334155",
}


def is_dark_mode() -> bool:
    if "dark_mode" not in st.session_state:
        st.session_state["dark_mode"] = st.query_params.get("theme") == "dark"
    return bool(st.session_state.get("dark_mode", False))


def render_theme_toggle(key: str = "dark_mode_toggle") -> bool:
    """Açık/Koyu tema geçiş anahtarını çizer ve değişikliği anında uygular."""
    cur = is_dark_mode()
    label = "🌙 Koyu" if not cur else "☀️ Açık"
    help_text = "Açık temaya geç" if cur else "Koyu temaya geç"
    val = st.toggle(label, value=cur, key=key, help=help_text)
    if bool(val) != cur:
        st.session_state["dark_mode"] = bool(val)
        st.query_params["theme"] = "dark" if bool(val) else "light"
        st.rerun()
    return is_dark_mode()


def plotly_theme() -> dict:
    """Aktif temaya uygun Plotly grafik ayarlarını döner."""
    dark = is_dark_mode()
    return {
        "template": "plotly_dark" if dark else "plotly_white",
        "paper_bgcolor": "rgba(0,0,0,0)",
        "plot_bgcolor": "rgba(0,0,0,0)",
        "font": {"color": "#F1F5F9" if dark else "#0F172A", "size": 13, "family": "Inter, Segoe UI, sans-serif"},
        "palette": ["#60A5FA", "#38BDF8", "#34D399", "#FBBF24", "#A78BFA"] if dark else [
            "#2563EB", "#0284C7", "#059669", "#D97706", "#6366F1"
        ],
    }


def inject_theme_css():
    """Aktif tema CSS'ini her iki modda yüksek kontrast ve sade hiyerarşiyle uygular."""
    dark = is_dark_mode()
    p = _DARK if dark else _LIGHT
    tab_active_text = "#FFFFFF" if dark else p["primary"]
    color_scheme = "dark" if dark else "light"
    btn_sec_bg = p["surface_alt"] if dark else p["surface"]

    dark_overrides = (
        """
        /* Koyu tema (Streamlit 1.68) kontrast ve okunabilirlik düzeltmeleri */
        /* 1. İkincil butonlar (özellikle tooltip sarmalayıcılı Yenile butonu ve üst bar butonları) */
        button[kind="secondary"],
        [data-testid="stBaseButton-secondary"],
        button[data-testid="stBaseButton-secondaryFormSubmit"],
        button[data-testid="stPopoverButton"],
        [data-testid="stPopover"] button:not([kind="primary"]):not([data-testid="stBaseButton-primary"]) {
            min-height: 2.38rem !important;
            border-radius: 9px !important;
            font-size: 0.88rem !important;
            font-weight: 600 !important;
            padding: 0.35rem 0.78rem !important;
            white-space: nowrap !important;
            background: #1e293b !important;
            background-color: #1e293b !important;
            border: 1px solid #334155 !important;
            color: #f8fafc !important;
        }
        button[kind="secondary"] p,
        button[kind="secondary"] span,
        button[kind="secondary"] div,
        button[kind="secondary"] svg,
        [data-testid="stBaseButton-secondary"] p,
        [data-testid="stBaseButton-secondary"] span,
        [data-testid="stBaseButton-secondary"] div,
        [data-testid="stBaseButton-secondary"] svg,
        button[data-testid="stBaseButton-secondaryFormSubmit"] p,
        button[data-testid="stBaseButton-secondaryFormSubmit"] span,
        button[data-testid="stPopoverButton"] p,
        button[data-testid="stPopoverButton"] span,
        button[data-testid="stPopoverButton"] svg,
        [data-testid="stPopover"] button:not([kind="primary"]):not([data-testid="stBaseButton-primary"]) p,
        [data-testid="stPopover"] button:not([kind="primary"]):not([data-testid="stBaseButton-primary"]) span,
        [data-testid="stPopover"] button:not([kind="primary"]):not([data-testid="stBaseButton-primary"]) svg {
            color: #f8fafc !important;
        }
        button[kind="secondary"]:hover,
        button[kind="secondary"]:focus-visible,
        button[kind="secondary"]:active,
        [data-testid="stBaseButton-secondary"]:hover,
        [data-testid="stBaseButton-secondary"]:focus-visible,
        [data-testid="stBaseButton-secondary"]:active,
        button[data-testid="stBaseButton-secondaryFormSubmit"]:hover,
        button[data-testid="stPopoverButton"]:hover,
        [data-testid="stPopover"] button:not([kind="primary"]):not([data-testid="stBaseButton-primary"]):hover {
            background: #334155 !important;
            background-color: #334155 !important;
            border: 1px solid #334155 !important;
            color: #f8fafc !important;
        }
        button[kind="secondary"]:hover p,
        button[kind="secondary"]:hover span,
        [data-testid="stBaseButton-secondary"]:hover p,
        [data-testid="stBaseButton-secondary"]:hover span {
            color: #f8fafc !important;
        }

        /* 2. Metrik kartlarındaki delta rozetleri */
        [data-testid="stMetricDelta"] {
            background: rgba(16, 185, 129, 0.16) !important;
            background-color: rgba(16, 185, 129, 0.16) !important;
            color: #6ee7b7 !important;
        }
        [data-testid="stMetricDelta"] div,
        [data-testid="stMetricDelta"] span,
        [data-testid="stMetricDelta"] p,
        [data-testid="stMetricDelta"] [data-testid="stMarkdownContainer"] p,
        [data-testid="stMetricDelta"] svg {
            background: transparent !important;
            color: #6ee7b7 !important;
            fill: #6ee7b7 !important;
        }

        /* 3. Alt başlıklar ve grafik başlıkları (örn. Kategori Dağılımı, Günlük Vaka Trendi) */
        h1, h2, h3, h4,
        .stApp h1, .stApp h2, .stApp h3, .stApp h4,
        [data-testid="stHeading"],
        [data-testid="stHeading"] *,
        [data-testid="stHeadingWithActionElements"],
        [data-testid="stHeadingWithActionElements"] *,
        [data-heading-text],
        [data-heading-text] *,
        [data-testid="stMarkdownContainer"] h1,
        [data-testid="stMarkdownContainer"] h2,
        [data-testid="stMarkdownContainer"] h3,
        [data-testid="stMarkdownContainer"] h4,
        [data-testid="stMarkdownContainer"] h1 *,
        [data-testid="stMarkdownContainer"] h2 *,
        [data-testid="stMarkdownContainer"] h3 *,
        [data-testid="stMarkdownContainer"] h4 * {
            color: #f1f5f9 !important;
        }
        [data-testid="stPlotlyChart"] .gtitle,
        [data-testid="stPlotlyChart"] .g-gtitle text,
        [data-testid="stPlotlyChart"] .xtitle,
        [data-testid="stPlotlyChart"] .ytitle,
        [data-testid="stPlotlyChart"] .g-xtitle text,
        [data-testid="stPlotlyChart"] .g-ytitle text,
        [data-testid="stPlotlyChart"] .xtick text,
        [data-testid="stPlotlyChart"] .ytick text,
        [data-testid="stPlotlyChart"] .legendtext,
        [data-testid="stPlotlyChart"] .legendtitletext {
            fill: #f1f5f9 !important;
            color: #f1f5f9 !important;
        }

        /* 4. Uyarı kutuları (stAlert + Streamlit 1.68 stAlertContainer iç katman sıfırlaması) */
        [data-testid="stAlert"] [data-testid="stAlertContainer"],
        [data-testid="stAlert"] .stAlertContainer,
        [data-testid="stAlert"] [data-testid^="stAlertContent"],
        [data-testid="stAlert"] [data-testid^="stNotificationContent"] {
            background: transparent !important;
            background-color: transparent !important;
            border: none !important;
            box-shadow: none !important;
            padding: 0 !important;
        }
        [data-testid="stAlert"],
        [data-testid="stAlert"]:has([data-testid="stAlertContentWarning"]),
        [data-testid="stAlert"]:has([data-testid="stNotificationContentWarning"]) {
            background: rgba(245, 158, 11, 0.12) !important;
            background-color: rgba(245, 158, 11, 0.12) !important;
            border: 1px solid rgba(245, 158, 11, 0.35) !important;
            color: #fde68a !important;
        }
        [data-testid="stAlert"] p,
        [data-testid="stAlert"] span,
        [data-testid="stAlert"] strong,
        [data-testid="stAlert"] b,
        [data-testid="stAlert"] li,
        [data-testid="stAlert"] div,
        [data-testid="stAlert"] [data-testid="stMarkdownContainer"] p,
        [data-testid="stAlert"]:has([data-testid="stAlertContentWarning"]) code {
            color: #fde68a !important;
        }
        [data-testid="stAlert"]:has([data-testid="stAlertContentWarning"]) code {
            background-color: rgba(245, 158, 11, 0.18) !important;
            border-color: rgba(245, 158, 11, 0.35) !important;
        }
        [data-testid="stAlert"]:has([data-testid="stAlertContentWarning"]) svg,
        [data-testid="stAlert"]:has([data-testid="stNotificationContentWarning"]) svg {
            color: #fde68a !important;
            fill: #fde68a !important;
        }
        [data-testid="stAlert"]:has([data-testid="stAlertContentInfo"]),
        [data-testid="stAlert"]:has([data-testid="stNotificationContentInfo"]) {
            background: rgba(59, 130, 246, 0.14) !important;
            background-color: rgba(59, 130, 246, 0.14) !important;
            border: 1px solid rgba(59, 130, 246, 0.38) !important;
            color: #dbeafe !important;
        }
        [data-testid="stAlert"]:has([data-testid="stAlertContentInfo"]) p,
        [data-testid="stAlert"]:has([data-testid="stAlertContentInfo"]) span,
        [data-testid="stAlert"]:has([data-testid="stAlertContentInfo"]) strong,
        [data-testid="stAlert"]:has([data-testid="stAlertContentInfo"]) b,
        [data-testid="stAlert"]:has([data-testid="stAlertContentInfo"]) li,
        [data-testid="stAlert"]:has([data-testid="stAlertContentInfo"]) div {
            color: #dbeafe !important;
        }
        [data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]),
        [data-testid="stAlert"]:has([data-testid="stNotificationContentSuccess"]) {
            background: rgba(16, 185, 129, 0.14) !important;
            background-color: rgba(16, 185, 129, 0.14) !important;
            border: 1px solid rgba(16, 185, 129, 0.38) !important;
            color: #d1fae5 !important;
        }
        [data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]) p,
        [data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]) span,
        [data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]) strong,
        [data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]) b,
        [data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]) li,
        [data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]) div {
            color: #d1fae5 !important;
        }
        [data-testid="stAlert"]:has([data-testid="stAlertContentError"]),
        [data-testid="stAlert"]:has([data-testid="stNotificationContentError"]) {
            background: rgba(239, 68, 68, 0.14) !important;
            background-color: rgba(239, 68, 68, 0.14) !important;
            border: 1px solid rgba(239, 68, 68, 0.38) !important;
            color: #fecaca !important;
        }
        [data-testid="stAlert"]:has([data-testid="stAlertContentError"]) p,
        [data-testid="stAlert"]:has([data-testid="stAlertContentError"]) span,
        [data-testid="stAlert"]:has([data-testid="stAlertContentError"]) strong,
        [data-testid="stAlert"]:has([data-testid="stAlertContentError"]) b,
        [data-testid="stAlert"]:has([data-testid="stAlertContentError"]) li,
        [data-testid="stAlert"]:has([data-testid="stAlertContentError"]) div {
            color: #fecaca !important;
        }

        /* 5. Koyu temada açılır kutular (beyaz kare ve sert çerçeve düzeltmesi) */
        [data-testid="stSelectbox"] > div:last-child,
        [data-testid="stSelectbox"] > div:last-child > div,
        [data-testid="stMultiSelect"] > div:last-child,
        [data-testid="stMultiSelect"] > div:last-child > div,
        [role="combobox"] {
            background-color: #162032 !important;
            color: #cbd5e1 !important;
            border: 1px solid #2b3b57 !important;
            border-radius: 9px !important;
        }
        [data-testid="stSelectbox"] > div:last-child span,
        [data-testid="stSelectbox"] > div:last-child div,
        [data-testid="stMultiSelect"] > div:last-child span,
        [data-testid="stMultiSelect"] > div:last-child div {
            background-color: transparent !important;
            color: #cbd5e1 !important;
            -webkit-text-fill-color: #cbd5e1 !important;
        }
        /* Sağdaki ok ikonunu beyaz kare yapmadan yumuşak gri ok olarak göster */
        [data-testid="stSelectbox"] svg,
        [data-testid="stMultiSelect"] svg {
            background-color: transparent !important;
            color: #94a3b8 !important;
            fill: currentColor !important;
        }
        [data-testid="stSelectbox"] svg rect,
        [data-testid="stMultiSelect"] svg rect {
            fill: transparent !important;
        }
        /* Açılır menünün parlak beyaz dış çerçevesini kaldır */
        [data-baseweb="popover"],
        [data-baseweb="popover"] > div,
        [role="listbox"],
        ul[data-baseweb="menu"] {
            background-color: #162032 !important;
            border: 1px solid #2b3b57 !important;
            outline: none !important;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.45) !important;
        }
        [role="option"] {
            background-color: #162032 !important;
            color: #cbd5e1 !important;
        }
        [role="option"]:hover,
        [role="option"][aria-selected="true"] {
            background-color: #22324f !important;
            color: #f1f5f9 !important;
        }
        """
        if dark
        else ""
    )

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        /* Kök değişkenler ve ana zemin */
        :root, html, body, .stApp,
        [data-testid="stAppViewContainer"],
        [data-testid="stAppViewBlockContainer"],
        [data-testid="stMain"],
        section.main {{
            color-scheme: {color_scheme} !important;
            --primary-color: {p["primary"]} !important;
            --background-color: {p["bg"]} !important;
            --secondary-background-color: {p["surface_alt"]} !important;
            --text-color: {p["text"]} !important;
            background-color: {p["bg"]} !important;
            color: {p["text"]} !important;
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif !important;
        }}

        /* İnce tema uyumlu kaydırma çubuğu */
        ::-webkit-scrollbar {{ width: 8px; height: 8px; }}
        ::-webkit-scrollbar-track {{ background: {p["bg"]}; }}
        ::-webkit-scrollbar-thumb {{ background: {p["scrollbar_thumb"]}; border-radius: 999px; }}

        /* Streamlit üst araç çubuğunu sadeleştir */
        [data-testid="stAppDeployButton"],
        [data-testid="stMainMenu"],
        [data-testid="stToolbar"],
        #MainMenu,
        footer {{
            display: none !important;
        }}
        header[data-testid="stHeader"] {{
            background: transparent !important;
            height: 0 !important;
            min-height: 0 !important;
            pointer-events: none !important;
        }}

        /* Dengeli, kompakt ana çalışma alanı */
        .block-container,
        [data-testid="stMainBlockContainer"],
        section.main > div.block-container {{
            max-width: 1380px !important;
            width: 100% !important;
            padding-top: 4.2rem !important;
            padding-bottom: 2rem !important;
            padding-left: 1.75rem !important;
            padding-right: 1.75rem !important;
        }}

        /* Metin kontrastı (rozet/pill font boyutlarını ezmeden) */
        [data-testid="stMarkdownContainer"] p,
        [data-testid="stMarkdownContainer"] li,
        [data-testid="stWidgetLabel"] p,
        [data-testid="stCheckbox"] label p,
        [data-testid="stRadio"] label p,
        [data-testid="stToggle"] label p,
        [data-testid="stSlider"] label p,
        [data-testid="stFileUploaderDropzone"] span,
        [data-testid="stFileUploaderDropzone"] small,
        [data-testid="stFileUploaderFileName"],
        [data-testid="stFileUploaderFile"] small {{
            color: {p["text"]} !important;
            line-height: 1.55;
        }}
        [data-testid="stMarkdownContainer"] p,
        [data-testid="stMarkdownContainer"] li {{
            font-size: 0.95rem;
        }}
        [data-testid="stWidgetLabel"] p {{
            font-size: 0.9rem !important;
            font-weight: 600 !important;
            color: {p["text"]} !important;
        }}

        .stApp h1, [data-testid="stMarkdownContainer"] h1 {{
            font-size: 1.65rem !important; font-weight: 700 !important;
            letter-spacing: -0.02em; color: {p["text"]} !important; margin-bottom: 0.35rem !important;
        }}
        .stApp h2, [data-testid="stMarkdownContainer"] h2 {{
            font-size: 1.32rem !important; font-weight: 700 !important;
            letter-spacing: -0.015em; color: {p["text"]} !important; margin-bottom: 0.3rem !important;
        }}
        .stApp h3, [data-testid="stMarkdownContainer"] h3 {{
            font-size: 1.12rem !important; font-weight: 700 !important;
            color: {p["text"]} !important; margin-bottom: 0.25rem !important;
        }}
        .stApp h4, [data-testid="stMarkdownContainer"] h4 {{
            font-size: 1rem !important; font-weight: 600 !important;
            color: {p["text"]} !important;
        }}

        [data-testid="stCaptionContainer"],
        [data-testid="stCaptionContainer"] p,
        [data-testid="stCaptionContainer"] span,
        [data-testid="InputInstructions"],
        [data-testid="InputInstructions"] span {{
            font-size: 0.84rem !important;
            color: {p["text_muted"]} !important;
            line-height: 1.45 !important;
        }}

        .stApp hr {{
            border-color: {p["border_soft"]} !important;
            margin: 0.8rem 0 !important;
        }}
        [data-testid="stTooltipIcon"] svg {{
            color: {p["text_muted"]} !important;
            fill: {p["text_muted"]} !important;
        }}

        /* Satır içi kod ve kod blokları */
        .stApp code,
        [data-testid="stMarkdownContainer"] code {{
            background-color: {p["code_bg"]} !important;
            color: {p["code_text"]} !important;
            border: 1px solid {p["border_soft"]} !important;
            padding: 0.1rem 0.4rem !important;
            border-radius: 6px !important;
            font-size: 0.86rem !important;
        }}
        [data-testid="stCode"],
        [data-testid="stCodeBlock"],
        [data-testid="stCode"] pre,
        [data-testid="stCodeBlock"] pre {{
            background-color: {p["code_bg"]} !important;
            color: {p["text"]} !important;
            border: 1px solid {p["border"]} !important;
            border-radius: 10px !important;
        }}
        [data-testid="stCode"] pre code,
        [data-testid="stCodeBlock"] pre code {{
            color: {p["text"]} !important;
            background: transparent !important;
            border: none !important;
            padding: 0 !important;
        }}

        .stApp blockquote {{
            border-left: 3px solid {p["primary"]} !important;
            background: {p["surface_alt"]} !important;
            padding: 0.5rem 0.9rem !important;
            border-radius: 0 8px 8px 0 !important;
            color: {p["text"]} !important;
        }}

        /* Kompakt tek satırlık kurumsal üst bar */
        .app-brand {{
            display: flex;
            align-items: center;
            gap: 0.85rem;
            padding: 0.25rem 0;
        }}
        .app-logo {{
            width: 42px;
            height: 42px;
            flex-shrink: 0;
            border-radius: 11px;
            background: {p["logo_grad"]};
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.25rem;
            color: #FFFFFF;
            box-shadow: 0 2px 10px rgba(37, 99, 235, 0.28);
        }}
        .app-brand-text {{
            display: flex;
            flex-direction: column;
            gap: 0.12rem;
            min-width: 0;
        }}
        .app-brand-title-row {{
            display: flex;
            align-items: center;
            flex-wrap: wrap;
            gap: 0.45rem;
        }}
        .app-org-name {{
            font-size: 1.18rem;
            font-weight: 700;
            letter-spacing: -0.015em;
            color: {p["text"]};
            line-height: 1.2;
        }}
        .app-portal-sub {{
            font-size: 0.81rem;
            color: {p["text_muted"]};
            font-weight: 500;
        }}
        .app-header-line {{
            border-bottom: 1px solid {p["border"]};
            margin: 0.45rem 0 0.85rem 0;
        }}

        /* Renkli anlamsal rozetler */
        .badge {{
            display: inline-flex;
            align-items: center;
            gap: 0.3rem;
            font-size: 0.78rem !important;
            font-weight: 600 !important;
            line-height: 1.3 !important;
            padding: 0.22rem 0.62rem;
            border-radius: 999px;
            border: 1px solid transparent;
            white-space: normal;
            word-break: break-word;
            vertical-align: middle;
        }}
        .badge-guide {{ background: {p["badge_guide_bg"]}; color: {p["badge_guide_fg"]}; border-color: {p["badge_guide_bd"]}; }}
        .badge-ai {{ background: {p["badge_ai_bg"]}; color: {p["badge_ai_fg"]}; border-color: {p["badge_ai_bd"]}; }}
        .badge-err {{ background: {p["badge_err_bg"]}; color: {p["badge_err_fg"]}; border-color: {p["badge_err_bd"]}; }}
        .badge-warn {{ background: {p["badge_ai_bg"]}; color: {p["badge_ai_fg"]}; border-color: {p["badge_ai_bd"]}; }}
        .badge-info {{ background: {p["badge_info_bg"]}; color: {p["badge_info_fg"]}; border-color: {p["badge_info_bd"]}; }}
        .badge-neutral {{ background: {p["badge_neutral_bg"]}; color: {p["badge_neutral_fg"]}; border-color: {p["badge_neutral_bd"]}; }}

        /* Boş durum kartı */
        .empty-state {{
            background: {p["surface"]};
            border: 1px dashed {p["border"]};
            border-radius: 14px;
            padding: 2rem 1.25rem;
            text-align: center;
            margin: 0.5rem 0;
        }}
        .empty-state-icon {{ font-size: 2rem; margin-bottom: 0.35rem; }}
        .empty-state-title {{ font-size: 1rem; font-weight: 700; color: {p["text"]}; margin-bottom: 0.25rem; }}
        .empty-state-desc {{ font-size: 0.88rem; color: {p["text_muted"]}; margin: 0 auto; max-width: 460px; }}

        /* Bölüm başlığı */
        .sec-head {{ margin-bottom: 0.65rem; }}
        .sec-head-title {{ font-size: 1.08rem; font-weight: 700; color: {p["text"]}; margin: 0; }}
        .sec-head-sub {{ font-size: 0.85rem; color: {p["text_muted"]}; margin: 0.12rem 0 0 0; }}

        /* İnce alt bilgi şeridi (güvenlik uyarısı vb.) */
        .slim-footer {{
            margin-top: 1.5rem;
            padding: 0.55rem 0.9rem;
            background: {p["strip_bg"]};
            border: 1px solid {p["strip_border"]};
            border-left: 3px solid {p["primary"]};
            border-radius: 10px;
            font-size: 0.82rem;
            color: {p["text_muted"]};
        }}
        .slim-footer b {{ color: {p["text"]}; }}

        /* Kılavuz popover listesi */
        .guide-list {{
            display: flex;
            flex-direction: column;
            gap: 0.55rem;
        }}
        .guide-item {{
            background: {p["surface_alt"]};
            border: 1px solid {p["border_soft"]};
            border-radius: 10px;
            padding: 0.6rem 0.78rem;
            font-size: 0.85rem;
            color: {p["text"]};
            line-height: 1.45;
        }}
        .guide-item b {{ color: {p["accent"]}; }}

        /* Eski sınıflarla tam uyumluluk (auth_view ve diğer ekranlar Faz 2'ye kadar kırılmasın) */
        .hero-banner {{
            background: {p["hero_grad"]} !important;
            color: #FFFFFF !important;
            padding: 1.15rem 1.5rem;
            border-radius: 14px;
            margin-bottom: 0.85rem;
            border: 1px solid rgba(255, 255, 255, 0.1);
            box-shadow: 0 6px 20px rgba(15, 23, 42, 0.18);
        }}
        .hero-banner *, .hero-banner h2, .hero-banner h3, .hero-banner p, .hero-banner span {{
            color: #FFFFFF !important;
        }}
        .hero-kicker {{
            display: inline-block;
            font-size: 0.74rem;
            font-weight: 600;
            letter-spacing: 0.05em;
            text-transform: uppercase;
            background: rgba(255, 255, 255, 0.18);
            padding: 0.18rem 0.6rem;
            border-radius: 999px;
            margin-bottom: 0.3rem;
        }}
        .hero-meta {{ display: flex; flex-wrap: wrap; gap: 0.45rem; margin-top: 0.45rem; }}
        .hero-pill {{
            display: inline-flex; align-items: center; gap: 0.3rem;
            background: rgba(255, 255, 255, 0.16); border: 1px solid rgba(255, 255, 255, 0.24);
            color: #FFFFFF !important; padding: 0.18rem 0.62rem; border-radius: 999px;
            font-size: 0.82rem; font-weight: 500;
        }}
        .security-strip {{
            background: {p["strip_bg"]}; border: 1px solid {p["strip_border"]};
            border-left: 3px solid {p["primary"]}; color: {p["text_muted"]};
            padding: 0.48rem 0.85rem; border-radius: 10px; font-size: 0.83rem; margin-bottom: 0.6rem;
        }}
        .guide-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.75rem; }}
        .guide-box {{
            background: {p["surface_alt"]}; border: 1px solid {p["border"]};
            border-radius: 10px; padding: 0.8rem 0.95rem;
        }}
        .guide-box h5 {{ margin: 0 0 0.4rem 0 !important; font-size: 0.92rem !important; font-weight: 700 !important; color: {p["accent"]} !important; }}
        .guide-box ul, .guide-box ol {{ margin: 0; padding-left: 1.15rem; }}
        .guide-box li, .guide-box p {{ font-size: 0.85rem; color: {p["text"]}; margin-bottom: 0.24rem; }}

        .clean-card {{
            background: {p["surface"]};
            color: {p["text"]};
            border: 1px solid {p["border"]};
            border-radius: 12px;
            padding: 1rem 1.2rem;
            margin-bottom: 0.75rem;
            box-shadow: {p["shadow"]};
        }}
        .clean-card h4 {{ margin: 0 0 0.45rem 0 !important; color: {p["accent"]} !important; }}
        .clean-card p, .clean-card li {{ color: {p["text"]}; margin-bottom: 0.32rem; }}

        .steps-strip {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.65rem; margin-bottom: 0.75rem; }}
        .step-box {{
            background: {p["surface"]}; border: 1px solid {p["border"]};
            border-left: 3px solid {p["primary"]}; border-radius: 10px;
            padding: 0.65rem 0.85rem; box-shadow: {p["shadow"]};
        }}
        .step-title {{ font-weight: 700; font-size: 0.88rem; color: {p["accent"]}; margin-bottom: 0.1rem; }}
        .step-desc {{ font-size: 0.81rem; color: {p["text_muted"]}; margin: 0; }}

        .profile-card {{
            background: {p["surface_alt"]};
            border: 1px solid {p["border"]};
            border-radius: 10px;
            padding: 0.6rem 0.85rem;
            margin-bottom: 0.65rem;
        }}
        .profile-row {{
            display: flex; justify-content: space-between; align-items: center; gap: 0.6rem;
            padding: 0.28rem 0; border-bottom: 1px solid {p["border_soft"]}; font-size: 0.85rem;
        }}
        .profile-row:last-child {{ border-bottom: none; }}
        .profile-label {{ color: {p["text_muted"]}; font-weight: 500; }}
        .profile-val {{ color: {p["text"]}; font-weight: 600; text-align: right; }}

        .stat-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 0.75rem; margin-bottom: 0.9rem; }}
        .stat-card {{
            background: {p["surface"]}; border: 1px solid {p["border"]};
            border-radius: 12px; padding: 0.8rem 1rem; box-shadow: {p["shadow"]};
        }}
        .stat-label {{ font-size: 0.82rem; color: {p["text_muted"]}; font-weight: 600; }}
        .stat-value {{ font-size: 1.45rem; font-weight: 700; color: {p["text"]}; margin-top: 0.08rem; }}

        /* Sekmeler (tam kontrast + yatay taşma koruması) */
        [data-testid="stTabs"] [role="tablist"] {{
            gap: 0.35rem;
            background: {p["tab_bg"]} !important;
            padding: 0.32rem;
            border-radius: 11px;
            border: 1px solid {p["border"]} !important;
            margin-bottom: 0.85rem;
            overflow-x: auto;
            flex-wrap: nowrap;
        }}
        [data-testid="stTabs"] button[role="tab"] {{
            border-radius: 8px !important;
            padding: 0.48rem 0.95rem !important;
            font-size: 0.9rem !important;
            font-weight: 600 !important;
            color: {p["text_muted"]} !important;
            border: 1px solid transparent !important;
            background: transparent !important;
            white-space: nowrap !important;
            transition: background-color 0.15s ease, color 0.15s ease;
        }}
        [data-testid="stTabs"] button[role="tab"] p,
        [data-testid="stTabs"] button[role="tab"] span {{
            color: {p["text_muted"]} !important;
            font-size: 0.9rem !important;
            font-weight: 600 !important;
        }}
        [data-testid="stTabs"] button[role="tab"]:hover {{
            background: {p["hover_bg"]} !important;
            color: {p["text"]} !important;
        }}
        [data-testid="stTabs"] button[role="tab"]:hover p {{ color: {p["text"]} !important; }}
        [data-testid="stTabs"] button[role="tab"][aria-selected="true"] {{
            background: {p["tab_active_bg"]} !important;
            color: {tab_active_text} !important;
            border-color: {p["primary"] if dark else p["border"]} !important;
            box-shadow: 0 1px 4px rgba(15, 23, 42, 0.14);
        }}
        [data-testid="stTabs"] button[role="tab"][aria-selected="true"] p,
        [data-testid="stTabs"] button[role="tab"][aria-selected="true"] span {{
            color: {tab_active_text} !important;
            font-weight: 700 !important;
        }}
        [data-testid="stTabs"] [data-baseweb="tab-highlight"],
        [data-testid="stTabs"] [data-baseweb="tab-border"] {{
            display: none !important;
        }}

        /* Butonlar (eski kind ve güncel stBaseButton seçicileri birlikte) */
        .stButton > button,
        .stFormSubmitButton > button,
        .stDownloadButton > button,
        button[data-testid="stPopoverButton"],
        [data-testid="stPopover"] > div > button,
        [data-testid="stFileUploaderDropzone"] button {{
            min-height: 2.38rem !important;
            border-radius: 9px !important;
            font-size: 0.88rem !important;
            font-weight: 600 !important;
            padding: 0.35rem 0.78rem !important;
            border: 1px solid {p["border"]} !important;
            background-color: {btn_sec_bg} !important;
            color: {p["text"]} !important;
            transition: background-color 0.15s ease, border-color 0.15s ease !important;
            white-space: nowrap !important;
        }}
        .stButton > button p,
        .stButton > button span,
        .stFormSubmitButton > button p,
        .stFormSubmitButton > button span,
        .stDownloadButton > button p,
        .stDownloadButton > button span,
        button[data-testid="stPopoverButton"] p,
        button[data-testid="stPopoverButton"] span,
        [data-testid="stPopover"] > div > button p,
        [data-testid="stPopover"] > div > button span {{
            color: {p["text"]} !important;
            font-size: 0.88rem !important;
        }}
        .stButton > button:hover,
        .stFormSubmitButton > button:hover,
        .stDownloadButton > button:hover,
        button[data-testid="stPopoverButton"]:hover,
        [data-testid="stPopover"] > div > button:hover,
        [data-testid="stFileUploaderDropzone"] button:hover {{
            border-color: {p["primary"]} !important;
            background-color: {p["hover_bg"]} !important;
            color: {p["accent"] if dark else p["primary"]} !important;
        }}
        .stButton > button[kind="primary"],
        .stFormSubmitButton > button[kind="primary"],
        button[data-testid="stBaseButton-primary"],
        button[data-testid="stBaseButton-primaryFormSubmit"] {{
            background-color: {p["primary"]} !important;
            border-color: {p["primary"]} !important;
            color: #FFFFFF !important;
        }}
        .stButton > button[kind="primary"] p,
        .stButton > button[kind="primary"] span,
        .stFormSubmitButton > button[kind="primary"] p,
        .stFormSubmitButton > button[kind="primary"] span,
        button[data-testid="stBaseButton-primary"] p,
        button[data-testid="stBaseButton-primaryFormSubmit"] p {{
            color: #FFFFFF !important;
        }}
        .stButton > button[kind="primary"]:hover,
        .stFormSubmitButton > button[kind="primary"]:hover,
        button[data-testid="stBaseButton-primary"]:hover,
        button[data-testid="stBaseButton-primaryFormSubmit"]:hover {{
            background-color: {p["primary_hover"]} !important;
            border-color: {p["primary_hover"]} !important;
            color: #FFFFFF !important;
        }}
        button[data-testid="stBaseButton-tertiary"],
        button[kind="tertiary"] {{
            background: transparent !important;
            border-color: transparent !important;
        }}
        .stButton > button:disabled,
        .stFormSubmitButton > button:disabled {{
            opacity: 0.5 !important;
        }}

        /* Form ve çerçeveli konteynerler */
        [data-testid="stForm"],
        [data-testid="stVerticalBlockBorderWrapper"] {{
            background-color: {p["surface"]} !important;
            border: 1px solid {p["border"]} !important;
            border-radius: 12px !important;
        }}

        /* Giriş alanları */
        [data-baseweb="input"],
        [data-baseweb="base-input"],
        [data-baseweb="textarea"],
        .stTextInput > div > div,
        .stTextArea > div > div,
        .stNumberInput > div > div,
        [data-baseweb="select"] > div {{
            background-color: {p["input_bg"]} !important;
            color: {p["text"]} !important;
            border-color: {p["border"]} !important;
            border-radius: 9px !important;
        }}
        .stTextInput input,
        .stTextArea textarea,
        .stNumberInput input,
        [data-baseweb="input"] input,
        [data-baseweb="textarea"] textarea {{
            background-color: {p["input_bg"]} !important;
            color: {p["text"]} !important;
            -webkit-text-fill-color: {p["text"]} !important;
            caret-color: {p["text"]} !important;
            font-size: 0.93rem !important;
        }}
        [data-baseweb="input"]:focus-within,
        [data-baseweb="textarea"]:focus-within,
        [data-baseweb="select"] > div:focus-within {{
            border-color: {p["primary"]} !important;
            box-shadow: 0 0 0 1px {p["primary"]} !important;
        }}
        .stTextInput input::placeholder,
        .stTextArea textarea::placeholder,
        .stNumberInput input::placeholder {{
            color: {p["placeholder"]} !important;
            -webkit-text-fill-color: {p["placeholder"]} !important;
            opacity: 1 !important;
        }}
        /* Parola göster/gizle ve +/- küçük butonları */
        [data-baseweb="input"] button,
        .stNumberInput button {{
            min-height: auto !important;
            padding: 0 0.45rem !important;
            background-color: {p["surface_alt"]} !important;
            color: {p["text"]} !important;
            border: none !important;
        }}
        [data-baseweb="input"] button:hover,
        .stNumberInput button:hover {{
            background-color: {p["hover_bg"]} !important;
        }}
        [data-baseweb="select"] span,
        [data-baseweb="select"] div,
        [data-baseweb="select"] svg,
        .stTextInput svg,
        .stNumberInput svg {{
            color: {p["text"]} !important;
            fill: {p["text"]} !important;
        }}
        /* MultiSelect etiketleri */
        [data-baseweb="tag"] {{
            background-color: {p["badge_info_bg"]} !important;
            color: {p["badge_info_fg"]} !important;
            border: 1px solid {p["badge_info_bd"]} !important;
        }}
        [data-baseweb="tag"] span {{ color: {p["badge_info_fg"]} !important; }}

        /* Radyo, Checkbox ve Toggle */
        [data-testid="stRadio"] div[role="radiogroup"] > label > div:first-child,
        [data-testid="stCheckbox"] label > span:first-child {{
            border-color: {p["control_border"]} !important;
        }}
        [data-testid="stRadio"] div[role="radiogroup"] > label {{
            font-size: 0.9rem !important;
        }}

        /* Açılır listeler, Popover, Modal/Dialog, Takvim ve Toast */
        [data-baseweb="popover"],
        [data-baseweb="menu"],
        [role="listbox"],
        ul[data-testid="stSelectboxVirtualDropdown"],
        [data-testid="stPopoverBody"],
        [data-testid="stDialog"] [role="dialog"],
        [data-baseweb="calendar"],
        [data-testid="stToast"] {{
            background-color: {p["surface"]} !important;
            color: {p["text"]} !important;
            border: 1px solid {p["border"]} !important;
            border-radius: 12px !important;
        }}
        [data-testid="stPopoverBody"] {{
            min-width: 310px !important;
            max-width: min(92vw, 410px) !important;
        }}
        [role="option"],
        [data-baseweb="menu"] li {{
            background-color: {p["surface"]} !important;
            color: {p["text"]} !important;
            font-size: 0.9rem !important;
        }}
        [role="option"]:hover,
        [role="option"][aria-selected="true"],
        [data-baseweb="menu"] li:hover {{
            background-color: {p["hover_bg"]} !important;
            color: {p["text"]} !important;
        }}
        [data-baseweb="calendar"] button,
        [data-baseweb="calendar"] div {{
            color: {p["text"]} !important;
        }}

        /* Expander */
        [data-testid="stExpander"],
        [data-testid="stExpander"] details {{
            background-color: {p["surface"]} !important;
            border: 1px solid {p["border"]} !important;
            border-radius: 11px !important;
            overflow: hidden;
        }}
        [data-testid="stExpander"] details {{ border: none !important; }}
        [data-testid="stExpander"] summary {{
            background-color: {p["surface"]} !important;
            color: {p["text"]} !important;
            padding: 0.62rem 0.92rem !important;
            font-weight: 600 !important;
        }}
        [data-testid="stExpander"] summary:hover {{ background-color: {p["hover_bg"]} !important; }}
        [data-testid="stExpander"] summary p,
        [data-testid="stExpander"] summary span,
        [data-testid="stExpander"] summary svg {{
            color: {p["text"]} !important;
            fill: {p["text"]} !important;
            font-size: 0.91rem !important;
            font-weight: 600 !important;
        }}
        [data-testid="stExpanderDetails"] {{
            background-color: {p["surface"]} !important;
            color: {p["text"]} !important;
            border-top: 1px solid {p["border_soft"]} !important;
            padding-top: 0.68rem !important;
        }}

        /* Dosya yükleyici */
        [data-testid="stFileUploaderDropzone"] {{
            background-color: {p["surface_alt"]} !important;
            border: 1.5px dashed {p["border"]} !important;
            border-radius: 11px !important;
            padding: 0.85rem !important;
        }}
        [data-testid="stFileUploaderFile"] {{
            background-color: {p["surface_alt"]} !important;
            border: 1px solid {p["border_soft"]} !important;
            border-radius: 8px !important;
            padding: 0.3rem 0.6rem !important;
        }}
        [data-testid="stFileUploaderFile"] button {{
            background: transparent !important;
            border: none !important;
            min-height: auto !important;
            color: {p["text_muted"]} !important;
        }}

        /* Tablo ve metrik kartları */
        [data-testid="stDataFrame"] {{
            border: 1px solid {p["border"]} !important;
            border-radius: 11px !important;
            overflow: hidden !important;
        }}
        [data-testid="stMetric"] {{
            background: {p["surface"]} !important;
            border: 1px solid {p["border"]} !important;
            border-radius: 11px !important;
            padding: 0.8rem 1rem !important;
            box-shadow: {p["shadow"]};
        }}
        [data-testid="stMetricLabel"] p {{
            font-size: 0.83rem !important;
            color: {p["text_muted"]} !important;
            font-weight: 600 !important;
        }}
        [data-testid="stMetricValue"],
        [data-testid="stMetricValue"] div {{
            font-size: 1.45rem !important;
            font-weight: 700 !important;
            color: {p["text"]} !important;
        }}
        [data-testid="stMetricDelta"] div {{ color: {p["accent"]} !important; }}

        /* İlerleme çubuğu */
        [data-testid="stProgress"] > div > div {{
            background-color: {p["surface_alt"]} !important;
        }}

        /* Uyarı kutuları (eski stNotificationContent ve güncel stAlertContent) */
        [data-testid="stAlert"] {{
            border-radius: 10px !important;
            border-width: 1px !important;
            border-style: solid !important;
            padding: 0.65rem 0.9rem !important;
        }}
        [data-testid="stAlert"] p,
        [data-testid="stAlert"] strong,
        [data-testid="stAlert"] b,
        [data-testid="stAlert"] li,
        [data-testid="stAlert"] span {{
            color: {p["text"]} !important;
            font-size: 0.9rem !important;
        }}
        [data-testid="stAlert"]:has([data-testid="stNotificationContentInfo"]),
        [data-testid="stAlert"]:has([data-testid="stAlertContentInfo"]),
        [data-testid="stAlertContentInfo"],
        [data-testid="stNotificationContentInfo"] {{
            background-color: {p["alert_info_bg"]} !important;
            border-color: {p["alert_info_border"]} !important;
        }}
        [data-testid="stAlert"]:has([data-testid="stAlertContentInfo"]) svg,
        [data-testid="stAlert"]:has([data-testid="stNotificationContentInfo"]) svg {{
            fill: {p["alert_info_icon"]} !important; color: {p["alert_info_icon"]} !important;
        }}
        [data-testid="stAlert"]:has([data-testid="stNotificationContentWarning"]),
        [data-testid="stAlert"]:has([data-testid="stAlertContentWarning"]),
        [data-testid="stAlertContentWarning"],
        [data-testid="stNotificationContentWarning"] {{
            background-color: {p["alert_warn_bg"]} !important;
            border-color: {p["alert_warn_border"]} !important;
        }}
        [data-testid="stAlert"]:has([data-testid="stAlertContentWarning"]) svg,
        [data-testid="stAlert"]:has([data-testid="stNotificationContentWarning"]) svg {{
            fill: {p["alert_warn_icon"]} !important; color: {p["alert_warn_icon"]} !important;
        }}
        [data-testid="stAlert"]:has([data-testid="stNotificationContentSuccess"]),
        [data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]),
        [data-testid="stAlertContentSuccess"],
        [data-testid="stNotificationContentSuccess"] {{
            background-color: {p["alert_ok_bg"]} !important;
            border-color: {p["alert_ok_border"]} !important;
        }}
        [data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]) svg,
        [data-testid="stAlert"]:has([data-testid="stNotificationContentSuccess"]) svg {{
            fill: {p["alert_ok_icon"]} !important; color: {p["alert_ok_icon"]} !important;
        }}
        [data-testid="stAlert"]:has([data-testid="stNotificationContentError"]),
        [data-testid="stAlert"]:has([data-testid="stAlertContentError"]),
        [data-testid="stAlertContentError"],
        [data-testid="stNotificationContentError"] {{
            background-color: {p["alert_err_bg"]} !important;
            border-color: {p["alert_err_border"]} !important;
        }}
        [data-testid="stAlert"]:has([data-testid="stAlertContentError"]) svg,
        [data-testid="stAlert"]:has([data-testid="stNotificationContentError"]) svg {{
            fill: {p["alert_err_icon"]} !important; color: {p["alert_err_icon"]} !important;
        }}

        {dark_overrides}

        /* Mobil / dar ekran uyumu */
        @media (max-width: 900px) {{
            .block-container, [data-testid="stMainBlockContainer"] {{
                padding-left: 0.9rem !important;
                padding-right: 0.9rem !important;
            }}
            .steps-strip, .guide-grid {{ grid-template-columns: 1fr; }}
            .stat-grid {{ grid-template-columns: repeat(2, 1fr); }}
            .app-org-name {{ font-size: 1.05rem; }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )
