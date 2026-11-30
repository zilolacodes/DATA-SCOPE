"""
DATA-SCOPE: Clean Scoped Theme Exporter & Dispatcher
Refactored architecture enforcing complete isolation between Light Mode and Dark Mode.
Visual tokens, colors, surfaces, shadows, and button systems are 100% decoupled.
Only typography scale, spacing, border-radius constants, and layout invariants are shared.
"""

import hashlib
import json
import re
from typing import Dict, Tuple, Union
import streamlit as st
from styles.tokens import (
    FONT_FAMILY,
    MONO_FONT_FAMILY,
    SPACING,
    RADII,
    TRANSITIONS,
    LIGHT_TOKENS,
    DARK_TOKENS,
)
from styles.themes.generator import ICONS
from styles.tokens.dark_tokens import DARK_PALETTE
from styles.tokens.light_tokens import LIGHT_PALETTE

# Compatibility view only. Each theme's real source is its own token module;
# the dispatcher is the one place allowed to know about both.
THEMES: Dict[str, Dict[str, str]] = {
    "light": LIGHT_PALETTE,
    "dark": DARK_PALETTE,
}
from styles.themes.light import get_light_theme_css
from styles.themes.dark import get_dark_theme_css
from styles.themes.dark_fx import THUNDER_FIELD_JS
from styles.themes.light_fx import LIGHT_FIELD_JS


def get_theme_css(is_dark_or_mode: Union[bool, str] = True) -> str:
    """
    Generate stylesheet for the requested theme.
    Returns completely independent CSS rules scoped to the selected theme.
    """
    is_dark = (is_dark_or_mode is True) or (is_dark_or_mode == "dark")
    if is_dark:
        return get_dark_theme_css()
    else:
        return get_light_theme_css()


# st.html runs its content through DOMPurify, which DELETES any <style> or
# <script> whose text contains "<" followed by a letter or "/" (an mXSS guard).
# One such sequence - even inside a CSS comment - silently drops the whole
# stylesheet and leaves the app unstyled. Comments carry no runtime meaning,
# so they are stripped; any remaining "<" is CSS-escaped.
DOMPURIFY_TRIGGER = re.compile(r"<[/\w]")


