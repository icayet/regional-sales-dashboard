#!/usr/bin/env python3
"""区域销售数据看板构建器。

用法：
  python3 build.py --data 1-9月.xls 10月.xlsx --price 价格表.xlsx --out ./输出
可选：
  --config 自定义默认配置.json   --rules 自定义规则.json
  --title 看板标题               --password 进入密码（默认 4030）
  --year 主年度（默认取数据中最大年份）

输出：<out>/区域销售数据看板.html + <out>/数据体检报告.md
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import geo as geo_mod          # noqa: E402
import pipeline                # noqa: E402

SKILL_DIR = os.path.dirname(HERE)
ASSETS = os.path.join(SKILL_DIR, "assets")


def load_json(path, default=None):
    if path and os.path.exists(path):
        return json.load(open(path, encoding="utf-8"))
    return default


def build_raw(detail_rows, geo, price_map, cfg, issues_extra):
    provs, cities, custs, series, models = {}, {}, {}, {}, {}
    cat_idx = {c: i for i, c in enumerate(pipeline.CATS)}
    cat_meta = [{"name": c, "block": pipeline.BLOCK_OF.get(c, pipeline.BLOCK_FUNC)} for c in pipeline.CATS]

    out_rows = []
    unknown_geo = defaultdict(lambda: {"rows": 0, "amount": 0.0})
    fixes = defaultdict(int)
    unmatched = defaultdict(lambda: {"rows": 0, "amount": 0.0})

    for r in detail_rows:
        res = geo.normalize(r["prov"], r["city"])
        pname, cname = res["prov"], res["city"]
        if res["note"]:
            fixes[res["note"]] += 1
        if res["unknown"]:
            unknown_geo[f"{r['prov']}|{r['city']}"]["rows"] += 1
            unknown_geo[f"{r['prov']}|{r['city']}"]["amount"] += r["amount"]

        if pname not in provs:
            provs[pname] = len(provs)
        if cname not in cities:
            c = geo._city_idx.get(geo_mod.clean(cname))
            lng = lat = 0
            if c:
                lng, lat = c[0].get("lng", 0), c[0].get("lat", 0)
            else:
                pc = geo._prov_idx.get(geo_mod.clean(pname))
                if pc:
                    pcity = [x for x in geo.cities if x["name"] == pc][0]
                    lng, lat = pcity["lng"], pcity["lat"]
            cities[cname] = {"i": len(cities), "name": cname, "prov": pname, "lng": lng, "lat": lat}
        if r["cust"] not in custs:
            custs[r["cust"]] = len(custs)
        ser = r["series"] or "未匹配"
        if ser not in series:
            series[ser] = len(series)
        mname = r["model"]
        if mname not in models:
            models[mname] = {"i": len(models), "name": mname, "cat": cat_idx[r["cat"]],
                             "ser": series[ser], "off": bool(r["off"])}
        elif r["off"]:
            models[mname]["off"] = True
        if ser == "未匹配":
            unmatched[mname]["rows"] += 1
            unmatched[mname]["amount"] += r["amount"]

        out_rows.append([r["year"], r["month"], provs[pname], cities[cname]["i"], custs[r["cust"]],
                         cat_idx[r["cat"]], series[ser], models[mname]["i"],
                         round(r["amount"], 2), int(round(r["qty"]))])

    years = sorted({r[0] for r in out_rows})
    return {
        "years": years,
        "provs": [{"name": k, "i": v} for k, v in sorted(provs.items(), key=lambda x: x[1])],
        "cities": [{"name": v["name"], "prov": v["prov"], "lng": v["lng"], "lat": v["lat"], "i": v["i"]}
                   for k, v in sorted(cities.items(), key=lambda x: x[1]["i"])],
        "allCities": [{"name": c["name"], "prov": c["prov"], "lng": c["lng"], "lat": c["lat"]}
                      for c in geo.cities],
        "allProvs": [p["name"] for p in geo.provinces],
        "custs": [k for k, v in sorted(custs.items(), key=lambda x: x[1])],
        "cats": cat_meta,
        "series": [k for k, v in sorted(series.items(), key=lambda x: x[1])],
        "models": [{"name": v["name"], "cat": v["cat"], "ser": v["ser"], "off": v["off"]}
                   for k, v in sorted(models.items(), key=lambda x: x[1]["i"])],
        "rows": out_rows,
        "issues": {
            "unknownGeo": [{"key": k, "rows": v["rows"], "amount": round(v["amount"], 2)}
                           for k, v in unknown_geo.items()],
            "unmatchedModels": [{"name": k, "rows": v["rows"], "amount": round(v["amount"], 2)}
                                for k, v in sorted(unmatched.items(), key=lambda x: -x[1]["amount"])][:200],
            "geoFixes": [{"note": k, "count": v} for k, v in sorted(fixes.items(), key=lambda x: -x[1])][:100],
            **issues_extra,
        },
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", nargs="+", required=True, help="销售发(退)货明细，可多个文件")
    ap.add_argument("--price", default="", help="产品价格总表（型号->系列）")
    ap.add_argument("--out", default="./看板输出")
    ap.add_argument("--config", default="")
    ap.add_argument("--rules", default="")
    ap.add_argument("--title", default="")
    ap.add_argument("--password", default="")
    ap.add_argument("--year", type=int, default=0)
    ap.add_argument("--keep-json", action="store_true")
    args = ap.parse_args()

    rules = load_json(args.rules or os.path.join(ASSETS, "rules.json"), {})
    cfg = load_json(args.config or os.path.join(ASSETS, "default_config.json"), {})
    price_map = pipeline.read_price_table(args.price) if args.price else {}

    for p in args.data:
        if not os.path.exists(p):
            sys.exit(f"找不到文件：{p}")

    rows, file_sums, issues = pipeline.load_details(args.data, rules, price_map)
    if not rows:
        sys.exit("没有可用数据行，请检查表头与列名。")

    geo = geo_mod.Geo(os.path.join(ASSETS, "cn_regions.json"))
    raw = build_raw(rows, geo, price_map, cfg, issues)

    total = round(sum(r[8] for r in raw["rows"]), 2)
    main_year = args.year or max(raw["years"])
    cur = [r for r in raw["rows"] if r[0] == main_year]
    prev = [r for r in raw["rows"] if r[0] == main_year - 1]
    cur_amt = sum(r[8] for r in cur)
    prev_amt = sum(r[8] for r in prev)

    meta = {
        "builtAt": __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M"),
        "title": args.title or cfg.get("title") or "区域销售数据看板",
        "password": args.password or cfg.get("password") or "4030",
        "mainYear": main_year,
        "files": [f["file"] for f in file_sums],
        "rows": len(raw["rows"]),
        "total": total,
        "version": "1.0",
    }
    raw["meta"] = meta
    raw["priceMatched"] = bool(price_map)
    cfg.setdefault("password", meta["password"])
    cfg.setdefault("title", meta["title"])

    template = open(os.path.join(ASSETS, "template.html"), encoding="utf-8").read()
    echarts_js = open(os.path.join(ASSETS, "echarts.min.js"), encoding="utf-8").read()
    china = json.load(open(os.path.join(ASSETS, "geo", "china.json"), encoding="utf-8"))

    def safe(js: str) -> str:
        """避免内嵌脚本里的 </ 被 HTML 解析器提前截断。"""
        return js.replace("</", "<\\/")

    template = template.replace("__BUILT_AT__", meta["builtAt"])
    html = (template
            .replace("/*__ECHARTS__*/", safe(echarts_js))
            .replace("/*__RAW__*/", safe(json.dumps(raw, ensure_ascii=False, separators=(",", ":"))))
            .replace("/*__CONFIG__*/", safe(json.dumps(cfg, ensure_ascii=False, separators=(",", ":"))))
            .replace("/*__GEO__*/", safe(json.dumps(china, ensure_ascii=False, separators=(",", ":")))))
    os.makedirs(args.out, exist_ok=True)
    out_html = os.path.join(args.out, f"{meta['title']}.html")
    open(out_html, "w", encoding="utf-8").write(html)
    if args.keep_json:
        json.dump(raw, open(os.path.join(args.out, "看板数据.json"), "w", encoding="utf-8"),
                  ensure_ascii=False)

    # 体检报告
    rep = [f"# 数据体检报告 {meta['builtAt']}", "",
           f"- 明细行数：{len(raw['rows'])}",
           f"- 销售总额：{round(total / 10000, 2)} 万元",
           f"- {main_year} 年：{round(cur_amt / 10000, 2)} 万元；{main_year - 1} 年：{round(prev_amt / 10000, 2)} 万元",
           f"- 客户数：{len(raw['custs'])}；型号数：{len(raw['models'])}；城市数：{len(raw['cities'])}", "",
           "## 分文件金额勾稽", "| 文件 | 行数 | 金额（万元） |", "|---|---|---|"]
    for f in file_sums:
        rep.append(f"| {f['file']} | {f['rows']} | {round(f['amount'] / 10000, 2)} |")
    rep.append(f"| 合计 | {len(raw['rows'])} | {round(total / 10000, 2)} |")
    rep += ["", "## 去重与异常",
            f"- 全列重复剔除：{issues.get('dup_full', 0)} 行",
            f"- 单据号+行号+物料+批次重复剔除：{issues.get('dup_key', 0)} 行",
            f"- 跨文件单据号重叠：{issues.get('bill_overlap', 0)} 个",
            f"- 无单据号行：{issues.get('no_bill', 0)}",
            f"- 日期无法解析丢弃：{issues.get('bad_date', 0)}",
            f"- 缺列提示：{issues.get('missing_cols', {})}"]
    if issues.get("excluded_hit"):
        rep += ["", "## 剔除客户影响", "| 客户 | 行数 | 金额（万元） |", "|---|---|---|"]
        for k, v in issues["excluded_hit"].items():
            rep.append(f"| {k} | {v['rows']} | {round(v['amount'] / 10000, 2)} |")
    if raw["issues"]["unknownGeo"]:
        rep += ["", "## 未识别地区", "| 原始写法 | 行数 | 金额（万元） |", "|---|---|---|"]
        for u in raw["issues"]["unknownGeo"]:
            rep.append(f"| {u['key']} | {u['rows']} | {round(u['amount'] / 10000, 2)} |")
    if raw["issues"]["unmatchedModels"]:
        rep += ["", f"## 价格表未匹配型号（前 20 / 共 {len(raw['issues']['unmatchedModels'])}）",
                "| 型号 | 行数 | 金额（万元） |", "|---|---|---|"]
        for u in raw["issues"]["unmatchedModels"][:20]:
            rep.append(f"| {u['name']} | {u['rows']} | {round(u['amount'] / 10000, 2)} |")
    if not price_map:
        rep += ["", "> 未提供价格总表，系列全部标记为「未匹配」。"]
    open(os.path.join(args.out, "数据体检报告.md"), "w", encoding="utf-8").write("\n".join(rep))

    print(f"完成：{out_html}")
    print(f"总额 {round(total / 10000, 2)} 万元 | {main_year} {round(cur_amt / 10000, 2)} 万 | "
          f"同比 {(round((cur_amt - prev_amt) / prev_amt * 100, 1) if prev_amt else '新增')}")
    print(f"客户 {len(raw['custs'])} | 型号 {len(raw['models'])} | 城市 {len(raw['cities'])} | "
          f"未识别地区 {len(raw['issues']['unknownGeo'])} | 未匹配型号 {len(raw['issues']['unmatchedModels'])}")


if __name__ == "__main__":
    main()
