from gymnasium import spaces, core
import socket
import numpy as np
import time
import logging
import requests
from urllib.parse import urljoin

logger = logging.getLogger(__name__)

def getAllNodesState(base_url="http://localhost:5000", retry=3, timeout=5):
	"""
	一次性获取所有节点的状态
	:param base_url: 监控服务的基础URL
	:param retry: 重试次数
	:param timeout: 超时时间（秒）
	:return: Dict[node_name, node_state_list] 或 None
	"""
	for attempt in range(retry):
		try:
			url = "{}/metrics".format(base_url)
			
			# 发送HTTP GET请求
			response = requests.get(url, timeout=timeout)
			response.raise_for_status()  # 如果状态码不是200，抛出异常
			
			# 解析JSON响应，格式: {node_name: {metrics_dict}, ...}
			all_nodes_data = response.json()
			
			if not isinstance(all_nodes_data, dict):
				raise ValueError("Expected dict response, got {}".format(type(all_nodes_data)))
			
			# 将每个节点的指标转换为列表格式
			result = {}
			for node_name, metrics in all_nodes_data.items():
				# 节点返回6个指标：cpu_usage, memory_usage, network_in_usage, network_out_usage, gpu_usage, latency
				node_state = [
					float(metrics.get('cpu_usage', 0.0)),           # CPU使用率
					float(metrics.get('memory_usage', 0.0)),        # 内存使用率
					float(metrics.get('network_in_usage', 0.0)),  # 网络利用率（作为net_out）
					float(metrics.get('network_out_usage', 0.0)),  # 网络利用率（作为net_out）
					float(metrics.get('gpu_usage', 0.0)),            # GPU使用率
					float(metrics.get('latency', 0.0))              # 延迟
				]
				result[node_name] = node_state
			return result
			
		except requests.exceptions.RequestException as e:
			logger.warning("[WARNING] 获取所有节点状态失败 (尝试 {}/{}): HTTP请求错误 - {}".format(
				attempt + 1, retry, str(e)))
			if attempt == retry - 1:
				logger.error("[ERROR] 无法获取所有节点状态，使用默认值")
				return None
			time.sleep(0.5)  # 等待后重试
			
		except (ValueError, KeyError) as e:
			logger.warning("[WARNING] 获取所有节点状态失败 (尝试 {}/{}): 数据解析错误 - {}".format(
				attempt + 1, retry, str(e)))
			if attempt == retry - 1:
				logger.error("[ERROR] 无法解析所有节点状态数据，使用默认值")
				return None
			time.sleep(0.1)  # 短暂等待后重试
			
		except Exception as e:
			logger.warning("[WARNING] 获取所有节点状态失败 (尝试 {}/{}): 未知错误 - {}".format(
				attempt + 1, retry, str(e)))
			if attempt == retry - 1:
				logger.error("[ERROR] 无法获取所有节点状态，使用默认值")
				return None
			time.sleep(0.1)  # 短暂等待后重试
	
	return None

