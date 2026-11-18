"""构建产物自检：脚本语法 + 数据勾稽 + 索引越界。

用法：python3 scripts/validate.py <看板.html>
退出码 0 = 全部通过，1 = 有问题。
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

FAILS = []


def ok(name, cond, extra=""):
    print(("PASS  " if cond else "FAIL  ") + name + ("  " + extra if extra else ""))
    if not cond:
        FAILS.append(name)


def extract_block(html, marker):
    """取 `const X = {...};` / `const X = [...];` 的 JSON 部分。"""
    i = html.find(marker)
    if i < 0:
        return None
    start = html.find("{", i)
    arr = html.find("[", i)
    if arr >= 0 and (start < 0 or arr < start):
        start, open_ch, close_ch = arr, "[", "]"
    else:
        open_ch, close_ch = "{", "}"
    depth, in_str, esc = 0, False, False
    for p in range(start, len(html)):
        c = html[p]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
            continue
        if c == '"':
            in_str = True
        elif c == open_ch:
            depth += 1
        elif c == close_ch:
            depth -= 1
            if depth == 0:
                return json.loads(html[start:p + 1])
    return None


def check_scripts(html):
    node = shutil.which("node")
    if not node:
        print("SKIP  脚本语法检查（未安装 node）")
        return
    scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
    big = [s for s in scripts if len(s) > 200]
    ok("内嵌脚本块数量", len(big) >= 3, f"{len(big)} 个")
    for idx, s in enumerate(big):
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
            f.write(s.replace("<\\/", "</"))
            path = f.name
        try:
            r = subprocess.run([node, "--check", path], capture_output=True, text=True)
            ok(f"脚本块 {idx + 1} 语法", r.returncode == 0,
               (r.stderr or "").strip().splitlines()[0] if r.returncode else "")
        finally:
            os.unlink(path)


def check_truncation(html):
    ok("未被 HTML 解析器截断", html.count("<\\/") > 0 or "echarts" not in html)
    ok("页面结尾完整", html.rstrip().endswith("</html>"), html.rstrip()[-20:])


def check_data(html):
    raw = extract_block(html, "const RAW =")
    if raw is None:
        ok("RAW 数据可解析", False)
        return
    ok("RAW 数据可解析", True)
    rows = raw.get("rows") or []
    ok("明细行数 > 0", len(rows) > 0, str(len(rows)))

    total = sum(float(r[8]) for r in rows)
    meta = raw.get("meta") or {}
    if meta.get("amount") is not None:
        ok("行金额合计 = meta 金额", abs(total - float(meta["amount"])) < 1.0,
           f"{total / 10000:.2f} 万 vs {float(meta['amount']) / 10000:.2f} 万")

    bad = []
    for n, r in enumerate(rows):
        if len(r) != 10:
            bad.append((n, "列数"))
            continue
        if not (0 <= r[2] < len(raw.get("provs") or [1])):
            bad.append((n, "省份索引"))
        if not (0 <= r[3] < len(raw.get("cities") or [1])):
            bad.append((n, "城市索引"))
        if not (0 <= r[4] < len(raw.get("custs") or [1])):
            bad.append((n, "客户索引"))
        if not (0 <= r[5] < len(raw.get("cats") or [1])):
            bad.append((n, "品类索引"))
    ok("索引不越界", not bad, f"{len(bad)} 处异常" if bad else "")

    ok("客户维度非空", bool(raw.get("custs")))
    ok("品类维度非空", bool(raw.get("cats")))
    ok("城市维度非空", bool(raw.get("cities")))

    cfg = extract_block(html, "const DEFAULT_CFG =")
    if cfg:
        ok("配置可解析", True)
        ok("目标结构完整", all(k in (cfg.get("targets") or {}) for k in ("company", "region", "sales", "city")))
        ok("区域含兜底区", any(r.get("id") == "r_na" for r in cfg.get("regions") or []))
        ok("布局含 17 个模块", len(cfg.get("layout") or []) >= 17, str(len(cfg.get("layout") or [])))

    geo = extract_block(html, "const CHINA_GEO =")
    ok("地图 GeoJSON 可用", bool(geo and geo.get("features")), str(len(geo.get("features") or [])) + " features")


def main():
    if len(sys.argv) < 2:
        print("用法：python3 scripts/validate.py <看板.html>")
        return 2
    path = sys.argv[1]
    html = open(path, encoding="utf-8").read()
    size_mb = os.path.getsize(path) / 1024 / 1024
    print(f"文件：{path}（{size_mb:.2f} MB）\n")
    check_truncation(html)
    check_scripts(html)
    check_data(html)
    print()
    if FAILS:
        print("未通过：" + "、".join(FAILS))
        return 1
    print("全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
