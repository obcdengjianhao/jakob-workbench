#!/usr/bin/env python3
"""Generate a mobile-first PWA launcher for an agent or agent team.

Usage:
    python3 generate_entry.py \
      --agent-id food-rd-lead \
      --display-name "食品研发" \
      --agent-type team \
      --icon-theme lab \
      --default-prompt "为一款低糖饮品生成三因素试验方案" \
      --feature "生成试验方案、分析和报告草稿" \
      --feature "所有合规与生产结论转人工批准" \
      --template "为一款零蔗糖酸奶做三因素试验方案草稿" \
      --template "审查这份研发报告的合规证据是否充足" \
      --badge "Team" --badge "需人工审批"

The entry page is data-driven: it fetches ../../registry.json at load time for
templates/badges/features, so adding templates never requires regenerating HTML.
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AGENTS_DIR = ROOT / "agents"
REGISTRY = ROOT / "registry.json"

THEMES = {
    "forge":  {"bg": "#3b82f6", "fg": "#ffffff", "label": "🛠️"},
    "lab":    {"bg": "#10b981", "fg": "#ffffff", "label": "🧪"},
    "shield": {"bg": "#f59e0b", "fg": "#ffffff", "label": "🛡️"},
    "users":  {"bg": "#8b5cf6", "fg": "#ffffff", "label": "👥"},
    "chat":   {"bg": "#ec4899", "fg": "#ffffff", "label": "💬"},
    "custom": {"bg": "#64748b", "fg": "#ffffff", "label": "✦"},
}


def make_svg(agent_id: str, theme: dict, size: int = 512) -> str:
    glyph = theme.get("label") or (agent_id.split("-")[0][:1].upper() or "A")
    bg = theme["bg"]
    fg = theme["fg"]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" width="{size}" height="{size}">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{bg}" stop-opacity="1"/>
      <stop offset="100%" stop-color="{bg}" stop-opacity="0.78"/>
    </linearGradient>
  </defs>
  <rect width="{size}" height="{size}" rx="{int(size*0.22)}" ry="{int(size*0.22)}" fill="url(#g)"/>
  <text x="50%" y="54%" font-family="Arial, Helvetica, sans-serif" font-size="{int(size*0.48)}" font-weight="700" fill="{fg}" text-anchor="middle" dominant-baseline="middle">{glyph}</text>
</svg>'''


def svg_to_png(svg_path: Path, png_path: Path, size: int) -> bool:
    """Try multiple converters; fall back gracefully so script doesn't fail."""
    import shutil
    import subprocess

    candidates = [
        ("rsvg-convert", ["-w", str(size), "-h", str(size), "-o", str(png_path), str(svg_path)]),
        ("inkscape", ["--export-filename", str(png_path), "--export-width", str(size), "--export-height", str(size), str(svg_path)]),
        ("convert", [str(svg_path), "-resize", f"{size}x{size}", str(png_path)]),
        ("magick", [str(svg_path), "-resize", f"{size}x{size}", str(png_path)]),
    ]
    for cmd, args in candidates:
        if shutil.which(cmd):
            try:
                subprocess.run([cmd, *args], check=True, capture_output=True)
                if png_path.exists() and png_path.stat().st_size > 0:
                    return True
            except Exception:
                continue
    return False


