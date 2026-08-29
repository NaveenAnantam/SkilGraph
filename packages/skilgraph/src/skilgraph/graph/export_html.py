from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from skilgraph.graph.store import graph_path, load_graph
from skilgraph.paths import load_config, utc_now

NODE_COLORS = {
    "skill": "#14b8a6",
    "reference": "#8b5cf6",
    "section": "#64748b",
    "issue": "#f59e0b",
}

EDGE_COLORS = {
    "has_reference": "#8b5cf6",
    "has_section": "#64748b",
    "affects": "#f59e0b",
    "shared_tags": "#14b8a6",
    "uses_skill": "#22d3ee",
    "related_skill": "#0ea5e9",
    "related_keywords": "#06b6d4",
    "co_target": "#eab308",
}
SKILL_EDGE_TYPES = frozenset(
    {"shared_tags", "uses_skill", "related_skill", "related_keywords", "co_target"}
)


def default_html_path(root: Path) -> Path:
    config = load_config(root)
    rel = config.get("graph", {}).get("html_output", ".skilgraph/graph.html")
    path = Path(rel)
    if path.is_absolute():
        return path
    return root / path


def export_graph_html(root: Path, output: Path | None = None) -> Path:
    """Export the skill graph as a self-contained interactive HTML file."""
    graph = load_graph(root)
    out = output or default_html_path(root)
    out.parent.mkdir(parents=True, exist_ok=True)

    payload = {
        "built_at": graph.get("built_at", graph.get("updated_at", "")),
        "node_count": graph.get("node_count", len(graph.get("nodes", []))),
        "edge_count": graph.get("edge_count", len(graph.get("edges", []))),
        "nodes": graph.get("nodes", []),
        "edges": graph.get("edges", []),
        "exported_at": utc_now(),
        "source": str(graph_path(root).relative_to(root)).replace("\\", "/"),
    }

    out.write_text(_render_html(payload), encoding="utf-8")
    return out


def _render_html(payload: dict[str, Any]) -> str:
    data_json = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    node_colors_json = json.dumps(NODE_COLORS)
    edge_colors_json = json.dumps(EDGE_COLORS)
    skill_edge_types_json = json.dumps(sorted(SKILL_EDGE_TYPES))

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>SkilGraph — Skill Graph</title>
  <style>
    :root {{
      --bg: #0f172a;
      --panel: #1e293b;
      --text: #e2e8f0;
      --muted: #94a3b8;
      --border: #334155;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, sans-serif;
      background: var(--bg);
      color: var(--text);
      height: 100vh;
      display: grid;
      grid-template-rows: auto 1fr;
    }}
    header {{
      padding: 12px 16px;
      border-bottom: 1px solid var(--border);
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      align-items: center;
      justify-content: space-between;
      background: var(--panel);
    }}
    header h1 {{ margin: 0; font-size: 1.1rem; font-weight: 600; }}
    .stats {{ color: var(--muted); font-size: 0.85rem; }}
    .filters {{ display: flex; gap: 8px; flex-wrap: wrap; }}
    .filters label {{
      display: inline-flex;
      align-items: center;
      gap: 4px;
      font-size: 0.8rem;
      cursor: pointer;
      padding: 4px 8px;
      border-radius: 6px;
      background: var(--bg);
      border: 1px solid var(--border);
    }}
    main {{
      display: grid;
      grid-template-columns: 1fr 320px;
      min-height: 0;
    }}
    #canvas-wrap {{
      position: relative;
      overflow: hidden;
      background: radial-gradient(circle at 20% 20%, #111827 0%, var(--bg) 55%);
    }}
    canvas {{ display: block; width: 100%; height: 100%; cursor: grab; }}
    canvas:active {{ cursor: grabbing; }}
    aside {{
      border-left: 1px solid var(--border);
      background: var(--panel);
      padding: 16px;
      overflow: auto;
    }}
    aside h2 {{ margin: 0 0 8px; font-size: 0.95rem; }}
    .detail {{ font-size: 0.85rem; line-height: 1.5; color: var(--muted); }}
    .detail strong {{ color: var(--text); }}
    .legend {{ display: grid; gap: 6px; margin-top: 16px; }}
    .legend-item {{ display: flex; align-items: center; gap: 8px; font-size: 0.8rem; }}
    .dot {{ width: 10px; height: 10px; border-radius: 50%; }}
    .hint {{ margin-top: 16px; font-size: 0.75rem; color: var(--muted); }}
    @media (max-width: 900px) {{
      main {{ grid-template-columns: 1fr; grid-template-rows: 1fr auto; }}
      aside {{ border-left: none; border-top: 1px solid var(--border); max-height: 40vh; }}
    }}
  </style>
