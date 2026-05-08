# -*- coding: utf-8 -*-
"""
固收量化分析终端 Python版

启动方式：
    streamlit run app.py

功能：
1. AkShare 自动获取部分宏观/债市/资金面数据
2. 手动补充月度数据
3. 本地保存历史数据
4. 自动生成 1日/1周/1月/1季度/半年/全年债市判断
5. 输出操作指令、止损条件、简报和客户话术
"""

from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pandas as pd
import streamlit as st

try:
    import akshare as ak
except Exception:
    ak = None


# =========================================================
# 0. 基础路径
# =========================================================

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

HISTORY_PATH = DATA_DIR / "history.csv"
FALLBACK_PATH = DATA_DIR / "fallback_data.json"


DEFAULT_DATA: Dict[str, Any] = {
    "date": datetime.now().strftime("%Y-%m-%d"),

    # 宏观
    "pmi": 50.3,
    "cpi": 1.0,
    "ppi": 0.5,
    "exportYoy": 5.0,
    "importYoy": 2.0,
    "tsfMom": 20.0,
    "tsfYoy": -6.0,
    "loanMom": 18.0,
    "loanYoy": -8.0,
    "m2": 8.5,
    "retail": 1.7,
    "fai": 1.7,
    "ip": 5.7,
    "profit": 15.5,
    "houseSales": -10.4,
    "stockChg": 1.2,

    # 债市与资金
    "yield10y": 1.757,
    "dr007": 1.75,
    "r007": 1.85,
    "cd1y": 1.95,

    # 政策主观项
    "liquidityTone": 1,      # -2很紧 -1偏紧 0中性 1偏松 2很松
    "monetaryPolicy": 1,     # 1偏宽松 0中性 -1偏收敛
    "fiscalPolicy": -1,      # 1供给压力小 0中性 -1财政扩张/供给压力大

    # 国债期货技术面
    "tClose": 108.59,
    "tMa5": 108.52,
    "tMa20": 108.30,
    "tRsi": 56.0,
    "yieldChgBp": 0.5,

    # 仓位
    "maxPosition": 50,
}


FIELD_LABELS = {
    "date": "日期",
    "pmi": "制造业PMI",
    "cpi": "CPI同比",
    "ppi": "PPI同比",
    "exportYoy": "出口同比",
    "importYoy": "进口同比",
    "tsfMom": "社融增量环比",
    "tsfYoy": "社融增量同比",
    "loanMom": "新增人民币贷款环比",
    "loanYoy": "新增人民币贷款同比",
    "m2": "M2同比",
    "retail": "社会消费品零售同比",
    "fai": "固定资产投资累计同比",
    "ip": "工业增加值同比",
    "profit": "工业企业利润累计同比",
    "houseSales": "商品房销售面积同比",
    "stockChg": "主要股指近5日涨跌",
    "yield10y": "10年国债活跃券收益率",
    "dr007": "DR007 / Shibor 1W代理",
    "r007": "R007",
    "cd1y": "1年期存单利率",
    "liquidityTone": "资金面主观判断",
    "monetaryPolicy": "央行/货币政策",
    "fiscalPolicy": "财政政策/供给压力",
    "tClose": "10年国债期货主力收盘",
    "tMa5": "T合约5日均线",
    "tMa20": "T合约20日均线",
    "tRsi": "T合约RSI",
    "yieldChgBp": "活跃券收益率日变动BP",
    "maxPosition": "持仓建议上限",
}


# =========================================================
# 1. 页面配置与 CSS
# =========================================================

st.set_page_config(
    page_title="固收量化分析终端 Python版",
    layout="wide",
    initial_sidebar_state="expanded",
    page_icon="💠",
)

st.markdown(
    """
<style>
.stApp {
    background-color: #030712;
    background-image:
        linear-gradient(rgba(0, 242, 254, 0.035) 1px, transparent 1px),
        linear-gradient(90deg, rgba(0, 242, 254, 0.035) 1px, transparent 1px);
    background-size: 30px 30px;
}
.block-container { padding-top: 1.2rem; padding-bottom: 2rem; }
div[data-testid="stMetricValue"] {
    font-size: 2.1rem !important;
    font-weight: 800 !important;
    background: -webkit-linear-gradient(45deg, #00f2fe, #4facfe);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}
div[data-testid="stMetricLabel"] {
    color: #94a3b8 !important;
    font-size: .92rem !important;
}
.card {
    background: rgba(15, 23, 42, 0.72);
    border: 1px solid rgba(0, 242, 254, 0.16);
    border-radius: 14px;
    padding: 18px;
    margin: 8px 0 14px 0;
}
.big-signal {
    border-radius: 16px;
    padding: 24px;
    text-align: center;
    margin: 12px 0 20px 0;
}
.buy {
    background: rgba(0, 255, 170, 0.08);
    border: 2px solid #00ffaa;
    box-shadow: 0 0 36px rgba(0, 255, 170, 0.18);
}
.sell {
    background: rgba(255, 71, 87, 0.08);
    border: 2px solid #ff4757;
    box-shadow: 0 0 36px rgba(255, 71, 87, 0.18);
}
.wait {
    background: rgba(255, 209, 102, 0.08);
    border: 2px solid #ffd166;
    box-shadow: 0 0 36px rgba(255, 209, 102, 0.16);
}
.small-muted { color:#94a3b8; font-size: .9rem; }
</style>
""",
    unsafe_allow_html=True,
)


