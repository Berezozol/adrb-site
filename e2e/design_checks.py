"""Design-system tables of design/README.md and browser-side helpers (stage D3).

The tables are copied from the "Club" direction (colour tokens, contrast pairs) so a change of
the stylesheet that drifts from the document fails a test; the browser computes the values.
"""

# --- AC-1: colour tokens, ``(light, dark)`` hex -------------------------------------------------
TOKENS: dict[str, tuple[str, str]] = {
    "--bg": ("#FBF4E6", "#221A1C"),
    "--surface": ("#FFFAF0", "#2E2326"),
    "--surface-2": ("#F3E8D2", "#3A2D31"),
    "--text": ("#2A1F17", "#F7ECDD"),
    "--muted": ("#5C4B3D", "#D0BFAE"),
    "--pri": ("#1E4D3B", "#A7D6B4"),
    "--hero": ("#1E4D3B", "#36232C"),
    "--on-hero": ("#FBF4E6", "#F7ECDD"),
    "--hero-muted": ("#E3D9C0", "#D9C7B6"),
    "--act": ("#F0A04B", "#F2A65E"),
    "--on-act": ("#2A1608", "#251508"),
    "--act-edge": ("#8F4A08", "#F2A65E"),
    "--date": ("#7A3B1D", "#F2B88C"),
    "--ok": ("#1B6B3E", "#8FD9A8"),
    "--maybe": ("#8A4B00", "#F4BC6A"),
    "--no": ("#A3281F", "#FFA39A"),
}

# --- AC-2: text pairs ``(foreground, background)`` from the contrast table ----------------------
MIN_TEXT_CONTRAST = 5.8
TEXT_PAIRS: tuple[tuple[str, str], ...] = (
    ("--text", "--bg"),
    ("--text", "--surface"),
    ("--text", "--surface-2"),
    ("--muted", "--bg"),
    ("--muted", "--surface"),
    ("--muted", "--surface-2"),
    ("--pri", "--bg"),
    ("--pri", "--surface"),
    ("--pri", "--surface-2"),
    ("--on-hero", "--hero"),
    ("--hero-muted", "--hero"),
    ("--on-act", "--act"),
    ("--date", "--bg"),
    ("--date", "--surface"),
    ("--date", "--surface-2"),
    ("--ok", "--bg"),
    ("--ok", "--surface"),
    ("--maybe", "--bg"),
    ("--maybe", "--surface"),
    ("--no", "--bg"),
    ("--no", "--surface"),
    ("--bg", "--pri"),  # text on a filled pill: current language, current filter
)

# Shared by the JS snippets below: parse any CSS colour through a canvas, WCAG 2.x ratio.
_JS_LIB = """
const toRgb = (value) => {
  const ctx = document.createElement('canvas').getContext('2d', {willReadFrequently: true});
  ctx.clearRect(0, 0, 1, 1);
  ctx.fillStyle = '#000';
  ctx.fillStyle = value;
  ctx.fillRect(0, 0, 1, 1);
  const [r, g, b, a] = ctx.getImageData(0, 0, 1, 1).data;
  return {r, g, b, a: a / 255};
};
const lum = ({r, g, b}) => {
  const f = (c) => {
    c /= 255;
    return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
  };
  return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
};
const ratio = (x, y) => {
  const [hi, lo] = [lum(x), lum(y)].sort((p, q) => q - p);
  return (hi + 0.05) / (lo + 0.05);
};
const hex = ({r, g, b}) =>
  '#' + [r, g, b].map((c) => c.toString(16).padStart(2, '0')).join('').toUpperCase();
const tokenColor = (name) => {
  const probe = document.createElement('i');
  probe.style.color = `var(${name})`;
  document.body.appendChild(probe);
  const value = getComputedStyle(probe).color;
  probe.remove();
  return toRgb(value);
};
const backdrop = (el) => {
  // The first opaque background up the tree (the page has no gradients behind text).
  for (let node = el; node; node = node.parentElement) {
    const color = toRgb(getComputedStyle(node).backgroundColor);
    if (color.a === 1) return color;
  }
  return toRgb(getComputedStyle(document.documentElement).backgroundColor);
};
const ownText = (el) =>
  [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim() !== '');
const visible = (el) => {
  const box = el.getBoundingClientRect();
  const style = getComputedStyle(el);
  return box.width > 0 && box.height > 0 && style.visibility !== 'hidden';
};
"""

