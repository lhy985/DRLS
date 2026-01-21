# getNodeState 函数失败原因及修复方案

## 问题分析

### 根本原因：协议不匹配

1. **`getNodeState` 函数的原始实现**：
   - 使用 TCP Socket 协议
   - 通过 `sock.send("getState".encode("utf-8"))` 发送字符串
   - 期望接收纯文本响应，格式如：`"cpu,mem,net_in,net_out,disk_read,disk_write"`

2. **`monitor.py` 的实际实现**：
   - 使用 **HTTP REST API** 协议
   - 通过 Flask + waitress 在端口 5000 上运行 HTTP 服务器
   - 只提供 `/metrics` 端点，返回 **JSON 格式**的数据：
     ```json
     {
       "cpu_usage": 25.5,
       "memory_usage": 45.2,
       "network_in": 120.5,
       "network_out": 80.3,
       "disk_read": 1024.0,
       "disk_write": 512.0
     }
     ```

3. **失败原因**：
   - Socket 发送字符串到 HTTP 服务器，HTTP 服务器无法理解
   - HTTP 服务器返回的是 HTTP 响应头 + JSON 数据，不是纯文本
   - Socket 接收到的数据无法正确解析

## 修复方案

### 方案：将 Socket 通信改为 HTTP 请求

#### 1. 修改 `getNodeState` 函数

**修改前**（Socket 协议）：
```python
def getNodeState(sock, node, retry=3, timeout=5):
    sock.send("getState".encode("utf-8"))
    msg = sock.recv(2048)
    # 解析纯文本响应
```

**修改后**（HTTP 协议）：
```python
def getNodeState(node_address, node, retry=3, timeout=5):
    # 构建HTTP请求URL
    url = "http://{}:{}/metrics".format(host, port)
    # 发送HTTP GET请求
    response = requests.get(url, timeout=timeout)
    # 解析JSON响应
    data = response.json()
    # 提取指标
    node_state = [
        data.get('cpu_usage', 0.0),
        data.get('memory_usage', 0.0),
        data.get('network_in', 0.0),
        data.get('network_out', 0.0),
        data.get('disk_read', 0.0),
        data.get('disk_write', 0.0)
    ]
```

#### 2. 修改 `K8sEnv` 类

- **修改前**：存储 socket 连接对象
- **修改后**：存储节点地址 `(host, port)` 元组

```python
# 修改前
self.socks = []
def setsocks(self, *socks):
    self.socks = list(socks)

# 修改后
self.node_addresses = []
def set_node_addresses(self, *addresses):
    self.node_addresses = list(addresses)
```

#### 3. 修改 `main.py` 中的节点连接逻辑

- **修改前**：创建 TCP Socket 连接
- **修改后**：测试 HTTP 连接可用性

```python
# 修改前
sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.connect((host, port))

# 修改后
import requests
url = "http://{}:{}/health".format(host, port)
response = requests.get(url, timeout=5)
if response.status_code == 200:
    node_addresses.append((host, port))
```

## 修复后的优势

1. **协议匹配**：客户端和服务器使用相同的 HTTP 协议
2. **更好的错误处理**：HTTP 状态码提供明确的错误信息
3. **更灵活**：HTTP 协议支持更多功能（如认证、压缩等）
4. **标准化**：REST API 是更标准的接口设计
5. **易于调试**：可以使用浏览器或 curl 直接测试接口

## 数据格式对应关系

### monitor.py 返回的 JSON 格式：
```json
{
  "cpu_usage": 25.5,        // CPU使用率 (%)
  "memory_usage": 45.2,      // 内存使用率 (%)
  "network_in": 120.5,       // 网络接收 (KB/s)
  "network_out": 80.3,       // 网络发送 (KB/s)
  "disk_read": 1024.0,       // 磁盘读 (KB/s)
  "disk_write": 512.0         // 磁盘写 (KB/s)
}
```

### getNodeState 提取的状态数组：
```python
[
  cpu_usage,      # 索引 0: CPU使用率
  memory_usage,   # 索引 1: 内存使用率
  network_in,     # 索引 2: 网络接收
  network_out,    # 索引 3: 网络发送
  disk_read,      # 索引 4: 磁盘读
  disk_write      # 索引 5: 磁盘写
]
```

## 测试方法

### 1. 测试 monitor.py 服务
```bash
# 启动监控服务
cd monitor
python monitor.py

# 在另一个终端测试HTTP接口
curl http://localhost:5000/metrics
curl http://localhost:5000/health
```

### 2. 测试 getNodeState 函数
```python
from myenv.k8s_env import getNodeState

# 测试获取节点状态
node_addr = ("localhost", 5000)
state = getNodeState(node_addr, "Node1")
print(state)  # 应该输出 [cpu, mem, net_in, net_out, disk_read, disk_write]
```

## 注意事项

1. **依赖库**：需要安装 `requests` 库
   ```bash
   pip install requests>=2.28.0
   ```

2. **向后兼容**：保留了 `setsocks()` 方法以兼容旧代码，但实际使用 HTTP

3. **错误处理**：HTTP 请求失败时会返回默认值 `[0.0] * 6`，不会导致程序崩溃

4. **超时设置**：HTTP 请求默认超时 5 秒，可通过参数调整

## 总结

`getNodeState` 函数失败的根本原因是**协议不匹配**：
- 客户端使用 TCP Socket 协议
- 服务器使用 HTTP REST API 协议

修复方案是将客户端改为使用 HTTP 请求，与服务器的实现保持一致。这样既解决了协议不匹配的问题，又提供了更好的错误处理和调试能力。
