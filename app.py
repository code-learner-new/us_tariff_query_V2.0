import streamlit as st
import os
import sys
from io import BytesIO
from openpyxl import Workbook
import pandas as pd
from country_rules import ALL_COUNTRIES, country_label, country_from_label
from tariff_core import TariffEngine, clean_hs
# ===================== 配置 =====================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE_DIR, "tariff.db")
# 数据库不存在则自动重建（解决 Streamlit 容器重启丢失 db）
if not os.path.exists(DB):
    st.warning("数据库不存在，正在重建税则数据库，请稍候...")
    import init_db
    init_db.main()

# -------- 修改点1：优先置顶指定国家/地区，其余在后面保持原有顺序 --------
PRIOR_ORIGIN_EN = [
    "China",
    "Vietnam",
    "Mexico",
    "Malaysia",
    "Indonesia",
    "India",
    "Taiwan,China",
    "South Korea",
    "Japan",
    "Singapore",
    "Philippines"
]
# 获取置顶标签列表
prior_labels = [country_label(en) for en in PRIOR_ORIGIN_EN]
# 剩余国家：不在优先列表中的全部
all_label_full = [country_label(en) for en, _ in ALL_COUNTRIES]
rest_labels = [lab for lab in all_label_full if lab not in prior_labels]
COUNTRY_LABELS = prior_labels + rest_labels


@st.cache_resource(show_spinner=False)
def get_engine(db_path, _mtime):
    return TariffEngine(db_path)
engine = get_engine(DB, os.path.getmtime(DB))

# 查询结果表头映射；增加SN放在第一列
RESULT_COL_MAP = {
    "sn": "SN",
    "hs_code": "USHTS",
    "origin": "原产国\nOrigin Country",
    "product_desc": "产品描述\nProduct Description",
    "mfn_rate": "基础关税\nMFN Rate",
    "tariff301_CN": "技术转移\n301-CN",
    "sec232": "232加征\nSection 232",
    "tariff301_forcedlabor": "强迫劳动\nForced Labor",
    "composite_expr": "关税组成\nComposition",
    "composite_total": "累计关税\nTotal Rate",
}

# ===================== Excel 导出 =====================
def generate_excel(rows, lang="zh") -> bytes:
    wb = Workbook()
    ws = wb.active
    if lang == "en":
        headers = ["SN","HS CODE", "Origin", "Description", "Base Tariff",
                   "Section301(China)", "Section232", "Forced-Labor Tariff",
                   "Composite Formula", "Total"]
    else:
        headers = ["SN","HS CODE", "原产国", "商品描述", "基础关税", "对华301加征",
                   "232加征", "强迫劳动加征", "综合关税公式", "综合关税合计"]
    ws.append(headers)
    for r in rows:
        ws.append([
            r.get("sn",""),
            r.get("hs_code", ""),
            r.get("origin", ""),
            r.get("product_desc", ""),
            r.get("mfn_rate", ""),
            r.get("tariff301_CN", ""),
            r.get("sec232", ""),
            r.get("tariff301_forcedlabor", ""),
            r.get("composite_expr", ""),
            r.get("composite_total", ""),
        ])
    output = BytesIO()
    wb.save(output)
    output.seek(0)
    return output.read()
# ===================== 页面 =====================
st.set_page_config(page_title="US关税查询工具", layout="wide")
st.title("美国综合关税查询工具")
lang = st.radio("Language / 语言", ["zh", "en"], horizontal=True)