JS_TOKENS = (
    "(names) => {"
    + _JS_LIB
    + "return Object.fromEntries(names.map((name) => [name, hex(tokenColor(name))]));}"
)

JS_PAIR_RATIOS = (
    "(pairs) => {"
    + _JS_LIB
    + "return pairs.map(([fg, bg]) => [fg, bg, ratio(tokenColor(fg), tokenColor(bg))]);}"
)

# Text elements under ``root``: ``[description, ratio]`` of each against its real backdrop.
JS_TEXT_RATIOS = (
    "(root) => {"
    + _JS_LIB
    + """
  const rows = [];
  for (const el of [root, ...root.querySelectorAll('*')]) {
    if (!ownText(el) || !visible(el)) continue;
    const fg = toRgb(getComputedStyle(el).color);
    const label = el.tagName.toLowerCase() + '.' + (el.className.baseVal ?? el.className)
      + ' "' + el.textContent.trim().slice(0, 30) + '"';
    rows.push([label, ratio(fg, backdrop(el)), hex(fg), hex(backdrop(el))]);
  }
  return rows;
}"""
)

# The element's own colour and background (a button whose text sits directly on its fill).
JS_SELF_RATIO = (
    "(el) => {"
    + _JS_LIB
    + """
  const fg = toRgb(getComputedStyle(el).color);
  const bg = toRgb(getComputedStyle(el).backgroundColor);
  return [ratio(fg, bg), hex(fg), hex(bg)];
}"""
)

JS_FONT_FAMILIES = """async () => {
  await document.fonts.ready;
  return [...document.fonts]
    .filter((face) => face.status === 'loaded')
    .map((face) => face.family.replace(/["']/g, ''));
}"""

# Interactive elements that are smaller than the touch target; inline links in running text
# (display: inline) and the visually hidden skip link are exempt, as in WCAG 2.5.8. Height must
# reach ``minimum`` everywhere; width too, except for text links (a short word such as "Blog" in
# a breadcrumb cannot be 44 px wide) which need WCAG 2.5.8's 24 px.
JS_SMALL_TARGETS = """(minimum) => {
  const small = [];
  const selector = 'a[href], button, summary, input:not([type=hidden]), select, textarea';
  for (const el of document.querySelectorAll(selector)) {
    const style = getComputedStyle(el);
    const box = el.getBoundingClientRect();
    if (box.width === 0 || box.height === 0 || style.visibility === 'hidden') continue;
    if (el.closest('.visually-hidden, .skip')) continue;
    if (style.display === 'inline') continue;
    const minWidth = el.matches('a[href]') && el.textContent.trim() ? 24 : minimum;
    if (box.height < minimum - 0.5 || box.width < minWidth - 0.5) {
      const name = (el.textContent || el.name || '').trim().slice(0, 30);
      small.push(el.tagName.toLowerCase() + ' "' + name + '" '
        + Math.round(box.width) + 'x' + Math.round(box.height));
    }
  }
  return small;
}"""

# The focus ring of an element against its own background: ``[ratio, outline colour, background,
# outline style, outline width]`` (the focus ring is a graphical object: 3:1, WCAG 1.4.11).
JS_FOCUS_RING = (
    "(el) => {"
    + _JS_LIB
    + """
  const style = getComputedStyle(el);
  const ring = toRgb(style.outlineColor);
  const bg = backdrop(el);
  return [ratio(ring, bg), hex(ring), hex(bg), style.outlineStyle, parseFloat(style.outlineWidth)];
}"""
)


