"""销售明细读取与清洗。所有口径在此固化，AI 不参与判断，保证跨平台输出一致。"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import unicodedata

CAT_BASIC_HINGE = "基础五金-铰链"
CAT_BASIC_RAIL = "基础五金-滑轨"
CAT_BASIC_REBOUND = "基础五金-反弹器"
CAT_BASKET = "拉篮"
CAT_LIFT = "升降机"
CAT_WARDROBE = "衣帽间五金"
CAT_PROMO = "辅料宣传"
CAT_SINK = "水槽"
CAT_FAUCET = "水龙头"
CAT_LIGHT = "柜体照明"
CAT_OPENER = "开门器"
CAT_OTHER = "其他"

BLOCK_BASIC = "基础五金"
BLOCK_FUNC = "功能五金"
BLOCK_PROMO = "辅料宣传"

BLOCK_OF = {
    CAT_BASIC_HINGE: BLOCK_BASIC,
    CAT_BASIC_RAIL: BLOCK_BASIC,
    CAT_BASIC_REBOUND: BLOCK_BASIC,
    CAT_PROMO: BLOCK_PROMO,
}

CATS = [
    CAT_BASIC_HINGE, CAT_BASIC_RAIL, CAT_BASIC_REBOUND, CAT_BASKET, CAT_LIFT,
    CAT_WARDROBE, CAT_SINK, CAT_FAUCET, CAT_LIGHT, CAT_OPENER, CAT_PROMO, CAT_OTHER,
]

# ---------------------------------------------------------------- 列名语义识别
ALIASES = {
    "customer": ["客户名称", "客户", "往来单位", "单位名称", "购货单位"],
    "province": ["省份", "省"],
    "city": ["城市", "地市", "所在市", "地区", "市县"],
    "big": ["大类"],
    "small": ["小类"],
    "series": ["系列"],
    "model": ["物料描述", "物料名称", "商品名称", "存货名称", "规格型号", "型号"],
    "amount": ["含税金额", "价税合计", "金额"],
    "qty": ["数量"],
    "date": ["日期"],
    "bill": ["单据号", "单号"],
    "line": ["行号"],
    "batch": ["批次"],
    "kind": ["单据类型", "出入库", "业务类型"],
}
REQUIRED = ["customer", "amount", "qty", "date"]


def _s(v):
    if v is None:
        return ""
    if isinstance(v, float) and v == int(v):
        return str(int(v))
    return str(v).strip()


def norm_key(v: str) -> str:
    """型号/客户名比较用：全角转半角、去空格、统一大写拉丁。"""
    s = unicodedata.normalize("NFKC", _s(v))
    s = re.sub(r"\s+", "", s)
    return s.upper()


def semantic_columns(headers):
    """按语义把表头映射到字段，返回 {field: idx}。"""
    cols = {}
    used = set()
    hdr = [norm_key(h) for h in headers]
    for field, keys in ALIASES.items():
        best = None
        for k in keys:
            kk = norm_key(k)
            for i, h in enumerate(hdr):
                if i in used or not h:
                    continue
                if field in ("big", "small"):
                    if kk in h:
                        best = i
                        break
                elif h == kk or kk in h:
                    best = i
                    break
            if best is not None:
                break
        if best is not None:
            cols[field] = best
            used.add(best)
    return cols


def _open_rows(path):
    """返回 (headers, rows)，原始值。支持 .xlsx/.xlsm/.xls/.csv。"""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".csv":
        import csv
        with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
            return [r for r in csv.reader(f)]
    if ext in (".xls",):
        import xlrd
        wb = xlrd.open_workbook(path)
        sh = wb.sheet_by_index(0)
        out = []
        for r in range(sh.nrows):
            row = []
            for c in range(sh.ncols):
                cell = sh.cell(r, c)
                v = cell.value
                if cell.ctype == 3:
                    v = dt.datetime(*xlrd.xldate_as_tuple(v, wb.datemode))
                row.append(v)
            out.append(row)
        return out
    from openpyxl import load_workbook
    wb = load_workbook(path, read_only=True, data_only=True)
    sh = wb[wb.sheetnames[0]]
    out = [[c for c in row] for row in sh.iter_rows(values_only=True)]
    wb.close()
    return out


def find_header(rows, max_scan=15):
    """在前若干行里找表头：命中已知列名最多的一行。"""
    best_i, best_score = 0, -1
    all_keys = [norm_key(k) for ks in ALIASES.values() for k in ks]
    for i, row in enumerate(rows[:max_scan]):
        cells = [norm_key(c) for c in row]
        score = sum(1 for c in cells if c and any(k in c for k in all_keys))
        if score > best_score:
            best_i, best_score = i, score
    return best_i


def parse_num(v):
    if v is None or v == "":
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    s = unicodedata.normalize("NFKC", str(v)).replace(",", "").replace("￥", "").replace("¥", "").strip()
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()")
    m = re.search(r"-?\d+(\.\d+)?", s)
    if not m:
        return 0.0
    val = float(m.group(0))
    return -abs(val) if neg else val


def parse_date(v):
    if v is None or v == "":
        return None
    if isinstance(v, dt.datetime):
        return v
    if isinstance(v, dt.date):
        return dt.datetime(v.year, v.month, v.day)
    if isinstance(v, (int, float)):
        if 20000 < v < 60000:
            return dt.datetime(1899, 12, 30) + dt.timedelta(days=float(v))
        s = str(int(v))
        if len(s) == 8 and s.isdigit():
            return dt.datetime(int(s[:4]), int(s[4:6]), int(s[6:]))
        return None
    s = unicodedata.normalize("NFKC", str(v)).strip()
    s = s.replace("年", "-").replace("月", "-").replace("日", "")
    m = re.search(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", s)
    if m:
        return dt.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = re.search(r"(\d{4})(\d{2})(\d{2})", s)
    if m:
        return dt.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return None


# ---------------------------------------------------------------- 分类规则
def classify(big, small, series, desc):
    b, s, se, d = big, small, series, desc
    alltext = " ".join(x for x in (b, s, se, d) if x)

    if "铰链" in b or "铰链" in s:
        return CAT_BASIC_HINGE
    if "滑轨" in alltext or "钢珠" in s:
        return CAT_BASIC_RAIL
    if "拉篮" in alltext or "抽屉" in alltext:
        return CAT_BASKET
    if "升降机" in alltext or "智能收纳舱" in alltext or "升降" in se:
        return CAT_LIFT
    if "衣柜" in alltext or "衣杆" in alltext or "上移门" in alltext:
        return CAT_WARDROBE
    if "辅料" in b or "宣传" in s:
        return CAT_PROMO
    if "水槽" in s or ("X6" in se.upper() and "水龙头" not in s):
        return CAT_SINK
    if "水龙头" in s or "X7" in se.upper():
        return CAT_FAUCET
    if "照明" in s or "智能控制" in b or "电源" in se or "D012" in se.upper():
        return CAT_LIGHT
    if any(k in b for k in ("开门器", "上翻门", "电动推拉")) or "开门器" in s or "平推" in s:
        if "反弹" in alltext:
            return CAT_BASIC_REBOUND
        return CAT_OPENER
    if any(k in b for k in ("OEM", "零部件", "主体组件")):
        if "反弹" in alltext:
            return CAT_BASIC_REBOUND
        if "水槽" in alltext:
            return CAT_SINK
        if "水龙头" in alltext:
            return CAT_FAUCET
        if "照明" in alltext or "电源" in alltext:
            return CAT_LIGHT
        if "升降" in alltext or "收纳舱" in alltext:
            return CAT_LIFT
        if "衣柜" in alltext or "衣杆" in alltext:
            return CAT_WARDROBE
        if "开门器" in alltext or "OT" in se.upper():
            return CAT_OPENER
        if "拉篮" in alltext or "BCW" in se.upper() or "BCG" in se.upper():
            return CAT_BASKET
        if "铰链" in alltext:
            return CAT_BASIC_HINGE
        if "滑轨" in alltext:
            return CAT_BASIC_RAIL
    return CAT_OTHER


def extract_model(cat, desc, series):
    d = _s(desc)
    if cat in (CAT_BASIC_HINGE, CAT_BASIC_RAIL):
        return d
    if cat == CAT_OPENER:
        m = re.search(r"OT[A-Z0-9\-/\.]*", d.upper())
        return m.group(0) if m else d
    if cat == CAT_BASIC_REBOUND:
        if "TSM" in d.upper():
            return "K-TSM锁扣反弹器"
        for kw, label in (("长款", "长款"), ("重型", "重型"), ("暗装", "暗装")):
            if kw in d:
                return f"{label}柜门开门器"
        return d
    if cat == CAT_BASKET:
        s = re.sub(r"^L-", "", d, flags=re.I)
        s = re.sub(r"[\-\s]*\d{3,4}$", "", s)
        return s or d
    if cat in (CAT_SINK, CAT_FAUCET):
        s = re.sub(r"#.*$", "", d)
        s = s.replace("炬森", "")
        return s.strip() or d
    return d


# ---------------------------------------------------------------- 主流程
def read_price_table(path):
    """价格总表：型号 -> 系列，及下架标记。"""
    rows = _open_rows(path)
    hdr_i = find_header(rows)
    headers = [_s(h) for h in rows[hdr_i]]
    model_i = series_i = status_i = None
    for i, h in enumerate(headers):
        hk = norm_key(h)
        if model_i is None and any(k in hk for k in ("型号", "物料", "商品", "存货")):
            model_i = i
        if series_i is None and "系列" in hk:
            series_i = i
        if status_i is None and any(k in hk for k in ("状态", "下架", "备注")):
            status_i = i
    if model_i is None:
        model_i = 0
    table = {}
    for row in rows[hdr_i + 1:]:
        if model_i >= len(row):
            continue
        key = norm_key(row[model_i])
        if not key:
            continue
        series = _s(row[series_i]) if series_i is not None and series_i < len(row) else ""
        status = _s(row[status_i]) if status_i is not None and status_i < len(row) else ""
        table[key] = {"series": series, "off": ("下架" in status) or ("停售" in status)}
    return table


def is_off_shelf(model: str) -> bool:
    return bool(re.match(r"^(HD|HQ|DR)", norm_key(model)))


def normalize_customer(name, alias_map):
    s = re.sub(r"\s+", "", _s(name))
    for k, v in alias_map.items():
        if k and k in s:
            return v
    return s


def load_details(paths, rules, price_map):
    alias_map = {norm_key(k): v for k, v in rules.get("customerAliases", {}).items()}
    excluded = [norm_key(x) for x in rules.get("excludedCustomers", [])]

    file_sums = []
    raw_rows = []
    issues = {
        "no_bill": 0, "dup_full": 0, "dup_key": 0, "batch_variants": 0,
        "excluded_hit": {}, "bad_date": 0, "bad_amount": 0, "missing_cols": {},
    }
    seen_full = set()
    seen_key = {}
    bill_sets = {}

    for path in paths:
        rows = _open_rows(path)
        hdr_i = find_header(rows)
        headers = [_s(h) for h in rows[hdr_i]]
        cols = semantic_columns([_s(h) for h in headers])
        for f in REQUIRED:
            if f not in cols:
                issues["missing_cols"][f] = os.path.basename(path)

        file_sum = 0.0
        file_rows = 0
        for row in rows[hdr_i + 1:]:
            if not row or all(c in (None, "") for c in row):
                continue

            def get(field):
                i = cols.get(field)
                return row[i] if i is not None and i < len(row) else None

            cust = normalize_customer(get("customer"), alias_map)
            if not cust:
                continue
            if any(x and x in norm_key(cust) for x in excluded):
                amt = parse_num(get("amount"))
                rec = issues["excluded_hit"].setdefault(cust, {"rows": 0, "amount": 0.0})
                rec["rows"] += 1
                rec["amount"] += amt
                continue

            d = parse_date(get("date"))
            if d is None:
                issues["bad_date"] += 1
                continue

            amount_raw = get("amount")
            amount = parse_num(amount_raw)
            if amount_raw not in (None, "") and str(amount_raw).strip() in ("", "-"):
                issues["bad_amount"] += 1

            qty = parse_num(get("qty"))
            big = _s(get("big"))
            small = _s(get("small"))
            series = _s(get("series"))
            desc = _s(get("model"))
            bill = norm_key(get("bill"))
            line = norm_key(get("line"))
            batch = norm_key(get("batch"))
            kind = _s(get("kind"))

            cat = classify(big, small, series, desc)
            model = extract_model(cat, desc, series)
            p = price_map.get(norm_key(model))
            ser = (p or {}).get("series", "") or series or "未匹配"
            off = bool((p or {}).get("off")) or is_off_shelf(model)

            is_return = ("退" in kind) or amount < 0

            full_key = (norm_key(row[cols.get("customer", 0)]), norm_key(get("bill")),
                        norm_key(get("line")), norm_key(get("model")), batch,
                        round(amount, 2), round(qty, 2), d.date())
            if full_key in seen_full:
                issues["dup_full"] += 1
                continue
            seen_full.add(full_key)

            order_key = (bill, line, norm_key(get("model")), batch)
            if bill and order_key in seen_key:
                issues["dup_key"] += 1
                continue
            if bill:
                seen_key[order_key] = 1
                bill_sets.setdefault(os.path.basename(path), set()).add(bill)
            else:
                issues["no_bill"] += 1

            file_sum += amount
            file_rows += 1
            raw_rows.append({
                "path": os.path.basename(path),
                "date": d,
                "year": d.year,
                "month": d.month,
                "prov": _s(get("province")),
                "city": _s(get("city")),
                "cust": cust,
                "cat": cat,
                "series": ser,
                "model": model,
                "amount": amount,
                "qty": qty,
                "isReturn": is_return,
                "off": off,
                "bill": bill,
            })
        file_sums.append({"file": os.path.basename(path), "rows": file_rows, "amount": round(file_sum, 2)})

    # 跨文件单据号重叠检查
    overlap = 0
    names = list(bill_sets.keys())
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            overlap += len(bill_sets[names[i]] & bill_sets[names[j]])

    issues["bill_overlap"] = overlap
    return raw_rows, file_sums, issues
