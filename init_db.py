# -*- coding: utf-8 -*-
"""
init_db.py —— 重建 tariff.db
适配新数据版本：
  1) Forcelabor_2607.csv 已删除 country_rate_text / applicable_origin 列
     现为：hs_code, is_control, is_exclusion, effective_date
     -> 加征税率改为按国别规则在 app 层计算（见 country_rules.py），
        本表只负责“商品是否在清单内 + 是否豁免”。
  2) 其余表结构不变。
"""
import sqlite3
import csv
import os

DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tariff.db")
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def clean_hs(s):
    """清洗HS编码：剔除小数点/横线，只保留数字"""
    if s is None:
        return ""
    return "".join([c for c in str(s) if c.isdigit()])


def safe_int(val, default=0):
    if val is None:
        return default
    s = str(val).strip()
    if s == "":
        return default
    try:
        return int(float(s))
    except ValueError:
        return default


def _clean_cell(v):
    """去掉 CSV 里 \xa0 等不可见字符"""
    if v is None:
        return ""
    return str(v).replace("\u00a0", " ").strip()


def init_database(data_dir=DATA_DIR, db_file=DB_FILE):
    conn = sqlite3.connect(db_file)
    cur = conn.cursor()

    # =========建表=========
    cur.execute("DROP TABLE IF EXISTS hts")
    cur.execute("""
    CREATE TABLE hts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        hs_code TEXT,
        product_desc TEXT,
        unit TEXT,
        general_rate TEXT,
        applicable_origin TEXT
    )
    """)
    cur.execute("DROP TABLE IF EXISTS tariff_301")
    cur.execute("""
    CREATE TABLE tariff_301 (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        hs_code TEXT,
        add_tariff_rate TEXT,
        applicable_origin TEXT,
        is_exclusion INTEGER DEFAULT 0,
        list_id TEXT,
        effective_date TEXT
    )
    """)
    # 新结构：不再有 country_rate_text / applicable_origin
    cur.execute("DROP TABLE IF EXISTS forcedlabor_2607")
    cur.execute("""
    CREATE TABLE forcedlabor_2607 (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        hs_code TEXT,
        is_control INTEGER DEFAULT 0,
        is_exclusion INTEGER DEFAULT 0,
        effective_date TEXT
    )
    """)
    cur.execute("DROP TABLE IF EXISTS tariff_232")
    cur.execute("""
    CREATE TABLE tariff_232 (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        hs_code TEXT,
        add_tariff_rate TEXT,
        type TEXT,
        applicable_origin TEXT
    )
    """)

    logs = []

    # =========1、hts.csv=========
    success_hts = skip_hts = 0
    try:
        with open(os.path.join(data_dir, "hts.csv"), "r",
                  encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                hs = clean_hs(row.get("hs_code", ""))
                if not hs:
                    skip_hts += 1
                    continue
                cur.execute("""
                INSERT INTO hts(hs_code,product_desc,unit,general_rate,applicable_origin)
                VALUES(?,?,?,?,?)
                """, (
                    hs,
                    _clean_cell(row.get("product_desc", "")),
                    _clean_cell(row.get("unit", "")),
                    _clean_cell(row.get("general_rate", "")),
                    _clean_cell(row.get("applicable_origin", "")) or "ALL",
                ))
                success_hts += 1
    except FileNotFoundError:
        logs.append("⚠️ data/hts.csv 文件缺失！")
    except Exception as e:
        logs.append(f"⚠️ hts.csv读取异常:{e}")
    logs.append(f"hts导入完成：成功{success_hts}，跳过{skip_hts}")

    # =========2、301_china.csv（仅中国适用）=========
    success_301 = skip_301 = 0
    try:
        with open(os.path.join(data_dir, "301_china.csv"), "r",
                  encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                hs = clean_hs(row.get("hs_code", ""))
                if not hs:
                    skip_301 += 1
                    continue
                cur.execute("""
                INSERT INTO tariff_301(hs_code,add_tariff_rate,applicable_origin,is_exclusion,list_id,effective_date)
                VALUES(?,?,?,?,?,?)
                """, (
                    hs,
                    _clean_cell(row.get("add_tariff_rate", "")),
                    _clean_cell(row.get("applicable_origin", "")) or "China",
                    safe_int(row.get("is_exclusion")),
                    _clean_cell(row.get("list_id", "")),
                    _clean_cell(row.get("effective_date", "")),
                ))
                success_301 += 1
    except FileNotFoundError:
        logs.append("⚠️ 未找到 data/301_china.csv，跳过301数据导入")
    except Exception as e:
        logs.append(f"⚠️ 301_china.csv异常:{e}")
    logs.append(f"301导入完成：成功{success_301}，跳过{skip_301}")

    # =========3、Forcelabor_2607.csv（新结构，无国别列）=========
    success_fl = skip_fl = 0
    try:
        with open(os.path.join(data_dir, "Forcelabor_2607.csv"), "r",
                  encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                hs = clean_hs(row.get("hs_code", ""))
                if not hs:
                    skip_fl += 1
                    continue
                cur.execute("""
                INSERT INTO forcedlabor_2607(hs_code,is_control,is_exclusion,effective_date)
                VALUES(?,?,?,?)
                """, (
                    hs,
                    safe_int(row.get("is_control")),
                    safe_int(row.get("is_exclusion")),
                    _clean_cell(row.get("effective_date", "")),
                ))
                success_fl += 1
    except FileNotFoundError:
        logs.append("⚠️ 未找到 data/Forcelabor_2607.csv，请核对文件名大小写")
    except Exception as e:
        logs.append(f"⚠️ Forcelabor_2607.csv异常:{e}")
    logs.append(f"强迫劳动导入完成：成功{success_fl}，跳过{skip_fl}")

    # =========4、section232.csv=========
    success_232 = skip_232 = 0
    try:
        with open(os.path.join(data_dir, "section232.csv"), "r",
                  encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                hs = clean_hs(row.get("hs_code", ""))
                if not hs:
                    skip_232 += 1
                    continue
                cur.execute("""
                INSERT INTO tariff_232(hs_code, add_tariff_rate, type, applicable_origin)
                VALUES(?,?,?,?)
                """, (
                    hs,
                    _clean_cell(row.get("add_tariff_rate", "")),
                    _clean_cell(row.get("Type", "")),
                    _clean_cell(row.get("applicable_origin", "")) or "ALL",
                ))
                success_232 += 1
    except FileNotFoundError:
        logs.append("⚠️ 未找到 data/section232.csv，跳过232数据导入")
    except Exception as e:
        logs.append(f"⚠️ section232.csv异常:{e}")
    logs.append(f"Section232导入完成：成功{success_232}，跳过{skip_232}")

    # =========索引（前缀匹配查询提速）=========
    cur.execute("CREATE INDEX idx_hts_code ON hts(hs_code)")
    cur.execute("CREATE INDEX idx_301_code ON tariff_301(hs_code)")
    cur.execute("CREATE INDEX idx_fl_code ON forcedlabor_2607(hs_code)")
    cur.execute("CREATE INDEX idx_232_code ON tariff_232(hs_code)")

    conn.commit()
    conn.close()
    return logs


def main():
    logs = init_database()
    for msg in logs:
        print(msg)


if __name__ == "__main__":
    main()
