"""
extract_hes_v2.py — NHS HES Universal Excel Parser

Reads 26 NHS Hospital Episode Statistics workbooks (1998/99–2023/24)
whose column positions and sheet naming conventions vary between
years, auto-detects the FCE header row and code format, and outputs
two unified CSVs:
  - hes_3char_all_years.csv 
  - hes_summary_all_years.csv 

Usage:
    python extract_hes_v2.py 

Author: Ouwen Chen
COMP4037 CW2, 2026
"""

"""
NHS HES Data Extraction Script v2 (Universal)
===============================================
自动检测列位置和sheet名称，兼容1998-2024所有格式变体。
用法: python extract_hes_v2.py "D:/NHS Hospital Admissions-copy"
输出: hes_3char_all_years.csv + hes_summary_all_years.csv
"""

import pandas as pd
import os, re, glob, sys

# ============================================================
# 工具函数
# ============================================================
def extract_year_label(filepath):
    basename = os.path.basename(filepath)
    m = re.search(r'(\d{4})-(\d{2})', basename)
    if m:
        return f"{m.group(1)}-{m.group(2)}"
    m = re.search(r'(\d{2})-(\d{2})', basename)
    if m:
        y1 = int(m.group(1))
        century = 19 if y1 > 90 else 20
        return f"{century}{y1:02d}-{m.group(2)}"
    return None

def year_to_int(label):
    return int(label.split('-')[0])

def safe_num(row, col_idx):
    if col_idx is None or col_idx >= len(row):
        return None
    try:
        v = row.iloc[col_idx]
        if pd.isna(v):
            return None
        return float(v)
    except (ValueError, TypeError):
        return None

# ============================================================
# 通用列检测：找到"Finished consultant episodes"所在列
# ============================================================
def find_column_map(df, max_scan_rows=25):
    """
    扫描前N行，找到包含'Finished'的列头行。
    返回 {field_name: col_index} 映射字典，以及code格式信息。
    """
    col_map = {}
    header_row = None

    # 列名到搜索关键词的映射
    field_keywords = {
        'fce': 'finished consultant',
        'admissions': 'admission',
        'male': 'male',
        'emergency': 'emergency',
        'waiting_list': 'waiting list',
        'planned': 'planned',
        'mean_wait_time': 'mean time waited',
        'mean_los': 'mean length',
        'median_los': 'median length',
        'mean_age': 'mean age',
        'day_case': 'day case',
        'bed_days': 'bed day',
    }

    for i in range(min(max_scan_rows, len(df))):
        row = df.iloc[i]
        for j in range(len(row)):
            v = str(row.iloc[j]).lower().strip() if pd.notna(row.iloc[j]) else ''
            if 'finished' in v and 'episode' in v:
                header_row = i
                col_map['fce'] = j
                break
        if header_row is not None:
            break

    if header_row is None:
        return None, None

    # 从找到的header行提取所有列映射
    row = df.iloc[header_row]
    for j in range(len(row)):
        v = str(row.iloc[j]).lower().strip() if pd.notna(row.iloc[j]) else ''
        for field, keyword in field_keywords.items():
            if field not in col_map and keyword in v:
                # 对emergency/male等有歧义的词做精确匹配
                if field == 'male' and ('fe' in v):
                    continue
                if field == 'emergency' and 'zero' in v:
                    continue  # skip "Zero bed day Emergency" column
                col_map[field] = j
                break

    return col_map, header_row


def detect_code_format(df, header_row):
    """
    检测code是 merged("A41 Other septicaemia") 还是 split(Col0=A41, Col1=desc)。
    看header行之后的第一个数据行。
    """
    for i in range(header_row + 1, min(header_row + 10, len(df))):
        raw = str(df.iloc[i, 0]).strip() if pd.notna(df.iloc[i, 0]) else ''
        if not raw or raw.lower() == 'total' or raw.lower() == 'nan':
            continue
        # 检查是否匹配 "A41 Other septicaemia" 或 "A00-A09 Intestinal..." (merged)
        if re.match(r'^[A-Z]\d{2}(-[A-Z]?\d{2,3})?\s+\S', raw):
            return 'merged'
        # 检查是否匹配 "A41" 或 "A00-A09" (split)
        if re.match(r'^[A-Z]\d{2}(-[A-Z]?\d{2,3})?$', raw):
            return 'split'
    return 'unknown'