# =========================================================
# 2. 工具函数
# =========================================================

def load_fallback() -> Dict[str, Any]:
    if FALLBACK_PATH.exists():
        try:
            data = json.loads(FALLBACK_PATH.read_text(encoding="utf-8"))
            return {**DEFAULT_DATA, **data}
        except Exception:
            return DEFAULT_DATA.copy()
    FALLBACK_PATH.write_text(json.dumps(DEFAULT_DATA, ensure_ascii=False, indent=2), encoding="utf-8")
    return DEFAULT_DATA.copy()


def save_fallback(data: Dict[str, Any]) -> None:
    FALLBACK_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def safe_float(x: Any, default: float = 0.0) -> float:
    try:
        if x is None or x == "":
            return default
        return float(x)
    except Exception:
        return default


def clip(x: float, lo: float, hi: float) -> float:
    return min(hi, max(lo, x))


def score_linear(x: float | None, center: float, scale: float) -> float | None:
    if x is None:
        return None
    return clip((x - center) / scale * 50, -100, 100)


def latest_numeric(df: pd.DataFrame, columns: List[str], ndigits: int = 2) -> float:
    for col in columns:
        if col in df.columns:
            s = df[col].dropna()
            if len(s):
                value = s.iloc[-1]
                if isinstance(value, str):
                    value = value.replace("%", "").replace(",", "").strip()
                return round(float(value), ndigits)
    raise KeyError(f"未找到列：{columns}；实际列：{list(df.columns)}")


@st.cache_data(ttl=3600 * 6, show_spinner=False)
def fetch_akshare_data() -> Tuple[Dict[str, Any], List[str]]:
    """自动抓取相对稳定的免费数据。失败时返回 fallback。"""
    data = load_fallback()
    data["date"] = datetime.now().strftime("%Y-%m-%d")
    data["source"] = "AkShare"
    errors: List[str] = []

    if ak is None:
        errors.append("AkShare 未安装或导入失败。请运行：pip install akshare")
        data["errors"] = errors
        return data, errors

    # PMI
    try:
        df = ak.macro_china_pmi()
        data["pmi"] = latest_numeric(df, ["制造业-指数", "制造业PMI", "制造业"], 1)
    except Exception as e:
        errors.append(f"PMI 获取失败：{e}")

    # CPI
    try:
        df = ak.macro_china_cpi()
        data["cpi"] = latest_numeric(df, ["全国-当月同比", "全国同比", "当月同比", "全国-同比增长"], 2)
    except Exception as e:
        errors.append(f"CPI 获取失败：{e}")

    # PPI
    try:
        df = ak.macro_china_ppi()
        data["ppi"] = latest_numeric(df, ["当月同比", "工业品出厂价格指数-当月同比", "当月同比增长"], 2)
    except Exception as e:
        errors.append(f"PPI 获取失败：{e}")

    # Shibor 1W 代理资金面
    try:
        # 不同 AkShare 版本对 market/symbol 参数要求不一致，逐个尝试
        shibor_df = None
        shibor_errors = []
        shibor_attempts = [
            {"market": "上海银行同业拆借市场", "symbol": "Shibor人民币", "indicator": "1周"},
            {"market": "上海银行间同业拆放利率", "symbol": "Shibor人民币", "indicator": "1周"},
            {"market": "上海银行间同业拆借市场", "symbol": "Shibor人民币", "indicator": "1周"},
        ]
        for kwargs in shibor_attempts:
            try:
                shibor_df = ak.rate_interbank(**kwargs)
                if shibor_df is not None and len(shibor_df):
                    break
            except Exception as inner_e:
                shibor_errors.append(str(inner_e))

        if shibor_df is None or len(shibor_df) == 0:
            raise RuntimeError("；".join(shibor_errors) or "未返回数据")

        shibor = latest_numeric(shibor_df, ["利率", "定价", "最新价", "报告日利率"], 2)
        data["dr007"] = shibor
        data["r007"] = shibor
    except Exception as e:
        errors.append(f"Shibor 1W 获取失败：{e}")

    # 中国10年期国债收益率
    try:
        df = ak.bond_zh_us_rate()
        data["yield10y"] = latest_numeric(
            df,
            ["中国国债收益率10年", "中国10年期国债收益率", "中国国债收益率10年期"],
            3,
        )
    except Exception as e:
        errors.append(f"10Y 国债收益率获取失败：{e}")

    # 沪深300近5日涨跌
    # 东方财富接口在部分网络/代理环境下容易失败。失败时不作为严重错误，只保留 fallback_data.json 的备用值。
    try:
        df = ak.stock_zh_index_daily_em(symbol="sh000300")
        close_col = "close" if "close" in df.columns else ("收盘" if "收盘" in df.columns else None)
        if close_col and len(df) >= 6:
            last = float(df[close_col].iloc[-1])
            prev = float(df[close_col].iloc[-6])
            data["stockChg"] = round((last / prev - 1) * 100, 2)
    except Exception as e:
        # 不加入 errors，避免每次页面都显示大段代理报错。
        # 你可以在“参数阵列”里手动填写股指近5日涨跌，或修改 data/fallback_data.json。
        data["stockChgNote"] = f"沪深300近5日涨跌使用备用值，原因：{str(e)[:120]}"

    data["errors"] = errors
    return data, errors


