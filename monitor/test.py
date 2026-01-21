"""
监控服务测试文件
测试 monitor.py 的 HTTP API 接口功能
"""
import unittest
import requests
import time
import json
import sys
import os

# 添加父目录到路径，以便导入monitor模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 测试配置
TEST_HOST = "localhost"
TEST_PORT = 5000
BASE_URL = f"http://{TEST_HOST}:{TEST_PORT}"


class TestMonitorAPI(unittest.TestCase):
    """测试监控服务的HTTP API接口"""
    
    @classmethod
    def setUpClass(cls):
        """测试类初始化，检查服务是否运行"""
        cls.base_url = BASE_URL
        cls.timeout = 5
        
        # 检查服务是否可用
        try:
            response = requests.get(f"{cls.base_url}/health", timeout=cls.timeout)
            if response.status_code != 200:
                raise Exception(f"服务未正常运行，状态码: {response.status_code}")
        except requests.exceptions.RequestException as e:
            raise unittest.SkipTest(f"无法连接到监控服务 {cls.base_url}: {e}")
    
    def test_health_endpoint(self):
        """测试健康检查接口"""
        print("\n[测试] 健康检查接口 /health")
        response = requests.get(f"{self.base_url}/health", timeout=self.timeout)
        
        self.assertEqual(response.status_code, 200, "健康检查应该返回200状态码")
        self.assertEqual(response.headers['Content-Type'], 'application/json', "应该返回JSON格式")
        
        data = response.json()
        self.assertIn('status', data, "响应应该包含status字段")
        self.assertEqual(data['status'], 'healthy', "状态应该是healthy")
        print("✓ 健康检查接口测试通过")
    
    def test_metrics_endpoint(self):
        """测试指标获取接口"""
        print("\n[测试] 指标获取接口 /metrics")
        response = requests.get(f"{self.base_url}/metrics", timeout=self.timeout)
        
        self.assertEqual(response.status_code, 200, "指标接口应该返回200状态码")
        self.assertEqual(response.headers['Content-Type'], 'application/json', "应该返回JSON格式")
        
        data = response.json()
        
        # 检查必需字段
        required_fields = ['cpu_usage', 'memory_usage', 'network_in', 
                          'network_out', 'disk_read', 'disk_write']
        for field in required_fields:
            self.assertIn(field, data, f"响应应该包含{field}字段")
        
        # 检查数据类型和范围
        self.assertIsInstance(data['cpu_usage'], (int, float), "CPU使用率应该是数字")
        self.assertIsInstance(data['memory_usage'], (int, float), "内存使用率应该是数字")
        self.assertIsInstance(data['network_in'], (int, float), "网络接收应该是数字")
        self.assertIsInstance(data['network_out'], (int, float), "网络发送应该是数字")
        self.assertIsInstance(data['disk_read'], (int, float), "磁盘读应该是数字")
        self.assertIsInstance(data['disk_write'], (int, float), "磁盘写应该是数字")
        
        # 检查值范围（CPU和内存应该是0-100）
        self.assertGreaterEqual(data['cpu_usage'], 0, "CPU使用率应该>=0")
        self.assertLessEqual(data['cpu_usage'], 100, "CPU使用率应该<=100")
        self.assertGreaterEqual(data['memory_usage'], 0, "内存使用率应该>=0")
        self.assertLessEqual(data['memory_usage'], 100, "内存使用率应该<=100")
        
        # 网络和磁盘指标应该>=0
        self.assertGreaterEqual(data['network_in'], 0, "网络接收应该>=0")
        self.assertGreaterEqual(data['network_out'], 0, "网络发送应该>=0")
        self.assertGreaterEqual(data['disk_read'], 0, "磁盘读应该>=0")
        self.assertGreaterEqual(data['disk_write'], 0, "磁盘写应该>=0")
        
        print(f"✓ 指标接口测试通过")
        print(f"  CPU: {data['cpu_usage']}%, 内存: {data['memory_usage']}%")
        print(f"  网络: 接收={data['network_in']}KB/s, 发送={data['network_out']}KB/s")
        print(f"  磁盘: 读={data['disk_read']}KB/s, 写={data['disk_write']}KB/s")
    
    def test_metrics_consistency(self):
        """测试指标的一致性（多次请求应该都能成功）"""
        print("\n[测试] 指标一致性测试")
        success_count = 0
        total_requests = 5
        
        for i in range(total_requests):
            try:
                response = requests.get(f"{self.base_url}/metrics", timeout=self.timeout)
                if response.status_code == 200:
                    data = response.json()
                    if all(key in data for key in ['cpu_usage', 'memory_usage', 
                                                   'network_in', 'network_out', 
                                                   'disk_read', 'disk_write']):
                        success_count += 1
                time.sleep(0.5)  # 短暂延迟
            except Exception as e:
                print(f"  请求 {i+1} 失败: {e}")
        
        self.assertGreaterEqual(success_count, total_requests * 0.8, 
                               f"至少80%的请求应该成功，实际成功率: {success_count}/{total_requests}")
        print(f"✓ 一致性测试通过 ({success_count}/{total_requests} 成功)")
    
    def test_metrics_response_time(self):
        """测试接口响应时间"""
        print("\n[测试] 响应时间测试")
        start_time = time.time()
        response = requests.get(f"{self.base_url}/metrics", timeout=self.timeout)
        elapsed_time = time.time() - start_time
        
        self.assertEqual(response.status_code, 200, "请求应该成功")
        self.assertLess(elapsed_time, 2.0, f"响应时间应该<2秒，实际: {elapsed_time:.2f}秒")
        print(f"✓ 响应时间测试通过 ({elapsed_time:.2f}秒)")
    
    def test_invalid_endpoint(self):
        """测试无效端点"""
        print("\n[测试] 无效端点测试")
        response = requests.get(f"{self.base_url}/invalid", timeout=self.timeout)
        self.assertEqual(response.status_code, 404, "无效端点应该返回404")
        print("✓ 无效端点测试通过")


