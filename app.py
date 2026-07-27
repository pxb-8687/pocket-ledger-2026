"""
口袋记账 (PocketLedger)

一个移动端优先的个人记账 Web 应用。
技术栈：Streamlit + SQLite3 + Plotly
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import date, datetime

from database import LedgerDB

# ──────────────────────────────────────────────
# 页面配置
# ──────────────────────────────────────────────
st.set_page_config(
    page_title="口袋记账",
    page_icon="💰",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# ──────────────────────────────────────────────
# CSS 样式（移动端优化）
# ──────────────────────────────────────────────
st.markdown(
    """
    <style>
        /* 大按钮样式 */
        .stButton > button {
            font-size: 1.2rem !important;
            padding: 0.75rem !important;
            min-height: 60px !important;
        }
        /* 分类按钮 */
        .category-btn {
            width: 100%;
            padding: 0.8rem !important;
            font-size: 1.5rem !important;
            border-radius: 12px !important;
            margin: 4px 0 !important;
        }
        /* 金额输入框 */
        .stNumberInput input {
            font-size: 2rem !important;
            font-weight: bold !important;
            text-align: center !important;
        }
        /* 汇总卡片 */
        .summary-card {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            border-radius: 16px;
            padding: 1.2rem;
            color: white;
            margin-bottom: 1rem;
        }
        /* 流水列表滚动 */
        .transaction-list {
            max-height: 400px;
            overflow-y: auto;
        }
        /* 确保移动端字号 */
        html, body, [class*="css"] {
            font-size: 16px !important;
        }
        /* 隐藏 Streamlit 默认边栏 */
        [data-testid="collapsedControl"] { display: none; }
        /* 调整 Tab 字体 */
        .stTabs [data-baseweb="tab"] {
            font-size: 1.1rem !important;
            padding: 0.75rem 1rem !important;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

# ──────────────────────────────────────────────
# 初始化数据库（单例模式）
# ──────────────────────────────────────────────
@st.cache_resource
def get_db():
    """获取数据库实例（缓存，只初始化一次）"""
    return LedgerDB("data/ledger.db")


db = get_db()

# 初始化 session_state
if "selected_category" not in st.session_state:
    st.session_state.selected_category = None
if "amount_value" not in st.session_state:
    st.session_state.amount_value = 0.0
if "note_value" not in st.session_state:
    st.session_state.note_value = ""

# 获取分类列表
try:
    categories = db.get_all_categories()
    expense_categories = [c for c in categories if c["type"] == "expense"]
    income_categories = [c for c in categories if c["type"] == "income"]
except Exception as e:
    st.error(f"读取分类失败：{str(e)}")
    st.stop()


# ──────────────────────────────────────────────
# 界面标题
# ──────────────────────────────────────────────
today_str = date.today().strftime("%Y年%m月%d日")
weekday_map = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
weekday = weekday_map[date.today().weekday()]
st.markdown(
    f"<h1 style='text-align:center; margin-bottom:0;'>💰 口袋记账</h1>"
    f"<p style='text-align:center; color:#888; margin-top:0;'>📅 {today_str} {weekday}</p>",
    unsafe_allow_html=True,
)

# ──────────────────────────────────────────────
# Tab 页
# ──────────────────────────────────────────────
tab1, tab2 = st.tabs(["📝 记账", "📊 统计"])

# ==============================================
# Tab 1: 记账
# ==============================================
with tab1:
    try:
        # ── 今日汇总 ──
        summary = db.get_today_summary()
        col1, col2, col3 = st.columns(3)
        with col1:
            st.markdown(
                f"<p style='text-align:center; color:#FF6B6B; font-size:0.9rem; margin-bottom:0;'>今日支出</p>"
                f"<p style='text-align:center; color:#FF6B6B; font-size:1.5rem; font-weight:bold; margin-top:0;'>{summary['expense']:.2f}元</p>",
                unsafe_allow_html=True,
            )
        with col2:
            st.markdown(
                f"<p style='text-align:center; color:#51CF66; font-size:0.9rem; margin-bottom:0;'>今日收入</p>"
                f"<p style='text-align:center; color:#51CF66; font-size:1.5rem; font-weight:bold; margin-top:0;'>{summary['income']:.2f}元</p>",
                unsafe_allow_html=True,
            )
        with col3:
            st.markdown(
                f"<p style='text-align:center; color:#74C0FC; font-size:0.9rem; margin-bottom:0;'>今日净额</p>"
                f"<p style='text-align:center; color:#74C0FC; font-size:1.5rem; font-weight:bold; margin-top:0;'>{summary['net']:.2f}元</p>",
                unsafe_allow_html=True,
            )

        st.divider()

        # ── 金额输入 ──
        amount = st.number_input(
            "金额",
            min_value=0.0,
            step=0.5,
            format="%.2f",
            placeholder="输入金额...",
            label_visibility="collapsed",
            key="amount_input",
        )

        st.markdown("##### 分类")

        # ── 分类按钮（2行 × 3列）──
        # 将前6个分类排列成2行
        all_display = categories[:6]
        for row_idx in range(0, len(all_display), 3):
            cols = st.columns(3)
            for col_idx in range(3):
                if row_idx + col_idx < len(all_display):
                    cat = all_display[row_idx + col_idx]
                    cat_name = cat["name"]
                    cat_icon = cat["icon"]
                    is_selected = st.session_state.selected_category == cat_name
                    btn_label = f"{cat_icon} {cat_name}"
                    btn_key = f"cat_{cat_name}"

                    if is_selected:
                        # 选中状态：使用 primary 风格
                        if cols[col_idx].button(
                            btn_label,
                            key=btn_key,
                            use_container_width=True,
                            type="primary",
                        ):
                            st.session_state.selected_category = cat_name
                            st.rerun()
                    else:
                        # 未选中：使用次级风格
                        if cols[col_idx].button(
                            btn_label,
                            key=btn_key,
                            use_container_width=True,
                        ):
                            st.session_state.selected_category = cat_name
                            st.rerun()

        # 显示当前选中分类
        if st.session_state.selected_category:
            st.info(f"已选分类：{st.session_state.selected_category}")

        # ── 备注输入 ──
        note = st.text_input(
            "备注",
            placeholder="可选备注",
            label_visibility="collapsed",
            key="note_input",
        )

        # ── 保存按钮 ──
        if st.button("💾 记一笔", use_container_width=True, type="primary"):
            # 表单验证
            if amount <= 0:
                st.warning("请输入金额（大于0）")
            elif not st.session_state.selected_category:
                st.warning("请选择分类")
            else:
                try:
                    db.add_transaction(
                        amount=amount,
                        category=st.session_state.selected_category,
                        note=note,
                    )
                    st.success("✅ 记录成功！")
                    # 清空表单
                    st.session_state.selected_category = None
                    st.session_state.amount_value = 0.0
                    st.session_state.note_value = ""
                    st.rerun()
                except Exception as e:
                    st.error(f"保存失败：{str(e)}")

        st.divider()

        # ── 今天记录列表 ──
        today_records = [
            r
            for r in db.get_recent_transactions(limit=50)
            if r["created_at"].startswith(date.today().isoformat())
        ]
        st.markdown(f"##### 📋 今天记录 ({len(today_records)}笔)")

        if not today_records:
            st.caption("今天还没有记录，开始记账吧！")
        else:
            # 用容器包裹实现滚动
            with st.container():
                for record in today_records:
                    # 解析时间
                    created = datetime.fromisoformat(record["created_at"])
                    time_str = created.strftime("%H:%M")
                    amt = record["amount"]
                    icon = record["category_icon"] or ""
                    note_text = record["note"] or ""
                    rid = record["id"]

                    color = "#FF6B6B" if amt < 0 else "#51CF66"
                    sign = "" if amt < 0 else "+"

                    row_col1, row_col2, row_col3 = st.columns([1, 4, 2])
                    with row_col1:
                        st.text(time_str)
                    with row_col2:
                        st.markdown(f"{icon} {note_text}")
                    with row_col3:
                        col_a, col_b = st.columns([3, 1])
                        with col_a:
                            st.markdown(
                                f"<span style='color:{color}; font-weight:bold;'>{sign}{amt:.2f}元</span>",
                                unsafe_allow_html=True,
                            )
                        with col_b:
                            if st.button("🗑️", key=f"del_{rid}"):
                                try:
                                    db.delete_transaction(rid)
                                    st.rerun()
                                except Exception as e:
                                    st.error(f"删除失败：{str(e)}")

    except Exception as e:
        st.error(f"出错了：{str(e)}")
        st.stop()

# ==============================================
# Tab 2: 统计
# ==============================================
with tab2:
   try:
       today = date.today()
       monthly = db.get_monthly_summary(today.year, today.month)

       # ── 月度汇总卡片 ──
       st.markdown(
           f"""
           <div class="summary-card">
               <h3 style="margin:0 0 0.5rem 0; text-align:center;">📊 {today.year}年{today.month}月汇总</h3>
               <div style="display:flex; justify-content:space-around; text-align:center;">
                   <div>
                       <p style="margin:0; font-size:0.9rem; opacity:0.8;">总支出</p>
                       <p style="margin:0; font-size:1.5rem; font-weight:bold;">{monthly['expense']:.2f}元</p>
                   </div>
                   <div>
                       <p style="margin:0; font-size:0.9rem; opacity:0.8;">总收入</p>
                       <p style="margin:0; font-size:1.5rem; font-weight:bold;">{monthly['income']:.2f}元</p>
                   </div>
                   <div>
                       <p style="margin:0; font-size:0.9rem; opacity:0.8;">结余</p>
                       <p style="margin:0; font-size:1.5rem; font-weight:bold;">{monthly['net']:.2f}元</p>
                   </div>
               </div>
           </div>
           """,
           unsafe_allow_html=True,
       )

       # ── 分类支出饼图 ──
       if monthly["categories"]:
           df_cat = pd.DataFrame(monthly["categories"])
           fig_pie = px.pie(
               df_cat,
               values="amount",
               names="category",
               title="本月支出分类占比",
               color_discrete_sequence=px.colors.qualitative.Set3,
               hole=0.3,
           )
           fig_pie.update_traces(textposition="inside", textinfo="percent+label")
           fig_pie.update_layout(
               showlegend=False,
               margin=dict(t=50, l=20, r=20, b=20),
           )
           st.plotly_chart(fig_pie, use_container_width=True)
       else:
           st.info("本月暂无支出记录")

       # ── 近7天趋势折线图 ──
       trend_data = db.get_daily_trend(days=7)
       if trend_data:
           df_trend = pd.DataFrame(trend_data)
           fig_line = px.line(
               df_trend,
               x="date",
               y="expense",
               title="近7天支出趋势",
               markers=True,
               color_discrete_sequence=["#FF6B6B"],
           )
           fig_line.update_layout(
               xaxis_title="日期",
               yaxis_title="支出（元）",
               margin=dict(t=50, l=20, r=20, b=20),
           )
           st.plotly_chart(fig_line, use_container_width=True)
       else:
           st.info("近7天暂无支出数据")

   except Exception as e:
       st.error(f"出错了：{str(e)}")
       st.stop()
