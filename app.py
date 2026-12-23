import streamlit as st
import os
import sys
from io import BytesIO
from openpyxl import Workbook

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

# 全量国别：英文规范名 + 中文名，一并展示
COUNTRY_LABELS = [country_label(en) for en, _ in ALL_COUNTRIES]


@st.cache_resource(show_spinner=False)
def get_engine(db_path, _mtime):
    return TariffEngine(db_path)


engine = get_engine(DB, os.path.getmtime(DB))


# ===================== Excel 导出 =====================
def generate_excel(rows, lang="zh") -> bytes:
    wb = Workbook()
    ws = wb.active
    if lang == "en":
        headers = ["HS CODE", "Origin", "Description", "Base Tariff",
                   "Section301(China)", "Section232", "Forced-Labor Tariff",
                   "Composite Formula", "Total"]
    else:
        headers = ["HS CODE", "原产国", "商品描述", "基础关税", "对华301加征",
                   "232加征", "强迫劳动加征", "综合关税公式", "综合关税合计"]
    ws.append(headers)
    for r in rows:
        ws.append([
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
        "origin_label": "选择原产国/地区（可输入关键词搜索，共{}个）".format(len(COUNTRY_LABELS)),
        "hs_input_label": "输入6位/8位/10位美国HTS编码（支持单行，多行批量仅支持10位）",
        "metal_label": "是否包含钢铁/铝/铜或为汽车及其零部件",
        "warn_input": "请输入HS编码，单行支持6/8/10位；多行批量仅支持10位HS编码。",
        "warn_no_result": "输入HS编码未在HTS数据库找到，请核对编码。",
        "btn_search": "开始查询",
        "btn_export": "导出Excel",
    },
    "en": {
        "origin_label": "Select Origin Country/Region (type to search, {} in total)".format(len(COUNTRY_LABELS)),
        "hs_input_label": "Input HS code(s). Single search support 6/8/10-digit; batch multiple lines only support 10-digit HS.",
        "metal_label": "Contains Steel / Aluminum / Copper / Auto / Auto Parts?",
        "warn_input": "Please input HS code(s). Single search support 6/8/10-digit; batch multiple lines only support 10-digit HS.",
        "warn_no_result": "HS code not found in HTS database, please check your input.",
        "btn_search": "Search",
        "btn_export": "Export Excel",
    },
}[lang]

# 表单控件
sel_label = st.selectbox(ui_text["origin_label"], COUNTRY_LABELS, index=0)
sel_origin = country_from_label(sel_label)
search_hs = st.text_area(ui_text["hs_input_label"], height=120)
metal_flag = st.radio(ui_text["metal_label"], ["Yes", "No"], horizontal=True)

warn_msg = ""

if st.button(ui_text["btn_search"]):
    hs_batch = [clean_hs(line) for line in search_hs.splitlines()]
    hs_batch = [h for h in hs_batch if h]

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

                res = engine.evaluate(hs_clean, sel_origin, metal_flag, lang)

                if is_batch_mode:
                    disp = res
                else:
                    if len(hs_clean) == 8:      # 8位模式下的8位汇总行留空（原逻辑）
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
            st.session_state["query_result"] = result_data
            st.session_state["query_origin"] = sel_origin

if warn_msg:
    st.error(warn_msg)

result_data = st.session_state.get("query_result", [])
if result_data:
    st.subheader("查询结果 / Query Result")
    st.dataframe(result_data, width="stretch")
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
