# -*- coding: utf-8 -*-
"""
country_rules.py
================
国别规则库（与 Forced labor开发说明、sec232开发说明 一一对应）

1) ALL_COUNTRIES      : 全量国别/地区清单（用于 UI 下拉，取代原来 7 国固定清单）
2) FL_RULES           : 强迫劳动 301 加征规则（仅文档列明的 60 个经济体适用）
                        - ("fixed", 12.5)      固定加征 12.5%
                        - ("fixed", 10.0)      固定加征 10%
                        - ("gap",  10.0)       补差至合计 10%（合计已 ≥10% 则加征 0）
3) 232 国别特例分组   : AUTO_GAP / AUTO_UK_* / METAL_GAP15 / UAS_POLY_GAP15 / UAS_POLY_UK
其余国别（不在特例分组内）一律回到 section232.csv 中的基准加征率。

注意：国别名称以本文件为准（下拉框选出的即为规范名），
      匹配时另做了别名归一化，容错 "England / Turkey / Korea" 等写法。
"""

# ============================================================
# 1. 全量国别 / 地区（英文规范名, 中文名）
# ============================================================
ALL_COUNTRIES = [
    ("Afghanistan", "阿富汗"),
    ("Albania", "阿尔巴尼亚"),
    ("Algeria", "阿尔及利亚"),
    ("Andorra", "安道尔"),
    ("Angola", "安哥拉"),
    ("Antigua and Barbuda", "安提瓜和巴布达"),
    ("Argentina", "阿根廷"),
    ("Armenia", "亚美尼亚"),
    ("Australia", "澳大利亚"),
    ("Austria", "奥地利"),
    ("Azerbaijan", "阿塞拜疆"),
    ("The Bahamas", "巴哈马"),
    ("Bahrain", "巴林"),
    ("Bangladesh", "孟加拉国"),
    ("Barbados", "巴巴多斯"),
    ("Belarus", "白俄罗斯"),
    ("Belgium", "比利时"),
    ("Belize", "伯利兹"),
    ("Benin", "贝宁"),
    ("Bhutan", "不丹"),
    ("Bolivia", "玻利维亚"),
    ("Bosnia and Herzegovina", "波黑"),
    ("Botswana", "博茨瓦纳"),
    ("Brazil", "巴西"),
    ("Brunei", "文莱"),
    ("Bulgaria", "保加利亚"),
    ("Burkina Faso", "布基纳法索"),
    ("Burundi", "布隆迪"),
    ("Cabo Verde", "佛得角"),
    ("Cambodia", "柬埔寨"),
    ("Cameroon", "喀麦隆"),
    ("Canada", "加拿大"),
    ("Central African Republic", "中非"),
    ("Chad", "乍得"),
    ("Chile", "智利"),
    ("China", "中国"),
    ("Colombia", "哥伦比亚"),
    ("Comoros", "科摩罗"),
    ("Republic of the Congo", "刚果（布）"),
    ("Democratic Republic of the Congo", "刚果（金）"),
    ("Costa Rica", "哥斯达黎加"),
    ("Cote d'Ivoire", "科特迪瓦"),
    ("Croatia", "克罗地亚"),
    ("Cuba", "古巴"),
    ("Cyprus", "塞浦路斯"),
    ("Czechia", "捷克"),
    ("Denmark", "丹麦"),
    ("Djibouti", "吉布提"),
    ("Dominica", "多米尼克"),
    ("Dominican Republic", "多米尼加"),
    ("Ecuador", "厄瓜多尔"),
    ("Egypt", "埃及"),
    ("El Salvador", "萨尔瓦多"),
    ("Equatorial Guinea", "赤道几内亚"),
    ("Eritrea", "厄立特里亚"),
    ("Estonia", "爱沙尼亚"),
    ("Eswatini", "斯威士兰"),
    ("Ethiopia", "埃塞俄比亚"),
    ("European Union", "欧盟"),
    ("Fiji", "斐济"),
    ("Finland", "芬兰"),
    ("France", "法国"),
    ("Gabon", "加蓬"),
    ("The Gambia", "冈比亚"),
    ("Georgia", "格鲁吉亚"),
    ("Germany", "德国"),
    ("Ghana", "加纳"),
    ("Greece", "希腊"),
    ("Grenada", "格林纳达"),
    ("Guatemala", "危地马拉"),
    ("Guinea", "几内亚"),
    ("Guinea-Bissau", "几内亚比绍"),
    ("Guyana", "圭亚那"),
    ("Haiti", "海地"),
    ("Honduras", "洪都拉斯"),
    ("Hong Kong, China", "中国香港"),
    ("Hungary", "匈牙利"),
    ("Iceland", "冰岛"),
    ("India", "印度"),
    ("Indonesia", "印度尼西亚"),
    ("Iran", "伊朗"),
    ("Iraq", "伊拉克"),
    ("Ireland", "爱尔兰"),
    ("Israel", "以色列"),
    ("Italy", "意大利"),
    ("Jamaica", "牙买加"),
    ("Japan", "日本"),
    ("Jordan", "约旦"),
    ("Kazakhstan", "哈萨克斯坦"),
    ("Kenya", "肯尼亚"),
    ("Kiribati", "基里巴斯"),
    ("Kosovo", "科索沃"),
    ("Kuwait", "科威特"),
    ("Kyrgyzstan", "吉尔吉斯斯坦"),
    ("Laos", "老挝"),
    ("Latvia", "拉脱维亚"),
    ("Lebanon", "黎巴嫩"),
    ("Lesotho", "莱索托"),
    ("Liberia", "利比里亚"),
    ("Libya", "利比亚"),
    ("Liechtenstein", "列支敦士登"),
    ("Lithuania", "立陶宛"),
    ("Luxembourg", "卢森堡"),
    ("Macau, China", "中国澳门"),
    ("Madagascar", "马达加斯加"),
    ("Malawi", "马拉维"),
    ("Malaysia", "马来西亚"),
    ("Maldives", "马尔代夫"),
    ("Mali", "马里"),
    ("Malta", "马耳他"),
    ("Marshall Islands", "马绍尔群岛"),
    ("Mauritania", "毛里塔尼亚"),
    ("Mauritius", "毛里求斯"),
    ("Mexico", "墨西哥"),
    ("Micronesia", "密克罗尼西亚"),
    ("Moldova", "摩尔多瓦"),
    ("Monaco", "摩纳哥"),
    ("Mongolia", "蒙古"),
    ("Montenegro", "黑山"),
    ("Morocco", "摩洛哥"),
    ("Mozambique", "莫桑比克"),
    ("Myanmar", "缅甸"),
    ("Namibia", "纳米比亚"),
    ("Nauru", "瑙鲁"),
    ("Nepal", "尼泊尔"),
    ("Netherlands", "荷兰"),
    ("New Zealand", "新西兰"),
    ("Nicaragua", "尼加拉瓜"),
    ("Niger", "尼日尔"),
    ("Nigeria", "尼日利亚"),
    ("North Korea", "朝鲜"),
    ("North Macedonia", "北马其顿"),
    ("Norway", "挪威"),
    ("Oman", "阿曼"),
    ("Pakistan", "巴基斯坦"),
    ("Palau", "帕劳"),
    ("Palestine", "巴勒斯坦"),
    ("Panama", "巴拿马"),
    ("Papua New Guinea", "巴布亚新几内亚"),
    ("Paraguay", "巴拉圭"),
    ("Peru", "秘鲁"),
    ("Philippines", "菲律宾"),
    ("Poland", "波兰"),
    ("Portugal", "葡萄牙"),
    ("Qatar", "卡塔尔"),
    ("Romania", "罗马尼亚"),
    ("Russia", "俄罗斯"),
    ("Rwanda", "卢旺达"),
    ("Saint Kitts and Nevis", "圣基茨和尼维斯"),
    ("Saint Lucia", "圣卢西亚"),
    ("Saint Vincent and the Grenadines", "圣文森特和格林纳丁斯"),
    ("Samoa", "萨摩亚"),
    ("San Marino", "圣马力诺"),
    ("Sao Tome and Principe", "圣多美和普林西比"),
    ("Saudi Arabia", "沙特阿拉伯"),
    ("Senegal", "塞内加尔"),
    ("Serbia", "塞尔维亚"),
    ("Seychelles", "塞舌尔"),
    ("Sierra Leone", "塞拉利昂"),
    ("Singapore", "新加坡"),
    ("Slovakia", "斯洛伐克"),
    ("Slovenia", "斯洛文尼亚"),
    ("Solomon Islands", "所罗门群岛"),
    ("Somalia", "索马里"),
    ("South Africa", "南非"),
    ("South Korea", "韩国"),
    ("South Sudan", "南苏丹"),
    ("Spain", "西班牙"),
    ("Sri Lanka", "斯里兰卡"),
    ("Sudan", "苏丹"),
    ("Suriname", "苏里南"),
    ("Sweden", "瑞典"),
    ("Switzerland", "瑞士"),
    ("Syria", "叙利亚"),
    ("Taiwan, China", "中国台湾"),
    ("Tajikistan", "塔吉克斯坦"),
    ("Tanzania", "坦桑尼亚"),
    ("Thailand", "泰国"),
    ("Timor-Leste", "东帝汶"),
    ("Togo", "多哥"),
    ("Tonga", "汤加"),
    ("Trinidad and Tobago", "特立尼达和多巴哥"),
    ("Tunisia", "突尼斯"),
    ("Turkiye", "土耳其"),
    ("Turkmenistan", "土库曼斯坦"),
    ("Tuvalu", "图瓦卢"),
    ("Uganda", "乌干达"),
    ("Ukraine", "乌克兰"),
    ("United Arab Emirates", "阿联酋"),
    ("United Kingdom", "英国"),
    ("United States", "美国"),
    ("Uruguay", "乌拉圭"),
    ("Uzbekistan", "乌兹别克斯坦"),
    ("Vanuatu", "瓦努阿图"),
    ("Vatican City", "梵蒂冈"),
    ("Venezuela", "委内瑞拉"),
    ("Vietnam", "越南"),
    ("Yemen", "也门"),
    ("Zambia", "赞比亚"),
    ("Zimbabwe", "津巴布韦"),
]

