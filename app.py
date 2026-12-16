import re
import io
import sqlite3
from datetime import datetime, date
import pandas as pd
import streamlit as st

# 嘗試載入 pdfplumber（用於上傳新 PDF 自動解析）
try:
    import pdfplumber
    HAS_PDFPLUMBER = True
except ImportError:
    HAS_PDFPLUMBER = False

st.set_page_config(
    page_title="租賃車額自動配對與多人聯動系統",
    page_icon="🚗",
    layout="wide"
)

DB_PATH = "rental_quota_shared.db"

# =========================================================================
# 2. 內建五家公司監理站報表資料 (民國115年12月16日)
# =========================================================================
DEFAULT_COMPANIES = [
    {"id": "50802877", "name": "地然懺路有限公司", "short_quota": 11, "long_quota": 32, "print_date": "1151216"},
    {"id": "50850836", "name": "尚鼎租賃有限公司", "short_quota": 3, "long_quota": 15, "print_date": "1151216"},
    {"id": "53900070", "name": "赫茲國際有限公司", "short_quota": 7, "long_quota": 60, "print_date": "1151216"},
    {"id": "23384513", "name": "赫茲租賃有限公司", "short_quota": 123, "long_quota": 123, "print_date": "1151216"},
    {"id": "83786580", "name": "赫日國際有限公司", "short_quota": 6, "long_quota": 13, "print_date": "1151216"},
]