</head>
<body>
  <header>
    <div>
      <h1>SkilGraph Skill Graph</h1>
      <div class="stats" id="stats"></div>
    </div>
    <div class="filters" id="filters"></div>
  </header>
  <main>
    <div id="canvas-wrap"><canvas id="graph"></canvas></div>
    <aside>
      <h2 id="node-title">Select a node</h2>
      <div class="detail" id="node-detail">Click a node to inspect skills, references, sections, and logged issues.</div>
      <div class="legend" id="legend"></div>
      <p class="hint">Drag to pan. Scroll to zoom. Toggle types to filter.</p>
    </aside>
  </main>
  <script id="graph-data" type="application/json">{data_json}</script>
  <script>
    const GRAPH = JSON.parse(document.getElementById('graph-data').textContent);
    const NODE_COLORS = {node_colors_json};
    const EDGE_COLORS = {edge_colors_json};
    const SKILL_EDGE_TYPES = new Set({skill_edge_types_json});

    const canvas = document.getElementById('graph');
    const ctx = canvas.getContext('2d');
    const wrap = document.getElementById('canvas-wrap');
    let width = 0, height = 0, dpr = window.devicePixelRatio || 1;
    let pan = {{ x: 0, y: 0 }}, zoom = 1, dragging = false, last = null, selected = null;
    const enabledTypes = new Set(['skill', 'reference', 'section', 'issue']);

    function resize() {{
      width = wrap.clientWidth;
      height = wrap.clientHeight;
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      canvas.style.width = width + 'px';
      canvas.style.height = height + 'px';
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      draw();
    }}

    function layoutNodes() {{
      const byType = {{}};
      GRAPH.nodes.forEach((n, i) => {{
        byType[n.type] = byType[n.type] || [];
        byType[n.type].push(n);
      }});
      const types = Object.keys(byType);
      const cx = 0, cy = 0;
      types.forEach((type, ti) => {{
        const ring = 120 + ti * 90;
        const items = byType[type];
        items.forEach((n, i) => {{
          const angle = (i / items.length) * Math.PI * 2;
          n.x = cx + Math.cos(angle) * ring;
          n.y = cy + Math.sin(angle) * ring;
          n.vx = 0; n.vy = 0;
        }});
      }});
    }}

    function visibleNodes() {{
      return GRAPH.nodes.filter(n => enabledTypes.has(n.type));
    }}

    function visibleNodeSet() {{
      return new Set(visibleNodes().map(n => n.id));
    }}

    function simulate() {{
      const nodes = visibleNodes();
      const ids = visibleNodeSet();
      const edges = GRAPH.edges.filter(e => ids.has(e.source) && ids.has(e.target));
      for (let step = 0; step < 80; step++) {{
        nodes.forEach(n => {{ n.vx *= 0.85; n.vy *= 0.85; }});
        for (let i = 0; i < nodes.length; i++) {{
          for (let j = i + 1; j < nodes.length; j++) {{
            const a = nodes[i], b = nodes[j];
            let dx = a.x - b.x, dy = a.y - b.y;
            let dist = Math.hypot(dx, dy) || 1;
            const force = 800 / (dist * dist);
            dx = (dx / dist) * force;
            dy = (dy / dist) * force;
            a.vx += dx; a.vy += dy;
            b.vx -= dx; b.vy -= dy;
          }}
        }}
        edges.forEach(e => {{
          const a = nodes.find(n => n.id === e.source);
          const b = nodes.find(n => n.id === e.target);
          if (!a || !b) return;
          let dx = b.x - a.x, dy = b.y - a.y;
          let dist = Math.hypot(dx, dy) || 1;
          const force = (dist - 90) * 0.02;
          dx = (dx / dist) * force;
          dy = (dy / dist) * force;
          a.vx += dx; a.vy += dy;
          b.vx -= dx; b.vy -= dy;
        }});
        nodes.forEach(n => {{ n.x += n.vx; n.y += n.vy; }});
      }}
    }}

    function toScreen(x, y) {{
      return {{ x: (x + pan.x) * zoom + width / 2, y: (y + pan.y) * zoom + height / 2 }};
    }}

    function fromScreen(sx, sy) {{
      return {{ x: (sx - width / 2) / zoom - pan.x, y: (sy - height / 2) / zoom - pan.y }};
    }}

    function draw() {{
      ctx.clearRect(0, 0, width, height);
      const ids = visibleNodeSet();
      const nodes = visibleNodes();
      GRAPH.edges.forEach(e => {{
        if (!ids.has(e.source) || !ids.has(e.target)) return;
        const a = nodes.find(n => n.id === e.source);
        const b = nodes.find(n => n.id === e.target);
        if (!a || !b) return;
        const sa = toScreen(a.x, a.y), sb = toScreen(b.x, b.y);
        ctx.beginPath();
        ctx.moveTo(sa.x, sa.y);
        ctx.lineTo(sb.x, sb.y);
        ctx.strokeStyle = EDGE_COLORS[e.type] || '#475569';
        ctx.globalAlpha = SKILL_EDGE_TYPES.has(e.type) ? 0.9 : 0.45;
        ctx.lineWidth = SKILL_EDGE_TYPES.has(e.type) ? 2.5 : 1;
        ctx.stroke();
        ctx.globalAlpha = 1;
      }});
      nodes.forEach(n => {{
        const s = toScreen(n.x, n.y);
        const r = n.type === 'skill' ? 10 : 7;
        ctx.beginPath();
        ctx.arc(s.x, s.y, r, 0, Math.PI * 2);
        ctx.fillStyle = NODE_COLORS[n.type] || '#94a3b8';
        ctx.fill();
        if (selected === n.id) {{
          ctx.strokeStyle = '#fff';
          ctx.lineWidth = 2;
          ctx.stroke();
        }}
        if (n.type === 'skill') {{
          ctx.fillStyle = '#e2e8f0';
          ctx.font = '11px sans-serif';
          ctx.fillText(n.label, s.x + 12, s.y + 4);
        }}
      }});
    }}

    function pick(sx, sy) {{
      const p = fromScreen(sx, sy);
      let best = null, bestD = Infinity;
      visibleNodes().forEach(n => {{
        const d = Math.hypot(n.x - p.x, n.y - p.y);
        const r = n.type === 'skill' ? 12 : 10;
        if (d < r && d < bestD) {{ best = n; bestD = d; }}
      }});
      return best;
    }}

    function showNode(n) {{
      selected = n.id;
      document.getElementById('node-title').textContent = n.label;
      const lines = [
        ['Type', n.type],
        ['Source', n.source || ''],
        ['Description', n.description || ''],
      ];
      if (n.status) lines.push(['Status', n.status]);
      if (n.issue_type) lines.push(['Issue type', n.issue_type]);
      if (n.version) lines.push(['Version', n.version]);
      document.getElementById('node-detail').innerHTML = lines
        .filter(([, v]) => v)
        .map(([k, v]) => `<div><strong>${{k}}:</strong> ${{escapeHtml(String(v))}}</div>`)
        .join('');
      draw();
    }}

    function escapeHtml(s) {{
      return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
    }}

    function initFilters() {{
      const types = [...new Set(GRAPH.nodes.map(n => n.type))].sort();
      const el = document.getElementById('filters');
      types.forEach(type => {{
        const label = document.createElement('label');
        const cb = document.createElement('input');
        cb.type = 'checkbox'; cb.checked = true;
        cb.addEventListener('change', () => {{
          if (cb.checked) enabledTypes.add(type); else enabledTypes.delete(type);
          layoutNodes(); simulate(); draw();
        }});
        const dot = document.createElement('span');
        dot.className = 'dot';
        dot.style.background = NODE_COLORS[type] || '#94a3b8';
        label.append(cb, dot, type);
        el.append(label);
      }});
      const legend = document.getElementById('legend');
      types.forEach(type => {{
        const row = document.createElement('div');
        row.className = 'legend-item';
        row.innerHTML = `<span class="dot" style="background:${{NODE_COLORS[type] || '#94a3b8'}}"></span>${{type}}`;
        legend.append(row);
      }});
    }}

    document.getElementById('stats').textContent =
      `${{GRAPH.node_count}} nodes · ${{GRAPH.edge_count}} edges · built ${{GRAPH.built_at || 'unknown'}} · source ${{GRAPH.source}}`;

    canvas.addEventListener('wheel', e => {{
      e.preventDefault();
      zoom *= e.deltaY < 0 ? 1.08 : 0.92;
      zoom = Math.min(3, Math.max(0.2, zoom));
      draw();
    }});
    canvas.addEventListener('mousedown', e => {{
      dragging = true; last = {{ x: e.offsetX, y: e.offsetY }};
      const hit = pick(e.offsetX, e.offsetY);
      if (hit) showNode(hit);
    }});
    window.addEventListener('mouseup', () => {{ dragging = false; }});
    canvas.addEventListener('mousemove', e => {{
      if (!dragging || !last) return;
      pan.x += (e.offsetX - last.x) / zoom;
      pan.y += (e.offsetY - last.y) / zoom;
      last = {{ x: e.offsetX, y: e.offsetY }};
      draw();
    }});
    window.addEventListener('resize', () => {{ resize(); layoutNodes(); simulate(); }});

    initFilters();
    resize();
    layoutNodes();
    simulate();
    draw();
  </script>
</body>
</html>
"""
