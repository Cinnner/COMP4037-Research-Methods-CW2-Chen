"""
Interactive Treemap Builder (HTML)

Generates a self-contained HTML file with a Plotly treemap
mirroring the static figure produced by render_v7.py, plus
interactive features useful for exploration:

Output: 
treemap_interactive_v3.html 

Input:
treemap_payload.json

Author: Ouwen Chen
COMP4037 CW2, 2026
"""

"""HTML v3: 修正所有重叠 + 人口标准化声明"""
import json, numpy as np, re

with open('/home/treemap_payload.json') as f:
    P = json.load(f)

CHAPTER_MEAN = P['chapter_mean_growth']
def color_value(g):
    dev = g - CHAPTER_MEAN
    return float(np.sign(dev) * np.log1p(abs(dev)))

blocks = sorted(P['blocks'], key=lambda b: -b['block_f23'])
leaves = P['leaves']

ids, labels, parents, values, colors_val, hovers = ["Chapter I"], [], [""], [0], [0], []
labels.append("<b>Chapter I</b><br>Infectious & Parasitic")
hovers.append(f"<b>Chapter I: Infectious and Parasitic Diseases (A00–B99)</b><br>"
              f"Total FCE 2023/24: {P['chapter_total_f23']:,.0f}<br>"
              f"Total FCE 1998/99: {P['chapter_total_f98']:,.0f}<br>"
              f"25-year growth: +{CHAPTER_MEAN:.1f}%")

for b in blocks:
    bid = f"blk_{b['block_code']}"
    ids.append(bid)
    labels.append(f"<b>{b['block_code']}</b><br>{b['block_name']}")
    parents.append("Chapter I")
    values.append(0)
    colors_val.append(color_value(b['block_growth']))
    hovers.append(
        f"<b>{b['block_code']} — {b['block_name']}</b><br>"
        f"FCE 2023/24: {b['block_f23']:,.0f}<br>"
        f"FCE 1998/99: {b['block_f98']:,.0f}<br>"
        f"25-yr growth: {'+' if b['block_growth']>=0 else ''}{b['block_growth']:,.0f}%<br>"
        f"{b['n_leaves']} codes in block"
    )

for L in leaves:
    ids.append(L['code'])
    is_oth = L.get('type') == 'leaf_other' or L['code'].endswith('-OTH')
    if is_oth:
        m = re.search(r'\((\d+)\s*codes?\)', L['desc'])
        n = m.group(1) if m else '?'
        lab = f"<b>+{n} other codes</b>"
        hov = f"<b>{L['block_code']}-Others ({n} codes)</b><br>"
    else:
        d = L['desc']; d_short = d[:30] + ('…' if len(d)>30 else '')
        lab = f"<b>{L['code']}</b><br>{d_short}"
        hov = f"<b>{L['code']} — {L['desc']}</b><br>"
    labels.append(lab); parents.append(f"blk_{L['block_code']}"); values.append(L['f23'])
    colors_val.append(color_value(L['growth']))
    hov += (f"FCE 2023/24: {L['f23']:,.0f}<br>"
            f"FCE 1998/99: {L['f98']:,.0f}<br>"
            f"25-yr growth: {'+' if L['growth']>=0 else ''}{L['growth']:,.0f}%<br>"
            f"vs Ch.I mean (+358%): "
            f"{'<b style=color:#8b0000>above</b>' if L['growth']>CHAPTER_MEAN else '<b style=color:#1a4e8a>below</b>'}<br>"
            f"Block: {L['block_code']} {L['block_name']}")
    if L['code'] == 'A41':
        hov += ("<br><br><b>— Additional evidence —</b><br>"
                "FCE +1,846% | Mean LOS 14.7 → 11.0 days<br>"
                "Emergency share 65% → 44%<br>"
                "<i>Consistent with Sepsis Six reclassification (2012)<br>"
                "or improved early-sepsis recognition</i>")
    hovers.append(hov)

max_dev = max(abs(c) for c in colors_val)
spark = P['a41_series']

payload_js = {
    'ids': ids, 'labels': labels, 'parents': parents, 'values': values,
    'colors_val': colors_val, 'hovers': hovers,
    'max_dev': max_dev, 'chapter_mean': CHAPTER_MEAN,
    'spark_years': [s['year']+0.5 for s in spark],
    'spark_fce': [s['fce']/1000 for s in spark],
    'spark_er': [s['er_pct'] for s in spark],
    'tick_vals': [color_value(g) for g in [-80, 358, 900, 3000, 10000]],
    'tick_labs': ['−80%','+358%<br>(Ch.I mean)','+900%','+3,000%','+10,000%'],
}

