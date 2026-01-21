from gymnasium import spaces, core
import socket
import numpy as np
import time
import logging

logger = logging.getLogger(__name__)

def getNodeState(sock, node, retry=3, timeout=5):
	"""
	获取节点状态，支持重试机制
	:param sock: socket连接
	:param node: 节点名称
	:param retry: 重试次数
	:param timeout: 超时时间（秒）
	:return: 节点状态列表
	"""
	for attempt in range(retry):
		try:
			# 设置超时
			sock.settimeout(timeout)
			sock.send("getState".encode("utf-8"))
			msg = sock.recv(2048)
			
			if not msg:
				raise socket.error("Received empty message")
			
			msg_str = str(msg, encoding="utf-8")
			# 移除首尾可能的括号或空白字符
			msg_str = msg_str.strip().strip('[]()').strip()
			msg_list = msg_str.split(",")
			msg = [float(item.strip()) for item in msg_list if item.strip()]
			
			if len(msg) < 6:
				raise ValueError("Incomplete state data: expected 6 values, got {}".format(len(msg)))
			
			return msg[:6]  # 确保只返回6个值
		except (socket.error, ValueError, UnicodeDecodeError) as e:
			logger.warning("[WARNING] 获取节点 {} 状态失败 (尝试 {}/{}): {}".format(node, attempt + 1, retry, e))
			if attempt == retry - 1:
				# 最后一次尝试失败，返回默认值
				logger.error("[ERROR] 无法获取节点 {} 状态，使用默认值".format(node))
				return [0.0] * 6
			time.sleep(0.1)  # 短暂等待后重试

class K8sEnv(core.Env):
	def __init__(self, max_count=100):
		self.count = 0
		self.maxCount = max_count

		# env parameter
		self.viewer = None
		self.action_space = spaces.Discrete(4)
		low = np.array([0]*30, dtype=np.float32) 
		high = np.array([100]*30, dtype=np.float32)
		self.observation_space = spaces.Box(low, high, dtype=np.float32)
		self.state = np.zeros(30, dtype=np.float32)
		self.isDone = False

		# TCP connections - 支持动态节点数
		self.socks = []

	def setsocks(self, *socks):
		"""设置socket连接，支持可变数量的节点"""
		self.socks = list(socks)


	def _normalize_state(self, node_state, node_idx):
		"""
		归一化节点状态
		:param node_state: 原始节点状态 [cpu, mem, recv, tran, read, write]
		:param node_idx: 节点索引（用于日志）
		:return: 归一化后的状态
		"""
		normalized = [0.0] * 6
		
		# CPU: 将值乘以4后限制在100以内（假设原始值范围是0-25%）
		normalized[0] = float('%.2f' % min(node_state[0] * 4, 100))
		
		# 内存: 直接使用百分比
		normalized[1] = float('%.2f' % min(node_state[1], 100))
		
		# 网络接收/发送: 40KB/s => 100%
		normalized[2] = float('%.2f' % min(node_state[2] / 40 * 100, 100))
		normalized[3] = float('%.2f' % min(node_state[3] / 40 * 100, 100))
		
		# 磁盘读/写: 10240KB/s => 100%
		normalized[4] = float('%.2f' % min(node_state[4] / 10240 * 100, 100))
		normalized[5] = float('%.2f' % min(node_state[5] / 10240 * 100, 100))
		
		return normalized

	# 获取环境状态,并归一化
	def getState(self):
		"""获取所有节点的状态并归一化"""
		num_nodes = len(self.socks) if self.socks else 4
		
		# 确保有足够的socket连接
		if not self.socks or len(self.socks) < num_nodes:
			logger.warning("[WARNING] Socket连接不足，使用默认状态")
			self.state = np.zeros(30, dtype=np.float32)
			return
		
		# 获取每个节点的状态
		node_states = []
		for i, sock in enumerate(self.socks[:4]):  # 最多支持4个节点
			node_name = "Node{}".format(i + 1)
			raw_state = getNodeState(sock, node_name)
			normalized_state = self._normalize_state(raw_state, i)
			node_states.append(normalized_state)
		
		# 如果节点数不足4个，用零填充
		while len(node_states) < 4:
			node_states.append([0.0] * 6)
		
		# 更新状态向量（前24维是4个节点的状态）
		for i, node_state in enumerate(node_states):
			start_idx = i * 6
			self.state[start_idx:start_idx+6] = node_state

	# 每次episode开始前都需要调用此方法来重新初始化环境。
	def reset(self):
		"""重置环境状态"""
		self.getState()
		self.isDone = False
		self.count = 0
		return np.array(self.state, dtype=np.float32)

	def step(self, action):
		"""
		执行一步动作
		:param action: 选择的节点索引（0-3）
		:return: (next_state, reward, done, info)
		"""
		self.count = self.count + 1
		logger.info('[INFO] Start dql step {}/{}'.format(self.count, self.maxCount))

		logger.info('[INFO] Wait for pod execution...')
		time.sleep(5)

		# 获取执行动作后的新状态
		self.getState()
		logger.debug('[INFO] State after action: {}'.format(self.state))

		# 计算负载均衡奖励（负的标准差，鼓励负载均衡）
		cpu_values = np.array([self.state[0], self.state[6], self.state[12], self.state[18]], dtype=np.float32)
		mem_values = np.array([self.state[1], self.state[7], self.state[13], self.state[19]], dtype=np.float32)
		net_in_values = np.array([self.state[2], self.state[8], self.state[14], self.state[20]], dtype=np.float32)
		net_out_values = np.array([self.state[3], self.state[9], self.state[15], self.state[21]], dtype=np.float32)
		disk_read_values = np.array([self.state[4], self.state[10], self.state[16], self.state[22]], dtype=np.float32)
		disk_write_values = np.array([self.state[5], self.state[11], self.state[17], self.state[23]], dtype=np.float32)

		# 计算各项资源的标准差（负载不均衡程度）
		std_cpu = np.std(cpu_values)
		std_mem = np.std(mem_values)
		std_net = np.std(net_in_values) + np.std(net_out_values)
		std_io = np.std(disk_read_values) + np.std(disk_write_values)

		# 奖励为负的标准差之和（标准差越小，奖励越大，即负载越均衡）
		# 使用加权和，可以根据重要性调整各项权重
		reward = -1 * (std_cpu + std_mem + std_net + std_io)
		
		logger.info('[INFO] Reward of this step: {:.4f} (std_cpu={:.2f}, std_mem={:.2f}, std_net={:.2f}, std_io={:.2f})'.format(
			reward, std_cpu, std_mem, std_net, std_io))
		
		# 记录奖励到日志文件
		try:
			import config
			with open(config.REWARD_LOG_PATH, 'a') as f:
				f.write('Step: {}, Action: {}, Reward: {:.4f}, std_cpu: {:.2f}, std_mem: {:.2f}, std_net: {:.2f}, std_io: {:.2f}\n'.format(
					self.count, action, reward, std_cpu, std_mem, std_net, std_io))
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

		# 关闭所有socket连接
		for sock in self.socks:
			try:
				sock.close()
			except:
				pass