# --- critique pass N7-N11: computed styles of plain boxes and token values ---------------------

# ``{--token: computed rgb()}`` for colour tokens, resolved in the current theme.
JS_VAR_COLORS = """(names) => Object.fromEntries(names.map((name) => {
  const probe = document.createElement('i');
  probe.style.color = `var(${name})`;
  document.body.appendChild(probe);
  const value = getComputedStyle(probe).color;
  probe.remove();
  return [name, value];
}))"""

# A length token as a computed length of the given property: ``[property, token]`` -> ``"16px"``.
JS_VAR_LENGTH = """([property, name]) => {
  const probe = document.createElement('i');
  probe.style[property] = `var(${name})`;
  document.body.appendChild(probe);
  const value = getComputedStyle(probe)[property];
  probe.remove();
  return value;
}"""

# The paint of one element: background, shadow, corner radii and the four borders.
JS_BOX_STYLE = """el => {
  const s = getComputedStyle(el);
  const sides = ['Top', 'Right', 'Bottom', 'Left'];
  return {
    background: s.backgroundColor,
    shadow: s.boxShadow,
    radii: ['TopLeft', 'TopRight', 'BottomRight', 'BottomLeft']
      .map((corner) => s['border' + corner + 'Radius']),
    borders: Object.fromEntries(sides.map((side) => [side, {
      width: s['border' + side + 'Width'],
      style: s['border' + side + 'Style'],
      color: s['border' + side + 'Color'],
    }])),
  };
}"""

# The element and its direct children, one paint record each (to find the box that carries a rule).
JS_BOX_AND_CHILDREN = """el => [el, ...el.children].map((node) => {
  const s = getComputedStyle(node);
  const border = (side) => ({
    width: s['border' + side + 'Width'], style: s['border' + side + 'Style'],
    color: s['border' + side + 'Color'],
  });
  return {
    name: node.tagName.toLowerCase() + '.' + (node.className.baseVal ?? node.className),
    background: s.backgroundColor, top: border('Top'), right: border('Right'),
    bottom: border('Bottom'), left: border('Left'),
  };
})"""

# Number of text lines of an element now and with ``overflow-wrap: normal``: if both are equal,
# no word was broken in the middle (a word longer than the line would add lines when broken).
JS_WORD_BREAKS = """el => {
  const lines = (node) => {
    const lineHeight = parseFloat(getComputedStyle(node).lineHeight)
      || parseFloat(getComputedStyle(node).fontSize) * 1.5;
    return Math.round(node.getBoundingClientRect().height / lineHeight);
  };
  const before = lines(el);
  const wrap = el.style.overflowWrap;
  el.style.overflowWrap = 'normal';
  const normal = lines(el);
  el.style.overflowWrap = wrap;
  return {lines: before, normal, overflow: el.scrollWidth - el.clientWidth};
}"""

# WCAG 2.5.8 walk at 360 px: every visible interactive element is at least ``minimum`` px high,
# inline links in running text of a post, a biography or the history are the only exception.
JS_TOUCH_TARGET_WALK = """(minimum) => {
  const small = [];
  const selector = 'a[href], button, summary, input:not([type=hidden]), select';
  for (const el of document.querySelectorAll(selector)) {
    if (el.closest('.rich-text, .bio, .history-section, .visually-hidden, .skip')) continue;
    const box = el.getBoundingClientRect();
    if (box.width === 0 || box.height === 0) continue;
    if (getComputedStyle(el).visibility === 'hidden') continue;
    if (box.height < minimum - 0.5) {
      const name = (el.textContent || el.name || '').trim().slice(0, 30);
      small.push(el.tagName.toLowerCase() + ' "' + name + '" '
        + Math.round(box.width) + 'x' + Math.round(box.height));
    }
  }
  return small;
}"""