def sanitize_for_st_html(css: str) -> str:
    """Make a stylesheet safe to pass through st.html without being discarded."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return css.replace("<", "\\3c ")


def inject_theme_css(is_dark: bool = True) -> None:
    """
    Inject both stylesheets, each gated on the live <html> theme attribute, plus
    the bridge that keeps that attribute current.

    `is_dark` is still honoured: it chooses the fallback rules that apply if the
    bridge has not run yet (scripts disabled, or the very first paint), so the
    app is never left unstyled.
    """
    dark_gate = f'html[{THEME_ATTR}="dark"]'
    light_gate = f'html[{THEME_ATTR}="light"]'
    fallback_gate = f"html:not([{THEME_ATTR}])"

    chosen = get_theme_css(bool(is_dark))
    css = "\n".join(
        (
            scope_css(get_theme_css("dark"), dark_gate),
            scope_css(get_theme_css("light"), light_gate),
            scope_css(chosen, fallback_gate),
        )
    )
    st.html(f"<style>{sanitize_for_st_html(css + THEME_BUTTON_CSS)}</style>")
    st.html(runtime_loader_html(), unsafe_allow_javascript=True)


__all__ = [
    "ICONS",
    "THEMES",
    "LIGHT_TOKENS",
    "DARK_TOKENS",
    "FONT_FAMILY",
    "MONO_FONT_FAMILY",
    "SPACING",
    "RADII",
    "TRANSITIONS",
    "get_theme_css",
    "inject_theme_css",
    "scope_css",
    "THEME_ATTR",
    "runtime_loader_html",
    "theme_button_html",
    "sanitize_for_st_html",
    "DOMPURIFY_TRIGGER",
]


# ---------------------------------------------------------------------------
# Live theme gating.
#
# Streamlit applies a theme switch in the browser WITHOUT rerunning the Python
# script. A stylesheet generated server-side therefore stays on the previous
# theme until the next rerun, and because these rules use !important they then
# paint over Streamlit's newly applied theme: switching to Light left a light
# header above a dark body until the user clicked something.
#
# Fix: emit BOTH stylesheets on every run, each gated behind an attribute on
# <html> that a small script keeps in step with Streamlit's own theme source.
# The gate is evaluated by the browser, so the wrong theme's rules can never
# paint - even while the injected CSS is stale.
# ---------------------------------------------------------------------------

THEME_ATTR = "data-ds-theme"


def _split_top_level_blocks(css: str):
    """Split a stylesheet into top-level rules, respecting nesting."""
    blocks, depth, buf = [], 0, []
    for ch in css:
        buf.append(ch)
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                blocks.append("".join(buf))
                buf = []
    tail = "".join(buf)
    if tail.strip():
        blocks.append(tail)
    return blocks


def _gate_selector(selector: str, gate: str) -> str:
    """Bind one selector to the gate without changing what it targets."""
    sel = selector.strip()
    if not sel:
        return sel
    if sel in (":root", "html"):
        return gate
    if sel.startswith(":root"):
        return gate + sel[len(":root"):]
    if sel.startswith("html"):
        return gate + sel[len("html"):]
    return f"{gate} {sel}"


def scope_css(css: str, gate: str) -> str:
    """
    Bind every rule in a stylesheet to `gate`.

    @keyframes and @font-face are emitted unchanged (they define names, not
    targets). @media blocks are recursed into so their inner rules are gated.
    """
    out = []
    for block in _split_top_level_blocks(css):
        if "{" not in block:
            out.append(block)
            continue
        prelude, body = block.split("{", 1)
        body = body.rstrip()
        if body.endswith("}"):
            body = body[:-1]
        # Comments sitting above a rule belong to the output, not to the
        # selector list: gluing them into the selector would break the rule.
        comments = re.findall(r"/\*.*?\*/", prelude, re.S)
        head = re.sub(r"/\*.*?\*/", " ", prelude, flags=re.S).strip()
        for c in comments:
            out.append(c)
        if not head:
            continue

        if head.startswith("@keyframes") or head.startswith("@font-face"):
            out.append(block)
        elif head.startswith("@media") or head.startswith("@supports"):
            out.append(f"{head} {{\n{scope_css(body, gate)}\n}}")
        else:
            gated = ", ".join(
                _gate_selector(s, gate) for s in head.split(",") if s.strip()
            )
            out.append(f"{gated} {{{body}}}")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# Browser runtime.
#
# Runs once per page (idempotent across Streamlit reruns, reinstalled only when
# its code changes). It:
#   1. keeps <html data-ds-theme> in step with Streamlit's own theme source
#      (the stored menu choice, or the OS setting for "System");
#   2. makes switching smooth: a click on Light / Dark / System in the menu is
#      captured BEFORE Streamlit acts, the current screen is frozen as a View
#      Transition snapshot, the click is replayed, and the new theme is revealed
#      as a circle expanding from the point you clicked. Browsers without View
#      Transitions get a 0.6s colour cross-fade instead;
#   3. hosts each theme's own interactive field: dark_fx.py (circuit field)
#      and light_fx.py (lab lattice). Each one renders only in its theme.
# The runtime adds no styling of its own outside a switch.
# ---------------------------------------------------------------------------
_RUNTIME_JS = r"""
(function () {
  "use strict";
  var W = window, D = document, ROOT = D.documentElement;
  var ATTR = "__ATTR__", VERSION = "__VERSION__", REVEAL_MS = 760;
  var mqDark = W.matchMedia("(prefers-color-scheme: dark)");
  var mqReduce = W.matchMedia("(prefers-reduced-motion: reduce)");
  var cleanups = [], listeners = [];

  function on(target, type, fn, opts) {
    target.addEventListener(type, fn, opts);
    cleanups.push(function () { target.removeEventListener(type, fn, opts); });
  }
  function storedPick() {
    try {
      for (var i = 0; i < W.localStorage.length; i++) {
        var k = W.localStorage.key(i);
        if (k && k.indexOf("stActiveTheme") === 0) return JSON.parse(W.localStorage.getItem(k)) || "System";
      }
    } catch (e) {}
    return "System";
  }
  function resolve(pick) {
    return (pick === "Light" || pick === "Dark") ? pick.toLowerCase() : (mqDark.matches ? "dark" : "light");
  }
  function current() { return resolve(storedPick()); }
  function setTheme(v, how) {
    if (ROOT.getAttribute(ATTR) === v) return;
    ROOT.setAttribute(ATTR, v);
    for (var i = 0; i < listeners.length; i++) { try { listeners[i](v, how); } catch (e) {} }
  }

  // Transition machinery only - inert while no switch is in progress.
  var style = D.createElement("style");
  style.setAttribute("data-ds-runtime-style", VERSION);
  style.textContent =
    "::view-transition-old(root),::view-transition-new(root){animation:none;mix-blend-mode:normal;}" +
    "html[data-ds-switching] *,html[data-ds-switching] *::before,html[data-ds-switching] *::after{" +
    "transition:background-color .6s ease,color .6s ease,border-color .6s ease,box-shadow .6s ease," +
    "fill .6s ease,stroke .6s ease !important;}";
  D.head.appendChild(style);

  var fadeTimer = 0;
  function crossFade() {
    ROOT.setAttribute("data-ds-switching", "");
    clearTimeout(fadeTimer);
    fadeTimer = setTimeout(function () { ROOT.removeAttribute("data-ds-switching"); }, 700);
  }

  var busy = false;
  function poll() {
    if (busy) return;
    var v = current();
    if (ROOT.getAttribute(ATTR) === null) { setTheme(v, "init"); return; }
    if (ROOT.getAttribute(ATTR) !== v) { crossFade(); setTheme(v, "fade"); }
  }
  poll();
  var pollId = setInterval(poll, 200);
  cleanups.push(function () { clearInterval(pollId); });
  on(mqDark, "change", poll);

  var replaying = false;
  on(D, "click", function (e) {
    if (replaying) return;
    var btn = e.target && e.target.closest ? e.target.closest('[data-testid^="stMainMenuItem-theme-"]') : null;
    if (!btn) return;
    var target = resolve((btn.getAttribute("data-testid") || "").split("-").pop());
    if (target === ROOT.getAttribute(ATTR)) return;
    if (!D.startViewTransition || mqReduce.matches) { crossFade(); return; }

    // Freeze the current screen BEFORE Streamlit applies anything.
    e.preventDefault(); e.stopImmediatePropagation();
    var r = btn.getBoundingClientRect();
    var x = e.clientX || (r.left + r.width / 2), y = e.clientY || (r.top + r.height / 2);
    var radius = Math.hypot(Math.max(x, W.innerWidth - x), Math.max(y, W.innerHeight - y));
    busy = true;
    var vt;
    try {
      vt = D.startViewTransition(function () {
        return new Promise(function (done) {
          replaying = true; try { btn.click(); } finally { replaying = false; }
          var t0 = performance.now();
          (function wait() {
            // Timers, not animation frames: rendering is paused during this step.
            var v = current();
            if (v === target || performance.now() - t0 > 1500) { setTheme(v, "reveal"); setTimeout(done, 60); }
            else setTimeout(wait, 16);
          })();
        });
      });
    } catch (err) {
      busy = false; replaying = true; try { btn.click(); } finally { replaying = false; }
      return;
    }
    vt.ready.then(function () {
      ROOT.animate(
        { clipPath: ["circle(0px at " + x + "px " + y + "px)", "circle(" + radius + "px at " + x + "px " + y + "px)"] },
        { duration: REVEAL_MS, easing: "cubic-bezier(.65,0,.35,1)", pseudoElement: "::view-transition-new(root)" }
      );
    }).catch(function () {});
    vt.finished.then(function () { busy = false; }, function () { busy = false; });
  }, true);

  // Header theme button: switch Streamlit's own theme without opening its menu on
  // screen and without a server round trip. The menu is opened invisibly (CSS hides
  // menu popovers while html[data-ds-menu-hidden] is set), the matching theme item is
  // clicked at the button's position so the reveal starts from the button, and the
  // menu is closed again before it is shown.
  function menuButton() {
    return D.querySelector('[data-testid="stMainMenu"] button') || D.querySelector('[data-testid="stMainMenuButton"]');
  }
  function menuOpen() { return !!D.querySelector('[data-testid^="stMainMenuItem"]'); }
  function closeMenu(done) {
    var t0 = performance.now();
    (function tick() {
      if (!menuOpen() || performance.now() - t0 > 1500) { done(); return; }
      D.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", code: "Escape", keyCode: 27, bubbles: true }));
      setTimeout(function () {
        if (menuOpen()) { var b = menuButton(); if (b) b.click(); }
        setTimeout(tick, 60);
      }, 40);
    })();
  }
  var switching = false;
  on(D, "click", function (e) {
    var tb = e.target && e.target.closest ? e.target.closest("[data-ds-theme-btn]") : null;
    if (!tb || switching || busy) return;
    e.preventDefault();
    var mb = menuButton();
    if (!mb) return;
    var target = ROOT.getAttribute(ATTR) === "dark" ? "Light" : "Dark";
    var r = tb.getBoundingClientRect();
    var x = r.left + r.width / 2, y = r.top + r.height / 2;
    switching = true;
    ROOT.setAttribute("data-ds-menu-hidden", "");
    function finish() {
      // The reveal replays the item click inside a view transition, a moment later;
      // close the menu only once the theme has really changed (or after 2.5 s).
      var want = target.toLowerCase(), t1 = performance.now();
      (function waitTheme() {
        if (current() !== want && performance.now() - t1 < 2500) { setTimeout(waitTheme, 30); return; }
        closeMenu(function () {
          setTimeout(function () { ROOT.removeAttribute("data-ds-menu-hidden"); switching = false; }, 80);
        });
      })();
    }
    mb.click();
    var t0 = performance.now();
    (function pick() {
      var item = D.querySelector('[data-testid="stMainMenuItem-theme-' + target + '"]');
      if (item) {
        item.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, clientX: x, clientY: y, view: W }));
        finish();
        return;
      }
      if (performance.now() - t0 < 1500) setTimeout(pick, 16); else finish();
    })();
  });

  W.__dsRuntime = {
    version: VERSION,
    theme: function () { return ROOT.getAttribute(ATTR); },
    onTheme: function (fn) { listeners.push(fn); },
    addCleanup: function (fn) { cleanups.push(fn); },
    destroy: function () {
      var c = cleanups.splice(0);
      for (var i = 0; i < c.length; i++) { try { c[i](); } catch (e) {} }
      style.remove(); clearTimeout(fadeTimer); ROOT.removeAttribute("data-ds-switching");
    }
  };
})();
"""


def _runtime_bundle() -> Tuple[str, str]:
    """The full runtime source and its content hash (used as its version)."""
    code = (_RUNTIME_JS.replace("__ATTR__", THEME_ATTR) + "\n" + THUNDER_FIELD_JS
            + "\n" + LIGHT_FIELD_JS)
    version = hashlib.sha1(code.encode("utf-8")).hexdigest()[:12]
    return code.replace("__VERSION__", version), version


def runtime_loader_html() -> str:
    """
    A <script> that installs the runtime into the page once. Streamlit reruns
    re-send it; the version check makes those reruns a no-op, and a changed
    runtime replaces the old one cleanly instead of stacking a second copy.
    """
    code, version = _runtime_bundle()
    payload = json.dumps(code).replace("</", "<\\/")
    v = json.dumps(version)
    return (
        "<script>(function(){var w=window,cur=w.__dsRuntime;"
        "if(cur&&cur.version===" + v + ")return;"
        "if(cur&&cur.destroy){try{cur.destroy();}catch(e){}}"
        "var old=document.querySelectorAll('script[data-ds-runtime]');"
        "for(var i=0;i < old.length;i++)old[i].remove();"
        "var s=document.createElement('script');s.setAttribute('data-ds-runtime'," + v + ");"
        "s.textContent=" + payload + ";document.head.appendChild(s);})();</script>"
    )


# Header theme button, styled like the Privacy button next to it in each theme.
# Lives outside the frozen theme files; gated on the same html attribute as they are.
THEME_BUTTON_CSS = """
.ds-theme-btn{box-sizing:border-box;width:100%;height:44px;display:flex;align-items:center;justify-content:center;
  border-radius:999px;border:1px solid #FFFFFF;cursor:pointer;padding:0;color:rgb(30,27,75);
  background:linear-gradient(#FFFFFF 0%,#F5F3EF 100%);
  box-shadow:inset 0 1.5px 1.5px #FFFFFF,inset 0 -1.5px 2px rgba(0,0,0,.05),0 6px 18px -2px rgba(40,35,70,.08),0 1px 3px rgba(0,0,0,.04);
  transition:background .22s cubic-bezier(.16,1,.3,1),box-shadow .22s cubic-bezier(.16,1,.3,1),border-color .22s cubic-bezier(.16,1,.3,1);}
.ds-theme-btn:hover{border-color:rgba(79,70,229,.35);background:linear-gradient(#FFFFFF 0%,#EDEAE2 100%);
  box-shadow:inset 0 1.5px 2px #FFFFFF,inset 0 -1.5px 2px rgba(0,0,0,.05),0 10px 24px rgba(40,35,70,.12),0 0 14px rgba(79,70,229,.10);}
.ds-theme-btn:focus-visible{outline:2px solid rgba(79,70,229,.6);outline-offset:2px;}
.ds-theme-btn .ds-icon{width:20px;height:20px;display:block;background-color:currentColor;
  -webkit-mask:var(--ds-icon) center/20px 20px no-repeat;mask:var(--ds-icon) center/20px 20px no-repeat;}
.ds-theme-btn .ds-moon{--ds-icon:url("data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 24 24%22 fill=%22none%22 stroke=%22black%22 stroke-width=%221.8%22 stroke-linecap=%22round%22 stroke-linejoin=%22round%22%3E%3Cpath d=%22M20.5 14.2A8.5 8.5 0 1 1 9.8 3.5a6.6 6.6 0 0 0 10.7 10.7z%22/%3E%3C/svg%3E");}
.ds-theme-btn .ds-sun{--ds-icon:url("data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 24 24%22 fill=%22none%22 stroke=%22black%22 stroke-width=%221.8%22 stroke-linecap=%22round%22%3E%3Ccircle cx=%2212%22 cy=%2212%22 r=%224.2%22/%3E%3Cpath d=%22M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M5.3 18.7l1.6-1.6M17.1 6.9l1.6-1.6%22/%3E%3C/svg%3E");}
.ds-theme-btn .ds-sun{display:none;}
html[data-ds-theme="dark"] .ds-theme-btn{border-radius:14px;border-color:rgba(255,255,255,.08);color:rgb(234,245,239);
  background:linear-gradient(rgb(22,48,38) 0%,rgb(11,24,19) 100%);
  box-shadow:inset 0 1px 1px rgba(255,255,255,.06),0 4px 12px rgba(0,0,0,.5);}
html[data-ds-theme="dark"] .ds-theme-btn:hover{border-color:rgba(39,213,139,.4);
  background:linear-gradient(rgb(25,58,44) 0%,rgb(16,42,34) 100%);
  box-shadow:inset 0 1px 1px rgba(255,255,255,.12),0 8px 18px rgba(0,0,0,.6);}
html[data-ds-theme="dark"] .ds-theme-btn:focus-visible{outline-color:rgba(39,213,139,.7);}
html[data-ds-theme="dark"] .ds-theme-btn .ds-moon{display:none;}
html[data-ds-theme="dark"] .ds-theme-btn .ds-sun{display:block;}
html[data-ds-menu-hidden] [data-floating-ui-portal],
html[data-ds-menu-hidden] [data-baseweb="popover"]{opacity:0!important;pointer-events:none!important;}
"""

def theme_button_html() -> str:
    """
    The header theme button. It works entirely in the browser (the theme runtime handles
    the click), so switching is instant, needs no server round trip and keeps files loaded.
    Shows a moon in light mode and a sun in dark mode.
    """
    # Icons are CSS masks on plain spans: st.html removes inline SVG.
    return (f'<button type="button" class="ds-theme-btn" data-ds-theme-btn="1" '
            f'title="Switch to the other theme (light / dark). Your files stay loaded." '
            f'aria-label="Switch between light and dark theme">'
            '<span class="ds-icon ds-moon"></span><span class="ds-icon ds-sun"></span></button>')
