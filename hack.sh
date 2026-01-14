# 创建python虚拟环境
python3 -m venv venv
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt


# 运行脚本
python3 -u monitor.py > node.log 2>&1


# 构建Docker镜像
docker build -t system-monitor:1.0 .

# 运行Docker容器
docker run -p 5000:5000 system-monitor:1.0

# 1. 将 Docker 镜像保存为 tar 文件
docker save qwer8012/system-monitor:1.0 > system-monitor.tar

# 2. 将镜像导入到 containerd
ctr -n k8s.io images import system-monitor.tar

# 3. 验证镜像是否导入成功
ctr -n k8s.io images list | grep system-monitor