# 英文规范名 -> 中文名
COUNTRY_ZH = {en: zh for en, zh in ALL_COUNTRIES}

# 别名归一化（用户 / 历史数据里的各种写法 -> 规范名）
COUNTRY_ALIAS = {
    "taiwan": "Taiwan, China",
    "taiwan,china": "Taiwan, China",
    "taiwan, china": "Taiwan, China",
    "china taiwan": "Taiwan, China",
    "chinese taipei": "Taiwan, China",
    "hong kong": "Hong Kong, China",
    "hongkong": "Hong Kong, China",
    "hong kong, china": "Hong Kong, China",
    "macao": "Macau, China",
    "macau": "Macau, China",
    "england": "United Kingdom",
    "great britain": "United Kingdom",
    "britain": "United Kingdom",
    "uk": "United Kingdom",
    "turkey": "Turkiye",
    "türkiye": "Turkiye",
    "turkiye": "Turkiye",
    "korea": "South Korea",
    "south korea": "South Korea",
    "republic of korea": "South Korea",
    "korea, south": "South Korea",
    "russia": "Russia",
    "russian federation": "Russia",
    "eu": "European Union",
    "european union": "European Union",
    "viet nam": "Vietnam",
    "czech republic": "Czechia",
    "ivory coast": "Cote d'Ivoire",
    "côte d'ivoire": "Cote d'Ivoire",
    "bahamas": "The Bahamas",
    "the bahamas": "The Bahamas",
    "gambia": "The Gambia",
    "burma": "Myanmar",
    "lao pdr": "Laos",
    "usa": "United States",
    "united states of america": "United States",
    "holland": "Netherlands",
    "uae": "United Arab Emirates",
}