ui_text = {
    "zh": {
        "origin_label_multi": "选择原产国/地区（可输入关键词搜索，共200个）",
        "origin_label_single": "选择原产国/地区（可输入关键词搜索，共200个）",
        "multi_select_tip_zh": "<span style='color:#244FB4'>💡10位HS编码下支持多选</span>",
        "hs_input_label": "输入6位/8位/10位美国HTS编码（支持单行、<span style='color:#244FB4'>仅支持10位HS编码多行批量</span>）",
        "multi_batch_red_note": "<span style='color:red'>⚠️多行批量仅支持10位HS编码</span>",
        "metal_label": "是否包含钢铁/铝/铜或为汽车及其零部件",
        "warn_input": "请输入HS编码，单行支持6/8/10位；多行批量仅支持10位HS编码。",
        "warn_no_result": "输入HS编码未在HTS数据库找到，请核对编码。",
        "warn_multi_only_10digit": "批量模式仅支持10-digit HS codes, non-10-digit skipped.",
        "btn_search": "开始查询",
        "btn_export": "导出Excel",
    },
    "en": {
        "origin_label_multi": "Select Origin Country/Region (type to search, total 200)",
        "origin_label_single": "Select Origin Country/Region (type to search, total 200)",
        "multi_select_tip_en": "<span style='color:#244FB4'>💡Multi‑select available under 10‑digit HTS</span>",
        "hs_input_label": "Input HS code(s). Single line supported, <span style='color:#244FB4'>Multi‑line batch only for 10‑digit HS</span>",
        "multi_batch_red_note": "<span style='color:red'>⚠️Batch mode only support 10-digit HS codes</span>",
        "metal_label": "Contains Steel / Aluminum / Copper / Auto / Auto Parts?",
        "warn_input": "Please input HS code(s). Single search support 6/8/10-digit; batch multiple lines only support 10-digit HS.",
        "warn_no_result": "HS code not found in HTS database, please check your input.",
        "warn_multi_only_10digit": "Batch mode only supports 10-digit HS codes, non-10-digit skipped.",
        "btn_search": "Search",
        "btn_export": "Export Excel",
    },
}[lang]

# HS输入框 + 蓝色提示文字
st.markdown(ui_text["hs_input_label"], unsafe_allow_html=True)
search_hs = st.text_area("", height=120)

hs_batch_raw = [clean_hs(line) for line in search_hs.splitlines()]
hs_batch_raw = [h for h in hs_batch_raw if h]

# 判断是否全部输入均为10位HS（单行 OR 多行批量全部10位 → 开启多选）
all_is_10digit = len(hs_batch_raw) > 0 and all(len(h) == 10 for h in hs_batch_raw)

# 多行批量红色提示
st.markdown(ui_text["multi_batch_red_note"], unsafe_allow_html=True)

sel_labels = []
# 下拉组件标题移除html；蓝色提示单独一行markdown输出
if all_is_10digit:
    if lang == "zh":
        st.markdown(ui_text["multi_select_tip_zh"], unsafe_allow_html=True)
    else:
        st.markdown(ui_text["multi_select_tip_en"], unsafe_allow_html=True)
    sel_labels = st.multiselect(ui_text["origin_label_multi"], COUNTRY_LABELS, default=[])
else:
    sel_label = st.selectbox(ui_text["origin_label_single"], COUNTRY_LABELS, index=0)
    sel_labels = [sel_label]

metal_flag = st.radio(ui_text["metal_label"], ["Yes", "No"], horizontal=True)
warn_msg = ""

