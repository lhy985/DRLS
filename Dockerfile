# Dockerfile
FROM python:3.11-slim

# 安装依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# 设置工作目录
WORKDIR /app

# 安装 Python 依赖
COPY ./monitor/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 拷贝代码
COPY ./monitor/monitor.py .

# 暴露端口
EXPOSE 5000

# 启动服务
CMD ["python", "monitor.py"]