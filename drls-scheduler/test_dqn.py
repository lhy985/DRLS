"""
DQN调度器测试文件
测试 DQN 模型、环境交互和API接口
"""
import unittest
import sys
import os
import numpy as np
import torch

# 添加当前目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from myenv.k8s_env import K8sEnv, getNodeState
import config


class TestDQNNetwork(unittest.TestCase):
    """测试DQN网络结构"""
    
    def setUp(self):
        """设置测试环境"""
        from main import Net, N_STATES, N_ACTIONS
        self.Net = Net
        self.N_STATES = N_STATES
        self.N_ACTIONS = N_ACTIONS
    
    def test_network_initialization(self):
        """测试网络初始化"""
        print("\n[测试] DQN网络初始化")
        net = self.Net(self.N_STATES, self.N_ACTIONS, 
                      config.HIDDEN_SIZE_1, config.HIDDEN_SIZE_2)
        
        # 检查网络层数
        self.assertEqual(len(list(net.modules())) - 1, 3, "应该有3个主要层")
        print("✓ 网络初始化测试通过")
    
    def test_network_forward(self):
        """测试网络前向传播"""
        print("\n[测试] DQN网络前向传播")
        net = self.Net(self.N_STATES, self.N_ACTIONS,
                      config.HIDDEN_SIZE_1, config.HIDDEN_SIZE_2)
        net.eval()  # 设置为评估模式
        
        # 创建测试输入
        test_input = torch.randn(1, self.N_STATES)
        
        # 前向传播
        output = net(test_input)
        
        # 检查输出形状
        self.assertEqual(output.shape, (1, self.N_ACTIONS), 
                        f"输出形状应该是(1, {self.N_ACTIONS})")
        self.assertFalse(torch.isnan(output).any(), "输出不应该包含NaN")
        self.assertFalse(torch.isinf(output).any(), "输出不应该包含Inf")
        
        print(f"✓ 前向传播测试通过，输出形状: {output.shape}")
    
    def test_network_batch_forward(self):
        """测试批量前向传播"""
        print("\n[测试] DQN网络批量前向传播")
        net = self.Net(self.N_STATES, self.N_ACTIONS,
                      config.HIDDEN_SIZE_1, config.HIDDEN_SIZE_2)
        net.eval()
        
        batch_size = 32
        test_input = torch.randn(batch_size, self.N_STATES)
        
        output = net(test_input)
        
        self.assertEqual(output.shape, (batch_size, self.N_ACTIONS),
                        f"批量输出形状应该是({batch_size}, {self.N_ACTIONS})")
        print(f"✓ 批量前向传播测试通过")


class TestDQNClass(unittest.TestCase):
    """测试DQN类"""
    
    def setUp(self):
        """设置测试环境"""
        from main import DQN, N_STATES, N_ACTIONS
        self.DQN = DQN
        self.N_STATES = N_STATES
        self.N_ACTIONS = N_ACTIONS
    
    def test_dqn_initialization(self):
        """测试DQN初始化"""
        print("\n[测试] DQN类初始化")
        dqn = self.DQN()
        
        # 检查网络是否创建
        self.assertIsNotNone(dqn.eval_net, "eval_net应该被创建")
        self.assertIsNotNone(dqn.target_net, "target_net应该被创建")
        
        # 检查经验回放池
        self.assertEqual(dqn.memory.shape[0], config.MEMORY_CAPACITY,
                        "经验回放池大小应该正确")
        
        # 检查epsilon
        self.assertGreaterEqual(dqn.epsilon, config.EPSILON_END,
                               "epsilon应该>=EPSILON_END")
        self.assertLessEqual(dqn.epsilon, config.EPSILON_START,
                            "epsilon应该<=EPSILON_START")
        
        print(f"✓ DQN初始化测试通过，epsilon={dqn.epsilon:.4f}")
    
    def test_choose_action(self):
        """测试动作选择"""
        print("\n[测试] DQN动作选择")
        dqn = self.DQN()
        
        # 创建测试状态
        test_state = np.random.rand(self.N_STATES) * 100
        
        # 测试训练模式
        action_train = dqn.choose_action(test_state, training=True)
        self.assertIsInstance(action_train, (int, np.integer),
                             "动作应该是整数")
        self.assertGreaterEqual(action_train, 0,
                               "动作应该>=0")
        self.assertLess(action_train, self.N_ACTIONS,
                       f"动作应该<{self.N_ACTIONS}")
        
        # 测试推理模式
        action_infer = dqn.choose_action(test_state, training=False)
        self.assertIsInstance(action_infer, (int, np.integer),
                             "动作应该是整数")
        self.assertGreaterEqual(action_infer, 0,
                               "动作应该>=0")
        self.assertLess(action_infer, self.N_ACTIONS,
                       f"动作应该<{self.N_ACTIONS}")
        
        print(f"✓ 动作选择测试通过，训练模式动作: {action_train}, 推理模式动作: {action_infer}")
    
    def test_store_transition(self):
        """测试经验存储"""
        print("\n[测试] DQN经验存储")
        dqn = self.DQN()
        
        initial_counter = dqn.memory_counter
        
        # 存储一条经验
        state = np.random.rand(self.N_STATES) * 100
        action = 0
        reward = -10.5
        next_state = np.random.rand(self.N_STATES) * 100
        
        dqn.store_transition(state, action, reward, next_state)
        
        # 检查计数器增加
        self.assertEqual(dqn.memory_counter, initial_counter + 1,
                        "memory_counter应该增加1")
        
        # 检查经验是否正确存储
        stored_idx = (dqn.memory_counter - 1) % config.MEMORY_CAPACITY
        stored_transition = dqn.memory[stored_idx]
        
        # 验证存储的数据
        self.assertTrue(np.allclose(stored_transition[:self.N_STATES], state),
                       "状态应该正确存储")
        self.assertEqual(stored_transition[self.N_STATES], action,
                        "动作应该正确存储")
        self.assertAlmostEqual(stored_transition[self.N_STATES + 1], reward,
                              places=5, msg="奖励应该正确存储")
        self.assertTrue(np.allclose(stored_transition[-self.N_STATES:], next_state),
                       "下一状态应该正确存储")
        
        print("✓ 经验存储测试通过")
    
    def test_epsilon_decay(self):
        """测试epsilon衰减"""
        print("\n[测试] DQN epsilon衰减")
        dqn = self.DQN()
        
        initial_epsilon = dqn.epsilon
        
        # 更新epsilon多次
        for _ in range(10):
            dqn.update_epsilon()
        
        # 检查epsilon是否衰减
        self.assertLess(dqn.epsilon, initial_epsilon,
                        "epsilon应该衰减")
        self.assertGreaterEqual(dqn.epsilon, config.EPSILON_END,
                               "epsilon应该>=EPSILON_END")
        
        print(f"✓ Epsilon衰减测试通过，初始: {initial_epsilon:.4f}, 当前: {dqn.epsilon:.4f}")