def normalize_country(name: str) -> str:
    """把任意写法的国别归一化为 ALL_COUNTRIES 中的规范英文名。"""
    if not name:
        return ""
    s = str(name).replace("\u00a0", " ").strip()
    s = " ".join(s.split())
    # 已是规范名
    if s in COUNTRY_ZH:
        return s
    key = s.lower()
    if key in COUNTRY_ALIAS:
        return COUNTRY_ALIAS[key]
    # 去掉逗号再试
    key2 = key.replace(",", "")
    for en in COUNTRY_ZH:
        if en.lower().replace(",", "") == key2:
            return en
    return s


def country_label(en_name: str) -> str:
    """下拉框展示用：English｜中文"""
    en = normalize_country(en_name)
    zh = COUNTRY_ZH.get(en)
    return f"{en}｜{zh}" if zh else en


def country_from_label(label: str) -> str:
    """从 'English｜中文' 还原规范英文名"""
    if "｜" in label:
        return normalize_country(label.split("｜")[0])
    return normalize_country(label)


# EU 成员国 -> 适用“European Union”整体规则（文档中欧盟按一个经济体列示）
EU_MEMBERS = {
    "Austria", "Belgium", "Bulgaria", "Croatia", "Cyprus", "Czechia",
    "Denmark", "Estonia", "Finland", "France", "Germany", "Greece",
    "Hungary", "Ireland", "Italy", "Latvia", "Lithuania", "Luxembourg",
    "Malta", "Netherlands", "Poland", "Portugal", "Romania", "Slovakia",
    "Slovenia", "Spain", "Sweden",
}


