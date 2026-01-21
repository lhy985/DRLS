# 测试文件说明

本项目包含两个测试文件，用于测试监控服务和DQN调度器的功能。

## 测试文件

### 1. `monitor/test.py` - 监控服务测试

测试 `monitor.py` 的 HTTP API 接口功能。

**测试内容：**
- ✅ 健康检查接口 (`/health`)
- ✅ 指标获取接口 (`/metrics`)
- ✅ 指标一致性测试
- ✅ 响应时间测试
- ✅ `getNodeState` 函数测试
- ✅ `K8sEnv` 环境类测试
- ✅ 完整工作流程集成测试

### 2. `drls-scheduler/test_dqn.py` - DQN调度器测试

测试 DQN 模型、环境交互和配置。

**测试内容：**
- ✅ DQN网络结构测试
- ✅ DQN类功能测试（初始化、动作选择、经验存储）
- ✅ K8sEnv环境集成测试
- ✅ 配置值验证

## 运行测试

### 前置条件

1. **安装依赖**：
```bash
pip install -r requirements.txt
```

2. **启动监控服务**（用于监控服务测试）：
```bash
cd monitor
python monitor.py
```

服务将在 `http://localhost:5000` 上运行。

### 运行监控服务测试

```bash
cd monitor
python test.py
```

**预期输出：**
```
============================================================
监控服务测试套件
============================================================
测试目标: http://localhost:5000
请确保监控服务正在运行 (python monitor.py)
============================================================

[测试] 健康检查接口 /health
✓ 健康检查接口测试通过
[测试] 指标获取接口 /metrics
✓ 指标接口测试通过
  CPU: 25.5%, 内存: 45.2%
  网络: 接收=120.5KB/s, 发送=80.3KB/s
  磁盘: 读=1024.0KB/s, 写=512.0KB/s
...
```

### 运行DQN调度器测试

```bash
cd drls-scheduler
python test_dqn.py
```

**预期输出：**
```
============================================================
DQN调度器测试套件
============================================================

[测试] DQN网络初始化
✓ 网络初始化测试通过
[测试] DQN类初始化
✓ DQN初始化测试通过，epsilon=0.9500
...
```

## 测试说明

### 监控服务测试 (`monitor/test.py`)

#### TestMonitorAPI
- **test_health_endpoint**: 测试 `/health` 接口返回正确的JSON响应
- **test_metrics_endpoint**: 测试 `/metrics` 接口返回6个必需的指标字段
- **test_metrics_consistency**: 测试多次请求的一致性
- **test_metrics_response_time**: 测试接口响应时间<2秒
- **test_invalid_endpoint**: 测试无效端点返回404

#### TestGetNodeState
- **test_get_node_state_success**: 测试成功获取节点状态
- **test_get_node_state_invalid_address**: 测试无效地址的处理（返回默认值）
- **test_get_node_state_retry_mechanism**: 测试重试机制

#### TestK8sEnv
- **test_env_initialization**: 测试环境初始化
- **test_set_node_addresses**: 测试设置节点地址
- **test_get_state_with_valid_node**: 测试从有效节点获取状态
- **test_reset**: 测试环境重置

#### TestIntegration
- **test_full_workflow**: 测试完整工作流程（创建环境→设置节点→重置→执行步骤）

### DQN调度器测试 (`drls-scheduler/test_dqn.py`)

#### TestDQNNetwork
- **test_network_initialization**: 测试网络初始化
- **test_network_forward**: 测试网络前向传播
- **test_network_batch_forward**: 测试批量前向传播

#### TestDQNClass
- **test_dqn_initialization**: 测试DQN类初始化
- **test_choose_action**: 测试动作选择（训练模式和推理模式）
- **test_store_transition**: 测试经验存储
- **test_epsilon_decay**: 测试epsilon衰减机制

#### TestK8sEnvIntegration
- **test_env_observation_space**: 测试观察空间（30维）
- **test_env_action_space**: 测试动作空间（4个动作）
- **test_env_reset**: 测试环境重置
- **test_env_step**: 测试环境步进

#### TestConfig
- **test_config_values**: 测试配置值的有效性
- **test_pod_profiles**: 测试Pod资源配置

## 测试覆盖率

### 监控服务测试覆盖：
- ✅ HTTP API接口（100%）
- ✅ 错误处理
- ✅ 数据格式验证
- ✅ 性能测试（响应时间）

### DQN调度器测试覆盖：
- ✅ 网络结构（100%）
- ✅ DQN核心功能（初始化、动作选择、经验存储）
- ✅ 环境交互
- ✅ 配置验证

## 故障排查

### 问题1: 监控服务测试失败

**错误**: `无法连接到监控服务`

**解决方案**:
1. 确保监控服务正在运行：
   ```bash
   cd monitor
   python monitor.py
   ```

2. 检查端口是否被占用：
   ```bash
   netstat -an | grep 5000
   # 或
   lsof -i :5000
   ```

3. 检查防火墙设置

### 问题2: 导入错误

**错误**: `ImportError: No module named 'xxx'`

**解决方案**:
1. 安装所有依赖：
   ```bash
   pip install -r requirements.txt
   ```

2. 确保在正确的目录运行测试：
   ```bash
   # 监控服务测试
   cd monitor
   python test.py
   
   # DQN调度器测试
   cd drls-scheduler
   python test_dqn.py
   ```

### 问题3: 测试超时

**错误**: `TimeoutError` 或测试运行时间过长

**解决方案**:
1. 检查网络连接
2. 增加超时时间（在测试文件中修改 `timeout` 参数）
3. 确保监控服务响应正常

## 持续集成

可以将这些测试集成到CI/CD流程中：

```yaml
# 示例 GitHub Actions workflow
name: Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Set up Python
        uses: actions/setup-python@v2
        with:
          python-version: '3.9'
      - name: Install dependencies
        run: |
          pip install -r requirements.txt
      - name: Start monitor service
        run: |
          cd monitor
          python monitor.py &
          sleep 5
      - name: Run monitor tests
        run: |
          cd monitor
          python test.py
      - name: Run DQN tests
        run: |
          cd drls-scheduler
          python test_dqn.py
```

## 添加新测试

### 添加监控服务测试

在 `monitor/test.py` 中添加新的测试类：

```python
class TestNewFeature(unittest.TestCase):
    def test_new_feature(self):
        # 测试代码
        pass
```

### 添加DQN调度器测试

在 `drls-scheduler/test_dqn.py` 中添加新的测试类：

```python
class TestNewFeature(unittest.TestCase):
    def setUp(self):
        # 设置代码
        pass
    
    def test_new_feature(self):
        # 测试代码
        pass
```

## 测试最佳实践

1. **独立测试**: 每个测试应该独立运行，不依赖其他测试
2. **清理资源**: 在 `tearDown` 中清理测试创建的资源
3. **使用断言**: 使用明确的断言消息
4. **测试边界**: 测试正常情况、边界情况和错误情况
5. **文档化**: 为每个测试添加清晰的文档字符串

## 联系与支持

如有问题或建议，请提交Issue或Pull Request。