class TestK8sEnvIntegration(unittest.TestCase):
    """测试K8sEnv环境集成"""
    
    def setUp(self):
        """设置测试环境"""
        self.env = K8sEnv(max_count=10)
    
    def test_env_observation_space(self):
        """测试观察空间"""
        print("\n[测试] K8sEnv观察空间")
        self.assertEqual(self.env.observation_space.shape[0], 30,
                         "观察空间应该是30维")
        print("✓ 观察空间测试通过")
    
    def test_env_action_space(self):
        """测试动作空间"""
        print("\n[测试] K8sEnv动作空间")
        self.assertEqual(self.env.action_space.n, 4,
                         "动作空间应该有4个动作")
        print("✓ 动作空间测试通过")
    
    def test_env_reset(self):
        """测试环境重置"""
        print("\n[测试] K8sEnv重置")
        state = self.env.reset()
        
        self.assertIsInstance(state, np.ndarray,
                              "状态应该是numpy数组")
        self.assertEqual(len(state), 30,
                         "状态应该是30维")
        self.assertEqual(self.env.count, 0,
                        "重置后count应该是0")
        self.assertFalse(self.env.isDone,
                        "重置后isDone应该是False")
        
        print("✓ 环境重置测试通过")
    
    def test_env_step(self):
        """测试环境步进"""
        print("\n[测试] K8sEnv步进")
        self.env.reset()
        
        # 设置一个模拟节点地址（如果监控服务不可用，会使用默认值）
        self.env.set_node_addresses(("localhost", 5000))
        
        action = 0
        next_state, reward, done, info = self.env.step(action)
        
        self.assertIsInstance(next_state, np.ndarray,
                              "下一状态应该是numpy数组")
        self.assertEqual(len(next_state), 30,
                         "下一状态应该是30维")
        self.assertIsInstance(reward, (int, float),
                             "奖励应该是数字")
        self.assertIsInstance(done, bool,
                             "done应该是布尔值")
        self.assertEqual(self.env.count, 1,
                        "步数应该增加")
        
        print(f"✓ 环境步进测试通过，奖励: {reward:.4f}, Done: {done}")


class TestConfig(unittest.TestCase):
    """测试配置"""
    
    def test_config_values(self):
        """测试配置值"""
        print("\n[测试] 配置值")
        
        # 检查关键配置
        self.assertGreater(config.BATCH_SIZE, 0, "BATCH_SIZE应该>0")
        self.assertGreater(config.LR, 0, "学习率应该>0")
        self.assertLess(config.LR, 1, "学习率应该<1")
        self.assertGreaterEqual(config.EPSILON_START, config.EPSILON_END,
                               "EPSILON_START应该>=EPSILON_END")
        self.assertGreater(config.GAMMA, 0, "GAMMA应该>0")
        self.assertLessEqual(config.GAMMA, 1, "GAMMA应该<=1")
        self.assertGreater(config.MEMORY_CAPACITY, 0,
                          "MEMORY_CAPACITY应该>0")
        
        print("✓ 配置值测试通过")
    
    def test_pod_profiles(self):
        """测试Pod资源配置文件"""
        print("\n[测试] Pod资源配置")
        
        self.assertIn('default', config.POD_RESOURCE_PROFILES,
                     "应该有default配置")
        
        for pod_type, profile in config.POD_RESOURCE_PROFILES.items():
            self.assertEqual(len(profile), 6,
                           f"{pod_type}配置应该有6个值")
            for value in profile:
                self.assertIsInstance(value, (int, float),
                                     f"{pod_type}配置值应该是数字")
                self.assertGreaterEqual(value, 0,
                                       f"{pod_type}配置值应该>=0")
        
        print("✓ Pod资源配置测试通过")


def run_tests():
    """运行所有测试"""
    print("=" * 60)
    print("DQN调度器测试套件")
    print("=" * 60)
    
    # 创建测试套件
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # 添加测试类
    suite.addTests(loader.loadTestsFromTestCase(TestDQNNetwork))
    suite.addTests(loader.loadTestsFromTestCase(TestDQNClass))
    suite.addTests(loader.loadTestsFromTestCase(TestK8sEnvIntegration))
    suite.addTests(loader.loadTestsFromTestCase(TestConfig))
    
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