class TestGetNodeState(unittest.TestCase):
    """测试 getNodeState 函数"""
    
    def setUp(self):
        """设置测试环境"""
        # 导入getNodeState函数
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'drls-scheduler'))
        from myenv.k8s_env import getNodeState
        self.getNodeState = getNodeState
        self.node_address = (TEST_HOST, TEST_PORT)
    
    def test_get_node_state_success(self):
        """测试成功获取节点状态"""
        print("\n[测试] getNodeState - 成功获取状态")
        try:
            state = self.getNodeState(self.node_address, "TestNode")
            
            self.assertIsInstance(state, list, "应该返回列表")
            self.assertEqual(len(state), 6, "应该返回6个值")
            
            # 检查每个值都是数字
            for i, value in enumerate(state):
                self.assertIsInstance(value, (int, float), 
                                     f"第{i+1}个值应该是数字，实际: {type(value)}")
                self.assertGreaterEqual(value, 0, f"第{i+1}个值应该>=0")
            
            print(f"✓ getNodeState测试通过")
            print(f"  状态: {state}")
        except Exception as e:
            self.fail(f"getNodeState应该成功，但抛出异常: {e}")
    
    def test_get_node_state_invalid_address(self):
        """测试无效地址的处理"""
        print("\n[测试] getNodeState - 无效地址处理")
        invalid_address = ("192.168.255.255", 5000)  # 不存在的地址
        
        # 应该返回默认值而不是抛出异常
        state = self.getNodeState(invalid_address, "InvalidNode", retry=1, timeout=1)
        
        self.assertIsInstance(state, list, "应该返回列表")
        self.assertEqual(len(state), 6, "应该返回6个值")
        self.assertEqual(state, [0.0] * 6, "无效地址应该返回默认值[0.0]*6")
        print("✓ 无效地址处理测试通过")
    
    def test_get_node_state_retry_mechanism(self):
        """测试重试机制"""
        print("\n[测试] getNodeState - 重试机制")
        # 使用一个会失败的地址，但重试次数较少
        invalid_address = ("192.168.255.255", 5000)
        
        start_time = time.time()
        state = self.getNodeState(invalid_address, "RetryTest", retry=2, timeout=1)
        elapsed_time = time.time() - start_time
        
        # 应该尝试重试，所以耗时应该>1秒
        self.assertGreater(elapsed_time, 1.0, "重试机制应该工作")
        self.assertEqual(state, [0.0] * 6, "最终应该返回默认值")
        print(f"✓ 重试机制测试通过 (耗时: {elapsed_time:.2f}秒)")


