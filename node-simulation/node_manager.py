"""
节点管理器：管理多个模拟节点
提供统一的接口进行Pod调度和资源查询
"""
import logging
from typing import Dict, List, Optional
from node import SimulatedNode, ResourceCapacity, PodResourceRequest

logger = logging.getLogger(__name__)

class NodeManager:
    """
    节点管理器类
    负责管理集群中的所有模拟节点
    """
    
    def __init__(self):
        """初始化节点管理器"""
        self.nodes: Dict[str, SimulatedNode] = {}
        self.pod_to_node: Dict[str, str] = {}  # 记录Pod调度到哪个节点
    
    def add_node(self, node_name: str, capacity: ResourceCapacity) -> SimulatedNode:
        """
        添加节点到集群
        
        Args:
            node_name: 节点名称
            capacity: 节点资源容量
            
        Returns:
            SimulatedNode: 创建的节点对象
        """
        node = SimulatedNode(node_name, capacity)
        self.nodes[node_name] = node
        logger.info(f"[INFO] Node {node_name} added to cluster")
        return node
    
    def schedule_pod(self, pod_name: str, pod_request: PodResourceRequest, 
                    target_node: Optional[str] = None) -> Optional[str]:
        """
        调度Pod到节点
        
        Args:
            pod_name: Pod名称
            pod_request: Pod资源需求
            target_node: 目标节点名称（如果指定，则尝试调度到该节点）
            
        Returns:
            Optional[str]: 调度成功的节点名称，失败返回None
        """
        # 如果指定了目标节点，优先尝试
        if target_node and target_node in self.nodes:
            if self.nodes[target_node].allocate_pod(pod_name, pod_request):
                self.pod_to_node[pod_name] = target_node
                return target_node
        
        # 否则尝试所有节点（简单策略：找到第一个能容纳的节点）
        for node_name, node in self.nodes.items():
            if node.allocate_pod(pod_name, pod_request):
                self.pod_to_node[pod_name] = node_name
                return node_name
        
        logger.warning(f"[WARNING] Failed to schedule pod {pod_name} to any node")
        return None
    
    def remove_pod(self, pod_name: str) -> bool:
        """
        从集群中移除Pod
        
        Args:
            pod_name: Pod名称
            
        Returns:
            bool: 是否成功移除
        """
        if pod_name not in self.pod_to_node:
            logger.warning(f"[WARNING] Pod {pod_name} not found in cluster")
            return False
        
        node_name = self.pod_to_node[pod_name]
        if node_name in self.nodes:
            success = self.nodes[node_name].release_pod(pod_name)
            if success:
                del self.pod_to_node[pod_name]
            return success
        return False
    
    def get_node_metrics(self, node_name: str) -> Optional[Dict[str, float]]:
        """
        获取节点指标
        
        Args:
            node_name: 节点名称
            
        Returns:
            Optional[Dict]: 节点指标字典，节点不存在返回None
        """
        if node_name in self.nodes:
            return self.nodes[node_name].get_metrics()
        return None
    
    def get_all_nodes_metrics(self) -> Dict[str, Dict[str, float]]:
        """
        获取所有节点的指标
        
        Returns:
            Dict: {node_name: metrics_dict}
        """
        return {name: node.get_metrics() for name, node in self.nodes.items()}
    
    def get_node_status(self, node_name: str) -> Optional[Dict]:
        """获取节点详细状态"""
        if node_name in self.nodes:
            return self.nodes[node_name].get_status()
        return None
    
    def list_nodes(self) -> List[str]:
        """列出所有节点名称"""
        return list(self.nodes.keys())