if st.button(ui_text["btn_search"]):
    hs_batch = hs_batch_raw
    if not hs_batch:
        warn_msg = ui_text["warn_input"]
    else:
        conn = engine.conn
        is_batch_mode = len(hs_batch) > 1
        result_data = []
        for hs_item in hs_batch:
            if is_batch_mode:
                if len(hs_item) != 10:
                    continue
                rows_hts = conn.execute(
                    "SELECT * FROM hts WHERE hs_code = ?", (hs_item,)
                ).fetchall()
            else:
                if len(hs_item) == 10:
                    rows_hts = conn.execute(
                        "SELECT * FROM hts WHERE hs_code = ? ORDER BY hs_code",
                        (hs_item,),
                    ).fetchall()
                elif len(hs_item) in (8, 6):
                    rows_hts = conn.execute(
                        "SELECT * FROM hts WHERE hs_code LIKE ? ORDER BY hs_code",
                        (hs_item + "%",),
                    ).fetchall()
                else:
                    rows_hts = []
            if not rows_hts:
                continue
            for hts_row in rows_hts:
                hs = hts_row["hs_code"]
                desc = hts_row["product_desc"]
                hs_clean = clean_hs(hs)
                # 循环选中全部国别
                for sel_label in sel_labels:
                    sel_origin = country_from_label(sel_label)
                    res = engine.evaluate(hs_clean, sel_origin, metal_flag, lang)
                    if is_batch_mode:
                        disp = res
                    else:
                        if len(hs_clean) == 8:
                            disp = {k: "" for k in (
                                "mfn_rate", "tariff301_CN", "sec232",
                                "tariff301_forcedlabor", "composite_expr",
                                "composite_total")}
                        else:
                            disp = res
                    result_data.append({
                        "hs_code": hs,
                        "origin": sel_label,
                        "product_desc": desc,
                        "mfn_rate": disp["mfn_rate"],
                        "tariff301_CN": disp["tariff301_CN"],
                        "sec232": disp["sec232"],
                        "tariff301_forcedlabor": disp["tariff301_forcedlabor"],
                        "composite_expr": disp["composite_expr"],
                        "composite_total": disp["composite_total"],
                    })
        if not result_data:
            warn_msg = ui_text["warn_no_result"]
        else:
            # 排序：hs优先，再原产国
            result_data.sort(key=lambda x: (x["hs_code"], x["origin"]))
            # -------- SN生成逻辑：相同USHTS同一个SN，从1开始 --------
            sn_counter = 1
            last_hs = None
            for row in result_data:
                curr_hs = row["hs_code"]
                if curr_hs != last_hs:
                    if last_hs is not None:
                        sn_counter += 1
                    last_hs = curr_hs
                row["sn"] = sn_counter
            st.session_state["query_result"] = result_data

if warn_msg:
    st.error(warn_msg)

result_data = st.session_state.get("query_result", [])
if result_data:
    st.subheader("查询结果 / Query Result")
    df = pd.DataFrame(result_data)
    # 【修复KeyError】兼容session旧缓存没有sn字段，自动补全SN
    if "sn" not in df.columns:
        sn_counter = 1
        last_hs = None
        for idx, row in df.iterrows():
            curr_hs = row["hs_code"]
            if curr_hs != last_hs:
                if last_hs is not None:
                    sn_counter +=1
                last_hs = curr_hs
            df.loc[idx, "sn"] = sn_counter
    # 只取df真实存在的列，避免KeyError
    show_cols_all = list(RESULT_COL_MAP.keys())
    show_cols = [c for c in show_cols_all if c in df.columns]
    df_show = df[show_cols].copy()
    df_show.columns = [RESULT_COL_MAP[c] for c in show_cols]
    st.dataframe(df_show, width="stretch")

    st.download_button(
        label=ui_text["btn_export"],
        data=generate_excel(result_data, lang),
        file_name="US_Tariff_Query.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

st.info(
    "⚠️本工具仅供内部参考，报关请以美国海关官方数据为准。\n\n"
    "**国别适用范围**：对华301仅适用于中国原产；强迫劳动加征适用于 Forced labor 说明中的 60 个经济体；"
    "Section232 按公告区分国别处理——半导体为全球统一税率；汽车及零部件对韩国/日本/中国台湾/欧盟补差至 MFN+232=12.5%，"
    "英国按清单固定 7.5%/0%、其余税号补差至 10%，其他国家为基准税率；钢铁及衍生品、铝及衍生品、铜制品对"
    "阿根廷/厄瓜多尔/萨尔瓦多/危地马拉/英国/列支敦士登补差至 MFN+232=15%，其他国家为基准税率；"
    "UAS、多晶硅对韩国/日本/瑞士/中国台湾/欧盟/列支敦士登补差至 MFN+232=15%，英国固定加征 10%，其他国家为基准税率。\n\n"
    "**叠加说明**：铜/铁/铝及其衍生品以及汽车及零部件下的 232 关税与强迫劳动加征不叠加（勾选金属/汽车后 232 生效、强迫劳动显示 0）；"
    "UAS、多晶硅、半导体与强迫劳动加征可叠加。UAS 带*有适用条件（如仅适用于热成像功能无人机），请参公告。"
)
st.caption(
    "计算口径：基础关税取 HTS general_rate（10→8→6 位逐级回退）；"
    "差额补足型 232 = max(0, 目标值 − MFN)；强迫劳动“补差至合计 X%” = max(0, X − (MFN+301+232))。"
)