# =========================================================
# 3. 策略评分模型
# =========================================================

WEIGHTS = {
    "pmi": 6,
    "cpi": 13,
    "ppi": 16,
    "exportYoy": 5,
    "importYoy": 4,
    "tsfMom": 8,
    "tsfYoy": 18,
    "loanMom": 5,
    "loanYoy": 11,
    "m2": 7,
    "retail": 7,
    "fai": 5,
    "ip": 6,
    "profit": 5,
    "houseSales": 8,
    "stockChg": 4,
}


def factor_score(key: str, x: float | None) -> float | None:
    if x is None:
        return None
    if key == "pmi":
        return score_linear(x, 50, 3)
    if key == "cpi":
        return score_linear(x, 0.5, 2.0)
    if key == "ppi":
        return score_linear(x, -1.0, 4.0)
    if key in ["exportYoy", "importYoy"]:
        return score_linear(x, 0, 12)
    if key in ["tsfMom", "loanMom"]:
        return score_linear(x, 0, 35)
    if key in ["tsfYoy", "loanYoy"]:
        return score_linear(x, 0, 25)
    if key == "m2":
        return score_linear(x, 7.5, 3.5)
    if key == "retail":
        return score_linear(x, 3.5, 5)
    if key == "fai":
        return score_linear(x, 3, 5)
    if key == "ip":
        return score_linear(x, 4.5, 4)
    if key == "profit":
        return score_linear(x, 0, 20)
    if key == "houseSales":
        return score_linear(x, -5, 20)
    if key == "stockChg":
        return score_linear(x, 0, 6)
    return None


def calc_macro_score(data: Dict[str, Any]) -> Tuple[int, List[Dict[str, Any]]]:
    total = 0.0
    total_w = 0.0
    details = []
    for k, w in WEIGHTS.items():
        x = safe_float(data.get(k), None)
        fs = factor_score(k, x)
        if fs is not None:
            total += fs * w
            total_w += w
            details.append({"字段": FIELD_LABELS.get(k, k), "数值": x, "因子分": round(fs, 1), "权重": w})
    score = round(total / total_w) if total_w else 0
    return int(clip(score, -100, 100)), details


def calc_fund_score(data: Dict[str, Any]) -> int:
    scores = []
    dr = safe_float(data.get("dr007"), None)
    r = safe_float(data.get("r007"), None)
    cd = safe_float(data.get("cd1y"), None)
    tone = safe_float(data.get("liquidityTone"), 0)

    if dr is not None:
        scores.append(clip((1.85 - dr) / 0.45 * 50, -100, 100))
    if r is not None:
        scores.append(clip((1.95 - r) / 0.55 * 45, -100, 100))
    if cd is not None:
        scores.append(clip((2.0 - cd) / 0.55 * 40, -100, 100))
    scores.append(tone * 28)
    return int(clip(round(sum(scores) / len(scores)), -100, 100))


def calc_policy_score(data: Dict[str, Any]) -> int:
    m = safe_float(data.get("monetaryPolicy"), 0)
    f = safe_float(data.get("fiscalPolicy"), 0)
    return int(clip(round(m * 45 + f * 35), -100, 100))