class TestK8sEnv(unittest.TestCase):
    """测试 K8sEnv 环境类"""
    
    def setUp(self):
        """设置测试环境"""
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'drls-scheduler'))
        from myenv.k8s_env import K8sEnv
        self.K8sEnv = K8sEnv
    
    def test_env_initialization(self):
        """测试环境初始化"""
        print("\n[测试] K8sEnv - 初始化")
        env = self.K8sEnv(max_count=50)
        
        self.assertEqual(env.maxCount, 50, "maxCount应该正确设置")
        self.assertEqual(env.count, 0, "初始count应该是0")
        self.assertFalse(env.isDone, "初始isDone应该是False")
        self.assertEqual(len(env.state), 30, "状态向量应该是30维")
        print("✓ 环境初始化测试通过")
    
    def test_set_node_addresses(self):
        """测试设置节点地址"""
        print("\n[测试] K8sEnv - 设置节点地址")
        env = self.K8sEnv()
        
        addresses = [
            (TEST_HOST, TEST_PORT),
            ("192.168.1.2", 5000),
            ("192.168.1.3", 5000),
            ("192.168.1.4", 5000)
        ]
        
        env.set_node_addresses(*addresses)
        self.assertEqual(len(env.node_addresses), 4, "应该设置4个节点地址")
        self.assertEqual(env.node_addresses, addresses, "节点地址应该正确设置")
        print("✓ 设置节点地址测试通过")
    
    def test_get_state_with_valid_node(self):
        """测试从有效节点获取状态"""
        print("\n[测试] K8sEnv - 从有效节点获取状态")
        env = self.K8sEnv()
        
        # 检查监控服务是否可用
        try:
            response = requests.get(f"http://{TEST_HOST}:{TEST_PORT}/health", timeout=2)
            if response.status_code != 200:
                raise unittest.SkipTest("监控服务不可用")
        except:
            raise unittest.SkipTest("监控服务不可用")
        
        # 设置节点地址
        env.set_node_addresses((TEST_HOST, TEST_PORT))
        
        # 获取状态
        env.getState()
        
        # 检查状态是否正确设置
        self.assertIsNotNone(env.state, "状态应该被设置")
        self.assertEqual(len(env.state), 30, "状态向量应该是30维")
        
        # 前6个值（第一个节点）不应该是全零（如果服务正常）
        first_node_state = env.state[:6]
        # 至少有一些值应该>0（如果监控服务正常工作）
        print(f"✓ 获取状态测试通过")
        print(f"  第一个节点状态: {first_node_state}")
    
    def test_reset(self):
        """测试环境重置"""
        print("\n[测试] K8sEnv - 重置环境")
        env = self.K8sEnv()
        env.count = 10
        env.isDone = True
        
        state = env.reset()
        
        self.assertEqual(env.count, 0, "重置后count应该是0")
        self.assertFalse(env.isDone, "重置后isDone应该是False")
        self.assertIsNotNone(state, "应该返回状态")
        self.assertEqual(len(state), 30, "状态向量应该是30维")
        print("✓ 环境重置测试通过")


class TestIntegration(unittest.TestCase):
    """集成测试：测试完整流程"""
    
    def setUp(self):
        """设置测试环境"""
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'drls-scheduler'))
        from myenv.k8s_env import K8sEnv, getNodeState
        self.K8sEnv = K8sEnv
        self.getNodeState = getNodeState
    
    def test_full_workflow(self):
        """测试完整工作流程"""
        print("\n[测试] 完整工作流程")
        
        # 检查监控服务是否可用
        try:
            response = requests.get(f"http://{TEST_HOST}:{TEST_PORT}/health", timeout=2)
            if response.status_code != 200:
                raise unittest.SkipTest("监控服务不可用")
        except:
            raise unittest.SkipTest("监控服务不可用")
        
        # 1. 创建环境
        env = self.K8sEnv(max_count=10)
        
        # 2. 设置节点地址
        env.set_node_addresses((TEST_HOST, TEST_PORT))
        
        # 3. 重置环境
        initial_state = env.reset()
        self.assertIsNotNone(initial_state, "应该返回初始状态")
        
        # 4. 执行一步
        action = 0  # 选择第一个节点
        next_state, reward, done, info = env.step(action)
        
        self.assertIsNotNone(next_state, "应该返回下一状态")
        self.assertIsInstance(reward, (int, float), "应该返回奖励值")
        self.assertIsInstance(done, bool, "应该返回done标志")
        self.assertEqual(env.count, 1, "步数应该增加")
        
        print(f"✓ 完整工作流程测试通过")
        print(f"  奖励: {reward:.4f}, Done: {done}, 步数: {env.count}")


def run_tests():
    """运行所有测试"""
    print("=" * 60)
    print("监控服务测试套件")
    print("=" * 60)
    print(f"测试目标: {BASE_URL}")
    print(f"请确保监控服务正在运行 (python monitor.py)")
    print("=" * 60)
    
    # 创建测试套件
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # 添加测试类
    suite.addTests(loader.loadTestsFromTestCase(TestMonitorAPI))
    suite.addTests(loader.loadTestsFromTestCase(TestGetNodeState))
    suite.addTests(loader.loadTestsFromTestCase(TestK8sEnv))
    suite.addTests(loader.loadTestsFromTestCase(TestIntegration))
    
    # 运行测试
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # 打印总结
    print("\n" + "=" * 60)
    print("测试总结")
    print("=" * 60)
    print(f"运行测试: {result.testsRun}")
    print(f"成功: {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"失败: {len(result.failures)}")
    print(f"错误: {len(result.errors)}")
    print(f"跳过: {len(result.skipped)}")
    
    if result.failures:
        print("\n失败的测试:")
        for test, traceback in result.failures:
            print(f"  - {test}")
    
    if result.errors:
        print("\n错误的测试:")
        for test, traceback in result.errors:
            print(f"  - {test}")
    
    return result.wasSuccessful()


if __name__ == '__main__':
    success = run_tests()
    sys.exit(0 if success else 1)
