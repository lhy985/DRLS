"""
模拟监控服务：提供与真实monitor.py兼容的HTTP接口
使用模拟节点替代真实节点，降低实验成本
"""
import sys
import os
import logging
from flask import Flask, jsonify, request
from waitress import serve
import config
from node_manager import NodeManager
from node import ResourceCapacity




logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# 全局节点管理器
node_manager = NodeManager()

def initialize_simulated_cluster():
    """
    初始化模拟集群
    根据config.py中的节点配置创建模拟节点
    """
    NODES_CONFIG = config.NODE_CAPACITIES

    # 创建节点
    node_name_to_port = {}  # 记录节点名称到端口的映射
    for node_name, node_capacity in NODES_CONFIG.items():
        node_manager.add_node(node_name, node_capacity)
        logger.info(f"[INFO] Initialized simulated node: {node_name}")
    
 
@app.route('/metrics', methods=['GET'])
def get_metrics():
    """
    获取所有节点的指标
    返回格式: {node_name: {metrics_dict}, ...}
    """
    all_metrics = node_manager.get_all_nodes_metrics()
    if all_metrics:
        return jsonify(all_metrics)
    else:
        return jsonify({'error': 'No nodes available'}), 404

@app.route('/health', methods=['GET'])
def health():
    """健康检查接口"""
    return jsonify({'status': 'healthy', 'mode': 'simulated'})

@app.route('/nodes', methods=['GET'])
def list_nodes():
    """列出所有节点"""
    return jsonify({
        'nodes': node_manager.list_nodes(),
        'count': len(node_manager.list_nodes())
    })

@app.route('/node/<node_name>/status', methods=['GET'])
def get_node_status(node_name):
    """获取节点详细状态"""
    status = node_manager.get_node_status(node_name)
    if status:
        return jsonify(status)
    return jsonify({'error': f'Node {node_name} not found'}), 404

@app.route('/schedule', methods=['POST'])
def schedule_pod():
    """
    调度Pod到节点（用于测试）
    """
    from node import PodResourceRequest
    
    data = request.json
    pod_name = data.get('pod_name')
    target_node = data.get('target_node')  # 可选
    pod_request = PodResourceRequest(**data.get('resources', {}))
    
    node_name = node_manager.schedule_pod(pod_name, pod_request, target_node)
    if node_name:
        return jsonify({'success': True, 'node': node_name})
    return jsonify({'success': False, 'error': 'No available node'}), 400

if __name__ == '__main__':
    # 初始化模拟集群
    initialize_simulated_cluster()
    
    logger.info("Starting Simulated Monitor Service on port 5000...")
    logger.info(f"Simulated nodes: {node_manager.list_nodes()}")
    
    serve(app, host='0.0.0.0', port=5000)
