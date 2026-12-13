"""CloudBase PostgreSQL HTTP 数据适配层（PostgREST over HTTPS）。

把 sqlite3 风格 conn.execute(sql, args) 翻译成 CloudBase PG 的 REST 调用，
让 backend/services/* 里的业务 SQL 无需改动即可在云端运行。

设计：
- 只覆盖本项目实际用到的 SQL 模式（单表 SELECT/INSERT/UPDATE + 2 个 JOIN 视图）。
- SELECT 的 WHERE 支持：col=?、col='字面量'、col IN (?,?,...)、col > ?、IS NOT NULL。
- UPDATE 支持 col=? 与 col=col+N / col=col-N 自增表达式。
- 结果行统一用 _Row（支持 row["col"] / dict(row) / row[0]）。
- 所有写操作带 Prefer: return=representation 以便取回行。

依赖：requests；环境变量 CLOUDBASE_ENV_ID、CLOUDBASE_API_KEY。
"""
import json
import os
import re
from urllib.parse import quote

try:
    import requests
except ImportError:  # 延迟到真正使用时报错
    requests = None

BASE = "https://{env}.api.tcloudbasegateway.com/v1/rdb/rest"


def _config():
    env = os.environ.get("CLOUDBASE_ENV_ID", "")
    # 云托管「API Key 设置」开关注入 CLOUDBASE_APIKEY，手动配置为 CLOUDBASE_API_KEY，两者都兼容
    key = os.environ.get("CLOUDBASE_API_KEY", "") or os.environ.get("CLOUDBASE_APIKEY", "")
    if not env or not key:
        raise RuntimeError("PG-HTTP 模式需要 CLOUDBASE_ENV_ID 和 CLOUDBASE_API_KEY 环境变量")
    return BASE.format(env=env), key


class _Row:
    """兼容 sqlite3.Row：支持下标、键访问与 dict()。"""

    def __init__(self, data):
        self._d = dict(data)

    def __getitem__(self, key):
        if isinstance(key, int):
            return list(self._d.values())[key]
        return self._d[key]

    def get(self, key, default=None):
        return self._d.get(key, default)

    def keys(self):
        return self._d.keys()

    def dict(self):
        return dict(self._d)

    def __repr__(self):
        return f"<Row {self._d}>"


class _Cursor:
    def __init__(self, rows=None, lastrowid=None, rowcount=0):
        self._rows = rows or []
        self.lastrowid = lastrowid
        self.rowcount = rowcount

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)

    def __iter__(self):
        return iter(self._rows)


class CursorHTTP:
    """conn.execute 的返回值：延迟执行，提供 fetchone/fetchall。"""

    def __init__(self, rows, lastrowid=None, rowcount=0):
        self._cur = _Cursor(rows, lastrowid, rowcount)

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()

    @property
    def lastrowid(self):
        return self._cur.lastrowid

    @property
    def rowcount(self):
        return self._cur.rowcount

    def __iter__(self):
        return iter(self._cur)


