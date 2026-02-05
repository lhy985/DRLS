"""
节点仿真类：模拟K8s节点的资源状态
支持设置初始资源容量，并根据Pod请求动态消耗和释放资源
"""
import time
import threading
import logging
from typing import Dict, List, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class ResourceCapacity:
    """节点资源容量定义"""
    cpu: float = 16.0      # CPU核心数
    memory: float = 32.0   # 内存(GB)
    gpu: float = 1.0      # GPU数量
    gpu_memory: float = 16.0   # 单块GPU显存存(GB)
    network_in: float = 1000.0   # 网络接收带宽(Mbps)
    network_out: float = 1000.0  # 网络发送带宽(Mbps)
    latency_base: float = 5.0    # 基础延迟(ms)

@dataclass
class PodResourceRequest:
    """Pod资源需求定义"""
    cpu: float = 0.0
    memory: float = 0.0
    gpu: float = 0.0
    gpu_memory: float = 0.0
    network_in: float = 0.0
    network_out: float = 0.0
    latency_sensitivity: float = 0.0  # 延迟敏感度(0-100)

class SimulatedNode:
    """
    模拟K8s节点类
    支持资源分配、释放和利用率计算
    """
    
    def __init__(self, node_name: str, capacity: ResourceCapacity):
        """
        Args:
            node_name: 节点名称
            capacity: 节点资源容量
        """
        self.node_name = node_name
        self.capacity = capacity
        
        # 当前已分配的资源
        self.allocated = ResourceCapacity(0, 0, 0, 0, 0, 0, 0)
        
        # 当前运行的Pod列表 {pod_name: PodResourceRequest}
        self.running_pods: Dict[str, PodResourceRequest] = {}
        
        # 资源锁，保证线程安全
        self.lock = threading.Lock()
        
        # 基础延迟（可动态调整）
        self.current_latency = capacity.latency_base
        
        logger.info(f"[INFO] Node {node_name} initialized with capacity: CPU={capacity.cpu}, MEM={capacity.memory}GB, GPU={capacity.gpu}, GPU_MEMORY={capacity.gpu_memory}GB, latency_base={capacity.latency_base}")
    
    def allocate_pod(self, pod_name: str, pod_request: PodResourceRequest) -> bool:
        """
        Args:
            pod_name: Pod名称
            pod_request: Pod资源需求
        Returns:
            bool: 是否分配成功
        """
        with self.lock:
            # 检查资源是否充足
            if not self._check_resource_available(pod_request):
                logger.warning(f"[WARNING] Node {self.node_name} insufficient resources for pod {pod_name}")
                return False
            
            # 分配资源
            self.allocated.cpu += pod_request.cpu
            self.allocated.memory += pod_request.memory
            self.allocated.network_in += pod_request.network_in
            self.allocated.network_out += pod_request.network_out
            self.allocated.gpu += pod_request.gpu
            
            # 记录Pod
            self.running_pods[pod_name] = pod_request
            
            # 更新延迟（资源使用率越高，延迟可能增加）
            self._update_latency()
            
            logger.info(f"[INFO] Pod {pod_name} allocated to {self.node_name}. "
                       f"CPU: {self.get_cpu_utilization():.1f}%, MEM: {self.get_memory_utilization():.1f}%")
            return True
    
    def release_pod(self, pod_name: str) -> bool:
        """
        释放Pod占用的资源
        Args:
            pod_name: Pod名称
        Returns:
            bool: 是否释放成功
        """
        with self.lock:
            if pod_name not in self.running_pods:
                logger.warning(f"[WARNING] Pod {pod_name} not found on node {self.node_name}")
                return False
            
            pod_request = self.running_pods[pod_name]
            
            # 释放资源
            self.allocated.cpu = max(0, self.allocated.cpu - pod_request.cpu)
            self.allocated.memory = max(0, self.allocated.memory - pod_request.memory)
            self.allocated.network_in = max(0, self.allocated.network_in - pod_request.network_in)
            self.allocated.network_out = max(0, self.allocated.network_out - pod_request.network_out)
            self.allocated.gpu = max(0, self.allocated.gpu - pod_request.gpu)
            
            # 移除Pod记录
            del self.running_pods[pod_name]
            
            # 更新延迟
            self._update_latency()
            
            logger.info(f"[INFO] Pod {pod_name} released from {self.node_name}")
            return True
    
    def _check_resource_available(self, pod_request: PodResourceRequest) -> bool:
        """检查资源是否充足"""
        return (
            self.allocated.cpu + pod_request.cpu <= self.capacity.cpu and
            self.allocated.memory + pod_request.memory <= self.capacity.memory and
            self.allocated.network_in + pod_request.network_in <= self.capacity.network_in and
            self.allocated.network_out + pod_request.network_out <= self.capacity.network_out and
            pod_request.gpu * pod_request.gpu_memory <= (self.capacity.gpu - self.allocated.gpu)*self.capacity.gpu_memory
        )
    
    def _update_latency(self):
        """根据资源使用率动态更新延迟"""
        # 计算平均资源使用率
        avg_util = (
            self.get_cpu_utilization() +
            self.get_memory_utilization() +
            self.get_network_utilization() 
        ) / 3.0
        
        # 延迟随使用率增加（模拟网络拥塞）
        # 使用率50%以下：基础延迟
        # 使用率50-90%：线性增加
        # 使用率90%以上：指数增加
        if avg_util < 50:
            self.current_latency = self.capacity.latency_base
        elif avg_util < 90:
            self.current_latency = self.capacity.latency_base * (1 + (avg_util - 50) / 100)
        else:
            self.current_latency = self.capacity.latency_base * (1.4 + (avg_util - 90) / 10)
    
    # 资源利用率计算方法
    def get_cpu_utilization(self) -> float:
        if self.capacity.cpu == 0:
            return 0.0
        return (self.allocated.cpu / self.capacity.cpu) * 100.0
    
    def get_memory_utilization(self) -> float:
        """获取内存利用率(%)"""
        if self.capacity.memory == 0:
            return 0.0
        return (self.allocated.memory / self.capacity.memory) * 100.0
    
    def get_network_utilization(self) -> float:
        """获取网络平均利用率(%)"""
        in_util = (self.allocated.network_in / self.capacity.network_in * 100.0) if self.capacity.network_in > 0 else 0
        out_util = (self.allocated.network_out / self.capacity.network_out * 100.0) if self.capacity.network_out > 0 else 0
        return (in_util + out_util) / 2.0
      
    def get_gpu_utilization(self) -> float:
        """获取GPU利用率(%)"""
        if self.capacity.gpu == 0:
            return 0.0
        return (self.allocated.gpu / self.capacity.gpu) * 100.0
    
    def get_latency(self) -> float:
        """获取当前延迟(ms)"""
        return self.current_latency
    
    def get_metrics(self) -> Dict[str, float]:
        """
        获取节点8维指标（与monitor.py返回格式一致）
        
        Returns:
            Dict: 包含6个指标的字典
        """
        with self.lock:
            return {
                'cpu_usage': self.get_cpu_utilization(),
                'memory_usage': self.get_memory_utilization(),
                'network_in_usage': self.allocated.network_in / self.capacity.network_in * 100.0,  # 实际使用率(%)
                'network_out_usage': self.allocated.network_out / self.capacity.network_out * 100.0,  # 实际使用率(%)
                'gpu_usage': self.get_gpu_utilization(),
                'latency': self.get_latency()
            }
    
    def get_status(self) -> Dict:
        """获取节点详细状态（用于调试）"""
        with self.lock:
            return {
                'node_name': self.node_name,
                'capacity': {
                    'cpu': self.capacity.cpu,
                    'memory': self.capacity.memory,
                    'gpu': self.capacity.gpu
                },
                'allocated': {
                    'cpu': self.allocated.cpu,
                    'memory': self.allocated.memory,
                    'gpu': self.allocated.gpu
                },
                'utilization': {
                    'cpu': self.get_cpu_utilization(),
                    'memory': self.get_memory_utilization(),
                    'gpu': self.get_gpu_utilization()
                },
                'running_pods': list(self.running_pods.keys()),
                'pod_count': len(self.running_pods)
            }
