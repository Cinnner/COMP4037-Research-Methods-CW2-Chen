"""
Static Treemap Renderer

Produces the main coursework figure: a nested squarified treemap
of NHS HES Chapter I admissions in England, 1998/99 to 2023/24.

Output：
treemap_v7.png
treemap_v7.pdf

Input：
treemap_payload.json

Author: Ouwen Chen
COMP4037 CW2, 2026
"""

"""v4: 关键修复
1. Sparkline 用 ax.inset_axes(bounds, transform=ax.transData) 直接嵌入 A41 方块
2. 所有文本标签严格裁剪不超出 rectangle
3. 小 block 的 title band 根据实际宽度决定显示策略
4. OTH 标签用短名 "+N others"

"""
import json
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
import matplotlib as mpl

mpl.rcParams['font.family'] = 'DejaVu Sans'
mpl.rcParams['pdf.fonttype'] = 42

with open('/home/treemap_payload.json') as f:
    P = json.load(f)

CHAPTER_MEAN = P['chapter_mean_growth']

# ============================================================
# Squarified treemap
# ============================================================
def squarify(sizes, x, y, w, h):
    total = sum(sizes)
    areas = [s/total*(w*h) for s in sizes]
    rects = []
    _sq_rec(areas, x, y, w, h, rects)
    return rects

def _worst_ratio(row, length):
    s = sum(row); mx = max(row); mn = min(row)
    if s == 0 or length == 0: return float('inf')
    return max((length*length*mx)/(s*s), (s*s)/(length*length*mn))

def _sq_rec(areas, x, y, w, h, rects):
    if not areas: return
    if len(areas) == 1:
        rects.append((x, y, w, h)); return
    short = min(w, h)
    row = [areas[0]]; i = 1
    while i < len(areas):
        if _worst_ratio(row + [areas[i]], short) <= _worst_ratio(row, short):
            row.append(areas[i]); i += 1
        else: break
    rs = sum(row)
    if w >= h:
        rw = rs/h; cy = y
        for a in row:
            rh_ = a/rw
            rects.append((x, cy, rw, rh_)); cy += rh_
        _sq_rec(areas[len(row):], x+rw, y, w-rw, h, rects)
    else:
        rh_ = rs/w; cx = x
        for a in row:
            rw_ = a/rh_
            rects.append((cx, y, rw_, rh_)); cx += rw_
        _sq_rec(areas[len(row):], x, y+rh_, w, h-rh_, rects)

# ============================================================
# Build hierarchy
# ============================================================
blocks = sorted(P['blocks'], key=lambda b: -b['block_f23'])
leaves_by_block = {}
for leaf in P['leaves']:
    leaves_by_block.setdefault(leaf['block_code'], []).append(leaf)

W, H = 1000, 620
block_rects = squarify([b['block_f23'] for b in blocks], 0, 0, W, H)

leaf_rects = {}
for blk, (bx, by, bw, bh) in zip(blocks, block_rects):
    # Reserve 18px top band for block title if possible
    band_h = min(18, bh*0.08) if bw*bh > 6000 else 0
    inner_y, inner_h = by + band_h, bh - band_h
    blk_leaves = sorted(leaves_by_block[blk['block_code']], key=lambda L: -L['f23'])
    inner = squarify([L['f23'] for L in blk_leaves], bx, inner_y, bw, inner_h)
    for L, rc in zip(blk_leaves, inner):
        leaf_rects[L['code']] = (rc, L, blk, (bx, by, bw, bh, band_h))

# Color
def color_value(g):
    dev = g - CHAPTER_MEAN
    return np.sign(dev) * np.log1p(abs(dev))
cmap = LinearSegmentedColormap.from_list('ch1',
    ['#0b3d78','#3d7ab8','#9ac1de','#f5f5f5','#f7a897','#d9372a','#6d0000'])