def rule_key(name: str) -> str:
    """规则归属经济体：EU 成员国统一归到 'European Union'，其余用规范名。"""
    c = normalize_country(name)
    return "European Union" if c in EU_MEMBERS else c


# ============================================================
# 2. 强迫劳动 301 加征规则（Forced labor开发说明：仅 60 个经济体）
#    ("fixed", x) 固定加征 x%；("gap", x) 补差至合计 x%，已达标则 0
# ============================================================
FL_RULES = {
    "Algeria": ("fixed", 12.5),
    "Angola": ("fixed", 12.5),
    "Argentina": ("fixed", 10.0),
    "Australia": ("fixed", 12.5),
    "The Bahamas": ("fixed", 12.5),
    "Bahrain": ("fixed", 12.5),
    "Bangladesh": ("fixed", 10.0),
    "Brazil": ("fixed", 12.5),
    "Cambodia": ("fixed", 10.0),
    "Canada": ("fixed", 10.0),
    "Chile": ("fixed", 12.5),
    "China": ("fixed", 12.5),
    "Colombia": ("fixed", 12.5),
    "Costa Rica": ("fixed", 12.5),
    "Dominican Republic": ("fixed", 12.5),
    "Ecuador": ("fixed", 10.0),
    "Egypt": ("fixed", 12.5),
    "El Salvador": ("fixed", 10.0),
    "European Union": ("gap", 10.0),
    "Guatemala": ("fixed", 10.0),
    "Guyana": ("fixed", 12.5),
    "Honduras": ("fixed", 10.0),
    "Hong Kong, China": ("fixed", 12.5),
    "India": ("fixed", 10.0),
    "Indonesia": ("fixed", 10.0),
    "Iraq": ("fixed", 12.5),
    "Israel": ("fixed", 12.5),
    "Japan": ("gap", 12.5),
    "Jordan": ("fixed", 10.0),
    "Kazakhstan": ("fixed", 12.5),
    "Kuwait": ("fixed", 12.5),
    "Libya": ("fixed", 12.5),
    "Malaysia": ("fixed", 10.0),
    "Mexico": ("fixed", 10.0),
    "Morocco": ("fixed", 12.5),
    "New Zealand": ("fixed", 12.5),
    "Nicaragua": ("fixed", 12.5),
    "Nigeria": ("fixed", 12.5),
    "Norway": ("fixed", 12.5),
    "Oman": ("fixed", 12.5),
    "Pakistan": ("fixed", 10.0),
    "Peru": ("fixed", 12.5),
    "Philippines": ("fixed", 12.5),
    "Qatar": ("fixed", 12.5),
    "Russia": ("fixed", 12.5),
    "Saudi Arabia": ("fixed", 12.5),
    "Singapore": ("fixed", 12.5),
    "South Africa": ("fixed", 12.5),
    "South Korea": ("gap", 12.5),
    "Sri Lanka": ("fixed", 10.0),
    "Switzerland": ("gap", 12.5),
    "Taiwan, China": ("gap", 10.0),
    "Thailand": ("fixed", 12.5),
    "Trinidad and Tobago": ("fixed", 10.0),
    "Turkiye": ("fixed", 12.5),
    "United Arab Emirates": ("fixed", 12.5),
    "United Kingdom": ("fixed", 10.0),
    "Uruguay": ("fixed", 12.5),
    "Venezuela": ("fixed", 12.5),
    "Vietnam": ("fixed", 12.5),
}

