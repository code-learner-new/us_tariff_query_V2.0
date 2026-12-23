# -*- coding: utf-8 -*-
"""
tariff_core.py —— 关税查核核心逻辑（与 UI 解耦，便于单元测试）

计算顺序（与旧版一致，仅扩展“国别维度”）：
    基础MFN  →  对华301（仅 China）  →  Section232（按国别规则取税率/补差）
    →  强迫劳动加征（60个经济体，含“补差至合计”规则）

叠加规则（保持原有约定）：
    1) 钢铁 / 铝 / 铜 / 汽车及其零部件（需勾选金属·汽车）：232 生效，强迫劳动不叠加；
    2) UAS、Polysilicon、Semiconductors：232 直接叠加，强迫劳动照常叠加；
    3) 差额补足型税率（GAP）：
       - 232 的 GAP 按 “MFN + 232 = X%” 计算，即 232 = max(0, X - MFN)；
       - 强迫劳动的 GAP 按 “合计(MFN+301+232) 补足到 X%”，已达标则为 0。
"""
import re
import sqlite3

from country_rules import (
    normalize_country, rule_key, FL_RULES,
    AUTO_GAP12_5, AUTO_UK_7_5, AUTO_UK_ZERO, AUTO_UK_GAP10,
    METAL_GAP15, UAS_POLY_GAP15, UAS_POLY_UK_FIXED,
    sec232_group,
)

SKIP_FL_TEXT = {"不在清单", "Not in list", "0（豁免清单内）", "0 (Exempted)"}


# ---------------------------------------------------------------- 基础工具
def clean_hs(s) -> str:
    if not s:
        return ""
    return "".join([c for c in str(s) if c.isdigit()])


def parse_rate_number(rate_str):
    """'12.5%' / 'Free' / '25.00%' -> float；'N/A'、'-'、空 -> None"""
    if rate_str is None:
        return None
    s = str(rate_str).strip()
    if s in ("", "-", "N/A"):
        return None
    if "FREE" in s.upper():
        return 0.0
    m = re.search(r"(\d+(?:\.\d+)?)\s*%", s)
    if m:
        return float(m.group(1))
    m = re.search(r"(\d+(?:\.\d+)?)", s)      # 从量税兜底（保持旧行为）
    if m:
        return float(m.group(1))
    return None


def parse_advalorem(rate_str):
    """仅从价百分比（或 Free）返回数值，用于差额补足；从量税返回 None"""
    if rate_str is None:
        return None
    s = str(rate_str).strip().upper()
    if "FREE" in s:
        return 0.0
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*%", s)
    if m:
        return float(m.group(1))
    return None


def _gap_rate(target, mfn_num):
    """差额补足：max(0, target - MFN)"""
    mfn = mfn_num if mfn_num is not None else 0.0
    return max(0.0, round(target - mfn, 2))


def _uk_auto_hit(hs_clean):
    """英国汽车：命中清单返回 (税点, 说明)，未命中返回 None（落入 10% 合计档）"""
    for c in AUTO_UK_7_5:
        if hs_clean.startswith(clean_hs(c)):
            return 7.5, "英国清单品目固定7.5%"
    for c in AUTO_UK_ZERO:
        if hs_clean.startswith(clean_hs(c)):
            return 0.0, "英国清单品目不加征"
    return None