def calc_tech_score(data: Dict[str, Any]) -> int:
    scores = []
    close = safe_float(data.get("tClose"), None)
    ma5 = safe_float(data.get("tMa5"), None)
    ma20 = safe_float(data.get("tMa20"), None)
    rsi = safe_float(data.get("tRsi"), None)
    ychg = safe_float(data.get("yieldChgBp"), None)

    if close is not None and ma5 is not None:
        scores.append(clip((close - ma5) / 0.25 * 50, -100, 100))
    if close is not None and ma20 is not None:
        scores.append(clip((close - ma20) / 0.55 * 50, -100, 100))
    if rsi is not None:
        if rsi > 70:
            scores.append(-35)
        elif rsi < 30:
            scores.append(35)
        else:
            scores.append((rsi - 50) * 0.8)
    if ychg is not None:
        scores.append(clip(-ychg / 5 * 35, -100, 100))

    if not scores:
        return 0
    return int(clip(round(sum(scores) / len(scores)), -100, 100))


def desc_by_score(score: int, macro: bool = False) -> str:
    if macro:
        if score >= 35:
            return "经济/通胀/信用偏强"
        if score >= 15:
            return "温和修复"
        if score > -15:
            return "中性震荡"
        if score > -35:
            return "偏弱"
        return "明显偏弱"

    if score >= 35:
        return "强偏多债"
    if score >= 15:
        return "偏多债"
    if score > -15:
        return "中性观望"
    if score > -35:
        return "偏空债"
    return "强偏空债"


def action_from_score(score: int, max_position: float) -> Dict[str, str]:
    pos = round(min(max_position, max(0, abs(score) / 100 * max_position)))
    if score >= 35:
        return {"方向": "偏多债", "操作": f"做多/持有多单，目标仓位 {pos}%—{int(max_position)}%"}
    if score >= 15:
        return {"方向": "谨慎偏多", "操作": f"轻仓做多或持有，目标仓位 {max(10, pos)}%以内"}
    if score > -15:
        return {"方向": "震荡观望", "操作": "不追多不追空，等待突破或数据确认"}
    if score > -35:
        return {"方向": "谨慎偏空", "操作": f"降低久期/减多，可轻仓套保，仓位 {max(10, pos)}%以内"}
    return {"方向": "偏空债", "操作": f"做空期货/降低久期/套保，目标仓位 {pos}%—{int(max_position)}%"}


def target_yield_range(score: int, horizon: str, data: Dict[str, Any]) -> str:
    y = safe_float(data.get("yield10y"), None)
    if y is None:
        return "未填收益率"
    amp_map = {"1日": 2, "1周": 5, "1月": 10, "1季度": 16, "半年": 22, "全年": 30}
    amp = amp_map.get(horizon, 8)
    move_bp = amp * clip(score / 100, -1, 1)
    center = y - move_bp / 100
    half = max(1.5, amp * 0.28) / 100
    return f"{center - half:.3f}% — {center + half:.3f}%"


def futures_ref(score: int, horizon: str, data: Dict[str, Any]) -> str:
    t = safe_float(data.get("tClose"), None)
    if t is None:
        return "未填T合约"
    amp_map = {"1日": 0.08, "1周": 0.18, "1月": 0.38, "1季度": 0.65, "半年": 0.9, "全年": 1.2}
    amp = amp_map.get(horizon, 0.2)
    move = amp * clip(score / 100, -1, 1)
    center = t + move
    half = max(0.04, amp * 0.28)
    return f"{center - half:.3f} — {center + half:.3f}"


def stop_rule(score: int, data: Dict[str, Any]) -> str:
    t = safe_float(data.get("tClose"), None)
    y = safe_float(data.get("yield10y"), None)
    if score >= 15:
        return f"T跌破 {(t - 0.18):.3f} 或10Y上破 {(y + 0.035):.3f}%，减仓/止损"
    if score <= -15:
        return f"T上破 {(t + 0.18):.3f} 或10Y下破 {(y - 0.035):.3f}%，减仓/止损"
    return "等待T合约突破5/20日均线，或10Y收益率突破近3日区间"


def build_horizon_table(data: Dict[str, Any], macro_score: int, fund_score: int, policy_score: int, tech_score: int) -> pd.DataFrame:
    macro_bond = -macro_score
    horizons = [
        ("1日", 0.25, 0.35, 0.20, 0.20),
        ("1周", 0.35, 0.25, 0.25, 0.15),
        ("1月", 0.50, 0.15, 0.15, 0.20),
        ("1季度", 0.60, 0.10, 0.05, 0.25),
        ("半年", 0.65, 0.05, 0.05, 0.25),
        ("全年", 0.70, 0.00, 0.00, 0.30),
    ]
    max_pos = safe_float(data.get("maxPosition"), 50)
    rows = []
    for name, wm, wf, wt, wp in horizons:
        s = int(round(macro_bond * wm + fund_score * wf + tech_score * wt + policy_score * wp))
        s = int(clip(s, -100, 100))
        a = action_from_score(s, max_pos)
        rows.append({
            "周期": name,
            "债券信号分": s,
            "方向": a["方向"],
            "操作指令": a["操作"],
            "10Y收益率目标区间": target_yield_range(s, name, data),
            "T合约参考": futures_ref(s, name, data),
            "触发/止损条件": stop_rule(s, data),
        })
    return pd.DataFrame(rows)