max_dev = max(abs(color_value(L['growth'])) for L in P['leaves'])
norm = TwoSlopeNorm(vmin=-max_dev, vcenter=0, vmax=max_dev)

def _tcol(rgba):
    r,g,b = rgba[:3]
    return 'white' if (0.299*r+0.587*g+0.114*b) < 0.55 else '#111'

def _short_desc(d, maxlen=22):
    if len(d) <= maxlen: return d
    return d[:maxlen-1] + '…'

# ============================================================
# Figure layout
# ============================================================
fig = plt.figure(figsize=(16, 10.5), dpi=120)
gs = fig.add_gridspec(3, 2,
    height_ratios=[0.09, 0.70, 0.21],
    width_ratios=[0.88, 0.12],
    hspace=0.025, wspace=0.02,
    left=0.02, right=0.98, top=0.98, bottom=0.02)

# ---- Title ----
ax_t = fig.add_subplot(gs[0,:]); ax_t.axis('off')
ax_t.text(0.5, 0.78,
    "Inside the 358% Surge: Which Codes Drove Chapter I Growth, 1998/99 – 2023/24?",
    fontsize=17.5, weight='bold', ha='center', va='center')
ax_t.text(0.5, 0.42,
    "Focus cohort: All patients, both sexes, all ages  |  England (NHS HES only; Wales/PEDW excluded)  |  "
    "26 financial years 1998/99 – 2023/24",
    fontsize=9.8, ha='center', va='center', color='#333')
ax_t.text(0.5, 0.14,
    "ICD-10 Chapter I (A00–B99): Certain infectious and parasitic diseases.   "
    "Size = FCE 2023/24   |   Color = 25-year growth rate vs. chapter mean (+358%)   |   "
    "Hierarchy: ICD-10 official block → 3-character code",
    fontsize=8.8, ha='center', va='center', style='italic', color='#555')

# ---- Treemap ----
ax = fig.add_subplot(gs[1, 0])
ax.set_xlim(0, W); ax.set_ylim(0, H); ax.invert_yaxis()
ax.set_aspect('auto'); ax.axis('off')

# Leaves
a41_rect = None
for code, ((lx, ly, lw, lh), L, blk, blk_geom) in leaf_rects.items():
    fc = cmap(norm(color_value(L['growth'])))
    ax.add_patch(patches.Rectangle((lx,ly), lw, lh,
        facecolor=fc, edgecolor='white', linewidth=1.4))
    if code == 'A41':
        a41_rect = (lx, ly, lw, lh)

# Block title bands (drawn after leaves so they sit on top)
for blk, (bx, by, bw, bh) in zip(blocks, block_rects):
    if bw*bh < 6000: continue
    band_h = min(18, bh*0.08)
    ax.add_patch(patches.Rectangle((bx, by), bw, band_h,
        facecolor='#1a1a1a', edgecolor='none', alpha=0.85, zorder=5))
    label = f"{blk['block_code']}   {blk['block_name']}"
    # Truncate to fit
    max_chars = int(bw / 6.2)
    if len(label) > max_chars:
        label = label[:max_chars-1] + '…'
    ax.text(bx + 4, by + band_h/2, label,
        fontsize=max(7, min(9.5, bw/90)),
        color='white', va='center', ha='left',
        weight='bold', zorder=6)