class PGHTTPConnection:
    """用 REST 模拟 sqlite3 连接。commit/rollback 为 no-op（REST 自身即时提交）。"""

    def __init__(self):
        self.base, self.key = _config()
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
        })

    def _request(self, method, path, params=None, payload=None, prefer=None):
        url = f"{self.base}/{path}"
        headers = {}
        if prefer:
            headers["Prefer"] = prefer
        r = self.session.request(method, url, params=params, json=payload, headers=headers, timeout=30)
        self._last_content_range = r.headers.get("Content-Range", "")
        if r.status_code >= 400:
            raise RuntimeError(f"PG-HTTP {method} {path} -> {r.status_code}: {r.text[:300]}")
        if not r.text.strip():
            return []
        try:
            return r.json()
        except Exception:
            return []

    # ---------- SQL → REST ----------
    def execute(self, sql, args=()):
        s = " ".join(sql.split())
        m = re.match(r"^SELECT\s+(.+?)\s+FROM\s+([a-zA-Z_][\w]*)", s, re.I)
        if m:
            return self._select(s, m.group(1), m.group(2), args)
        m = re.match(r"^(INSERT\s+(?:OR\s+)?IGNORE\s+INTO|INSERT\s+INTO)\s+([a-zA-Z_][\w]*)\s*\(([^)]*)\)\s*VALUES\s*\(([^)]*)\)", s, re.I)
        if m:
            ignore = "IGNORE" in m.group(1).upper()
            return self._insert(m.group(2), m.group(3), m.group(4), args, ignore=ignore)
        m = re.match(r"^UPDATE\s+([a-zA-Z_][\w]*)\s+SET\s+(.+?)\s+WHERE\s+(.+)$", s, re.I)
        if m:
            return self._update(m.group(1), m.group(2), m.group(3), args)
        m = re.match(r"^DELETE\s+FROM\s+([a-zA-Z_][\w]*)\s+WHERE\s+(.+)$", s, re.I)
        if m:
            return self._delete(m.group(1), m.group(2), args)
        raise NotImplementedError(f"PG-HTTP 不支持的 SQL: {s[:120]}")

    def _select(self, s, cols, table, args):
        # JOIN 映射：业务里两条 JOIN 查询固定映射到视图
        is_view = False
        if "JOIN venues" in s and "JOIN users" in s:
            table = "v_pending_bookings"
            is_view = True
        elif "JOIN venues" in s:
            table = "v_my_bookings"
            is_view = True

        params = {}
        # select 列：COUNT(*) AS c -> 用 count=exact；其余原样
        count_mode = bool(re.search(r"\bCOUNT\s*\(\s*\*\s*\)", cols, re.I))
        # 视图已含 b.* + 别名列，直接 select 全部，忽略原始列清单
        if is_view:
            pass  # 不设置 select，返回视图全部列
        elif not count_mode and cols.strip() != "*":
            # b.* / u.name 等别名列在视图里已是普通列，去掉表前缀
            cleaned = []
            for c in cols.split(","):
                c = c.strip()
                # 保留 AS 别名（视图列名就是别名），仅去掉表前缀
                c = re.sub(r"^([a-z]+)\.(\w+)(\s+AS\s+\w+)?$",
                           lambda mm: mm.group(2) + (mm.group(3) or ""), c, flags=re.I)
                c = re.sub(r"^([a-z]+)\.\*", "*", c)
                # "COUNT(*) AS c" 之类不做列选择
                if "(" in c:
                    continue
                cleaned.append(c)
            # 去重（b.* 展开 + v.* 可能重复）
            seen, uniq = set(), []
            for c in cleaned:
                if c not in seen:
                    seen.add(c)
                    uniq.append(c)
            if uniq:
                params["select"] = ",".join(uniq)

        # WHERE 解析
        where = self._where(s, args, params, consumed=len(args))
        # ORDER BY
        m = re.search(r"ORDER\s+BY\s+(.+?)(?:\s+LIMIT\s+\d+)?$", s, re.I)
        if m:
            order = []
            for part in m.group(1).split(","):
                part = part.strip()
                mm = re.match(r"^([\w.]+)(?:\s+(ASC|DESC))?$", part, re.I)
                if mm:
                    col = re.sub(r"^[a-z]+\.", "", mm.group(1))
                    order.append(col + ("." + mm.group(2).lower() if mm.group(2) else ""))
            if order:
                params["order"] = ",".join(order)

        prefer = "count=exact" if count_mode else None
        data = self._request("GET", table, params=params, prefer=prefer)
        if count_mode:
            # PostgREST 用 Content-Range 返回总数；这里退化为返回行数
            n = len(data) if isinstance(data, list) else 0
            cr = getattr(self, "_last_content_range", "")
            mm = re.search(r"/(\d+)$", cr or "")
            if mm:
                n = int(mm.group(1))
            return CursorHTTP([_Row({"c": n})], rowcount=n)
        rows = [_Row(d) for d in data] if isinstance(data, list) else []
        return CursorHTTP(rows, rowcount=len(rows))

    def _where(self, s, args, params, consumed=0):
        """把 WHERE 条件翻译成 PostgREST 查询参数。args 按出现顺序消费。"""
        m = re.search(r"\bWHERE\s+(.+?)(?:\s+ORDER\s+BY\s+|\s+LIMIT\s+|$)", s, re.I)
        if not m:
            return
        clause = m.group(1).strip()
        ai = 0

        def take():
            nonlocal ai
            v = args[ai] if ai < len(args) else None
            ai += 1
            return v

        # col = ?  / col = 'literal'
        for mm in re.finditer(r"([\w.]+)\s*=\s*\?", clause):
            col = re.sub(r"^[a-z]+\.", "", mm.group(1))
            params[col] = "eq." + str(take())
        for mm in re.finditer(r"([\w.]+)\s*=\s*'([^']*)'", clause):
            col = re.sub(r"^[a-z]+\.", "", mm.group(1))
            params[col] = "eq." + mm.group(2)

        # col IN (?, ?, 'x') / IN ('a','b')
        for mm in re.finditer(r"([\w.]+)\s+IN\s*\(([^)]*)\)", clause, re.I):
            col = re.sub(r"^[a-z]+\.", "", mm.group(1))
            parts = []
            for tok in mm.group(2).split(","):
                tok = tok.strip()
                if tok == "?":
                    parts.append(str(take()))
                elif tok.startswith("'") and tok.endswith("'"):
                    parts.append(tok[1:-1])
            if parts:
                params[col] = "in.(" + ",".join(parts) + ")"

        # col > / >= / < / <= ?
        for mm in re.finditer(r"([\w.]+)\s*(>=|<=|>|<)\s*\?", clause):
            col = re.sub(r"^[a-z]+\.", "", mm.group(1))
            op = {">=": "gte", "<=": "lte", ">": "gt", "<": "lt"}[mm.group(2)]
            params[col] = f"{op}.{take()}"

        # col IS NOT NULL
        for mm in re.finditer(r"([\w.]+)\s+IS\s+NOT\s+NULL", clause, re.I):
            col = re.sub(r"^[a-z]+\.", "", mm.group(1))
            params[col] = "not.is.null"

        # col > 0 （字面量）
        for mm in re.finditer(r"([\w.]+)\s*>\s*0(?:\s|$)", clause):
            col = re.sub(r"^[a-z]+\.", "", mm.group(1))
            params[col] = "gt.0"

    def _insert(self, table, colstr, valstr, args, ignore=False):
        cols = [c.strip() for c in colstr.split(",")]
        vals = dict(zip(cols, args))
        params = {}
        prefer = "return=representation"
        if ignore:
            prefer = "return=representation,resolution=ignore-duplicates"
        data = self._request("POST", table, params=params, payload=vals, prefer=prefer)
        row = data[0] if isinstance(data, list) and data else {}
        return CursorHTTP([_Row(row)] if row else [], lastrowid=row.get("id"), rowcount=1)

    def _update(self, table, setstr, wherestr, args):
        # 拆分 SET 项；自增表达式单独处理
        assignments = [p.strip() for p in setstr.split(",")]
        vals = {}
        exprs = []
        ai = 0
        for a in assignments:
            mm = re.match(r"^(\w+)\s*=\s*\?$", a)
            if mm:
                vals[mm.group(1)] = args[ai] if ai < len(args) else None
                ai += 1
            else:
                mm = re.match(r"^(\w+)\s*=\s*(\w+)\s*([+-])\s*(\d+)$", a)
                if mm:
                    exprs.append(mm.groups())
                else:
                    mm = re.match(r"^(\w+)\s*=\s*'([^']*)'$", a)
                    if mm:
                        vals[mm.group(1)] = mm.group(2)

        # WHERE 剩余参数：从 ai 之后取
        rest_args = args[ai:]
        params = {}
        self._where(f"WHERE {wherestr}", rest_args, params, consumed=len(rest_args))

        # 自增表达式需先读后写（读当前值再 SET 绝对值）
        if exprs:
            current = self._request("GET", table, params=dict(params) | {"select": "*"})
            for row in current:
                for col, srccol, op, num in exprs:
                    base = row.get(srccol, 0) or 0
                    vals[col] = base + int(num) if op == "+" else base - int(num)
                self._request("PATCH", table, params={**params, "id": "eq." + str(row["id"])}, payload=vals)
        else:
            self._request("PATCH", table, params=params, payload=vals, prefer="return=representation")

        # 取回更新后的行（供业务 fetchone）
        rows = self._request("GET", table, params=params)
        return CursorHTTP([_Row(d) for d in rows] if isinstance(rows, list) else [], rowcount=len(rows))

    def _delete(self, table, wherestr, args):
        params = {}
        self._where(f"WHERE {wherestr}", args, params, consumed=len(args))
        data = self._request("DELETE", table, params=params, prefer="return=representation")
        return CursorHTTP([], rowcount=len(data) if isinstance(data, list) else 0)

    def commit(self):
        pass  # REST 已即时提交

    def rollback(self):
        pass  # 无事务语义（作业演示场景可接受）

    def close(self):
        try:
            self.session.close()
        except Exception:
            pass