# ============================================================
# 通用3-char解析器
# ============================================================
def parse_3char_universal(df, year_label):
    """通用解析器：自动检测列位置和code格式。"""
    col_map, header_row = find_column_map(df)

    if col_map is None or 'fce' not in col_map:
        print(f"[WARN] {year_label}: 未找到FCE列头")
        return pd.DataFrame()

    code_fmt = detect_code_format(df, header_row)
    rows = []

    for i in range(header_row + 1, len(df)):
        raw0 = str(df.iloc[i, 0]).strip() if pd.notna(df.iloc[i, 0]) else ''
        raw0 = raw0.replace('\u2021', '').replace('‡', '').strip()

        if code_fmt == 'merged':
            m = re.match(r'^([A-Z]\d{2})\s+(.+)$', raw0)
            if not m:
                continue
            code, desc = m.group(1), m.group(2).strip()
        elif code_fmt == 'split':
            m = re.match(r'^([A-Z]\d{2})$', raw0)
            if not m:
                continue
            code = m.group(1)
            desc = str(df.iloc[i, 1]).strip() if pd.notna(df.iloc[i, 1]) else ''
        else:
            continue

        row = df.iloc[i]
        rows.append({
            'year': year_label,
            'start_year': year_to_int(year_label),
            'code': code,
            'description': desc,
            'fce': safe_num(row, col_map.get('fce')),
            'admissions': safe_num(row, col_map.get('admissions')),
            'male': safe_num(row, col_map.get('male')),
            'emergency': safe_num(row, col_map.get('emergency')),
            'waiting_list': safe_num(row, col_map.get('waiting_list')),
            'mean_wait_time': safe_num(row, col_map.get('mean_wait_time')),
            'mean_los': safe_num(row, col_map.get('mean_los')),
            'mean_age': safe_num(row, col_map.get('mean_age')),
            'day_case': safe_num(row, col_map.get('day_case')),
            'bed_days': safe_num(row, col_map.get('bed_days')),
        })

    return pd.DataFrame(rows)


# ============================================================
# 通用summary解析器
# ============================================================
def parse_summary_universal(df, year_label):
    col_map, header_row = find_column_map(df)

    if col_map is None or 'fce' not in col_map:
        print(f"[WARN] {year_label} summary: 未找到FCE列头")
        return pd.DataFrame()

    code_fmt = detect_code_format(df, header_row)
    rows = []

    # Summary code pattern: A00-B99, A00-A09, etc.
    sum_pattern = r'^([A-Z]\d{2}-[A-Z]?\d{2,3})'

    for i in range(header_row + 1, len(df)):
        raw0 = str(df.iloc[i, 0]).strip() if pd.notna(df.iloc[i, 0]) else ''
        raw0 = raw0.replace('\u2021', '').replace('‡', '').strip()

        if code_fmt == 'merged':
            m = re.match(sum_pattern + r'\s+(.+)$', raw0)
            if not m:
                continue
            code, desc = m.group(1), m.group(2).strip()
        elif code_fmt == 'split':
            m = re.match(sum_pattern + r'$', raw0)
            if not m:
                # 可能code在Col 0但带描述在后面
                m = re.match(sum_pattern + r'\s+(.+)$', raw0)
                if not m:
                    continue
                code, desc = m.group(1), m.group(2).strip()
            else:
                code = m.group(1)
                desc = str(df.iloc[i, 1]).strip() if pd.notna(df.iloc[i, 1]) else ''
        else:
            continue

        row = df.iloc[i]
        rows.append({
            'year': year_label,
            'start_year': year_to_int(year_label),
            'code': code,
            'description': desc,
            'fce': safe_num(row, col_map.get('fce')),
            'admissions': safe_num(row, col_map.get('admissions')),
            'emergency': safe_num(row, col_map.get('emergency')),
            'mean_los': safe_num(row, col_map.get('mean_los')),
            'mean_age': safe_num(row, col_map.get('mean_age')),
            'bed_days': safe_num(row, col_map.get('bed_days')),
        })

    return pd.DataFrame(rows)


# ============================================================
# Sheet名称查找
# ============================================================
def find_sheet(xls, keywords):
    """在sheet名称中查找包含所有keywords的sheet。"""
    for name in xls.sheet_names:
        lower = name.lower()
        if all(k in lower for k in keywords):
            return name
    return None


# ============================================================
# 文件发现与处理
# ============================================================
def process_file(filepath, year_label, level):
    """处理单个文件，返回DataFrame。"""
    xls = pd.ExcelFile(filepath)
    sheets = xls.sheet_names

    if level == '3char':
        # 尝试多种sheet名称
        sheet = (find_sheet(xls, ['3', 'char', 'primary']) or
                 find_sheet(xls, ['3', 'char']))
        if sheet is None and len(sheets) == 1:
            sheet = sheets[0]  # 旧格式单sheet文件
        if sheet is None:
            return pd.DataFrame()
        df = pd.read_excel(filepath, sheet_name=sheet, header=None)
        return parse_3char_universal(df, year_label)

    elif level == 'summary':
        sheet = (find_sheet(xls, ['summary', 'primary']) or
                 find_sheet(xls, ['summary']))
        if sheet is None and len(sheets) == 1:
            sheet = sheets[0]
        if sheet is None:
            return pd.DataFrame()
        df = pd.read_excel(filepath, sheet_name=sheet, header=None)
        return parse_summary_universal(df, year_label)

    return pd.DataFrame()