def save_history(data: Dict[str, Any], scores: Dict[str, Any]) -> None:
    row = {**data, **scores, "saved_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    df_new = pd.DataFrame([row])
    if HISTORY_PATH.exists():
        df_old = pd.read_csv(HISTORY_PATH)
        df = pd.concat([df_old, df_new], ignore_index=True)
        if "date" in df.columns:
            df = df.drop_duplicates(subset=["date"], keep="last")
    else:
        df = df_new
    df.to_csv(HISTORY_PATH, index=False, encoding="utf-8-sig")


def load_history() -> pd.DataFrame:
    if HISTORY_PATH.exists():
        return pd.read_csv(HISTORY_PATH)
    return pd.DataFrame()


# =========================================================
# 4. 数据初始化
# =========================================================

if "data" not in st.session_state:
    st.session_state.data = load_fallback()
if "errors" not in st.session_state:
    st.session_state.errors = []


# =========================================================
# 5. 顶部标题
# =========================================================

st.markdown(
    """
    <h1 style='text-align:center;color:#f8fafc;font-size:2.35rem;margin-bottom:0;'>💠 农商行固收量化分析终端</h1>
    <div style='text-align:center;color:#64748b;font-size:.88rem;margin-bottom:1.6rem;font-family:monospace;'>
    PYTHON LOCAL TERMINAL | AKSHARE DATA FEED | MACRO + FUNDING + FUTURES MODEL
    </div>
    """,
    unsafe_allow_html=True,
)


# =========================================================
# 6. 侧边栏
# =========================================================

with st.sidebar:
    st.header("数据控制台")

    if st.button("📡 AkShare自动获取", use_container_width=True):
        with st.spinner("正在通过 AkShare 获取数据..."):
            data, errors = fetch_akshare_data()
            st.session_state.data = {**st.session_state.data, **data}
            st.session_state.errors = errors
        if errors:
            st.warning("部分接口失败，已保留备用值。")
        else:
            st.success("自动获取成功。")

    if st.button("🧹 清除AkShare缓存", use_container_width=True):
        fetch_akshare_data.clear()
        st.success("缓存已清除，下次将重新抓取。")

    st.divider()

    uploaded = st.file_uploader("导入 JSON / CSV", type=["json", "csv"])
    if uploaded is not None:
        try:
            if uploaded.name.endswith(".json"):
                imported = json.loads(uploaded.read().decode("utf-8"))
                if isinstance(imported, list):
                    imported = imported[-1]
                st.session_state.data = {**st.session_state.data, **imported}
            else:
                df_import = pd.read_csv(uploaded)
                imported = df_import.iloc[-1].to_dict()
                st.session_state.data = {**st.session_state.data, **imported}
            st.success("导入成功。")
        except Exception as e:
            st.error(f"导入失败：{e}")

    st.divider()

    if st.button("💾 保存当前数据为备用值", use_container_width=True):
        save_fallback(st.session_state.data)
        st.success("已保存到 data/fallback_data.json")


    st.divider()
    st.caption("云端部署说明：AkShare 免费源在部分云平台可能因网络策略失败，失败时系统会使用 data/fallback_data.json 备用值。")

    if st.button("📌 保存今日历史记录", use_container_width=True):
        macro_score, _ = calc_macro_score(st.session_state.data)
        fund_score = calc_fund_score(st.session_state.data)
        policy_score = calc_policy_score(st.session_state.data)
        tech_score = calc_tech_score(st.session_state.data)
        horizon_df = build_horizon_table(st.session_state.data, macro_score, fund_score, policy_score, tech_score)
        bond_score = int(round(horizon_df["债券信号分"].mean()))
        save_history(
            st.session_state.data,
            {
                "macroScore": macro_score,
                "fundScore": fund_score,
                "policyScore": policy_score,
                "techScore": tech_score,
                "bondScore": bond_score,
            },
        )
        st.success("历史记录已保存。")


# =========================================================
# 7. 主界面
# =========================================================

data = st.session_state.data

top1, top2, top3, top4, top5 = st.columns(5)
top1.metric("PMI", f"{safe_float(data.get('pmi')):.1f}")
top2.metric("CPI同比", f"{safe_float(data.get('cpi')):.2f}%")
top3.metric("PPI同比", f"{safe_float(data.get('ppi')):.2f}%")
top4.metric("资金利率", f"{safe_float(data.get('dr007')):.2f}%")
top5.metric("10Y收益率", f"{safe_float(data.get('yield10y')):.3f}%")

if st.session_state.errors:
    with st.expander("AkShare接口提示 / 失败项", expanded=False):
        for err in st.session_state.errors:
            st.write("- " + err)

if st.session_state.data.get("stockChgNote"):
    with st.expander("股指数据提示", expanded=False):
        st.write(st.session_state.data.get("stockChgNote"))


tab_input, tab_signal, tab_report, tab_history, tab_settings = st.tabs(
    ["① 参数阵列", "② 策略引擎", "③ 简报/话术", "④ 历史追踪", "⑤ 设置说明"]
)


# =========================================================
# Tab 1 参数录入
# =========================================================

with tab_input:
    st.markdown("<div class='card'>", unsafe_allow_html=True)
    st.subheader("宏观数据")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        data["date"] = st.text_input("日期", value=str(data.get("date", datetime.now().strftime("%Y-%m-%d"))))
        data["pmi"] = st.number_input("制造业PMI", value=safe_float(data.get("pmi")), step=0.1)
        data["cpi"] = st.number_input("CPI同比 %", value=safe_float(data.get("cpi")), step=0.1)
        data["ppi"] = st.number_input("PPI同比 %", value=safe_float(data.get("ppi")), step=0.1)
    with c2:
        data["exportYoy"] = st.number_input("出口同比 %", value=safe_float(data.get("exportYoy")), step=0.1)
        data["importYoy"] = st.number_input("进口同比 %", value=safe_float(data.get("importYoy")), step=0.1)
        data["tsfMom"] = st.number_input("社融增量环比 %", value=safe_float(data.get("tsfMom")), step=0.1)
        data["tsfYoy"] = st.number_input("社融增量同比 %", value=safe_float(data.get("tsfYoy")), step=0.1)
    with c3:
        data["loanMom"] = st.number_input("新增贷款环比 %", value=safe_float(data.get("loanMom")), step=0.1)
        data["loanYoy"] = st.number_input("新增贷款同比 %", value=safe_float(data.get("loanYoy")), step=0.1)
        data["m2"] = st.number_input("M2同比 %", value=safe_float(data.get("m2")), step=0.1)
        data["retail"] = st.number_input("社零同比 %", value=safe_float(data.get("retail")), step=0.1)
    with c4:
        data["fai"] = st.number_input("固投累计同比 %", value=safe_float(data.get("fai")), step=0.1)
        data["ip"] = st.number_input("工业增加值同比 %", value=safe_float(data.get("ip")), step=0.1)
        data["profit"] = st.number_input("工业企业利润同比 %", value=safe_float(data.get("profit")), step=0.1)
        data["houseSales"] = st.number_input("商品房销售面积同比 %", value=safe_float(data.get("houseSales")), step=0.1)

    st.divider()
    st.subheader("资金、政策、国债期货")

    f1, f2, f3, f4 = st.columns(4)
    with f1:
        data["yield10y"] = st.number_input("10年国债收益率 %", value=safe_float(data.get("yield10y")), step=0.001, format="%.3f")
        data["dr007"] = st.number_input("DR007 / Shibor 1W %", value=safe_float(data.get("dr007")), step=0.01)
        data["r007"] = st.number_input("R007 %", value=safe_float(data.get("r007")), step=0.01)
    with f2:
        data["cd1y"] = st.number_input("1年期存单利率 %", value=safe_float(data.get("cd1y")), step=0.01)
        data["stockChg"] = st.number_input("股指近5日涨跌 %", value=safe_float(data.get("stockChg")), step=0.1)
        data["maxPosition"] = st.number_input("持仓建议上限 %", value=safe_float(data.get("maxPosition"), 50), step=1.0)
    with f3:
        data["tClose"] = st.number_input("T合约收盘", value=safe_float(data.get("tClose")), step=0.01)
        data["tMa5"] = st.number_input("T合约5日均线", value=safe_float(data.get("tMa5")), step=0.01)
        data["tMa20"] = st.number_input("T合约20日均线", value=safe_float(data.get("tMa20")), step=0.01)
    with f4:
        data["tRsi"] = st.number_input("T合约RSI", value=safe_float(data.get("tRsi")), step=0.1)
        data["yieldChgBp"] = st.number_input("收益率日变动 BP", value=safe_float(data.get("yieldChgBp")), step=0.1)

        liq_map = {"很紧": -2, "偏紧": -1, "中性": 0, "偏松": 1, "很松": 2}
        inv_liq = {v: k for k, v in liq_map.items()}
        liq_choice = st.selectbox("资金面主观", list(liq_map.keys()), index=list(liq_map.keys()).index(inv_liq.get(int(safe_float(data.get("liquidityTone"), 0)), "中性")))
        data["liquidityTone"] = liq_map[liq_choice]

        mp_map = {"偏宽松": 1, "中性": 0, "偏收敛": -1}
        inv_mp = {v: k for k, v in mp_map.items()}
        mp_choice = st.selectbox("货币政策", list(mp_map.keys()), index=list(mp_map.keys()).index(inv_mp.get(int(safe_float(data.get("monetaryPolicy"), 0)), "中性")))
        data["monetaryPolicy"] = mp_map[mp_choice]

        fp_map = {"财政/供给压力小": 1, "中性": 0, "财政扩张/供给压力大": -1}
        inv_fp = {v: k for k, v in fp_map.items()}
        fp_choice = st.selectbox("财政政策", list(fp_map.keys()), index=list(fp_map.keys()).index(inv_fp.get(int(safe_float(data.get("fiscalPolicy"), 0)), "中性")))
        data["fiscalPolicy"] = fp_map[fp_choice]

    st.session_state.data = data
    st.markdown("</div>", unsafe_allow_html=True)


# =========================================================
# Tab 2 策略引擎
# =========================================================

macro_score, macro_details = calc_macro_score(data)
fund_score = calc_fund_score(data)
policy_score = calc_policy_score(data)
tech_score = calc_tech_score(data)
horizon_df = build_horizon_table(data, macro_score, fund_score, policy_score, tech_score)
bond_score = int(round(horizon_df["债券信号分"].mean()))

with tab_signal:
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("宏观经济分", macro_score, desc_by_score(macro_score, True))
    m2.metric("资金面分", fund_score, desc_by_score(fund_score))
    m3.metric("政策面分", policy_score, desc_by_score(policy_score))
    m4.metric("技术面分", tech_score, desc_by_score(tech_score))
    m5.metric("债券综合分", bond_score, desc_by_score(bond_score))

    if bond_score >= 25:
        css_class = "big-signal buy"
        title = "🟢 偏多债 / BUY BOND"
        desc = "资金、政策或基本面组合对债券偏友好，优先考虑做多或持有。"
    elif bond_score <= -25:
        css_class = "big-signal sell"
        title = "🔴 偏空债 / DEFENSIVE OR SHORT"
        desc = "宏观修复、价格回升或技术转弱压制长债，优先控制久期和仓位。"
    else:
        css_class = "big-signal wait"
        title = "🟡 震荡观望 / WAIT"
        desc = "多空因素交织，适合区间波段，不宜追涨杀跌。"

    st.markdown(
        f"""
        <div class='{css_class}'>
            <div style='font-family:monospace;color:#94a3b8;letter-spacing:2px;'>SYSTEM SIGNAL</div>
            <h1 style='margin:8px 0;color:#f8fafc;'>{title}</h1>
            <div style='color:#cbd5e1;font-size:1.05rem;'>{desc}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.subheader("分期限操作矩阵")
    st.dataframe(horizon_df, use_container_width=True, hide_index=True)

    with st.expander("驱动因素拆解", expanded=False):
        st.dataframe(pd.DataFrame(macro_details).sort_values("权重", ascending=False), use_container_width=True, hide_index=True)


# =========================================================
# Tab 3 简报/话术
# =========================================================

with tab_report:
    c1, c2 = st.columns(2)

    with c1:
        st.subheader("内部债市简报")
        style = st.radio("简报风格", ["发领导版", "自己看版", "客户版"], horizontal=True)
        note = st.text_input("今日备注", placeholder="例如：今日重点看社融数据")

        one_day = horizon_df[horizon_df["周期"] == "1日"].iloc[0]
        one_month = horizon_df[horizon_df["周期"] == "1月"].iloc[0]
        quarter = horizon_df[horizon_df["周期"] == "1季度"].iloc[0]

        remark_text = f"五、备注\n{note}" if note else ""
        customer_note_text = f"备注：{note}" if note else ""

        if style == "发领导版":
            brief = f"""【今日债市观察】

一、市场结论
今日10年国债综合信号为：{desc_by_score(bond_score)}，综合分 {bond_score}。短期以{one_day['方向']}为主，1个月维度判断为{one_month['方向']}。

二、主要依据
1. 宏观经济信号：{desc_by_score(macro_score, True)}，宏观分 {macro_score}。
2. 资金面信号：{desc_by_score(fund_score)}，资金分 {fund_score}。
3. 政策面信号：政策合成分 {policy_score}。
4. 技术面信号：{desc_by_score(tech_score)}，技术分 {tech_score}。

三、操作建议
1日：{one_day['操作指令']}。
1月：{one_month['操作指令']}。
1季度：{quarter['操作指令']}。

四、关注事项
重点关注后续CPI、PPI、社融、新增人民币贷款、资金利率和国债期货T合约是否突破关键位置。
{remark_text}"""
        elif style == "自己看版":
            brief = f"""【自己看版：10年国债操作指令】

综合分：{bond_score}
方向：{desc_by_score(bond_score)}

短线：
- 1日：{one_day['方向']}，{one_day['操作指令']}
- 1周：{horizon_df[horizon_df['周期']=='1周'].iloc[0]['方向']}，{horizon_df[horizon_df['周期']=='1周'].iloc[0]['操作指令']}

中线：
- 1月：{one_month['方向']}，{one_month['操作指令']}
- 1季度：{quarter['方向']}，{quarter['操作指令']}

纪律：
1. 连续3天同方向再提高仓位。
2. 收益率反向突破3.5BP时先减仓。
3. 宏观分和技术分冲突时，短线看技术，中线看宏观。
今日备注：{note or '无'}"""
        else:
            brief = f"""【今日市场简要说明】

当前市场整体处于{desc_by_score(bond_score)}状态。影响利率的主要因素包括物价、社融、资金面和政策预期。

从模型看，短期10年国债更偏向{one_day['方向']}，中期更偏向{one_month['方向']}。如果后续物价和社融继续走强，利率可能面临上行压力；如果资金面维持宽松、地产和消费偏弱，利率下行空间仍有支撑。

建议：稳健客户以安全性和流动性为主，不建议单纯追逐短期波动。
{customer_note_text}"""

        st.text_area("生成结果", brief, height=360)

    with c2:
        st.subheader("存款收益对比 / 客户话术")
        amount = st.number_input("客户金额（万元）", value=10.0, step=1.0)
        bank_large = st.number_input("本行5万以上一年定存利率 %", value=1.60, step=0.01)
        competitor_large = st.number_input("竞品5万以上一年定存利率 %", value=1.50, step=0.01)
        gift = st.number_input("赠品价值估算（元）", value=50.0, step=10.0)
        amount_yuan = amount * 10000
        interest_diff = amount_yuan * (bank_large - competitor_large) / 100
        total_diff = interest_diff + gift

        script = f"""【存款收益对比】

客户金额：{amount:.0f}万元
本行适用利率：{bank_large:.2f}%
竞品适用利率：{competitor_large:.2f}%

一年利息差：本行比竞品约多 {interest_diff:.2f} 元。
如叠加赠品价值约 {gift:.2f} 元，客户综合收益优势约为 {total_diff:.2f} 元。

客户沟通表达：
“您这笔资金如果放在我们这里，利率本身就比那边更有优势，另外还有配套礼品。按您现在的金额测算，一年下来综合收益大约能多 {total_diff:.0f} 元左右，而且资金安全性和办理便利性都一样，您可以优先考虑放在我们这边。”"""
        st.text_area("生成话术", script, height=360)


# =========================================================
# Tab 4 历史追踪
# =========================================================

with tab_history:
    hist = load_history()
    if hist.empty:
        st.info("暂无历史记录。点击侧边栏“保存今日历史记录”后，这里会显示趋势。")
    else:
        st.subheader("历史记录")
        st.dataframe(hist, use_container_width=True)

        chart_cols = [c for c in ["macroScore", "bondScore", "yield10y", "dr007"] if c in hist.columns]
        if "date" in hist.columns and chart_cols:
            chart_df = hist[["date"] + chart_cols].copy()
            chart_df = chart_df.set_index("date")
            st.line_chart(chart_df)


# =========================================================
# Tab 5 设置说明
# =========================================================

with tab_settings:
    st.subheader("数据说明")
    st.markdown(
        """
- **CPI、PPI、社融权重较高**：模型默认把 PPI、CPI、社融同比、新增贷款同比设为高权重。
- **宏观分越高**：代表经济/通胀/信用越强，对债券越偏空。
- **债券综合分越高**：代表越偏多债。
- **AkShare免费接口可能不稳定**：失败时系统会保留 `data/fallback_data.json` 的备用值。
- **社融、M2、社零、固投等月度数据**：建议每月公布后手动核对，并保存为备用值。
- **本工具是策略辅助系统，不构成投资建议。**
"""
    )

    st.subheader("当前数据 JSON")
    st.json(data)
