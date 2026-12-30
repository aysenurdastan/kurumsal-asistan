"""Güncel Streamlit (components.v2) uyumlu, harici paket gerektirmeyen serbest siyah kalem sansür bileşeni.

Herhangi bir çalışma zamanı / sürüm uyumsuzluğunda hata fırlatmaz; çağıran görünüm
otomatik olarak manuel koordinat kutusu moduna düşer.
"""
import base64
from collections.abc import Callable
import io
import logging
from PIL import Image
import streamlit as st

logger = logging.getLogger("kurumsal_asistan.canvas")

PEN_THICKNESS_MAP: dict[str, float] = {
    "İnce": 0.014,
    "Orta": 0.028,
    "Kalın": 0.050,
}

_CANVAS_HTML = """
<div class="pen-root" id="penRoot">
  <div class="pen-stage" id="penStage">
    <img id="penImg" alt="Sansürlenecek hata ekran görüntüsü" draggable="false" />
    <canvas id="penCanvas"></canvas>
  </div>
  <div class="pen-bar">
    <span class="pen-hint" id="penHint">🖊️ Gizlemek istediğiniz alanların üzerini fareyle veya dokunarak siyah kalemle çizin.</span>
    <button type="button" class="pen-undo" id="penUndo" disabled>↩️ Son Çizgiyi Geri Al</button>
  </div>
</div>
"""

_CANVAS_CSS = """
.pen-root {
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  background: #FFFFFF;
  border: 1px solid #D5DCE6;
  border-radius: 11px;
  padding: 0.55rem;
  color: #0F172A;
  box-sizing: border-box;
}
.pen-root.is-dark {
  background: #111B2E;
  border-color: #2B3B57;
  color: #CBD5E1;
}
.pen-stage {
  position: relative;
  width: 100%;
  border-radius: 8px;
  overflow: hidden;
  background: #0F172A;
  line-height: 0;
  user-select: none;
  -webkit-user-select: none;
  touch-action: none;
}
.pen-stage img {
  display: block;
  width: 100%;
  height: auto;
  pointer-events: none;
  user-select: none;
  -webkit-user-drag: none;
}
.pen-stage canvas {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  cursor: crosshair;
  touch-action: none;
}
.pen-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  margin-top: 0.48rem;
  flex-wrap: wrap;
}
.pen-hint {
  font-size: 0.8rem;
  color: #475569;
  line-height: 1.35;
}
.pen-root.is-dark .pen-hint {
  color: #94A3B8;
}
.pen-undo {
  appearance: none;
  border: 1px solid #CBD5E1;
  background: #F8FAFC;
  color: #0F172A;
  border-radius: 7px;
  padding: 0.24rem 0.58rem;
  font-size: 0.78rem;
  font-weight: 600;
  cursor: pointer;
  transition: background-color 0.15s ease, border-color 0.15s ease;
}
.pen-undo:hover:not(:disabled) {
  border-color: #2563EB;
  background: #EFF6FF;
}
.pen-root.is-dark .pen-undo {
  background: #1E293B;
  border-color: #334155;
  color: #F8FAFC;
}
.pen-root.is-dark .pen-undo:hover:not(:disabled) {
  background: #334155;
  border-color: #3B82F6;
}
.pen-undo:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}
"""