def discover_files(data_dir):
    """发现所有xlsx文件并去重。"""
    files = []
    seen = set()

    for fpath in glob.glob(os.path.join(data_dir, '**', '*.xlsx'), recursive=True):
        year_label = extract_year_label(fpath)
        if not year_label:
            continue

        basename = os.path.basename(fpath).lower()
        start_year = year_to_int(year_label)

        # 判断文件包含哪些level
        try:
            xls = pd.ExcelFile(fpath)
            has_3char = (find_sheet(xls, ['3', 'char']) is not None)
            has_summary = (find_sheet(xls, ['summary']) is not None)
            is_single_sheet = (len(xls.sheet_names) <= 2)
        except Exception:
            has_3char = False
            has_summary = False
            is_single_sheet = True

        if is_single_sheet and not has_3char and not has_summary:
            # 旧格式单sheet - 从文件名判断
            if any(k in basename for k in ['3cha', '3-cha', '3_cha', '3char']):
                has_3char = True
            elif 'sum' in basename:
                has_summary = True

        for level, has in [('3char', has_3char), ('summary', has_summary)]:
            if has:
                key = (year_label, level)
                if key not in seen:
                    seen.add(key)
                    files.append({
                        'path': fpath, 'year': year_label,
                        'level': level, 'start_year': start_year
                    })

    return sorted(files, key=lambda x: (x['start_year'], x['level']))


# ============================================================
# 主流程
# ============================================================
def main():
    if len(sys.argv) < 2:
        print('用法: python extract_hes_v2.py "D:/NHS Hospital Admissions-copy"')
        sys.exit(1)

    data_dir = sys.argv[1]
    if not os.path.isdir(data_dir):
        print(f"错误: 找不到目录 {data_dir}")
        sys.exit(1)

    print(f"扫描目录: {data_dir}")
    files = discover_files(data_dir)

    files_3char = [f for f in files if f['level'] == '3char']
    files_summary = [f for f in files if f['level'] == 'summary']
    print(f"找到 {len(files_3char)} 个3-char源, {len(files_summary)} 个summary源\n")

    for f in files_3char:
        print(f"  3char | {f['year']} | {os.path.basename(f['path'])}")

    # 提取 3-char
    all_3char = []
    for f in files_3char:
        print(f"\n提取 3-char {f['year']}...", end=' ', flush=True)
        try:
            result = process_file(f['path'], f['year'], '3char')
            if len(result) > 0:
                print(f"OK ({len(result)} codes, FCE列={result.iloc[0].get('fce', '?')})")
            else:
                print("EMPTY - 未匹配到任何代码")
            all_3char.append(result)
        except Exception as e:
            print(f"失败: {e}")

    # 提取 summary
    all_summary = []
    for f in files_summary:
        print(f"\n提取 summary {f['year']}...", end=' ', flush=True)
        try:
            result = process_file(f['path'], f['year'], 'summary')
            if len(result) > 0:
                print(f"OK ({len(result)} groups)")
            else:
                print("EMPTY")
            all_summary.append(result)
        except Exception as e:
            print(f"失败: {e}")

    # 合并保存
    output_dir = os.path.dirname(os.path.abspath(__file__))

    if all_3char:
        all_3char = [d for d in all_3char if len(d) > 0]
        df_3char = pd.concat(all_3char, ignore_index=True)
        out_path = os.path.join(output_dir, 'hes_3char_all_years.csv')
        df_3char.to_csv(out_path, index=False)
        n_years = df_3char['start_year'].nunique()
        print(f"\n{'='*60}")
        print(f"已保存: {out_path}")
        print(f"  {len(df_3char)} 行, {n_years} 年, {df_3char['code'].nunique()} 个唯一代码")

        # A41 验证
        a41 = df_3char[df_3char['code'] == 'A41'].sort_values('start_year')
        if len(a41) > 0:
            print(f"\n--- A41 Sepsis 跨年验证 ---")
            for _, r in a41.iterrows():
                fce = f"{r['fce']:,.0f}" if pd.notna(r['fce']) else '?'
                los = f"{r['mean_los']:.1f}" if pd.notna(r['mean_los']) else '?'
                emg = f"{r['emergency']:,.0f}" if pd.notna(r['emergency']) else '?'
                print(f"  {r['year']:>8s}  FCE={fce:>10s}  Emergency={emg:>10s}  MeanLOS={los}")

    if all_summary:
        all_summary = [d for d in all_summary if len(d) > 0]
        if all_summary:
            df_summary = pd.concat(all_summary, ignore_index=True)
            out_path = os.path.join(output_dir, 'hes_summary_all_years.csv')
            df_summary.to_csv(out_path, index=False)
            print(f"\n已保存: {out_path} ({len(df_summary)} 行)")

    print(f"\n{'='*60}")
    print("完成!")


if __name__ == '__main__':
    main()