def make_png_fallback(png_path: Path, theme: dict, size: int) -> bool:
    """Rounded-rect PNG via PIL, with a 1x1 placeholder as the last resort."""
    try:
        from PIL import Image, ImageDraw

        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        bg = tuple(int(theme["bg"][i:i + 2], 16) for i in (1, 3, 5)) + (255,)
        r = int(size * 0.22)
        draw.rounded_rectangle([(0, 0), (size - 1, size - 1)], radius=r, fill=bg)
        fg = tuple(int(theme["fg"][i:i + 2], 16) for i in (1, 3, 5)) + (255,)
        glyph = theme.get("label") or "A"
        try:
            draw.text((size // 2, size // 2), glyph, fill=fg, anchor="mm", font_size=int(size * 0.42))
        except TypeError:
            draw.text((size // 4, size // 4), glyph, fill=fg)
        img.save(png_path, "PNG")
        return png_path.exists() and png_path.stat().st_size > 0
    except ImportError:
        png_path.write_bytes(bytes.fromhex(
            "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
            "1f15c4890000000d49444154789c6300010000000500010d0a2db40000"
            "000049454e44ae426082"
        ))
        return True


def make_manifest(display_name: str, agent_type: str, theme: dict, templates: list[str]) -> str:
    data = {
        "name": display_name,
        "short_name": display_name[:8],
        "start_url": "./index.html",
        "scope": "../../",
        "display": "standalone",
        "orientation": "portrait",
        "background_color": "#ffffff",
        "theme_color": theme["bg"],
        "icons": [
            {"src": "icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": "icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"},
        ],
        "categories": ["productivity", "business"] if agent_type == "team" else ["productivity"],
        "description": f"Mobile launcher for {display_name}",
    }
    shortcuts = []
    for i, t in enumerate((templates or [])[:4]):
        label = t if len(t) <= 12 else t[:12] + "…"
        shortcuts.append({"name": label, "short_name": label[:12], "url": f"./index.html?tpl={i}"})
    if shortcuts:
        data["shortcuts"] = shortcuts
    return json.dumps(data, indent=2, ensure_ascii=False)


PAGE_TEMPLATE = '''<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"/>
  <meta name="theme-color" content="__COLOR__"/>
  <meta name="apple-mobile-web-app-capable" content="yes"/>
  <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent"/>
  <meta name="apple-mobile-web-app-title" content="__NAME_ATTR__"/>
  <link rel="manifest" href="./manifest.json"/>
  <link rel="apple-touch-icon" href="./icon-192.png"/>
  <title>__NAME_HTML__</title>
  <style>
    *{box-sizing:border-box;margin:0;padding:0;-webkit-tap-highlight-color:transparent}
    [hidden]{display:none!important}
    html,body{min-height:100%;font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Helvetica Neue",Arial,sans-serif;background:#f8fafc;color:#111827}
    .card{max-width:720px;margin:0 auto;padding:16px 16px calc(env(safe-area-inset-bottom) + 32px)}
    header{display:flex;align-items:center;gap:12px;padding:8px 4px 10px}
    .icon{width:50px;height:50px;border-radius:14px;background:__COLOR__;color:#fff;font-size:22px;font-weight:700;display:flex;align-items:center;justify-content:center;box-shadow:0 4px 14px rgba(0,0,0,.12)}
    .title{font-size:20px;font-weight:700}
    .sub{font-size:12px;color:#6b7280;margin-top:2px}
    .type-badge{display:inline-block;margin-left:8px;padding:2px 8px;border-radius:999px;font-size:10px;background:rgba(0,0,0,.08);color:#4b5563;vertical-align:middle}
    .badges{display:flex;flex-wrap:wrap;gap:5px;margin-top:4px}
    .badges span{font-size:10px;padding:2px 8px;border-radius:999px;background:#f1f5f9;color:#475569}
    .badges .team{background:#ede9fe;color:#6d28d9}
    .badges .warn{background:#fef3c7;color:#b45309}
    .badges .exp{background:#fee2e2;color:#b91c1c}
    .mode-tip{margin:0 2px 8px;padding:8px 12px;border-radius:10px;font-size:12px;background:#eef6ff;color:#1d4ed8;display:flex;justify-content:space-between;gap:8px;align-items:center}
    .mode-tip.ok{background:#ecfdf5;color:#047857}
    .mode-tip button{border:none;background:transparent;color:inherit;font-size:12px;font-weight:600;cursor:pointer;flex:0 0 auto}
    .section-title{font-size:12px;color:#6b7280;margin:16px 0 8px;font-weight:600}
    .templates{display:grid;grid-template-columns:1fr;gap:8px;margin-bottom:4px}
    .template-btn{background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:11px 13px;min-height:48px;font-size:14px;text-align:left;color:#374151;line-height:1.45;cursor:pointer;transition:border-color .12s,background .12s}
    .template-btn:active{background:#f1f5f9;border-color:__COLOR__}
    .template-loading{grid-column:1/-1;font-size:12px;color:#9ca3af;padding:6px 2px}
    .prompt-card{background:#fff;border-radius:16px;padding:14px;box-shadow:0 1px 3px rgba(0,0,0,.06);margin-top:10px}
    .prompt-label{display:block;font-size:12px;color:#64748b;font-weight:600;margin-bottom:8px}
    textarea{width:100%;min-height:92px;border:1px solid #e5e7eb;border-radius:10px;padding:11px;font-size:16px;font-family:inherit;resize:vertical;background:#f9fafb;line-height:1.5}
    textarea:focus{outline:none;border-color:__COLOR__;background:#fff}
    .actions{display:flex;gap:8px;margin-top:10px}
    .btn-primary{flex:1;padding:13px;min-height:48px;border:none;border-radius:10px;font-size:16px;font-weight:600;background:__COLOR__;color:#fff;cursor:pointer}
    .btn-primary:active{opacity:.85}
    .btn-secondary{padding:13px 18px;min-height:48px;border:none;border-radius:10px;font-size:14px;background:#f1f5f9;color:#334155;cursor:pointer}
    .action-hint{font-size:11px;color:#94a3b8;text-align:center;margin-top:8px}
    .handoff{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-top:10px;padding:10px 12px;border-radius:10px;background:#ecfdf5;color:#047857;font-size:12px;line-height:1.5}
    .handoff button{border:none;background:transparent;color:inherit;font-size:12px;font-weight:700;cursor:pointer;flex:0 0 auto}
    .history{background:#fff;border-radius:16px;padding:12px 14px;box-shadow:0 1px 3px rgba(0,0,0,.06);margin-top:10px}
    .history-item{padding:8px 0;border-bottom:1px solid #f1f5f9;font-size:13px;color:#374151;cursor:pointer;line-height:1.4}
    .history-item:last-child{border-bottom:none}
    .history-item .h-time{font-size:10px;color:#9ca3af;margin-top:2px}
    .features{background:#fff;border-radius:16px;padding:14px;margin-top:10px;box-shadow:0 1px 3px rgba(0,0,0,.06)}
    .features ul{list-style:none}
    .features li{font-size:13px;padding:5px 0 5px 16px;position:relative;color:#374151}
    .features li::before{content:"";position:absolute;left:0;top:10px;width:6px;height:6px;border-radius:50%;background:__COLOR__}
    .footer-actions{display:flex;gap:8px;margin-top:14px}
    .footer-actions button{flex:1;padding:10px;min-height:44px;border:none;border-radius:10px;font-size:13px;background:#fff;color:#475569;box-shadow:0 1px 3px rgba(0,0,0,.06);cursor:pointer}
    .footer-actions button:active{background:#f1f5f9}
    .toast{position:fixed;left:50%;bottom:calc(env(safe-area-inset-bottom) + 80px);transform:translateX(-50%);background:#111827;color:#fff;padding:10px 18px;border-radius:999px;font-size:13px;opacity:0;pointer-events:none;transition:opacity .25s;z-index:999;max-width:86vw;text-align:center}
    .share-sheet{position:fixed;inset:0;background:rgba(0,0,0,.5);z-index:998;display:none;align-items:flex-end;justify-content:center}
    .share-sheet.open{display:flex}
    .sheet{background:#fff;width:100%;max-width:480px;border-radius:18px 18px 0 0;padding:20px 18px calc(env(safe-area-inset-bottom) + 20px);text-align:center}
    .sheet h3{font-size:16px;font-weight:700;margin-bottom:4px}
    .sheet p{font-size:12px;color:#6b7280;margin-bottom:12px}
    .sheet canvas{background:#fff;border:1px solid #e5e7eb;border-radius:12px;margin:10px auto;display:block;width:180px;height:180px}
    .sheet .sheet-url{background:#f1f5f9;padding:8px 12px;border-radius:8px;font-family:ui-monospace,monospace;font-size:11px;color:#1f2937;word-break:break-all;margin-bottom:10px}
    .sheet-btns{display:flex;gap:8px;margin-top:10px}
    .sheet-btns button{flex:1;padding:11px;border:none;border-radius:10px;font-size:13px;font-weight:600;background:__COLOR__;color:#fff;cursor:pointer}
    .sheet-btns .cancel{background:#f1f5f9;color:#475569}
    .sheet-btns .danger{background:#dc2626;color:#fff}
    @media(min-width:560px){.templates{grid-template-columns:1fr 1fr}}
  </style>
</head>
<body>
  <div class="card">
    <header>
      <div class="icon">__GLYPH__</div>
      <div style="flex:1">
        <div class="title"><span id="a-name">__NAME_HTML__</span><span class="type-badge" id="a-type">__TYPE_LABEL__</span></div>
        <div class="badges" id="a-badges"></div>
        <div class="sub">选模板或直接输入，无需任何命令</div>
      </div>
    </header>

    <div class="mode-tip" id="mode-tip" hidden></div>

    <div class="prompt-card">
      <label class="prompt-label" for="task">你的需求（可直接修改）</label>
      <textarea id="task" placeholder="直接说需求，例如：帮我生成一份竞品分析">__PROMPT_HTML__</textarea>
      <div class="actions">
        <button class="btn-primary" onclick="sendTask()">发送需求</button>
        <button class="btn-secondary" onclick="copyPrompt()">复制</button>
      </div>
      <div class="action-hint">优先打开系统分享；不支持时自动复制</div>
      <div class="handoff" id="handoff" hidden>
        <span>需求已复制。打开 TRAE，在输入框长按并粘贴。</span>
        <button onclick="hideHandoff()">知道了</button>
      </div>
    </div>

    <div class="section-title">不知道怎么说？点一个模板</div>
    <div class="templates" id="templates"><div class="template-loading">正在加载模板…</div></div>

    <div id="history-wrap" style="display:none">
      <div class="section-title">最近使用</div>
      <div class="history" id="history-list"></div>
    </div>

    <div>
      <div class="section-title">这个 Agent 能做什么</div>
      <div class="features"><ul id="features-list">__FEATURES_HTML__</ul></div>
    </div>

    <div class="footer-actions">
      <button onclick="showShare()">分享入口</button>
      <button id="clear-btn" onclick="requestClear()" hidden>清除历史</button>
      <button onclick="location.href='../../index.html'">回到 Hub</button>
    </div>
  </div>

  <div class="share-sheet" id="share-sheet" onclick="if(event.target===this)hideShare()">
    <div class="sheet">
      <h3>分享「__NAME_HTML__」</h3>
      <p>对方打开链接后，也能添加到自己的手机桌面</p>
      <div class="sheet-url" id="sheet-url">加载中…</div>
      <canvas id="qr" width="180" height="180" aria-label="入口链接二维码"></canvas>
      <div class="sheet-btns">
        <button class="cancel" onclick="hideShare()">关闭</button>
        <button onclick="copySheetUrl()">复制链接</button>
        <button id="native-share-btn" onclick="shareEntry()">系统分享</button>
      </div>
    </div>
  </div>

  <div class="share-sheet" id="clear-sheet" onclick="if(event.target===this)closeClearSheet()">
    <div class="sheet">
      <h3>清除最近使用？</h3>
      <p>只清除这台设备上的记录，清除后无法恢复。</p>
      <div class="sheet-btns">
        <button class="cancel" onclick="closeClearSheet()">取消</button>
        <button class="danger" onclick="confirmClear()">确认清除</button>
      </div>
    </div>
  </div>

  <div class="toast" id="toast"></div>

<script src="../../assets/qrcode.min.js"></script>
<script>
  const AGENT_ID = __AGENT_ID_JS__;
  const HISTORY_KEY = "agent-history-" + AGENT_ID;
  let agentData = null;

  async function loadAgentConfig() {
    try {
      const res = await fetch("../../registry.json", {cache: "no-cache"});
      if (!res.ok) return null;
      const reg = await res.json();
      return (reg.agents || []).find(a => a.id === AGENT_ID) || null;
    } catch (e) { return null; }
  }

  function badgeClass(b) {
    if (b === "Team" || b.includes("团队")) return "team";
    if (b.includes("审批") || b.includes("人工") || b.includes("确认")) return "warn";
    if (b.includes("EXPERIMENTAL") || b.includes("试验") || b.includes("内测")) return "exp";
    return "";
  }

  function setPrompt(text) {
    const ta = document.getElementById("task");
    ta.value = text;
    hideHandoff();
    ta.focus();
    window.scrollTo({top: 0, behavior: "smooth"});
  }

  function renderTemplates(templates, loadFailed) {
    const el = document.getElementById("templates");
    el.innerHTML = "";
    if (!templates || !templates.length) {
      const msg = document.createElement("div");
      msg.className = "template-loading";
      msg.textContent = loadFailed
        ? "模板暂时没加载出来，检查网络后刷新；也可以直接输入需求"
        : "暂无模板，直接输入需求即可";
      el.appendChild(msg);
      return;
    }
    templates.forEach(t => {
      const b = document.createElement("button");
      b.className = "template-btn";
      b.textContent = t;
      b.addEventListener("click", () => setPrompt(t));
      el.appendChild(b);
    });
  }

  function renderBadges(badges) {
    const el = document.getElementById("a-badges");
    el.innerHTML = "";
    (badges || []).forEach(b => {
      const s = document.createElement("span");
      s.className = badgeClass(b);
      s.textContent = b;
      el.appendChild(s);
    });
  }

  function renderFeatures(features) {
    const el = document.getElementById("features-list");
    el.innerHTML = "";
    (features || []).forEach(f => {
      const li = document.createElement("li");
      li.textContent = f;
      el.appendChild(li);
    });
  }

  function render() {
    if (!agentData) return;
    renderTemplates(agentData.templates, agentData.loadFailed);
    renderBadges(agentData.badges);
    renderFeatures(agentData.features);
    const ta = document.getElementById("task");
    if (!ta.value.trim()) ta.value = agentData.default_prompt || "";
  }

  async function copyText(text) {
    if (!text.trim()) return false;
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (e) {
      const ta = document.getElementById("task");
      ta.select();
      try { document.execCommand("copy"); return true; }
      catch (_) { return false; }
    }
  }

  function hideHandoff() {
    document.getElementById("handoff").hidden = true;
  }

  async function copyPrompt() {
    const text = document.getElementById("task").value;
    if (!text.trim()) { toast("还没写需求"); return false; }
    const ok = await copyText(text);
    toast(ok ? "已复制" : "复制失败，请长按手动复制");
    return ok;
  }

  async function sendTask() {
    const text = document.getElementById("task").value.trim();
    if (!text) { toast("还没写需求"); return; }
    hideHandoff();
    if (navigator.share) {
      try {
        await navigator.share({title: document.title, text: text});
        pushHistory(text);
        toast("分享已完成");
        return;
      } catch (e) {
        if (e.name === "AbortError") return;
      }
    }
    const ok = await copyText(text);
    if (ok) {
      pushHistory(text);
      document.getElementById("handoff").hidden = false;
      toast("已复制，打开 TRAE 粘贴即可");
    } else {
      toast("复制失败，请长按文本手动复制");
    }
  }

  function pushHistory(text) {
    try {
      let arr = JSON.parse(localStorage.getItem(HISTORY_KEY) || "[]");
      if (arr[0] && arr[0].text === text) return;
      arr.unshift({text: text, time: Date.now()});
      arr = arr.slice(0, 8);
      localStorage.setItem(HISTORY_KEY, JSON.stringify(arr));
      renderHistory();
    } catch (e) {}
  }

  function renderHistory() {
    let arr = [];
    try { arr = JSON.parse(localStorage.getItem(HISTORY_KEY) || "[]"); } catch (e) {}
    const wrap = document.getElementById("history-wrap");
    const list = document.getElementById("history-list");
    const clearBtn = document.getElementById("clear-btn");
    if (!arr.length) {
      wrap.style.display = "none";
      clearBtn.hidden = true;
      return;
    }
    wrap.style.display = "block";
    clearBtn.hidden = false;
    list.innerHTML = "";
    arr.forEach(h => {
      const d = document.createElement("div");
      d.className = "history-item";
      const t = document.createElement("div");
      t.textContent = h.text;
      const time = document.createElement("div");
      time.className = "h-time";
      time.textContent = new Date(h.time).toLocaleString();
      d.appendChild(t);
      d.appendChild(time);
      d.addEventListener("click", () => setPrompt(h.text));
      list.appendChild(d);
    });
  }

  function requestClear() {
    document.getElementById("clear-sheet").classList.add("open");
  }
  function closeClearSheet() {
    document.getElementById("clear-sheet").classList.remove("open");
  }
  function confirmClear() {
    localStorage.removeItem(HISTORY_KEY);
    renderHistory();
    closeClearSheet();
    toast("历史已清除");
  }

  function entryUrl() {
    const url = new URL(location.href);
    url.search = "";
    url.hash = "";
    return url.href;
  }

  function showShare() {
    document.getElementById("share-sheet").classList.add("open");
    const url = entryUrl();
    document.getElementById("sheet-url").textContent = url;
    drawQR(url);
  }
  function hideShare() { document.getElementById("share-sheet").classList.remove("open"); }
  async function copySheetUrl() {
    try { await navigator.clipboard.writeText(entryUrl()); toast("链接已复制"); }
    catch (e) { toast("复制失败，请长按链接复制"); }
  }
  async function shareEntry() {
    if (!navigator.share) return;
    try {
      await navigator.share({title: document.title, url: entryUrl()});
      hideShare();
    } catch (e) {
      if (e.name !== "AbortError") toast("系统分享不可用，请复制链接");
    }
  }

  function drawQR(text) {
    const canvas = document.getElementById("qr");
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, 180, 180);
    function showFallback() {
      ctx.fillStyle = "#475569";
      ctx.font = "bold 11px ui-monospace,monospace";
      ctx.textAlign = "center";
      ctx.fillText("二维码未加载", 90, 86);
      ctx.fillText("请复制上方链接", 90, 106);
    }
    if (typeof qrcode !== "function") { showFallback(); return; }
    try {
      const qr = qrcode(0, "M");
      qr.addData(text);
      qr.make();
      const count = qr.getModuleCount();
      const quiet = 4;
      const cell = 180 / (count + quiet * 2);
      ctx.fillStyle = "#111827";
      for (let row = 0; row < count; row += 1) {
        for (let col = 0; col < count; col += 1) {
          if (!qr.isDark(row, col)) continue;
          const x = Math.floor((col + quiet) * cell);
          const y = Math.floor((row + quiet) * cell);
          ctx.fillRect(x, y, Math.ceil(cell), Math.ceil(cell));
        }
      }
    } catch (e) { showFallback(); }
  }

  function toast(msg) {
    const t = document.getElementById("toast");
    t.textContent = msg;
    t.style.opacity = 1;
    setTimeout(() => { t.style.opacity = 0; }, 1600);
  }

  let deferredInstall = null;
  function initModeTip() {
    const tip = document.getElementById("mode-tip");
    const standalone = matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
    tip.innerHTML = "";
    if (standalone) {
      tip.hidden = false;
      tip.classList.add("ok");
      tip.textContent = "已从桌面图标进入";
      return;
    }
    tip.classList.remove("ok");
    if (!deferredInstall && localStorage.getItem("install-tip-dismissed")) {
      tip.hidden = true;
      return;
    }
    tip.hidden = false;
    const span = document.createElement("span");
    const isIOS = /iphone|ipad|ipod/i.test(navigator.userAgent);
    span.textContent = isIOS
      ? "Safari 底部分享 → 添加到主屏幕"
      : "浏览器菜单 → 安装应用 / 添加到主屏幕";
    const btn = document.createElement("button");
    if (deferredInstall) {
      btn.textContent = "直接安装";
      btn.addEventListener("click", async () => {
        deferredInstall.prompt();
        await deferredInstall.userChoice;
        deferredInstall = null;
        initModeTip();
      });
    } else {
      btn.textContent = "收起";
      btn.addEventListener("click", () => {
        localStorage.setItem("install-tip-dismissed", "1");
        tip.hidden = true;
      });
    }
    tip.appendChild(span);
    tip.appendChild(btn);
  }

  window.addEventListener("beforeinstallprompt", e => {
    e.preventDefault();
    deferredInstall = e;
    initModeTip();
  });
  window.addEventListener("appinstalled", () => {
    deferredInstall = null;
    const tip = document.getElementById("mode-tip");
    tip.hidden = false;
    tip.classList.add("ok");
    tip.textContent = "已安装到手机桌面";
  });

  if ("serviceWorker" in navigator) navigator.serviceWorker.register("../../sw.js").catch(() => {});

  initModeTip();
  renderHistory();
  if (!navigator.share) document.getElementById("native-share-btn").hidden = true;

  const tplParam = new URLSearchParams(location.search).get("tpl");
  loadAgentConfig().then(d => {
    agentData = d || {name: __NAME_JS__, default_prompt: __PROMPT_JS__, features: [], loadFailed: true};
    render();
    if (tplParam !== null) {
      const i = parseInt(tplParam, 10);
      const list = (agentData.templates || []);
      if (!isNaN(i) && list[i]) setPrompt(list[i]);
    }
  });
</script>
</body>
</html>
'''


def make_index(agent_id: str, display_name: str, agent_type: str,
               default_prompt: str, features: list[str], theme: dict) -> str:
    """Render the entry page from a token template (no f-string brace traps)."""
    type_label = "团队" if agent_type == "team" else "Agent"
    features_html = "\n".join(f'        <li>{html.escape(f)}</li>' for f in features)
    return (PAGE_TEMPLATE
            .replace("__COLOR__", theme["bg"])
            .replace("__NAME_ATTR__", html.escape(display_name, quote=True))
            .replace("__NAME_HTML__", html.escape(display_name))
            .replace("__NAME_JS__", json.dumps(display_name, ensure_ascii=False))
            .replace("__TYPE_LABEL__", type_label)
            .replace("__GLYPH__", html.escape(theme.get("label") or "A"))
            .replace("__PROMPT_HTML__", html.escape(default_prompt))
            .replace("__PROMPT_JS__", json.dumps(default_prompt, ensure_ascii=False))
            .replace("__AGENT_ID_JS__", json.dumps(agent_id))
            .replace("__FEATURES_HTML__", features_html))


def existing_entry(agent_id: str) -> dict:
    if not REGISTRY.exists():
        return {}
    try:
        reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return next((a for a in reg.get("agents", []) if a.get("id") == agent_id), {})


def update_registry(agent_id: str, display_name: str, agent_type: str, icon_theme: str,
                    default_prompt: str, features: list[str],
                    templates: list[str] | None, badges: list[str] | None) -> None:
    """Upsert an agent without destroying its templates/badges."""
    reg = json.loads(REGISTRY.read_text(encoding="utf-8")) if REGISTRY.exists() else {"agents": []}
    old = next((a for a in reg.get("agents", []) if a.get("id") == agent_id), {})
    entry = {
        "id": agent_id,
        "name": display_name,
        "type": agent_type,
        "icon_theme": icon_theme,
        "default_prompt": default_prompt,
        "features": features or old.get("features", []),
        "templates": templates if templates else old.get("templates", []),
        "badges": badges if badges else old.get("badges", []),
    }
    agents = [a for a in reg.get("agents", []) if a.get("id") != agent_id]
    agents.append(entry)
    reg["agents"] = agents
    REGISTRY.write_text(json.dumps(reg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--agent-id", required=True)
    p.add_argument("--display-name", required=True)
    p.add_argument("--agent-type", choices=["agent", "team"], default="agent")
    p.add_argument("--icon-theme", choices=list(THEMES.keys()), default="forge")
    p.add_argument("--icon-color", default=None, help="#rrggbb for custom theme")
    p.add_argument("--default-prompt", required=True)
    p.add_argument("--feature", action="append", default=[], dest="features")
    p.add_argument("--template", action="append", default=[], dest="templates",
                   help="quick-pick prompt shown as a button (repeatable)")
    p.add_argument("--badge", action="append", default=[], dest="badges",
                   help="inline status badge, e.g. Team / 需人工审批 / EXPERIMENTAL")
    p.add_argument("--trae-url", default=None)
    args = p.parse_args()

    out = AGENTS_DIR / args.agent_id
    out.mkdir(parents=True, exist_ok=True)

    theme = dict(THEMES[args.icon_theme])
    if args.icon_theme == "custom":
        if not args.icon_color:
            sys.exit("--icon-color required for custom theme")
        theme["bg"] = args.icon_color
        theme["label"] = args.display_name[:1]

    (out / "icon.svg").write_text(make_svg(args.agent_id, theme), encoding="utf-8")

    icon_192 = out / "icon-192.png"
    icon_512 = out / "icon-512.png"
    if not svg_to_png(out / "icon.svg", icon_192, 192):
        make_png_fallback(icon_192, theme, 192)
    if not svg_to_png(out / "icon.svg", icon_512, 512):
        make_png_fallback(icon_512, theme, 512)

    (out / "manifest.json").write_text(
        make_manifest(args.display_name, args.agent_type, theme,
                      args.templates or existing_entry(args.agent_id).get("templates", [])),
        encoding="utf-8")

    (out / "index.html").write_text(
        make_index(args.agent_id, args.display_name, args.agent_type,
                   args.default_prompt, args.features, theme),
        encoding="utf-8")

    update_registry(args.agent_id, args.display_name, args.agent_type, args.icon_theme,
                    args.default_prompt, args.features, args.templates, args.badges)

    print(f"OK -> {out}")
    print("   hub is dynamic: no rebuild needed, refresh the page to see it")
    print("   serve: python3 -m http.server 9321 (from agent-mobile/)")


if __name__ == "__main__":
    main()