_CANVAS_JS = """
const instances = new WeakMap();

export default function (component) {
  const { data, parentElement, setStateValue } = component;
  const root = parentElement.querySelector("#penRoot");
  const stage = parentElement.querySelector("#penStage");
  const img = parentElement.querySelector("#penImg");
  const canvas = parentElement.querySelector("#penCanvas");
  const undoBtn = parentElement.querySelector("#penUndo");
  const captionEl = parentElement.querySelector("#penHint");
  if (!root || !stage || !img || !canvas || !undoBtn) {
    return () => {};
  }

  let state = instances.get(parentElement);
  if (!state) {
    state = {
      strokes: [],
      activeStroke: null,
      normWidth: 0.028,
      lastSyncToken: null,
      lastImageUrl: null,
      resizeObserver: null,
    };

    const syncCanvasSize = () => {
      const rect = stage.getBoundingClientRect();
      const dpr = window.devicePixelRatio || 1;
      const targetW = Math.max(1, Math.round(rect.width * dpr));
      const targetH = Math.max(1, Math.round(rect.height * dpr));
      if (canvas.width !== targetW || canvas.height !== targetH) {
        canvas.width = targetW;
        canvas.height = targetH;
      }
      redraw();
    };

    const drawSingleStroke = (ctx, stroke) => {
      if (!stroke || !Array.isArray(stroke.pts) || stroke.pts.length === 0) return;
      const pxW = Math.max(2, (Number(stroke.w) || 0.028) * canvas.width);
      ctx.strokeStyle = "#000000";
      ctx.fillStyle = "#000000";
      ctx.lineCap = "round";
      ctx.lineJoin = "round";
      ctx.lineWidth = pxW;

      if (stroke.pts.length === 1) {
        const x = stroke.pts[0][0] * canvas.width;
        const y = stroke.pts[0][1] * canvas.height;
        ctx.beginPath();
        ctx.arc(x, y, pxW / 2, 0, Math.PI * 2);
        ctx.fill();
        return;
      }

      ctx.beginPath();
      ctx.moveTo(stroke.pts[0][0] * canvas.width, stroke.pts[0][1] * canvas.height);
      for (let i = 1; i < stroke.pts.length; i += 1) {
        ctx.lineTo(stroke.pts[i][0] * canvas.width, stroke.pts[i][1] * canvas.height);
      }
      ctx.stroke();
    };

    const redraw = () => {
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      for (const s of state.strokes) {
        drawSingleStroke(ctx, s);
      }
      if (state.activeStroke) {
        drawSingleStroke(ctx, state.activeStroke);
      }
      undoBtn.disabled = state.strokes.length === 0;
    };

    const normPoint = (e) => {
      const rect = canvas.getBoundingClientRect();
      if (!rect.width || !rect.height) return null;
      const nx = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
      const ny = Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height));
      return [Math.round(nx * 10000) / 10000, Math.round(ny * 10000) / 10000];
    };

    const finishStroke = () => {
      if (!state.activeStroke) return;
      const finished = state.activeStroke;
      state.activeStroke = null;
      if (finished.pts.length > 0) {
        state.strokes = [...state.strokes, finished];
        redraw();
        setStateValue("strokes", state.strokes);
      }
    };

    canvas.onpointerdown = (e) => {
      if (e.button !== undefined && e.button !== 0) return;
      const pt = normPoint(e);
      if (!pt) return;
      e.preventDefault();
      try {
        canvas.setPointerCapture(e.pointerId);
      } catch (_) {}
      state.activeStroke = { w: state.normWidth, pts: [pt] };
      redraw();
    };

    canvas.onpointermove = (e) => {
      if (!state.activeStroke) return;
      const pt = normPoint(e);
      if (!pt) return;
      e.preventDefault();
      const pts = state.activeStroke.pts;
      const prev = pts[pts.length - 1];
      if (Math.hypot(pt[0] - prev[0], pt[1] - prev[1]) >= 0.0015) {
        pts.push(pt);
        redraw();
      }
    };

    canvas.onpointerup = (e) => {
      if (!state.activeStroke) return;
      e.preventDefault();
      try {
        canvas.releasePointerCapture(e.pointerId);
      } catch (_) {}
      finishStroke();
    };

    canvas.onpointercancel = () => {
      finishStroke();
    };

    undoBtn.onclick = () => {
      if (state.strokes.length === 0) return;
      state.strokes = state.strokes.slice(0, -1);
      redraw();
      setStateValue("strokes", state.strokes);
    };

    img.onload = () => {
      syncCanvasSize();
    };

    if (typeof ResizeObserver !== "undefined") {
      state.resizeObserver = new ResizeObserver(() => {
        syncCanvasSize();
      });
      state.resizeObserver.observe(stage);
    }

    state.redraw = redraw;
    state.syncCanvasSize = syncCanvasSize;
    instances.set(parentElement, state);
  }

  root.classList.toggle("is-dark", Boolean(data?.darkMode));
  state.normWidth = Number(data?.normWidth) || 0.028;

  if (data?.imgW && data?.imgH) {
    stage.style.aspectRatio = `${data.imgW} / ${data.imgH}`;
  }
  if (captionEl && data?.caption) {
    captionEl.textContent = data.caption;
  }

  const nextToken = data?.syncToken ?? "init";
  if (state.lastSyncToken !== nextToken) {
    state.lastSyncToken = nextToken;
    state.strokes = Array.isArray(data?.strokes) ? JSON.parse(JSON.stringify(data.strokes)) : [];
  } else if (state.strokes.length === 0 && Array.isArray(data?.strokes) && data.strokes.length > 0) {
    state.strokes = JSON.parse(JSON.stringify(data.strokes));
  }

  if (data?.imageUrl && state.lastImageUrl !== data.imageUrl) {
    state.lastImageUrl = data.imageUrl;
    img.src = data.imageUrl;
  }

  state.syncCanvasSize();

  return () => {
    const inst = instances.get(parentElement);
    if (inst?.resizeObserver) {
      inst.resizeObserver.disconnect();
    }
    instances.delete(parentElement);
  };
}
"""

