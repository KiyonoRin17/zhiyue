FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY server.py ./
COPY backend/ ./backend/

ENV PYTHONUNBUFFERED=1
# 微信云开发新环境无 PostgreSQL，改用容器内 SQLite（数据存 /tmp 可写目录）
ENV ZHIYUE_DB_TYPE=sqlite
ENV ZHIYUE_DB=/tmp/zhiyue.db

RUN mkdir -p /tmp

EXPOSE 80

CMD ["python", "server.py"]
