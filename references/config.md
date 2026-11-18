# 配置结构与优先级

看板所有可调项存在一个 JSON 里，浏览器本地键为 `localStorage['dsb.config.v1']`。`assets/default_config.json` 是初始值，`build.py --config` 可整体替换。

## 字段

```jsonc
{
  "title": "区域销售数据看板",
  "password": "4030",                 // 进入密码，空字符串表示不加密
  "regions": [                        // 业务区域，可增删
    {"id":"r_sd","name":"山东区","owners":["卢力"],"color":"#2f7d5f"},
    {"id":"r_na","name":"未分配","owners":[],"color":"#94a3b8"}   // 兜底区，勿删
  ],
  "provinceMap": {"山东省":"r_sd","浙江省":"r_zj"},   // 省 → 区域
  "cityMap":     {"苏州市":"r_zj"},                   // 市 → 区域（覆盖省份）
  "customerMap": {"苏州吴中橱柜":"r_zj"},              // 客户 → 区域（最高优先）
  "targets": {
    "company": 3290,                  // 公司年度目标（万元）
    "region": {"r_sd":2290,"r_zj":1000},
    "sales":  {"卢力":2290,"刘滔":1000},
    "city":   {"济南市":600,"青岛市":500,"杭州市":200}
  },
  "fixes": {"某某省|某某市":{"level":"city","to":"青岛市"}},   // 未识别地区的手工修正
  "layout": [{"k":"kpi","w":12,"v":true,"c":false}]            // 模块顺序/宽度/显隐/折叠
}
```

`layout` 字段：`k` 模块键、`w` 宽度（12=全宽，6=半宽，4=三分之一）、`v` 是否显示、`c` 是否折叠。数组顺序即页面顺序，拖动模块会改写顺序。

模块键：`kpi`、`cityTarget`、`monthly`、`cat`、`series`、`customer`、`map`、`custTable`、`sales`、`monthTable`、`modelTable`、`basic`、`func`、`promo`、`target`、`region`、`health`。

## 优先级

区域归属：`customerMap` > `cityMap` > `provinceMap` > `r_na`。

目标取值：城市目标（按城市）用于城市目标进度表；业务员目标用于业务员榜与个人达成；区域目标用于区域达成；公司目标用于 KPI 卡的目标完成率。未设的层级显示"—"，不回落猜测。

## 迁移

- 看板右上角「导出配置」下载 `看板配置.json`，「导入配置」选文件覆盖当前配置并重渲染。
- 换设备直接导入该文件即可，数据文件不用重发。
- 想改团队默认值：把导出的 JSON 改名覆盖 `assets/default_config.json`，之后每次构建都以此初始化。