try:
    _CCV2_AVAILABLE = hasattr(st, "components") and hasattr(st.components, "v2")
    _PEN_CANVAS = (
        st.components.v2.component(
            "kvkk_black_pen_canvas",
            html=_CANVAS_HTML,
            css=_CANVAS_CSS,
            js=_CANVAS_JS,
        )
        if _CCV2_AVAILABLE
        else None
    )
except Exception as exc:  # noqa: BLE001
    logger.warning("Streamlit components.v2 kalem bileşeni başlatılamadı: %s", exc)
    _PEN_CANVAS = None


def _image_to_data_url(image: Image.Image) -> str:
    buf = io.BytesIO()
    image.convert("RGB").save(buf, format="JPEG", quality=85)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def render_black_pen_canvas(
    base_image: Image.Image,
    *,
    initial_strokes: list[dict],
    thickness_label: str,
    dark_mode: bool,
    sync_token: str,
    caption: str,
    key: str,
    on_change_callback: Callable[[], None] | None = None,
) -> tuple[bool, list[dict]]:
    """Serbest siyah kalem tuvalini çizer.

    Dönüş: (canvas_aktif_mi, guncel_strokes_listesi).
    Herhangi bir uyumluluk hatasında (False, initial_strokes) döner ve uygulamayı çökertmez.
    """
    if _PEN_CANVAS is None:
        return False, initial_strokes

    norm_w = PEN_THICKNESS_MAP.get(thickness_label, PEN_THICKNESS_MAP["Orta"])
    w, h = base_image.size
    data_url = _image_to_data_url(base_image)
    cb = on_change_callback if on_change_callback is not None else (lambda: None)
    result = _PEN_CANVAS(
        key=key,
        data={
            "imageUrl": data_url,
            "imgW": w,
            "imgH": h,
            "normWidth": norm_w,
            "darkMode": bool(dark_mode),
            "syncToken": sync_token,
            "strokes": initial_strokes,
            "caption": caption,
        },
        default={"strokes": initial_strokes},
        on_strokes_change=cb,
    )
    comp_strokes = getattr(result, "strokes", None)
    if isinstance(comp_strokes, list) and (comp_strokes or not initial_strokes):
        return True, comp_strokes
    return True, initial_strokes