DEFAULT_VEHICLES = [
    # --- 地然懺路有限公司 (5 筆) ---
    {"company_id": "50802877", "company_name": "地然懺路有限公司", "plate": "RAP-3576", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "201805", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1121226", "origin": "1070056121", "mortgage": ""},
    {"company_id": "50802877", "company_name": "地然懺路有限公司", "plate": "RAP-3710", "type": "276-租賃小客貨車", "ton_seat": "1.84/5", "mfg": "201901", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1130221", "origin": "1080032178", "mortgage": ""},
    {"company_id": "50802877", "company_name": "地然懺路有限公司", "plate": "RAP-3711", "type": "276-租賃小客貨車", "ton_seat": "1.84/5", "mfg": "201901", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1141219", "origin": "1080032178", "mortgage": ""},
    {"company_id": "50802877", "company_name": "地然懺路有限公司", "plate": "RDM-0161", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202305", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1120721", "origin": "RAP-3581", "mortgage": "有"},
    {"company_id": "50802877", "company_name": "地然懺路有限公司", "plate": "RDM-0160", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202305", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1120721", "origin": "RAP-3579", "mortgage": "有"},

    # --- 尚鼎租賃有限公司 (13 筆) ---
    {"company_id": "50850836", "company_name": "尚鼎租賃有限公司", "plate": "RBU-1100", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "201904", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1130524", "origin": "1080141064", "mortgage": ""},
    {"company_id": "50850836", "company_name": "尚鼎租賃有限公司", "plate": "RBU-1097", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "201905", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1121226", "origin": "1080141064", "mortgage": ""},
    {"company_id": "50850836", "company_name": "尚鼎租賃有限公司", "plate": "RBU-1091", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "201905", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1141112", "origin": "1080141064", "mortgage": ""},
    {"company_id": "50850836", "company_name": "尚鼎租賃有限公司", "plate": "RBU-1089", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "201905", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1121222", "origin": "1080141064", "mortgage": ""},
    {"company_id": "50850836", "company_name": "尚鼎租賃有限公司", "plate": "RBU-1086", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "201905", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1150225", "origin": "1080141064", "mortgage": ""},
    {"company_id": "50850836", "company_name": "尚鼎租賃有限公司", "plate": "RDQ-0073", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202203", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1141126", "origin": "RBU-1090", "mortgage": ""},
    {"company_id": "50850836", "company_name": "尚鼎租賃有限公司", "plate": "RCE-5072", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202201", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1140319", "origin": "RBU-1092", "mortgage": ""},
    {"company_id": "50850836", "company_name": "尚鼎租賃有限公司", "plate": "RCE-5071", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202201", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1140703", "origin": "RBU-1095", "mortgage": ""},
    {"company_id": "50850836", "company_name": "尚鼎租賃有限公司", "plate": "RCE-5070", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202201", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1140423", "origin": "RBU-1093", "mortgage": ""},
    {"company_id": "50850836", "company_name": "尚鼎租賃有限公司", "plate": "RCE-5103", "type": "276-租賃小客貨車", "ton_seat": "2.1/5", "mfg": "202204", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1130327", "origin": "1110099606", "mortgage": ""},
    {"company_id": "50850836", "company_name": "尚鼎租賃有限公司", "plate": "RBK-1863", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202205", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1141021", "origin": "1110099606", "mortgage": ""},
    {"company_id": "50850836", "company_name": "尚鼎租賃有限公司", "plate": "RBK-1862", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202205", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1140815", "origin": "1110099606", "mortgage": ""},
    {"company_id": "50850836", "company_name": "尚鼎租賃有限公司", "plate": "RAP-3653", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "201808", "quota_status": "有效", "plate_status": "本區新領", "change_date": "1070810", "origin": "1153017856", "mortgage": "無"},

    # --- 赫茲國際有限公司 (25 筆) ---
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RBK-0250", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "201901", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1150410", "origin": "1080006708", "mortgage": "無"},
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RBK-0251", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "201901", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1151125", "origin": "1080006708", "mortgage": "無"},
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RBK-0252", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "201901", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1150427", "origin": "1080006708", "mortgage": ""},
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RBK-0256", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "201901", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1151112", "origin": "1080006708", "mortgage": ""},
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RBK-0330", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "201901", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1141015", "origin": "1080023538", "mortgage": ""},
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RBK-1171", "type": "276-租賃小客貨車", "ton_seat": "2.1/5", "mfg": "202106", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1131108", "origin": "1100135072", "mortgage": ""},
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RBK-1172", "type": "276-租賃小客貨車", "ton_seat": "2.1/5", "mfg": "202106", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1130902", "origin": "1100135072", "mortgage": ""},
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RBK-1175", "type": "276-租賃小客貨車", "ton_seat": "2.1/5", "mfg": "202106", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1140502", "origin": "1100135072", "mortgage": ""},
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RBK-1180", "type": "276-租賃小客貨車", "ton_seat": "2.1/5", "mfg": "202106", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1141210", "origin": "1100135072", "mortgage": ""},
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RBK-1181", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202106", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1140212", "origin": "1100135072", "mortgage": ""},
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RDF-8992", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202105", "quota_status": "有效", "plate_status": "外區繳銷重領", "change_date": "1100708", "origin": "RBK-0570", "mortgage": "無"},
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RCE-5067", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202201", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1110331", "origin": "RBK-0300", "mortgage": "有"},
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RCE-5065", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202201", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1140430", "origin": "RBK-0326", "mortgage": ""},
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RCE-5063", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202201", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1140707", "origin": "RBK-0327", "mortgage": ""},
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RCE-5073", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202201", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1140319", "origin": "RBK-0329", "mortgage": ""},
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RCE-5075", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202201", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1140207", "origin": "RBK-0239", "mortgage": ""},
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RCE-5076", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202203", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1140207", "origin": "RBK-0328", "mortgage": ""},
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RDM-0172", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202305", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1150423", "origin": "RBK-1182", "mortgage": ""},
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RDM-0173", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202305", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1120721", "origin": "RAV-0927", "mortgage": "有"},
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RDM-0175", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202305", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1150515", "origin": "RAV-0980", "mortgage": ""},
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RFT-0565", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202501", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1140108", "origin": "RAV-0981", "mortgage": "有"},
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RBU-5698", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202605", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150731", "origin": "RCE-5093", "mortgage": "有"},
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RBU-5701", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202605", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150731", "origin": "RCE-5095", "mortgage": "有"},
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RBU-5711", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202606", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150731", "origin": "RBK-1173", "mortgage": "有"},
    {"company_id": "53900070", "company_name": "赫茲國際有限公司", "plate": "RBU-5713", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202605", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150731", "origin": "RBK-1170", "mortgage": "有"},

    # --- 赫茲租賃有限公司 (75 筆) ---
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RAP-3519", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "201607", "quota_status": "有效", "plate_status": "停駛逾期逕行註銷", "change_date": "1140401", "origin": "RAG-3070", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RAP-3609", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "201807", "quota_status": "有效", "plate_status": "本區新領", "change_date": "1070727", "origin": "1070048418", "mortgage": "無"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RCE-3863", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202201", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1110114", "origin": "RAP-3597", "mortgage": "無"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RAP-2068", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202204", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1110627", "origin": "RAG-3173", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RAP-3775", "type": "172-租賃小客車", "ton_seat": "0/8", "mfg": "202211", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1151102", "origin": "RAP-3736", "mortgage": ""},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RCX-3907", "type": "276-租賃小客貨車", "ton_seat": "1.84/5", "mfg": "202301", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1120111", "origin": "RBK-1136", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RCX-5506", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202209", "quota_status": "有效", "plate_status": "外區繳銷重領", "change_date": "1120417", "origin": "RAG-3100", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RCX-5507", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202209", "quota_status": "有效", "plate_status": "外區繳銷重領", "change_date": "1120417", "origin": "RAG-3091", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RAP-3785", "type": "172-租賃小客車", "ton_seat": "0/9", "mfg": "202305", "quota_status": "有效", "plate_status": "本區新領", "change_date": "1120526", "origin": "1110133465", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDM-0152", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202307", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1120721", "origin": "RAP-3617", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDM-0162", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202305", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1120721", "origin": "RAG-3168", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDM-0167", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202305", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1120721", "origin": "RAP-3699", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDM-0165", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202305", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1120721", "origin": "RAP-3698", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDM-0163", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202305", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1120721", "origin": "RAG-3190", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDM-0170", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202305", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1120721", "origin": "RAG-3102", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDM-0218", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202305", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1120731", "origin": "RAG-3107", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDM-0220", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202307", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1120731", "origin": "RAP-3720", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDM-0221", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202307", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1120731", "origin": "RAP-3719", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDM-0223", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202307", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1120731", "origin": "RDC-5223", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDM-0282", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202307", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1120807", "origin": "RAP-3725", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDM-0309", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202306", "quota_status": "有效", "plate_status": "外區繳銷重領", "change_date": "1120810", "origin": "RAP-3650", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RAP-3786", "type": "172-租賃小客車", "ton_seat": "0/7", "mfg": "202308", "quota_status": "有效", "plate_status": "本區新領", "change_date": "1120817", "origin": "RAP-3615", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDM-1510", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202401", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1130115", "origin": "RAP-3511", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDM-1512", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202401", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1130115", "origin": "RAP-3628", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RAP-3792", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202401", "quota_status": "有效", "plate_status": "本區新領", "change_date": "1130117", "origin": "RAG-3076", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDM-1596", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202401", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1130124", "origin": "RAP-3766", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RCG-3608", "type": "172-租賃小客車", "ton_seat": "0/7", "mfg": "202403", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1130327", "origin": "REA-3656", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RAP-3832", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202407", "quota_status": "有效", "plate_status": "本區新領", "change_date": "1130805", "origin": "RAP-3505", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RAP-3851", "type": "172-租賃小客車", "ton_seat": "0/9", "mfg": "202404", "quota_status": "有效", "plate_status": "本區新領", "change_date": "1130812", "origin": "RAG-3138", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RAP-3861", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202408", "quota_status": "有效", "plate_status": "本區新領", "change_date": "1130822", "origin": "RAG-3056", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDM-3929", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202409", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1130930", "origin": "RAP-3765", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDM-3928", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202409", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1130930", "origin": "RAG-3181", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RFT-0307", "type": "172-租賃小客車", "ton_seat": "0/9", "mfg": "202407", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1131219", "origin": "RBK-1671", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RFT-0559", "type": "276-租賃小客貨車", "ton_seat": "2.14/5", "mfg": "202501", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1140108", "origin": "RAP-3657", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RFT-0560", "type": "276-租賃小客貨車", "ton_seat": "2.14/5", "mfg": "202501", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1140108", "origin": "RDC-6380", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RFT-0561", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202501", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1140108", "origin": "RAP-3532", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RFT-0562", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202501", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1140108", "origin": "RAP-3618", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RFT-0563", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202501", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1140108", "origin": "RAG-3127", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RAP-3863", "type": "172-租賃小客車", "ton_seat": "0/9", "mfg": "202409", "quota_status": "有效", "plate_status": "本區新領", "change_date": "1140117", "origin": "RAP-3539", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RAP-3871", "type": "172-租賃小客車", "ton_seat": "0/9", "mfg": "202411", "quota_status": "有效", "plate_status": "本區新領", "change_date": "1140117", "origin": "RAP-3612", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RFT-0915", "type": "276-租賃小客貨車", "ton_seat": "2.3/5", "mfg": "202501", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1140327", "origin": "RAP-3611", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RFT-0973", "type": "276-租賃小客貨車", "ton_seat": "2.3/5", "mfg": "202503", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1140408", "origin": "RAP-3613", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RAP-3875", "type": "172-租賃小客車", "ton_seat": "0/7", "mfg": "202601", "quota_status": "有效", "plate_status": "本區新領", "change_date": "1150112", "origin": "RAP-3639", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RAP-3882", "type": "172-租賃小客車", "ton_seat": "0/7", "mfg": "202601", "quota_status": "有效", "plate_status": "本區新領", "change_date": "1150112", "origin": "RAP-3626", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RFR-9837", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202604", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150429", "origin": "RCE-3853", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RFR-9838", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202603", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150429", "origin": "RAP-3718", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RFR-9850", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202603", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150429", "origin": "RAP-3750", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RFR-9851", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202603", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150429", "origin": "RDX-6092", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RFR-9852", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202603", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150429", "origin": "RAP-3592", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RFR-9853", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202603", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150429", "origin": "RAP-3735", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RFR-9855", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202603", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150429", "origin": "RAP-3722", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RFR-9856", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202603", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150429", "origin": "RAP-3553", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RFR-9859", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202603", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150429", "origin": "RAP-3768", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RFR-9860", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202603", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150429", "origin": "RAP-3769", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RFU-8275", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202409", "quota_status": "有效", "plate_status": "外站繳銷重領", "change_date": "1150507", "origin": "RCE-3852", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDP-9921", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202604", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150601", "origin": "RCE-3855", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDP-9923", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202604", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150601", "origin": "RDC-0765", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDP-9925", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202604", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150601", "origin": "RAP-3585", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDP-9927", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202604", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150601", "origin": "RAP-3565", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDP-9928", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202604", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150601", "origin": "RCE-3851", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDP-9929", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202604", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150601", "origin": "RCE-3862", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDP-9930", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202604", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150601", "origin": "RCE-3850", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDP-9931", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202604", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150601", "origin": "RCE-3875", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDP-9920", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202604", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150601", "origin": "RAP-3776", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RDP-9932", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202604", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150601", "origin": "RAP-3780", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RCZ-2563", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202605", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150629", "origin": "RAP-3510", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RCZ-2565", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202605", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150629", "origin": "RAP-3550", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RCZ-2571", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202604", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150629", "origin": "RAP-3781", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RCZ-2570", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202605", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150629", "origin": "RCX-3923", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RCZ-2572", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202605", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150629", "origin": "RDM-0219", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RCZ-2573", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202605", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150629", "origin": "RAP-3782", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RCZ-2576", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202605", "quota_status": "有效", "plate_status": "逕行註銷", "change_date": "1151123", "origin": "RDM-0153", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RCZ-2575", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202604", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150629", "origin": "RCX-5273", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RCZ-2577", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202605", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150629", "origin": "RDM-0283", "mortgage": "有"},
    {"company_id": "23384513", "company_name": "赫茲租賃有限公司", "plate": "RCZ-2578", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202605", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1150629", "origin": "RDM-3376", "mortgage": "有"},

    # --- 赫日國際有限公司 (10 筆) ---
    {"company_id": "83786580", "company_name": "赫日國際有限公司", "plate": "RCX-5591", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202303", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1120427", "origin": "1120026775", "mortgage": "有"},
    {"company_id": "83786580", "company_name": "赫日國際有限公司", "plate": "RCX-5590", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202303", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1120427", "origin": "1120026775", "mortgage": "有"},
    {"company_id": "83786580", "company_name": "赫日國際有限公司", "plate": "RCX-5592", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202303", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1120427", "origin": "1120026775", "mortgage": "有"},
    {"company_id": "83786580", "company_name": "赫日國際有限公司", "plate": "RCX-5596", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202303", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1120427", "origin": "1120026775", "mortgage": "有"},
    {"company_id": "83786580", "company_name": "赫日國際有限公司", "plate": "RCX-5593", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202303", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1150127", "origin": "1120026775", "mortgage": ""},
    {"company_id": "83786580", "company_name": "赫日國際有限公司", "plate": "RCX-5601", "type": "172-租賃小客車", "ton_seat": "0/7", "mfg": "202304", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1120427", "origin": "1120026775", "mortgage": "有"},
    {"company_id": "83786580", "company_name": "赫日國際有限公司", "plate": "RCX-5597", "type": "172-租賃小客車", "ton_seat": "0/7", "mfg": "202304", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1120427", "origin": "1120026775", "mortgage": "有"},
    {"company_id": "83786580", "company_name": "赫日國際有限公司", "plate": "RCX-5602", "type": "172-租賃小客車", "ton_seat": "0/7", "mfg": "202304", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1120427", "origin": "1120026775", "mortgage": "有"},
    {"company_id": "83786580", "company_name": "赫日國際有限公司", "plate": "RCX-5603", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202304", "quota_status": "有效", "plate_status": "繳銷", "change_date": "1150916", "origin": "1120026775", "mortgage": ""},
    {"company_id": "83786580", "company_name": "赫日國際有限公司", "plate": "RCX-5587", "type": "172-租賃小客車", "ton_seat": "0/5", "mfg": "202304", "quota_status": "有效", "plate_status": "外區新領", "change_date": "1120427", "origin": "1120026775", "mortgage": "無"},
]

# =========================================================================
# 3. 資料庫初始化與讀寫操作 (SQLite 多人共用資料庫)
# =========================================================================
def get_conn():
    return sqlite3.connect(DB_PATH, check_same_thread=False)

def init_db():
    conn = get_conn()
    cur = conn.cursor()
    # 公司總覽表
    cur.execute("""
        CREATE TABLE IF NOT EXISTS companies (
            id TEXT PRIMARY KEY,
            name TEXT,
            short_quota INTEGER,
            long_quota INTEGER,
            print_date TEXT
        )
    """)
    # 車輛明細表
    cur.execute("""
        CREATE TABLE IF NOT EXISTS vehicles (
            plate TEXT PRIMARY KEY,
            company_id TEXT,
            company_name TEXT,
            type TEXT,
            ton_seat TEXT,
            mfg TEXT,
            quota_status TEXT,
            plate_status TEXT,
            change_date TEXT,
            origin TEXT,
            mortgage TEXT
        )
    """)
    # 備註與保留狀態表（獨立存放，更新報表時不會被覆蓋）
    cur.execute("""
        CREATE TABLE IF NOT EXISTS notes (
            plate TEXT PRIMARY KEY,
            reserved INTEGER DEFAULT 0,
            note TEXT DEFAULT '',
            updated_by TEXT DEFAULT '',
            updated_at TEXT DEFAULT ''
        )
    """)

    # 寫入預設五家公司與車輛資料（若不存在則補入，並更新公司最新清單）
    for c in DEFAULT_COMPANIES:
        cur.execute("""
            INSERT INTO companies (id, name, short_quota, long_quota, print_date)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                short_quota = excluded.short_quota,
                long_quota = excluded.long_quota,
                print_date = excluded.print_date
        """, (c["id"], c["name"], c["short_quota"], c["long_quota"], c["print_date"]))

    for v in DEFAULT_VEHICLES:
        cur.execute("""
            INSERT OR IGNORE INTO vehicles
            (plate, company_id, company_name, type, ton_seat, mfg, quota_status, plate_status, change_date, origin, mortgage)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (v["plate"], v["company_id"], v["company_name"], v["type"], v["ton_seat"],
              v["mfg"], v["quota_status"], v["plate_status"], v["change_date"], v["origin"], v["mortgage"]))

    conn.commit()
    conn.close()

def load_all_data():
    conn = get_conn()
    companies_df = pd.read_sql_query("SELECT * FROM companies", conn)
    vehicles_df = pd.read_sql_query("SELECT * FROM vehicles", conn)
    notes_df = pd.read_sql_query("SELECT * FROM notes", conn)
    conn.close()
    return companies_df, vehicles_df, notes_df

def save_notes_changes(edited_df: pd.DataFrame, operator: str):
    conn = get_conn()
    cur = conn.cursor()
    now_str = datetime.now().strftime("%m/%d %H:%M")
    op_name = operator.strip() if operator.strip() else "未署名同事"

    existing = pd.read_sql_query("SELECT plate, reserved, note FROM notes", conn).set_index("plate").to_dict("index")
    changed_count = 0

    for _, row in edited_df.iterrows():
        plate = row["車號"]
        new_reserved = 1 if bool(row["已保留"]) else 0
        new_note = str(row["備註"]).strip() if pd.notna(row["備註"]) else ""

        old = existing.get(plate, {"reserved": 0, "note": ""})
        if int(old["reserved"]) != new_reserved or str(old["note"]).strip() != new_note:
            cur.execute("""
                INSERT INTO notes (plate, reserved, note, updated_by, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(plate) DO UPDATE SET
                    reserved = excluded.reserved,
                    note = excluded.note,
                    updated_by = excluded.updated_by,
                    updated_at = excluded.updated_at
            """, (plate, new_reserved, new_note, op_name, now_str))
            changed_count += 1

    conn.commit()
    conn.close()
    return changed_count

# =========================================================================
# 4. 日期換算與法規檢核邏輯
# =========================================================================
def parse_roc_date(roc_str: str):
    if not roc_str or not re.match(r"^\d{6,7}$", str(roc_str)):
        return None
    padded = str(roc_str).zfill(7)
    roc_y = int(padded[:3])
    m = int(padded[3:5])
    d = int(padded[5:7])
    try:
        return date(roc_y + 1911, m, d)
    except ValueError:
        return None

def format_roc_date(roc_str: str):
    if not roc_str or not re.match(r"^\d{6,7}$", str(roc_str)):
        return roc_str or "-"
    padded = str(roc_str).zfill(7)
    return f"{int(padded[:3])}/{padded[3:5]}/{padded[5:7]}"

def is_released_quota(plate_status: str):
    if not plate_status:
        return False
    if "重領" in plate_status or "新領" in plate_status:
        return False
    return ("繳銷" in plate_status) or ("註銷" in plate_status) or ("停駛" in plate_status)

def evaluate_validity(change_date_roc: str, base_dt: date):
    chg_dt = parse_roc_date(change_date_roc)
    if not chg_dt:
        return False, -9999, "-"
    try:
        exp_dt = date(chg_dt.year + 3, chg_dt.month, chg_dt.day)
    except ValueError:
        exp_dt = date(chg_dt.year + 3, chg_dt.month, 28)
    days_left = (exp_dt - base_dt).days
    return (days_left > 0), days_left, exp_dt.strftime("%Y-%m-%d")

def normalize_mfg_input(raw: str):
    if not raw:
        return ""
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 5:
        roc_y = int(digits[:3])
        return f"{roc_y + 1911}{digits[3:5]}"
    if len(digits) >= 6:
        return digits[:6]
    return ""

# =========================================================================
# 5. PDF 自動解析函式（強化支援各種監理站版面與表格擷取）
# =========================================================================
def parse_uploaded_pdf(file_bytes: bytes, filename: str):
    full_text = ""
    table_rows_text = []
    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        for page in pdf.pages:
            txt = page.extract_text() or ""
            full_text += txt + "\n"
            # 同步抽取表格儲存格，避免欄位文字黏在一起
            tables = page.extract_tables() or []
            for tbl in tables:
                for row in tbl:
                    clean_cells = [re.sub(r"\s+", " ", (c or "").strip()) for c in row if c and c.strip()]
                    if clean_cells:
                        table_rows_text.append(" | ".join(clean_cells))

    combined_source = full_text + "\n" + "\n".join(table_rows_text)

    comp_name_m = re.search(r"公司名稱\s*[:：]\s*([^\s\n|]+)", combined_source)
    comp_id_m = re.search(r"統一編號\s*[:：]\s*(\d{8})", combined_source)
    short_q_m = re.search(r"短租車最多可增加車額度[^:：]*[:：]\s*(\d+)", combined_source)
    long_q_m = re.search(r"長租車最多可增加車額度[^:：]*[:：]\s*(\d+)", combined_source)
    print_d_m = re.search(r"印製時間\s*[:：]\s*(\d{7})", combined_source)

    company_name = comp_name_m.group(1) if comp_name_m else filename.replace(".pdf", "").replace(".PDF", "")
    company_id = comp_id_m.group(1) if comp_id_m else f"ID_{abs(hash(company_name)) % 100000000}"
    short_quota = int(short_q_m.group(1)) if short_q_m else 0
    long_quota = int(long_q_m.group(1)) if long_q_m else 0
    print_date = print_d_m.group(1) if print_d_m else ""

    # 優先逐行解析（每列一筆車號），精準度最高
    lines = table_rows_text if table_rows_text else full_text.splitlines()
    parsed_vehicles = []
    seen_plates = set()

    for line in lines:
        plate_m = re.search(r"\b([A-Z]{2,3}-\d{4})\b", line)
        mfg_m = re.search(r"\b(20\d{4})\b", line)
        chg_m = re.search(r"\b(1[012]\d{5})\b", line)
        if not (plate_m and mfg_m and chg_m):
            continue

        plate = plate_m.group(1)
        if plate in seen_plates:
            continue
        seen_plates.add(plate)

        type_m = re.search(r"(172-租賃小客\s*車|276-租賃小客\s*貨車)", line)
        ton_m = re.search(r"\b(\d+(?:\.\d+)?/\d+)\b", line)

        plate_status = "本區新領"
        if "停駛逾期" in line and "註銷" in line:
            plate_status = "停駛逾期逕行註銷"
        elif "逕行註銷" in line:
            plate_status = "逕行註銷"
        elif "外站繳銷" in line and "重領" in line:
            plate_status = "外站繳銷重領"
        elif "外區繳銷" in line and "重領" in line:
            plate_status = "外區繳銷重領"
        elif "繳銷" in line:
            plate_status = "繳銷"
        elif "外區新領" in line:
            plate_status = "外區新領"

        all_plates_in_line = re.findall(r"\b[A-Z]{2,3}-\d{4}\b", line)
        doc_m = re.search(r"\b(\d{10})\b", line)
        origin = all_plates_in_line[1] if len(all_plates_in_line) > 1 else (doc_m.group(1) if doc_m else "")
        mortgage = "有" if re.search(r"(?:^|\s|\|)有(?:\s|\||$)", line) else ("無" if re.search(r"(?:^|\s|\|)無(?:\s|\||$)", line) else "")

        parsed_vehicles.append({
            "company_id": company_id,
            "company_name": company_name,
            "plate": plate,
            "type": re.sub(r"\s+", "", type_m.group(1)) if type_m else "172-租賃小客車",
            "ton_seat": ton_m.group(1) if ton_m else "0/5",
            "mfg": mfg_m.group(1),
            "quota_status": "無效" if "無效" in line else "有效",
            "plate_status": plate_status,
            "change_date": chg_m.group(1),
            "origin": origin,
            "mortgage": mortgage,
        })

    return {
        "id": company_id,
        "name": company_name,
        "short_quota": short_quota,
        "long_quota": long_quota,
        "print_date": print_date,
    }, parsed_vehicles


# =========================================================================
# 6. 主程式介面渲染
# =========================================================================
init_db()
companies_df, vehicles_df, notes_df = load_all_data()

# 頂部標題與協作控制列
col_title, col_user, col_refresh = st.columns([5, 2, 1.2])
with col_title:
    st.title("🚗 租賃車額自動配對與多人聯動系統")
    st.caption("多人共用資料庫｜輸入新車出廠年月自動配對（原車出廠日 ≦ 新車出廠日，且異動日 ＜ 3 年）")

with col_user:
    operator_name = st.text_input("👤 我的名稱（修改時自動署名）", placeholder="例如：業務-小王")

with col_refresh:
    st.write("")
    st.write("")
    if st.button("🔄 同步最新狀態", use_container_width=True):
        st.rerun()

# 左側邊欄：上傳新 PDF 更新資料
with st.sidebar:
    st.header("📂 報表更新與管理")
    st.info("每月印出新的監理站 PDF 報表時，可直接在此上傳覆蓋更新，系統會自動保留所有人已填寫的「保留勾選與備註」。")

    uploaded_files = st.file_uploader(
        "選擇公司車輛明細 PDF（可多選）",
        type=["pdf"],
        accept_multiple_files=True
    )
    if uploaded_files and st.button("🚀 解析並更新至共用資料庫", type="primary", use_container_width=True):
        if not HAS_PDFPLUMBER:
            st.error("請先在 requirements.txt 加入 `pdfplumber` 套件以啟用 PDF 解析功能。")
        else:
            conn = get_conn()
            cur = conn.cursor()
            updated_c = 0
            updated_v = 0
            for f in uploaded_files:
                comp_info, v_list = parse_uploaded_pdf(f.read(), f.name)
                if v_list:
                    cur.execute("""
                        INSERT INTO companies (id, name, short_quota, long_quota, print_date)
                        VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT(id) DO UPDATE SET
                            name = excluded.name,
                            short_quota = excluded.short_quota,
                            long_quota = excluded.long_quota,
                            print_date = excluded.print_date
                    """, (comp_info["id"], comp_info["name"], comp_info["short_quota"], comp_info["long_quota"], comp_info["print_date"]))

                    cur.execute("DELETE FROM vehicles WHERE company_id = ? OR company_name = ?", (comp_info["id"], comp_info["name"]))
                    for v in v_list:
                        cur.execute("""
                            INSERT OR REPLACE INTO vehicles
                            (plate, company_id, company_name, type, ton_seat, mfg, quota_status, plate_status, change_date, origin, mortgage)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """, (v["plate"], v["company_id"], v["company_name"], v["type"], v["ton_seat"],
                              v["mfg"], v["quota_status"], v["plate_status"], v["change_date"], v["origin"], v["mortgage"]))
                    updated_c += 1
                    updated_v += len(v_list)
            conn.commit()
            conn.close()
            if updated_c > 0:
                st.success(f"已更新 {updated_c} 家公司、共 {updated_v} 筆資料（原有備註已自動保留）！")
                st.rerun()
            else:
                st.warning("未能從檔案中解析出有效車輛資料，請確認是否為監理站報表格式。")

# 合併車輛與備註資料
merged = pd.merge(vehicles_df, notes_df, on="plate", how="left")
merged["reserved"] = merged["reserved"].fillna(0).astype(int)
merged["note"] = merged["note"].fillna("")
merged["updated_by"] = merged["updated_by"].fillna("")
merged["updated_at"] = merged["updated_at"].fillna("")

# 查詢條件面板
with st.container(border=True):
    c1, c2, c3, c4, c5 = st.columns([2, 1.6, 1.5, 1.5, 1.4])
    with c1:
        raw_new_mfg = st.text_input(
            "🔍 輸入新車出廠年月（配對條件）",
            placeholder="輸入如 202205 或 11105",
            help="系統會自動找出「原車出廠年月 ≦ 新車出廠年月」且「異動日未滿3年」的可用空牌"
        )
    with c2:
        company_options = ["全部公司"] + companies_df["name"].tolist()
        selected_company = st.selectbox("🏢 所屬公司", company_options)
    with c3:
        selected_type = st.selectbox("🚙 車種篩選", ["全部車種", "172-租賃小客車", "276-租賃小客貨車"])
    with c4:
        selected_reserve = st.selectbox("🔒 保留狀態", ["全部（含已保留）", "僅顯示未保留可用", "僅顯示已保留"])
    with c5:
        base_date = st.date_input("📅 3年有效期基準日", value=date(2026, 12, 16))

    c_sub1, c_sub2 = st.columns([3, 2])
    with c_sub1:
        keyword = st.text_input("🔎 關鍵字快搜（車號、來歷前車號、備註內容、保留人）", placeholder="例如：RAP-3576 或 王先生")
    with c_sub2:
        scope_mode = st.radio(
            "顯示範圍",
            ["僅顯示合格可用空牌（繳銷/註銷且＜3年）", "顯示全部車輛（含使用中與逾期）"],
            horizontal=True
        )

# 計算每筆車輛的狀態與有效期
normalized_new_mfg = normalize_mfg_input(raw_new_mfg)
if raw_new_mfg.strip():
    if len(normalized_new_mfg) == 6:
        st.info(f"✅ 目前配對條件：**原車出廠年月 ≦ {normalized_new_mfg[:4]}/{normalized_new_mfg[4:6]}** 且 **異動日未滿 3 年**（基準日：{base_date}）")
    else:
        st.warning("⚠️ 請輸入完整的 6 碼西元年（例如 `202205`）或 5 碼民國年（例如 `11105`）")

rows_computed = []
for _, r in merged.iterrows():
    released = is_released_quota(r["plate_status"])
    valid_3yr, days_left, expire_str = evaluate_validity(r["change_date"], base_date)
    mfg_ok = (r["mfg"] <= normalized_new_mfg) if len(normalized_new_mfg) == 6 else True
    all_ok = (r["quota_status"] == "有效") and released and valid_3yr and mfg_ok

    if r["reserved"] == 1:
        status_label = "🔒 已保留"
    elif all_ok:
        status_label = "✅ 可配對"
    elif not released:
        status_label = f"使用中({r['plate_status']})"
    elif not valid_3yr:
        status_label = "⚠️ 已滿3年逾期"
    else:
        status_label = "出廠日較新"

    rows_computed.append({
        "已保留": bool(r["reserved"] == 1),
        "配對狀態": status_label,
        "所屬公司": r["company_name"],
        "車號": r["plate"],
        "車種": r["type"],
        "噸/人": r["ton_seat"],
        "原車出廠日": f"{r['mfg'][:4]}/{r['mfg'][4:6]}" if len(str(r["mfg"])) == 6 else r["mfg"],
        "raw_mfg": str(r["mfg"]),
        "牌照狀態": r["plate_status"],
        "異動日(民國)": format_roc_date(r["change_date"]),
        "3年到期日": expire_str if released else "-",
        "剩餘天數": days_left if released else 99999,
        "動保": r["mortgage"] if r["mortgage"] else "無",
        "備註": r["note"],
        "最後修改人": r["updated_by"],
        "修改時間": r["updated_at"],
        "來歷": r["origin"],
        "_all_ok": all_ok,
        "_released": released,
    })

result_df = pd.DataFrame(rows_computed)

# 四家公司總覽指標卡片
st.subheader("📊 各公司可用空牌與增車額度總覽")
metric_cols = st.columns(len(companies_df))
for idx, comp in companies_df.iterrows():
    comp_sub = result_df[(result_df["所屬公司"] == comp["name"]) & (result_df["_released"]) & (result_df["剩餘天數"] > 0)]
    free_cnt = len(comp_sub[~comp_sub["已保留"]])
    res_cnt = len(comp_sub[comp_sub["已保留"]])
    with metric_cols[idx]:
        with st.container(border=True):
            st.markdown(f"**{comp['name']}**")
            st.metric(
                label="未保留可用空牌",
                value=f"{free_cnt} 台",
                delta=f"已保留 {res_cnt} 台" if res_cnt > 0 else "尚無保留",
                delta_color="off"
            )
            st.caption(f"短租可增額：**{comp['short_quota']}** ｜ 長租可增額：**{comp['long_quota']}**")

# 套用篩選條件
filtered_df = result_df.copy()
if selected_company != "全部公司":
    filtered_df = filtered_df[filtered_df["所屬公司"] == selected_company]
if selected_type != "全部車種":
    filtered_df = filtered_df[filtered_df["車種"] == selected_type]
if scope_mode.startswith("僅顯示合格"):
    filtered_df = filtered_df[filtered_df["_all_ok"]]
if selected_reserve == "僅顯示未保留可用":
    filtered_df = filtered_df[~filtered_df["已保留"]]
elif selected_reserve == "僅顯示已保留":
    filtered_df = filtered_df[filtered_df["已保留"]]
if keyword.strip():
    kw = keyword.strip().upper()
    mask = (
        filtered_df["車號"].str.upper().str.contains(kw, na=False)
        | filtered_df["來歷"].str.upper().str.contains(kw, na=False)
        | filtered_df["備註"].str.upper().str.contains(kw, na=False)
        | filtered_df["最後修改人"].str.upper().str.contains(kw, na=False)
    )
    filtered_df = filtered_df[mask]

# 智慧排序：未保留優先 -> 若有輸入新車出廠日則出廠日最接近者優先 -> 快滿3年到期者優先
if len(normalized_new_mfg) == 6:
    filtered_df = filtered_df.sort_values(by=["已保留", "raw_mfg", "剩餘天數"], ascending=[True, False, True])
else:
    filtered_df = filtered_df.sort_values(by=["已保留", "剩餘天數"], ascending=[True, True])

# =========================================================================
# 7. 可直接勾選保留與編輯備註的互動表格
# =========================================================================
st.subheader(f"📋 配對與備註管理清單（共 {len(filtered_df)} 筆，未保留可用 {len(filtered_df[filtered_df['_all_ok'] & (~filtered_df['已保留'])])} 筆）")
st.caption("💡 直接勾選「已保留」或在「備註」欄位雙擊輸入文字後，按下表格下方的「💾 儲存保留與備註（同步給所有同事）」即可即時寫入共用資料庫。")

display_cols = [
    "已保留", "配對狀態", "所屬公司", "車號", "車種", "噸/人",
    "原車出廠日", "牌照狀態", "異動日(民國)", "3年到期日", "剩餘天數",
    "動保", "備註", "最後修改人", "修改時間", "來歷"
]

edited_table = st.data_editor(
    filtered_df[display_cols],
    use_container_width=True,
    hide_index=True,
    num_rows="fixed",
    disabled=[
        "配對狀態", "所屬公司", "車號", "車種", "噸/人",
        "原車出廠日", "牌照狀態", "異動日(民國)", "3年到期日", "剩餘天數",
        "動保", "最後修改人", "修改時間", "來歷"
    ],
    column_config={
        "已保留": st.column_config.CheckboxColumn("已保留", width="small"),
        "備註": st.column_config.TextColumn("備註（可雙擊輸入保留對象或異動狀況）", width="large"),
        "剩餘天數": st.column_config.NumberColumn("剩餘天數", format="%d 天"),
    },
    key="quota_editor"
)

col_save, col_export, _ = st.columns([2, 1.5, 4])
with col_save:
    if st.button("💾 儲存保留與備註（同步給所有同事）", type="primary", use_container_width=True):
        cnt = save_notes_changes(edited_table, operator_name)
        if cnt > 0:
            st.success(f"已成功儲存 {cnt} 筆變更並同步至共用資料庫！")
            st.rerun()
        else:
            st.info("目前沒有偵測到新的修改內容。")

with col_export:
    csv_bytes = edited_table.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        label="📥 匯出 Excel (CSV)",
        data=csv_bytes,
        file_name=f"租賃車額查詢清冊_{base_date}.csv",
        mime="text/csv",
        use_container_width=True
    )