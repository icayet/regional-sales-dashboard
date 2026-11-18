"""省市识别：把原始明细里的省份/城市文本归一为标准行政区划。"""
from __future__ import annotations

import json
import re
import unicodedata

ETHNIC = ("蒙古", "回", "藏", "维吾尔", "苗", "彝", "壮", "侗", "瑶", "白", "傣", "布依", "朝鲜",
          "土家", "哈尼", "哈萨克", "黎", "傈僳", "佤", "畲", "高山", "拉祜", "水", "东乡", "纳西",
          "景颇", "柯尔克孜", "土", "达斡尔", "仫佬", "羌", "布朗", "撒拉", "毛南", "仡佬", "锡伯",
          "阿昌", "普米", "塔吉克", "怒", "乌孜别克", "俄罗斯", "鄂温克", "德昂", "保安", "裕固",
          "京", "塔塔尔", "独龙", "鄂伦春", "赫哲", "门巴", "珞巴", "基诺")

PROV_ALIAS = {
    "内蒙古": "内蒙古自治区", "内蒙": "内蒙古自治区",
    "广西": "广西壮族自治区", "西藏": "西藏自治区", "宁夏": "宁夏回族自治区",
    "新疆": "新疆维吾尔自治区", "香港": "香港特别行政区", "澳门": "澳门特别行政区",
}


def clean(s) -> str:
    if s is None:
        return ""
    s = unicodedata.normalize("NFKC", str(s))
    s = re.sub(r"\s+", "", s)
    s = s.replace("（", "(").replace("）", ")")
    return s.strip("　")


def prov_keys(name: str):
    base = re.sub(r"(省|市|自治区|特别行政区)$", "", name)
    base = re.sub(r"(壮族|回族|维吾尔)", "", base)
    keys = {name, base}
    if base in PROV_ALIAS:
        keys.add(PROV_ALIAS[base])
    for k, v in PROV_ALIAS.items():
        if v == name:
            keys.add(k)
    return {k for k in keys if k}


def split_ethnic(name: str) -> str:
    for e in ETHNIC:
        idx = name.find(e)
        if idx > 0:
            return name[:idx]
    return name


def city_keys(name: str):
    keys = {name}
    if name.endswith("自治州"):
        head = split_ethnic(name[:-3])
        keys.add(head)
        keys.add(head + "州")
        keys.add(head + "自治州")
    elif name.endswith("地区"):
        keys.add(name[:-2])
    elif name.endswith("盟"):
        keys.add(name[:-1])
    elif name.endswith("市"):
        keys.add(name[:-1])
    elif name.endswith("林区"):
        keys.add(name[:-1])
    if name.endswith("市") and len(name) > 2:
        keys.add(name[:-1] + "地区")
    return {k for k in keys if k}


class Geo:
    def __init__(self, path):
        data = json.load(open(path, encoding="utf-8"))
        self.provinces = data["provinces"]
        self.cities = data["cities"]
        self.counties = data.get("countyByProv", {})
        self.prov_by_name = {p["name"]: p for p in self.provinces}
        self._prov_idx = {}
        for p in self.provinces:
            for k in prov_keys(p["name"]):
                self._prov_idx.setdefault(clean(k), p["name"])
        self._city_idx = {}
        for c in self.cities:
            for k in city_keys(c["name"]):
                self._city_idx.setdefault(clean(k), []).append(c)
        self._county_idx = {}
        for prov, items in self.counties.items():
            for nm, city_name in items:
                self._county_idx.setdefault((prov, clean(nm)), city_name)

    def resolve_prov(self, raw: str):
        s = clean(raw)
        if not s:
            return None
        if s in self._prov_idx:
            return self._prov_idx[s]
        for k, v in self._prov_idx.items():
            if k and (k in s or s in k) and len(s) >= 2:
                return v
        return None

    def resolve_city(self, raw_city: str, prov_name: str | None):
        s = clean(raw_city)
        if not s:
            return None, None
        # 1. 精确命中
        cands = self._city_idx.get(s)
        if cands:
            if prov_name:
                for c in cands:
                    if c["prov"] == prov_name:
                        return c["name"], c["prov"]
            c = cands[0]
            return c["name"], c["prov"]
        # 2. 区县归位（优先于模糊匹配，避免「朝阳区」被配到「朝阳市」）
        provs = [prov_name] if prov_name else []
        provs += [p for p in self.counties.keys() if p not in provs]
        for p in provs:
            hit = self._county_idx.get((p, s))
            if hit:
                return hit, p
        # 3. 模糊匹配，限制长度差，避免短词误吸附
        best = None
        for k, v in self._city_idx.items():
            if not k or len(k) < 2:
                continue
            if k in s or s in k:
                if abs(len(k) - len(s)) > 3:
                    continue
                if best is None or len(k) > len(best[0]):
                    best = (k, v)
        if best:
            if prov_name:
                for c in best[1]:
                    if c["prov"] == prov_name:
                        return c["name"], c["prov"]
            c = best[1][0]
            return c["name"], c["prov"]
        return None, None

    def normalize(self, prov_raw, city_raw):
        """返回 dict: prov, city, note(修正说明), unknown(bool)。"""
        prov_name = self.resolve_prov(prov_raw)
        city_name, city_prov = self.resolve_city(city_raw, prov_name)
        note = ""
        if city_name and city_prov and prov_name and city_prov != prov_name:
            note = f"省份纠正:{clean(prov_raw)}→{city_prov}"
            prov_name = city_prov
        if city_name and not prov_name:
            prov_name = city_prov
        if not prov_name and not city_name:
            return {"prov": clean(prov_raw) or "未识别", "city": clean(city_raw) or "未识别",
                    "note": "整行未识别", "unknown": True}
        if not prov_name:
            return {"prov": clean(prov_raw) or "未识别", "city": city_name,
                    "note": "省份未识别,按城市归属", "unknown": True}
        if not city_name:
            return {"prov": prov_name, "city": f"{prov_name}-未填城市",
                    "note": "城市为空" if not clean(city_raw) else f"城市未识别:{clean(city_raw)}",
                    "unknown": bool(clean(city_raw))}
        return {"prov": prov_name, "city": city_name, "note": note, "unknown": False}