# Leaf labels
for code, ((lx, ly, lw, lh), L, blk, (bx, by, bw, bh, band_h)) in leaf_rects.items():
    fc = cmap(norm(color_value(L['growth'])))
    tc = _tcol(fc)
    if code == 'A41':
        # Top text only — sparkline fills lower portion
        ax.text(lx + 8, ly + 14, "A41   Other sepsis",
            fontsize=13.5, color=tc, weight='bold', va='top')
        ax.text(lx + 8, ly + 32, "FCE 2023/24: 230,023",
            fontsize=9.2, color=tc, va='top')
        ax.text(lx + 8, ly + 44, "+1,846% growth since 1998/99",
            fontsize=9.2, color=tc, va='top')
        ax.text(lx + 8, ly + 56, "43% of Chapter I's total increase",
            fontsize=8.8, color=tc, va='top', style='italic')
        continue
    if code == 'A09':
        ax.text(lx+5, ly+17, "A09", fontsize=13, color=tc, weight='bold', va='top')
        ax.text(lx+5, ly+33, "Gastroenteritis", fontsize=9.5, color=tc, va='top')
        ax.text(lx+5, ly+45, "(infectious & unspecified)", fontsize=7.8, color=tc, va='top')
        ax.text(lx+5, ly+59, f"137,090  |  +1,212%", fontsize=9, color=tc, va='top')
        continue
    if code == 'B34':
        ax.text(lx+5, ly+15, "B34", fontsize=11.5, color=tc, weight='bold', va='top')
        ax.text(lx+5, ly+28, "Viral infection,", fontsize=8.5, color=tc, va='top')
        ax.text(lx+5, ly+38, "unspecified site", fontsize=8.5, color=tc, va='top')
        ax.text(lx+5, ly+52, f"89,925  |  +141%", fontsize=8, color=tc, va='top')
        continue

    # OTH short name
    is_oth = L.get('type') == 'leaf_other' or code.endswith('-OTH')
    area = lw*lh
    if area < 1200 or lw < 30 or lh < 18:
        continue  # don't label tiny
    
    if is_oth:
        n_codes = L['desc'].split('(')[-1].rstrip(')').split()[0]
        main = f"+{n_codes} others"
        sub = f"{L['f23']:,.0f}"
    else:
        desc = _short_desc(L['desc'], maxlen=int(lw/6.5))
        main = f"{code}  {desc}" if lw > 70 else code
        sub = f"{L['f23']:,.0f}  |  {'+' if L['growth']>=0 else ''}{L['growth']:,.0f}%"

    if area > 8000:
        ax.text(lx+4, ly+13, main, fontsize=8.5, color=tc, weight='bold', va='top')
        if lh > 28:
            ax.text(lx+4, ly+26, sub, fontsize=7.3, color=tc, va='top')
    elif area > 3500:
        ax.text(lx+3, ly+11, code, fontsize=7.8, color=tc, weight='bold', va='top')
        if lh > 26:
            ax.text(lx+3, ly+22, f"{L['f23']:,.0f}", fontsize=6.8, color=tc, va='top')
    else:
        ax.text(lx+2, ly+10, code, fontsize=6.8, color=tc, weight='bold', va='top')