# Key: 布局改为固定列宽 + 左右两侧 min-width
# Sparkline 放入 side panel 独立 section，finding block 自适应
html = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Chapter I Treemap — Interactive | NHS HES 1998-2024</title>
<script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  html, body { height: 100%; }
  body { font-family: Arial, Helvetica, sans-serif; background: #fff; color: #222;
         display: flex; flex-direction: column; overflow: hidden; }

  header {
    padding: 14px 24px 10px;
    border-bottom: 1px solid #e0e0e0;
    flex-shrink: 0;
  }
  h1 { font-size: 18px; font-weight: 700; }
  .sub { font-size: 11.5px; color: #444; margin-top: 4px; line-height: 1.55; }
  .sub em { color: #666; font-style: italic; }

  /* Main layout: treemap grows, sidebar fixed width */
  #container {
    display: flex; flex: 1 1 auto;
    padding: 8px 16px; gap: 12px;
    min-height: 0;  /* crucial so flex children can scroll */
  }
  #tm {
    flex: 1 1 auto;
    min-width: 0;
    min-height: 0;
  }
  #side {
    flex: 0 0 360px;
    padding: 8px 10px;
    border-left: 1px solid #eee;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  #side h3 { font-size: 13px; color: #6d0000; margin-bottom: 4px; }

  .finding {
    background: #fafafa;
    border: 1px solid #ddd;
    padding: 8px 10px;
    font-size: 11px;
    line-height: 1.55;
    border-radius: 3px;
    flex-shrink: 0;
  }
  .finding b { color: #6d0000; }
  .finding ul { padding-left: 18px; margin-top: 4px; margin-bottom: 4px; }

  #spark-section {
    flex-shrink: 0;
    display: flex; flex-direction: column;
  }
  #spark {
    width: 100%;
    height: 180px;
    margin-bottom: 6px;
  }
  .hint {
    font-size: 10px;
    color: #777;
    line-height: 1.5;
  }

  footer {
    padding: 8px 24px 10px;
    font-size: 9.5px;
    color: #666;
    border-top: 1px solid #eee;
    line-height: 1.55;
    flex-shrink: 0;
  }
  footer .line2 { color: #777; font-style: italic; margin-top: 2px; }
</style>
</head>
<body>
<header>
  <h1>Inside the 358% Surge — Chapter I: Infectious &amp; Parasitic Diseases, 1998/99 – 2023/24</h1>
  <div class="sub">
    Focus cohort: All patients, both sexes, all ages &nbsp;|&nbsp;
    England (NHS HES only; Wales/PEDW excluded) &nbsp;|&nbsp;
    26 financial years 1998/99 – 2023/24<br>
    <em>Size = FCE 2023/24 &nbsp;·&nbsp; Colour = 25-year growth rate vs. Chapter mean (+358%) &nbsp;·&nbsp;
    Hierarchy: ICD-10 official block → 3-character code &nbsp;·&nbsp;
    <strong>Click any tile to zoom in; hover for full details.</strong></em>
  </div>
</header>

<div id="container">
  <div id="tm"></div>
  <div id="side">
    <section>
      <h3>Unique Observation</h3>
      <div class="finding">
        Chapter I's 358% growth is dominated by a handful of codes:
        <ul>
          <li><b>A41</b> <i>Other sepsis</i> — 43.0% of total increase</li>
          <li>A41 + A09 combined — 68.0%</li>
          <li>Top 5 codes — 87.1%</li>
        </ul>
        A41's simultaneous FCE rise (+1,846%), LOS decline (14.7 → 11.0 days)
        and falling emergency share (65% → 44%) are consistent with
        <b>either</b> diagnostic reclassification (UK Sepsis Six, 2012)
        <b>or</b> genuine early-sepsis recognition. These mechanisms cannot
        be separated from aggregated data.
      </div>
    </section>

    <section id="spark-section">
      <h3>A41 Sepsis — 25-year trajectory</h3>
      <div id="spark"></div>
      <div class="hint">
        <span style="color:#c0392b;">●</span> solid red = admissions (FCE, thousands; left axis)
        &nbsp;|&nbsp;
        <span style="color:#2980b9;">-</span>-- dashed blue = emergency share % (right axis).
        Dotted vertical = Sepsis Six launch (2012).
        The 2017/18 peak is a one-off HES re-coding audit.
      </div>
    </section>
  </div>
</div>

<footer>
  <b>Source:</b> NHS Hospital Episode Statistics (Admitted Patient Care, Primary diagnosis, 3-character), England only.
  Block grouping per WHO ICD-10 Volume 1, 2010 ed.
  COVID-19 (U07) codes belong to ICD-10 Chapter XXII and are excluded from Chapter I.
  <span class="line2">
    Growth rates computed from absolute FCE counts; England's population grew ~14% over the same period, so population-adjusted rates would be correspondingly lower.
    Blocks with &lt;0.5% share shown unlabelled due to space constraints.
  </span>
</footer>

<script>
const D = __PAYLOAD_JS__;

const treemap = {
  type: 'treemap',
  ids: D.ids, labels: D.labels, parents: D.parents, values: D.values,
  branchvalues: 'remainder',
  hovertext: D.hovers, hoverinfo: 'text',
  textfont: { family: 'Arial, sans-serif', size: 12 },
  pathbar: { visible: true, thickness: 24, textfont: { size: 11 } },
  tiling: { pad: 2, packing: 'squarify' },
  marker: {
    colors: D.colors_val,
    colorscale: [
      [0.0, '#0b3d78'], [0.22, '#3d7ab8'], [0.40, '#9ac1de'],
      [0.50, '#f5f5f5'],
      [0.60, '#f7a897'], [0.78, '#d9372a'], [1.0, '#6d0000']
    ],
    cmid: 0, cmin: -D.max_dev, cmax: D.max_dev,
    line: { color: 'white', width: 1.6 },
    colorbar: {
      title: { text: '25-yr growth<br>rate', font: { size: 12 } },
      tickvals: D.tick_vals, ticktext: D.tick_labs,
      thickness: 14, len: 0.65, x: 1.02
    }
  }
};

Plotly.newPlot('tm', [treemap], {
  margin: { t: 10, l: 5, r: 110, b: 5 },
  paper_bgcolor: 'white',
  autosize: true
}, { responsive: true, displayModeBar: true,
     toImageButtonOptions: { format: 'png', filename: 'chapter1_treemap', scale: 2 } });

// --- Sparkline ---
// The 2017 peak annotation and Sepsis Six marker must NOT collide.
// Sepsis Six at x=2012 (vertical line). Peak annotation anchored at 2017, arrow pointing up-left to avoid Sepsis Six label.
const peakIdx = D.spark_fce.indexOf(Math.max(...D.spark_fce));
const fceTrace = {
  x: D.spark_years, y: D.spark_fce,
  type: 'scatter', mode: 'lines', name: 'FCE (k)',
  line: { color: '#c0392b', width: 2.3 },
  fill: 'tozeroy', fillcolor: 'rgba(192,57,43,0.12)',
  hovertemplate: '%{x:.0f}: %{y:.0f}k FCE<extra></extra>'
};
const erTrace = {
  x: D.spark_years, y: D.spark_er,
  type: 'scatter', mode: 'lines', name: 'Emergency %',
  line: { color: '#2980b9', width: 1.4, dash: 'dash' },
  yaxis: 'y2',
  hovertemplate: '%{x:.0f}: %{y:.0f}% emergency<extra></extra>'
};
Plotly.newPlot('spark', [fceTrace, erTrace], {
  margin: { t: 22, l: 40, r: 38, b: 26 },
  xaxis: {
    tickmode: 'array',
    tickvals: [1998, 2005, 2012, 2017, 2023],
    showgrid: false, zeroline: false,
    tickfont: { size: 9 }
  },
  yaxis: {
    title: { text: 'FCE (k)', font: { size: 9 }, standoff: 4 },
    showgrid: false, zeroline: false,
    tickfont: { size: 9 }
  },
  yaxis2: {
    title: { text: 'ER %', font: { size: 9 }, standoff: 4 },
    overlaying: 'y', side: 'right',
    range: [40, 70],
    showgrid: false, zeroline: false,
    tickfont: { size: 9 }
  },
  shapes: [{
    type: 'line', x0: 2012, x1: 2012,
    yref: 'paper', y0: 0, y1: 1,
    line: { color: '#999', width: 1, dash: 'dot' }
  }],
  annotations: [
    {
      // Sepsis Six — label BELOW the axis top to stay out of peak area
      x: 2012, xref: 'x',
      y: 0.25, yref: 'paper',
      text: 'Sepsis Six<br>(2012)',
      showarrow: false,
      font: { size: 8, color: '#555', style: 'italic' },
      xanchor: 'left', yanchor: 'middle',
      xshift: 4, align: 'left',
      bgcolor: 'rgba(255,255,255,0.85)',
      borderpad: 2
    },
    {
      // 2017 peak — arrow points RIGHT-UP to the peak, label placed to the LEFT
      // so it does not collide with Sepsis Six vertical line
      x: D.spark_years[peakIdx], y: D.spark_fce[peakIdx],
      text: '2017/18 peak<br>(HES re-coding)',
      showarrow: true, arrowhead: 2,
      ax: 55, ay: 25,          // label offset toward the RIGHT-DOWN
      font: { size: 8, color: '#333' },
      arrowcolor: '#888', arrowwidth: 0.8,
      bgcolor: 'rgba(255,255,255,0.92)',
      borderpad: 2,
      xanchor: 'left'
    }
  ],
  showlegend: false,
  paper_bgcolor: 'white', plot_bgcolor: 'white'
}, { displayModeBar: false, responsive: true });
</script>
</body>
</html>
"""

html = html.replace('__PAYLOAD_JS__', json.dumps(payload_js, default=str))
with open('/home/treemap_interactive_v3.html', 'w') as f:
    f.write(html)
print(f"Saved: treemap_interactive_v3.html ({len(html):,} bytes)")
