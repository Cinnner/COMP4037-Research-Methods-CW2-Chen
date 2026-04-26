"""
Chapter I Aggregation and ICD-10 Block Mapping

Reads the unified `hes_3char_all_years.csv` produced by
`extract_hes_v2.py`, filters for ICD-10 Chapter I codes (A00-B99,
"Certain infectious and parasitic diseases"), and produces a
hierarchical aggregation suitable for the treemap renderer.

Output: 
treemap_payload.json — input for both render_v7.py and
build_interactive_html_v3.py.

Author: Ouwen Chen
COMP4037 CW2, 2026
"""

"""
数据准备：ICD-10 官方 block 分组，每 block 保留 top-3 + block-Others
输出：treemap_items.json (供渲染用)
"""
import pandas as pd
import json

df = pd.read_csv('/home/hes_3char_all_years.csv')
ch1 = df[df['code'].str.match(r'^[AB]\d{2}$', na=False)].copy()

# ICD-10 Chapter I 官方 blocks (WHO Volume 1, 2010)
# 合并了超细粒度的 block 以保持可读 (例如 A65/A70/A75 合并为 A65-A79)
def icd_block(code):
    L, n = code[0], int(code[1:])
    if L == 'A':
        if n <= 9:   return ("A00-A09", "Intestinal infections")
        if n <= 19:  return ("A15-A19", "Tuberculosis")
        if n <= 28:  return ("A20-A28", "Zoonotic bacterial")
        if n <= 49:  return ("A30-A49", "Other bacterial diseases")
        if n <= 64:  return ("A50-A64", "Sexually transmitted infections")
        if n <= 79:  return ("A65-A79", "Spirochaetal / Chlamydial / Rickettsial")
        if n <= 89:  return ("A80-A89", "Viral & prion CNS infections")
        return ("A90-A99", "Arthropod-borne viral fevers")
    else:
        if n <= 9:   return ("B00-B09", "Viral skin/mucous infections")
        if n <= 19:  return ("B15-B19", "Viral hepatitis")
        if n <= 24:  return ("B20-B24", "HIV disease")
        if n <= 34:  return ("B25-B34", "Other viral diseases")
        if n <= 49:  return ("B35-B49", "Mycoses")
        if n <= 64:  return ("B50-B64", "Protozoal diseases")
        if n <= 83:  return ("B65-B83", "Helminthiases")
        if n <= 89:  return ("B85-B89", "Pediculosis / acariasis")
        if n <= 94:  return ("B90-B94", "Sequelae of infectious diseases")
        if n <= 98:  return ("B95-B98", "Infectious agents (supplementary)")
        return ("B99", "Other infectious diseases")

y98 = ch1[ch1['start_year']==1998].set_index('code')
y23 = ch1[ch1['start_year']==2023].set_index('code')
common = y98.index.intersection(y23.index)

# 每个 code 的记录
rows = []
for c in common:
    f98, f23 = y98.loc[c,'fce'], y23.loc[c,'fce']
    if pd.isna(f98) or pd.isna(f23) or f23 < 1:
        continue
    blk_code, blk_name = icd_block(c)
    rows.append({
        'code': c,
        'desc': str(y23.loc[c,'description']),
        'block_code': blk_code,
        'block_name': blk_name,
        'f98': f98,
        'f23': f23,
        'growth': (f23/f98 - 1)*100 if f98 > 0 else None
    })
all_codes = pd.DataFrame(rows)

# Chapter I 均值增长率（作为 diverging color 零点）
chapter_mean = (all_codes['f23'].sum() / all_codes['f98'].sum() - 1) * 100
print(f"Chapter I mean growth 1998→2023: +{chapter_mean:.1f}%")
print(f"Total 2023 FCE: {all_codes['f23'].sum():,.0f}")
print(f"Total codes: {len(all_codes)}")

# 每个 block 内部：top 3 + rest merged into "block-Others"
TOP_PER_BLOCK = 3
MIN_FCE_TO_SHOW = 500  # block-Others 如果不足 500 FCE, 依然显示但不加标签

final_items = []
for (bc, bn), grp in all_codes.groupby(['block_code','block_name']):
    grp_sorted = grp.sort_values('f23', ascending=False)
    top = grp_sorted.head(TOP_PER_BLOCK)
    rest = grp_sorted.iloc[TOP_PER_BLOCK:]
    for _, r in top.iterrows():
        final_items.append({
            'type': 'leaf',
            'code': r['code'],
            'desc': r['desc'],
            'block_code': bc,
            'block_name': bn,
            'f98': r['f98'],
            'f23': r['f23'],
            'growth': r['growth']
        })
    if len(rest) > 0:
        rf98 = rest['f98'].sum()
        rf23 = rest['f23'].sum()
        final_items.append({
            'type': 'leaf_other',
            'code': f'{bc}-OTH',
            'desc': f'Other {bn.lower()} ({len(rest)} codes)',
            'block_code': bc,
            'block_name': bn,
            'f98': rf98,
            'f23': rf23,
            'growth': (rf23/rf98 - 1)*100 if rf98 > 0 else 0
        })

items_df = pd.DataFrame(final_items)
print(f"\nLeaf items after per-block top-3 + others: {len(items_df)}")

# Block 层总和（真实的，守恒）
block_totals = items_df.groupby(['block_code','block_name']).agg(
    block_f23=('f23','sum'),
    block_f98=('f98','sum'),
    n_leaves=('code','count')
).reset_index()
block_totals['block_growth'] = (block_totals['block_f23']/block_totals['block_f98']-1)*100
block_totals = block_totals.sort_values('block_f23', ascending=False)
print("\nBlock totals (ICD-10 官方 block, 守恒):")
print(block_totals.to_string(index=False))

# 导出
payload = {
    'chapter_mean_growth': chapter_mean,
    'chapter_total_f23': float(all_codes['f23'].sum()),
    'chapter_total_f98': float(all_codes['f98'].sum()),
    'blocks': block_totals.to_dict(orient='records'),
    'leaves': items_df.to_dict(orient='records'),
}

# A41 的时间序列（sparkline 数据）
a41 = df[df['code']=='A41'].sort_values('start_year')
payload['a41_series'] = [
    {'year': int(r['start_year']), 'fce': float(r['fce']),
     'er_pct': float(r['emergency']/r['fce']*100) if r['fce']>0 else None,
     'los': float(r['mean_los']) if pd.notna(r['mean_los']) else None}
    for _, r in a41.iterrows()
]

with open('/home/treemap_payload.json','w') as f:
    json.dump(payload, f, indent=1, default=str)

print(f"\nSaved: /home/treemap_payload.json")