# ============================================================
# SPARKLINE: inset_axes directly inside A41 rectangle (data coords)
# ============================================================
if a41_rect:
    ax41_x, ax41_y, ax41_w, ax41_h = a41_rect
    # Sparkline占 A41 下方 43%，更严格的 padding
    pad_x = 8
    inset_x = ax41_x + pad_x
    inset_w = ax41_w - 2*pad_x
    inset_h = ax41_h * 0.42
    inset_y = ax41_y + ax41_h - inset_h - 8
    # Note: ax is y-inverted, so y0 in inset_axes should be the TOP of the inset in data coords
    # But since axes is inverted, higher y_data = lower on screen. So "bottom-of-A41 top-of-inset" is inset_y
    # Actually for inset_axes with transform=ax.transData, bounds [x, y, w, h] treat y as the BOTTOM in data space
    # Since we inverted y, data y increases downward; inset_axes uses bottom-left corner in the AXES coord convention
    # Easiest fix: use axes fraction instead
    # Convert (inset_x, inset_y, inset_w, inset_h) in data to axes fraction 
    ax_x0, ax_x1 = 0, W
    ax_y0, ax_y1 = H, 0  # because inverted
    frac_x = (inset_x - ax_x0) / (ax_x1 - ax_x0)
    frac_y_top = (inset_y - ax_y1) / (ax_y0 - ax_y1)  # top edge fraction from axis bottom (0 = top of visual)
    frac_w = inset_w / (ax_x1 - ax_x0)
    frac_h = inset_h / (ax_y0 - ax_y1)
    # In inset_axes (axes fraction), y=0 is bottom of visible axes; we want the inset's BOTTOM visual edge
    # visual bottom = inset_y + inset_h in data (since y-inverted, larger data y = lower on screen)
    visual_bottom_data_y = inset_y + inset_h
    frac_bottom = (ax_y0 - visual_bottom_data_y) / (ax_y0 - ax_y1)
    
    ax_sp = ax.inset_axes([frac_x, frac_bottom, frac_w, frac_h])

    series = P['a41_series']
    years = [s['year'] + 0.5 for s in series]
    fce = [s['fce']/1000 for s in series]
    er = [s['er_pct'] for s in series]

    ax_sp.set_facecolor('none')
    ax_sp.fill_between(years, 0, fce, color='#ffd9b8', alpha=0.35)
    ax_sp.plot(years, fce, color='#fff2e6', linewidth=2.2)
    ax_sp.axvline(2012, color='white', linestyle=':', linewidth=1.0, alpha=0.75)
    ax_sp.text(2012.3, max(fce)*0.78, "Sepsis Six\n2012",
               fontsize=6.8, color='white', style='italic', va='top',
               weight='bold')

    ax_sp.annotate("2017/18 peak (394k)\none-off HES recoding",
        xy=(2017.5, fce[19]), xytext=(2007, fce[19]-40),
        fontsize=7, color='white', weight='bold',
        arrowprops=dict(arrowstyle='->', color='white', lw=0.8),
        ha='center')

    ax_sp.set_xlim(1998, 2024.5)
    ax_sp.set_ylim(0, max(fce)*1.12)
    ax_sp.tick_params(axis='both', colors='white', labelsize=6.8, length=2.5)
    ax_sp.set_xticks([1998, 2005, 2012, 2017, 2023])
    ax_sp.set_xticklabels(['1998','2005','2012','2017','2023'], fontsize=6.8)
    ax_sp.set_yticks([0, 100, 200, 300, 400])
    ax_sp.set_yticklabels(['0','100k','200k','300k','400k'], fontsize=6.8)

    ax_sp2 = ax_sp.twinx()
    ax_sp2.plot(years, er, color='#b8e0ff', linewidth=1.4,
                linestyle=(0,(4,2)))
    ax_sp2.set_ylim(40, 70)
    ax_sp2.set_facecolor('none')
    # Hide the y-ticks entirely — ER% is shown only as a dashed shape, not labeled
    ax_sp2.set_yticks([])
    ax_sp2.tick_params(axis='y', length=0)
    # Inline labels at start and end of dashed line
    ax_sp2.text(1998.2, er[0], f"ER {er[0]:.0f}%",
                fontsize=6.5, color='#d6ecff', va='center', ha='left',
                weight='bold')
    ax_sp2.text(2024.3, er[-1], f"{er[-1]:.0f}%",
                fontsize=6.5, color='#d6ecff', va='center', ha='left',
                weight='bold', clip_on=False)
    for sp in ax_sp.spines.values():
        sp.set_color('white'); sp.set_linewidth(0.7)
    for sp in ax_sp2.spines.values():
        sp.set_color('white'); sp.set_linewidth(0.7)
    ax_sp.set_title("FCE (solid, thousands)   ―   Emergency share % (dashed)",
        fontsize=7.2, color='white', pad=3, loc='left')

# ============================================================
# Colorbar
# ============================================================
ax_cb = fig.add_subplot(gs[1,1]); ax_cb.axis('off')
cbb = ax_cb.get_position()
cax = fig.add_axes([cbb.x0 + cbb.width*0.18,
                    cbb.y0 + cbb.height*0.15,
                    cbb.width*0.26,
                    cbb.height*0.72])