class K8sEnv(core.Env):
	def __init__(self, max_count=100):
		self.count = 0
		self.maxCount = max_count

		# env parameter
		self.viewer = None
		self.action_space = spaces.Discrete(4)
		# 状态空间：4节点 * 6指标 + 1Pod * 6指标 = 30维
		low = np.array([0]*30, dtype=np.float32) 
		high = np.array([100]*30, dtype=np.float32)
		self.observation_space = spaces.Box(low, high, dtype=np.float32)
		self.state = np.zeros(30, dtype=np.float32)
		self.isDone = False
		# 节点名称列表 - 用于映射节点地址到节点名称
		self.node_names = []
		# 监控服务的基础URL
		self.monitor_base_url = "http://localhost:5000"

	def _normalize_state(self, node_state, node_idx):
		"""
		归一化节点状态（6维）
		:param node_state: 原始节点状态 [cpu, mem, net_in, net_out, gpu, latency]
		:param node_idx: 节点索引（用于日志）
		:return: 归一化后的状态（6维）
		"""
		# 确保输入是6维
		if len(node_state) < 6:
			node_state = list(node_state) + [0.0] * (6 - len(node_state))
		
		normalized = [0.0] * 6
		
		# CPU: 直接使用百分比（0-100）
		normalized[0] = float('%.2f' % min(node_state[0], 100))
		
		# 内存: 直接使用百分比（0-100）
		normalized[1] = float('%.2f' % min(node_state[1], 100))
		
		# 网络接收/发送: 直接使用百分比（0-100）
		normalized[2] = float('%.2f' % min(node_state[2], 100))
		normalized[3] = float('%.2f' % min(node_state[3], 100))
		
		# GPU: 直接使用百分比（0-100）
		normalized[4] = float('%.2f' % min(node_state[4], 100))
		
		# 延迟: 归一化到0-100（假设最大100ms，延迟越低越好，所以用100-latency）
		latency = min(node_state[5], 100)
		normalized[5] = float('%.2f' % max(0, 100 - latency))  # 延迟越低，值越大
		
		return normalized

	# 获取环境状态,并归一化
	def getState(self):
		"""获取所有节点的状态并归一化"""
		# 一次性获取所有节点的状态
		all_nodes_data = getAllNodesState(self.monitor_base_url)
		
		if all_nodes_data is None:
			logger.warning("[WARNING] 无法获取节点状态，使用默认状态")
			self.state = np.zeros(30, dtype=np.float32)
			return
		
		# 根据配置的节点名称顺序提取状态
		node_states = []
		expected_node_names = self.node_names[:4] if self.node_names else ["node1", "node2", "node3", "node4"]
		
		for i, node_name in enumerate(expected_node_names[:4]):  # 最多支持4个节点
			if node_name in all_nodes_data:
				raw_state = all_nodes_data[node_name]
				normalized_state = self._normalize_state(raw_state, i)
				node_states.append(normalized_state)
			else:
				logger.warning("[WARNING] 节点 {} 不在返回的数据中，使用零状态".format(node_name))
				# 失败时使用零状态（6维）
				node_states.append([0.0] * 6)
		
		# 如果节点数不足4个，用零填充
		while len(node_states) < 4:
			node_states.append([0.0] * 6)
		
		# 更新状态向量（前24维是4个节点的状态，每节点6维）
		for i, node_state in enumerate(node_states):
			start_idx = i * 6
			self.state[start_idx:start_idx+6] = node_state
		
		# 后6维是当前Pod的需求（如果已设置）
		# 这部分在step函数中设置

	# 每次episode开始前都需要调用此方法来重新初始化环境。
	def reset(self):
		"""重置环境状态"""
		self.getState()
		self.isDone = False
		self.count = 0
		return np.array(self.state, dtype=np.float32)

	def step(self, action, pod_req=None):
		"""
		执行一步动作
		:param action: 选择的节点索引（0-3）
		:param pod_req: Pod资源需求（6维），可选
		:return: (next_state, reward, done, info)
		"""
		self.count = self.count + 1
		logger.info('[INFO] Start dql step {}/{}'.format(self.count, self.maxCount))

		logger.info('[INFO] Wait for pod execution...')
		time.sleep(5)

		# 获取执行动作后的新状态
		self.getState()
		
		# 如果提供了Pod需求，更新状态的后6维
		if pod_req is not None and len(pod_req) >= 6:
			self.state[24:30] = pod_req[:6]
		elif pod_req is not None:
			# 如果pod_req不足6维，补齐
			pod_req_extended = list(pod_req) + [0.0] * (6 - len(pod_req))
			self.state[24:30] = pod_req_extended[:6]
		
		logger.debug('[INFO] State after action: {}'.format(self.state))

		# 计算负载均衡奖励（负的标准差，鼓励负载均衡）
		# 每节点6维：索引 = 节点索引 * 6 + 维度索引
		cpu_values = np.array([self.state[0], self.state[6], self.state[12], self.state[18]], dtype=np.float32)
		mem_values = np.array([self.state[1], self.state[7], self.state[13], self.state[19]], dtype=np.float32)
		net_in_values = np.array([self.state[2], self.state[8], self.state[14], self.state[20]], dtype=np.float32)
		net_out_values = np.array([self.state[3], self.state[9], self.state[15], self.state[21]], dtype=np.float32)
		gpu_values = np.array([self.state[4], self.state[10], self.state[16], self.state[22]], dtype=np.float32)
		latency_values = np.array([self.state[5], self.state[11], self.state[17], self.state[23]], dtype=np.float32)

		# 计算各项资源的标准差（负载不均衡程度）
		std_cpu = np.std(cpu_values)
		std_mem = np.std(mem_values)
		std_net = np.std(net_in_values) + np.std(net_out_values)
		std_gpu = np.std(gpu_values)
		std_latency = np.std(latency_values)

		# 负载均衡奖励：负的标准差之和（标准差越小，奖励越大）
		balance_reward = -1 * (std_cpu + std_mem + std_net + std_gpu + std_latency)
		
		# 资源对齐奖励（如果state中包含Pod需求信息）
		alignment_reward = 0.0
		if len(self.state) >= 30:
			# 提取选择节点的剩余资源（假设已归一化）
			selected_node_idx = action * 6
			node_remaining = 100.0 - self.state[selected_node_idx:selected_node_idx+6]
			pod_req_state = self.state[24:30]  # Pod需求（后6维）
			
			# 计算余弦相似度
			denom = np.linalg.norm(node_remaining) * np.linalg.norm(pod_req_state)
			if denom > 1e-6:
				alignment_reward = np.dot(node_remaining, pod_req_state) / denom
		
		# 综合奖励
		reward = balance_reward + 10.0 * alignment_reward
		
		logger.info('[INFO] Reward of this step: {:.4f} (balance={:.2f}, alignment={:.2f}, std_cpu={:.2f}, std_mem={:.2f}, std_net={:.2f}, std_gpu={:.2f}, std_latency={:.2f})'.format(
			reward, balance_reward, alignment_reward, std_cpu, std_mem, std_net, std_gpu, std_latency))
		
		# 记录奖励到日志文件
		try:
			import config
			with open(config.REWARD_LOG_PATH, 'a') as f:
				f.write('Step: {}, Action: {}, Reward: {:.4f}, std_cpu: {:.2f}, std_mem: {:.2f}, std_net: {:.2f}, std_gpu: {:.2f}, std_latency: {:.2f}\n'.format(
					self.count, action, reward, std_cpu, std_mem, std_net, std_gpu, std_latency))
		except Exception as e:
			logger.warning("[WARNING] Failed to write reward log: {}".format(e))

		if self.count >= self.maxCount:
			self.isDone = True

		logger.info('[INFO] End dql step {}/{}'.format(self.count, self.maxCount))

		return np.array(self.state, dtype=np.float32), reward, self.isDone, {}

	def render(self, mode="human"):
		"""渲染环境（当前不需要可视化）"""
		pass

	def close(self):
		"""关闭环境，清理资源"""
		if self.viewer:
			self.viewer.close()

		# HTTP连接不需要显式关闭，requests会自动管理连接池
		# 清空节点名称列表
		self.node_names = []