# ============================================================
# 3. Section 232 国别特例（sec232开发说明）
# ============================================================

# 3.1 Automobile and Parts —— 差额补足至 MFN+232=12.5%
AUTO_GAP12_5 = {"South Korea", "Japan", "Taiwan, China", "European Union"}

# 3.2 Automobile and Parts —— 英国：清单内 7.5% / 0%，其余 MFN+232=10%
AUTO_UK_7_5 = [
    "8703.22.01", "8703.23.01", "8703.24.01", "8703.31.01", "8703.32.01",
    "8703.33.01", "8703.40.00", "8703.50.00", "8703.60.00", "8703.70.00",
    "8703.80.00",
]
AUTO_UK_ZERO = [
    "8703.90.01", "8704.21.01", "8704.31.01", "8704.41.00", "8704.51.00",
    "8704.60.00",
]
AUTO_UK_GAP10 = 10.0  # 其它 automobile and parts 税号：MFN+232=10%

# 3.3 铝衍生品 / 铜制品 / 钢铁衍生品 / 钢 / 铝 —— 差额补足至 MFN+232=15%
METAL_GAP15 = {"Argentina", "Ecuador", "El Salvador", "Guatemala",
               "United Kingdom",  # 文档写作 England，按英国处理
               "Liechtenstein"}

# 3.4 UAS / Polysilicon —— MFN+232=15%（英国固定 +10%）
UAS_POLY_GAP15 = {"South Korea", "Japan", "Switzerland", "Taiwan, China",
                  "European Union", "Liechtenstein"}
UAS_POLY_UK_FIXED = 10.0

# 3.5 Semiconductors and Derivative products —— 所有国家统一税率（取 CSV 值）
SEMI_ALL_SAME = True

# 232 类型 -> 归组（类型名来自 section232.csv 的 Type 列）
SEC232_GROUP_EXACT = {
    "STEEL": "METAL",
    "ALUMINUM": "METAL",
    "ALUMINUM DERIVATIVE": "METAL",
    "COPPER ARTICLES": "METAL",
    "STEEL DERIVATIVES": "METAL",
    "STEEL DERIVATIVES-TEM": "METAL",   # Tempered/Temporary 钢材衍生品
    "AUTOMOBILE AND PARTS": "AUTO",
    "UAS": "UAS_POLY",
    "UAS*": "UAS_POLY",
    "POLYSILICON": "UAS_POLY",
    "SEMICONDUCTORS AND DERIVATIVE PRODUCTS": "SEMI",
}


def sec232_group(type_raw: str) -> str:
    """把 CSV 的 Type 文本归为 METAL / AUTO / UAS_POLY / SEMI / OTHER"""
    if not type_raw:
        return "OTHER"
    t = str(type_raw).replace("\u00a0", " ").strip().upper()
    if t in SEC232_GROUP_EXACT:
        return SEC232_GROUP_EXACT[t]
    if "SEMICONDUCTOR" in t:
        return "SEMI"
    if "POLYSILICON" in t:
        return "UAS_POLY"
    if t.startswith("UAS"):
        return "UAS_POLY"
    if "AUTOMOBILE" in t or "AUTO" in t:
        return "AUTO"
    if any(k in t for k in ("STEEL", "ALUMINUM", "COPPER")):
        return "METAL"
    return "OTHER"
