"""
口袋记账 - 数据库操作模块

提供 SQLite 数据库的初始化、增删查等操作。
"""

import sqlite3
import os
from datetime import datetime, date


# 默认分类数据（支出 + 收入）
DEFAULT_CATEGORIES = [
    ("吃饭", "🍜", "expense"),
    ("交通", "🚇", "expense"),
    ("购物", "🛍️", "expense"),
    ("娱乐", "🎮", "expense"),
    ("收入", "💰", "income"),
    ("其他", "📦", "expense"),
]


class LedgerDB:
    """口袋记账数据库操作类"""

    def __init__(self, db_path="data/ledger.db"):
        """
        初始化数据库连接，创建表结构，插入默认分类。

        Args:
            db_path: 数据库文件路径，相对于项目根目录
        """
        self.db_path = db_path
        # 确保 data 目录存在
        db_dir = os.path.dirname(db_path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        self._init_db()

    def _get_conn(self):
        """获取数据库连接（使用 with 上下文管理器）"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _init_db(self):
        """创建表结构并插入默认分类"""
        with self._get_conn() as conn:
            # 交易记录表
            conn.execute("""
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    amount REAL NOT NULL,
                    category TEXT NOT NULL,
                    category_icon TEXT,
                    note TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            # 分类表
            conn.execute("""
                CREATE TABLE IF NOT EXISTS categories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    icon TEXT NOT NULL,
                    type TEXT CHECK(type IN ('expense', 'income'))
                )
            """)
            # 插入默认分类
            for name, icon, typ in DEFAULT_CATEGORIES:
                conn.execute(
                    "INSERT OR IGNORE INTO categories (name, icon, type) VALUES (?, ?, ?)",
                    (name, icon, typ),
                )

    def get_all_categories(self) -> list:
        """
        获取所有分类列表。

        Returns:
            包含 name, icon, type 的字典列表
        """
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT name, icon, type FROM categories ORDER BY id"
            ).fetchall()
            return [dict(row) for row in rows]

    def add_transaction(self, amount: float, category: str, note: str = "") -> int:
        """
        添加一笔交易记录。

        支出类分类：存储为负数；
        收入类分类：存储为正数。

        Args:
            amount: 金额（用户输入的正数）
            category: 分类名称
            note: 备注信息

        Returns:
            新记录的 ID
        """
        # 根据分类判断正负
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT type FROM categories WHERE name = ?", (category,)
            ).fetchone()
            if row and row["type"] == "expense":
                amount = -abs(amount)
            else:
                amount = abs(amount)

            # 查询分类图标
            cat_row = conn.execute(
                "SELECT icon FROM categories WHERE name = ?", (category,)
            ).fetchone()
            icon = cat_row["icon"] if cat_row else ""

            cursor = conn.execute(
                "INSERT INTO transactions (amount, category, category_icon, note) VALUES (?, ?, ?, ?)",
                (amount, category, icon, note),
            )
            return cursor.lastrowid

    def get_today_summary(self) -> dict:
        """
        获取今日收支汇总。

        Returns:
            {'expense': float, 'income': float, 'net': float, 'count': int}
        """
        today = date.today().isoformat()
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT amount FROM transactions WHERE date(created_at) = ?",
                (today,),
            ).fetchall()
            expense = sum(r["amount"] for r in rows if r["amount"] < 0)
            income = sum(r["amount"] for r in rows if r["amount"] > 0)
            return {
                "expense": round(expense, 2),
                "income": round(income, 2),
                "net": round(income + expense, 2),
                "count": len(rows),
            }

    def get_recent_transactions(self, limit: int = 20) -> list:
        """
        获取最近 N 笔交易记录（按时间倒序）。

        Args:
            limit: 返回记录数量上限

        Returns:
            包含 id, amount, category, category_icon, note, created_at 的字典列表
        """
        with self._get_conn() as conn:
            rows = conn.execute(
                """SELECT id, amount, category, category_icon, note, created_at
                   FROM transactions
                   ORDER BY created_at DESC
                   LIMIT ?""",
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def get_monthly_summary(self, year: int, month: int) -> dict:
        """
        获取指定月份的收支汇总和分类统计。

        Args:
            year: 年份
            month: 月份

        Returns:
            {
                'expense': 总支出,
                'income': 总收入,
                'net': 结余,
                'categories': [{'category': str, 'amount': float, 'icon': str}, ...]
            }
        """
        month_str = f"{year:04d}-{month:02d}%"
        with self._get_conn() as conn:
            # 总收支
            rows = conn.execute(
                "SELECT amount FROM transactions WHERE created_at LIKE ?",
                (month_str,),
            ).fetchall()
            expense = sum(r["amount"] for r in rows if r["amount"] < 0)
            income = sum(r["amount"] for r in rows if r["amount"] > 0)

            # 分类统计（仅支出）
            cat_rows = conn.execute(
                """SELECT category, category_icon, SUM(amount) as total
                   FROM transactions
                   WHERE created_at LIKE ? AND amount < 0
                   GROUP BY category
                   ORDER BY total ASC""",
                (month_str,),
            ).fetchall()

            return {
                "expense": round(abs(expense), 2),
                "income": round(income, 2),
                "net": round(income + expense, 2),
                "categories": [
                    {
                        "category": r["category"],
                        "amount": round(abs(r["total"]), 2),
                        "icon": r["category_icon"],
                    }
                    for r in cat_rows
                ],
            }

    def get_daily_trend(self, days: int = 7) -> list:
        """
        获取近 N 天每日支出数据。

        Args:
            days: 需要统计的天数

        Returns:
            [{'date': str, 'expense': float}, ...]，按日期升序排列
        """
        with self._get_conn() as conn:
            rows = conn.execute(
                """SELECT date(created_at) as day,
                          SUM(CASE WHEN amount < 0 THEN -amount ELSE 0 END) as expense
                   FROM transactions
                   WHERE created_at >= datetime('now', ? || ' days', 'start of day')
                   GROUP BY day
                   ORDER BY day ASC""",
                (f"-{days}",),
           ).fetchall()
            return [{"date": r["day"], "expense": round(r["expense"], 2)} for r in rows]

    def delete_transaction(self, transaction_id: int) -> bool:
        """
        删除指定交易记录。

        Args:
            transaction_id: 记录 ID

        Returns:
            是否成功删除
        """
        with self._get_conn() as conn:
            cursor = conn.execute(
                "DELETE FROM transactions WHERE id = ?", (transaction_id,)
            )
            return cursor.rowcount > 0


if __name__ == "__main__":
    # 简单测试
    db = LedgerDB(":memory:")
    print("分类列表:", db.get_all_categories())
    db.add_transaction(25, "吃饭", "午饭")
    db.add_transaction(500, "收入", "工资")
    print("今日汇总:", db.get_today_summary())
    print("最近记录:", db.get_recent_transactions())
    print("月度汇总:", db.get_monthly_summary(2026, 7))
    print("7天趋势:", db.get_daily_trend(7))