# ---------------------------------------------------------------- 引擎
class TariffEngine:
    """一次装载索引，多次查询；避免每条税号全表扫描。"""

    def __init__(self, db_path):
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.close = self.conn.close

        # section232：按税号长度降序，保证最长前缀优先
        self.rows232 = []
        for r in self.conn.execute(
            "SELECT hs_code, add_tariff_rate, type FROM tariff_232"
        ):
            code = clean_hs(r["hs_code"])
            if code:
                self.rows232.append((code, r["add_tariff_rate"], r["type"]))
        self.rows232.sort(key=lambda x: -len(x[0]))

        # 强迫劳动清单
        self.rows_fl = []
        for r in self.conn.execute(
            "SELECT hs_code, is_control, is_exclusion FROM forcedlabor_2607"
        ):
            code = clean_hs(r["hs_code"])
            if code:
                self.rows_fl.append((code, r["is_control"], r["is_exclusion"]))
        self.rows_fl.sort(key=lambda x: -len(x[0]))

    # ---------------- 取数
    def get_mfn_rate(self, hs_clean) -> str:
        """逐级截断 10→8→6，取最长匹配行的 general_rate（原逻辑保留）"""
        cands = []
        if len(hs_clean) >= 10:
            cands.append(hs_clean[:10])
        if len(hs_clean) >= 8:
            cands.append(hs_clean[:8])
        if len(hs_clean) >= 6:
            cands.append(hs_clean[:6])
        for seg in cands:
            # 先精确匹配本层税号
            row = self.conn.execute(
                "SELECT general_rate FROM hts WHERE hs_code = ?", (seg,)
            ).fetchone()
            if row and row["general_rate"] and str(row["general_rate"]).strip():
                raw = str(row["general_rate"]).strip()
                return "0.00%" if raw.upper() == "FREE" else raw
            # 再向下取该层下属（如输入8位、库中仅有10位）首个有税率者
            row = self.conn.execute(
                """SELECT general_rate FROM hts
                   WHERE hs_code LIKE ? AND general_rate IS NOT NULL
                         AND TRIM(REPLACE(general_rate, char(160), ' ')) <> ''
                   ORDER BY LENGTH(hs_code) LIMIT 1""",
                (seg + "%",),
            ).fetchone()
            if row and row["general_rate"]:
                raw = str(row["general_rate"]).strip()
                return "0.00%" if raw.upper() == "FREE" else raw
        return "N/A"

    def get_301_rate(self, hs_clean, country):
        """对华301：仅 China 适用（原逻辑保留）"""
        if normalize_country(country) != "China":
            return None
        row = self.conn.execute(
            """SELECT add_tariff_rate FROM tariff_301
               WHERE ? LIKE REPLACE(REPLACE(hs_code,'.',''),'-','') || '%'
               ORDER BY LENGTH(REPLACE(REPLACE(hs_code,'.',''),'-','')) DESC
               LIMIT 1""",
            (hs_clean,),
        ).fetchone()
        if row and row["add_tariff_rate"]:
            return row["add_tariff_rate"]
        return None

    @staticmethod
    def _hit(hs_clean, code):
        """清单税号命中：税号以清单号开头，或（输入8位时）清单号更细。"""
        if hs_clean.startswith(code):
            return True
        return len(hs_clean) == 8 and code.startswith(hs_clean)

    def get_232_row(self, hs_clean):
        for item in self.rows232:          # 已按长度降序 → 首个命中即最长
            if self._hit(hs_clean, item[0]):
                return item
        return None

    def get_fl_row(self, hs_clean):
        for item in self.rows_fl:
            if self._hit(hs_clean, item[0]):
                return item
        return None

    # ---------------- 232 国别规则
    def resolve_232(self, country, hs_clean, row, mfn_num):
        if row is None:
            return {"applied": False, "rate_num": None, "rate_text": "-",
                    "type": "", "group": "NONE", "need_metal": False,
                    "note": "", "csv_num": None}

        _, csv_rate, type_raw = row
        group = sec232_group(type_raw)
        csv_num = parse_rate_number(csv_rate)
        c = rule_key(country)

        need_metal = group in ("METAL", "AUTO")
        rate_num, note = csv_num, "基准税率"

        if group == "SEMI":
            note = "全球统一税率"
        elif group == "AUTO":
            if c in AUTO_GAP12_5:
                rate_num = _gap_rate(12.5, mfn_num)
                note = "补差至 MFN+232=12.5%"
            elif c == "United Kingdom":
                hit = _uk_auto_hit(hs_clean)
                if hit:
                    rate_num, note = hit[0], hit[1]
                else:
                    rate_num = _gap_rate(AUTO_UK_GAP10, mfn_num)
                    note = "补差至 MFN+232=10%"
        elif group == "METAL":
            if c in METAL_GAP15:
                rate_num = _gap_rate(15.0, mfn_num)
                note = "补差至 MFN+232=15%"
        elif group == "UAS_POLY":
            if c in UAS_POLY_GAP15:
                rate_num = _gap_rate(15.0, mfn_num)
                note = "补差至 MFN+232=15%"
            elif c == "United Kingdom":
                rate_num = UAS_POLY_UK_FIXED
                note = "英国固定加征10%"

        rate_text = f"{rate_num:.2f}%" if rate_num is not None else (csv_rate or "-")
        return {"applied": False, "rate_num": rate_num, "rate_text": rate_text,
                "type": type_raw, "group": group, "need_metal": need_metal,
                "note": note, "csv_num": csv_num}

    # ---------------- 强迫劳动规则
    @staticmethod
    def resolve_fl(country, is_exclusion, prior_total_num, lang="zh"):
        c = rule_key(country)
        rule = FL_RULES.get(c)

        if is_exclusion == 1:
            return {"rate_num": 0.0, "effective": False,
                    "text": "0 (Exempted)" if lang == "en" else "0（豁免清单内）"}
        if rule is None:
            return {"rate_num": None, "effective": False,
                    "text": "Not in list" if lang == "en" else "不在清单"}

        kind, val = rule
        if kind == "fixed":
            return {"rate_num": float(val), "effective": True, "text": f"{val:g}%"}

        gap = max(0.0, round(val - (prior_total_num or 0.0), 2))
        txt = (f"{gap:.2f}% (top-up to {val:g}% in total)" if lang == "en"
               else f"{gap:.2f}%（补差至合计{val:g}%）")
        return {"rate_num": gap, "effective": gap > 0, "text": txt}

    # ---------------- 主计算
    def evaluate(self, hs_clean, country, metal_flag="Yes", lang="zh"):
        base_raw = self.get_mfn_rate(hs_clean)
        base_num = parse_rate_number(base_raw)
        mfn_adv = parse_advalorem(base_raw)

        t301_raw = self.get_301_rate(hs_clean, country)
        t301_num = parse_rate_number(t301_raw) if t301_raw else None

        info232 = self.resolve_232(country, hs_clean,
                                   self.get_232_row(hs_clean), mfn_adv)

        if info232["group"] in ("METAL", "AUTO"):
            apply232 = (metal_flag == "Yes")
            use_232 = apply232
        elif info232["group"] in ("SEMI", "UAS_POLY"):
            apply232 = True
            use_232 = False
        else:
            apply232 = False
            use_232 = False

        if info232["group"] == "NONE":
            sec232_display = "-"
        elif apply232:
            sec232_display = f"{info232['rate_text']}｜{info232['type']}"
        else:
            sec232_display = (f"{info232['rate_text']}｜{info232['type']}"
                              f"（未适用：未勾选钢铁/铝/铜/汽车）")

        expr_parts = [base_raw if base_raw else "N/A"]
        num_list = []
        if base_num is not None:
            num_list.append(base_num)
        if t301_raw:
            expr_parts.append(t301_raw)
            if t301_num is not None:
                num_list.append(t301_num)

        if apply232 and info232["rate_num"] is not None:
            expr_parts.append(f"{info232['rate_num']:.2f}%")
            num_list.append(info232["rate_num"])

        running_total = sum(num_list)

        fl_row = self.get_fl_row(hs_clean)
        if fl_row is None:
            fl = {"rate_num": None, "effective": False,
                  "text": "Not in list" if lang == "en" else "不在清单"}
            is_excl = 0
        else:
            is_excl = fl_row[2]
            fl = self.resolve_fl(country, is_excl, running_total, lang)

        if use_232:
            fl_display = "0"
        else:
            fl_display = fl["text"]
            if fl["effective"] and fl["rate_num"] is not None:
                expr_parts.append(f"{fl['rate_num']:.2f}%")
                num_list.append(fl["rate_num"])

        expr = " + ".join([p for p in expr_parts if p])
        total = f"{sum(num_list):.2f}%" if num_list else "(无法计算)"

        return {
            "mfn_rate": base_raw,
            "tariff301_CN": t301_raw if t301_raw else "-",
            "sec232": sec232_display,
            "tariff301_forcedlabor": fl_display,
            "composite_expr": expr,
            "composite_total": total,
            "_meta": {
                "group": info232["group"],
                "apply232": apply232,
                "use_232": use_232,
                "mfn_num": base_num,
                "mfn_adv": mfn_adv,
                "fl_is_excl": is_excl,
                "fl_rate": fl["rate_num"],
                "rule_note": info232["note"],
            },
        }