sm = mpl.cm.ScalarMappable(norm=norm, cmap=cmap); sm.set_array([])
cbar = fig.colorbar(sm, cax=cax, orientation='vertical')
cbar.outline.set_linewidth(0.5)
growth_ticks = [-80, 358, 900, 3000, 10000]
tick_vals = [color_value(g) for g in growth_ticks]
tick_labs = ['−80%\n(decline)', '+358%\n(Ch.I mean)', '+900%', '+3,000%', '+10,000%\n(B99)']
cbar.set_ticks(tick_vals); cbar.set_ticklabels(tick_labs)
cbar.ax.tick_params(labelsize=7.2)
cbar.ax.set_title("25-year\ngrowth rate", fontsize=8, pad=7)

ax_cb.text(0.5, 0.07,
    "142 codes  •  18 ICD-10 blocks\nTop 3 per block + block-level\n\"Others\" (unlabelled small tiles\nretain full area within block)",
    fontsize=7, ha='center', va='bottom', color='#555',
    transform=ax_cb.transAxes)

# ============================================================
# Bottom caption
# ============================================================
ax_cap = fig.add_subplot(gs[2,:]); ax_cap.axis('off')
ax_cap.add_patch(patches.Rectangle((0.01, 0.05), 0.98, 0.92,
    facecolor='#fafafa', edgecolor='#888', linewidth=0.7,
    transform=ax_cap.transAxes))
ax_cap.text(0.02, 0.93,
    "Unique observation",
    fontsize=10.8, weight='bold', color='#6d0000',
    transform=ax_cap.transAxes, va='top')
ax_cap.text(0.02, 0.77,
    "Chapter I's 358% growth (1998/99 → 2023/24) is not broadly distributed: A41 Other sepsis alone accounts for 43.0% of the total increase, A41+A09 together 68.0%, and the top five codes 87.1%.",
    fontsize=8.8, color='#222', transform=ax_cap.transAxes, va='top')
ax_cap.text(0.02, 0.62,
    "A41's simultaneous trajectory — FCE +1,846%, mean length of stay 14.7 → 11.0 days, emergency-admission share 65% → 44% — is consistent with either diagnostic reclassification following the UK",
    fontsize=8.8, color='#222', transform=ax_cap.transAxes, va='top')
ax_cap.text(0.02, 0.47,
    "Sepsis Six campaign (2012) or genuine early-sepsis recognition; these mechanisms cannot be separated from aggregated data. The 2017/18 FCE peak (394k) reflects a one-off HES re-coding exercise.",
    fontsize=8.8, color='#222', transform=ax_cap.transAxes, va='top')

# Source 拆成两行，避免右侧溢出
ax_cap.text(0.02, 0.25, "Source:",
    fontsize=8.3, weight='bold', color='#444',
    transform=ax_cap.transAxes, va='top')
ax_cap.text(0.075, 0.25,
    "NHS Hospital Episode Statistics (Admitted Patient Care, Primary diagnosis, 3-character), England only.   "
    "Block grouping per WHO ICD-10 Volume 1, 2010 ed.   "
    "COVID-19 (U07) codes belong to ICD-10 Chapter XXII and are excluded from Chapter I.",
    fontsize=7.6, color='#444', transform=ax_cap.transAxes, va='top')
ax_cap.text(0.075, 0.10,
    "Growth rates computed from absolute FCE counts; England's population grew ~14% over the same period, so population-adjusted rates would be correspondingly lower.   "
    "Blocks with <0.5% share shown unlabelled due to space constraints.",
    fontsize=7.6, color='#444', transform=ax_cap.transAxes, va='top', style='italic')

plt.savefig('/home/treemap_v7.png', dpi=200, bbox_inches='tight',
            facecolor='white', pad_inches=0.20)
plt.savefig('/home/treemap_v7.pdf', bbox_inches='tight',
            facecolor='white', pad_inches=0.20)
print("Saved v7")
plt.close()
