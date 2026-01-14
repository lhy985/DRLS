import psutil
import queue
import time
import threading
from prettytable import PrettyTable
from flask import Flask, jsonify
from waitress import serve
app = Flask(__name__)

try:
    import pynvml
    GPU_AVAILABLE = True
except ImportError:
    GPU_AVAILABLE = False
    print("[WARNING] pynvml not found. GPU monitoring will be disabled.")

#配置参数
avgtime = 10  # 计算平均值的时间段，单位为秒
QUEUE_SIZE = 10  # 队列最大长度

# 网络监控专用变量
net_last_in = 0.0
net_last_out = 0.0
net_last_time = 0.0

# IO监控专用变量
io_last_in = 0.0
io_last_out = 0.0
io_last_time = 0.0

cpu_q = queue.Queue(maxsize = QUEUE_SIZE)
mem_q = queue.Queue(maxsize = QUEUE_SIZE)
net_q = queue.Queue(maxsize = QUEUE_SIZE)
io_q = queue.Queue(maxsize =  QUEUE_SIZE)


# GPU监控队列和变量
if GPU_AVAILABLE:
    try:
        pynvml.nvmlInit()
        GPU_DEVICE_COUNT = pynvml.nvmlDeviceGetCount()
        gpu_util_q = [queue.Queue(maxsize=QUEUE_SIZE) for _ in range(GPU_DEVICE_COUNT)]
        gpu_mem_q = [queue.Queue(maxsize=QUEUE_SIZE) for _ in range(GPU_DEVICE_COUNT)]
    except Exception as e:
        GPU_AVAILABLE = False
        print(f"[WARNING] Failed to initialize NVML: {e}")

# GPU监控函数
def getGpuInfo():
    if not GPU_AVAILABLE:
        return []
    
    gpu_info = []
    try:
        for i in range(GPU_DEVICE_COUNT):
            handle = pynvml.nvmlDeviceGetHandleByIndex(i)
            
            # 获取GPU利用率
            util = pynvml.nvmlDeviceGetUtilizationRates(handle)
            gpu_util = util.gpu  # GPU利用率百分比
            
            # 获取显存信息
            mem_info = pynvml.nvmlDeviceGetMemoryInfo(handle)
            mem_util = mem_info.used / mem_info.total * 100 if mem_info.total > 0 else 0  # 显存利用率百分比

            gpu_info.append({
                'util': gpu_util,
                'mem_util': mem_util,
            })
    except Exception as e:
        print(f"[ERROR] Failed to get GPU info: {e}")
        return []
    
    return gpu_info

def gpuQueue():
    if not GPU_AVAILABLE:
        return
    
    while True:
        gpu_info = getGpuInfo()
        if gpu_info:
            for i, info in enumerate(gpu_info):
                # 处理GPU利用率队列
                if gpu_util_q[i].full():
                    gpu_util_q[i].get()
                gpu_util_q[i].put(info['util'])
                
                # 处理显存利用率队列
                if gpu_mem_q[i].full():
                    gpu_mem_q[i].get()
                gpu_mem_q[i].put(info['mem_util'])
        time.sleep(1)
def getGpuState(num):
    if not GPU_AVAILABLE:
        return [], [], []
    
    gpu_utils = []
    gpu_mems = []
    
    for i in range(GPU_DEVICE_COUNT):
        # GPU利用率
        util_list = list(gpu_util_q[i].queue)[-1 * num:]
        if util_list:
            util_avg = float('%.2f' % (sum(util_list) / len(util_list)))
        else:
            util_avg = 0.0
        gpu_utils.append(util_avg)
        
        # 显存利用率
        mem_list = list(gpu_mem_q[i].queue)[-1 * num:]
        if mem_list:
            mem_avg = float('%.2f' % (sum(mem_list) / len(mem_list)))
        else:
            mem_avg = 0.0
        gpu_mems.append(mem_avg)     

    return gpu_utils, gpu_mems

class MonitorThread(threading.Thread):
    def __init__(self, name, func):
        threading.Thread.__init__(self)
        self.name = name
        self.func = func
    def run(self):
        print('[INFO] Start the {} thread...'.format(self.name))
        self.func()
        print('[INFO] Exit the {} thread!'.format(self.name))

#获取CPU使用率（前1s平均利用率）
def getCpuUsage():
    return psutil.cpu_percent(interval=1)
def cpuQueue():
    global cpu_q
    while True:
        if cpu_q.full():
            cpu_q.get()
        cpu_q.put(getCpuUsage())
        time.sleep(1)
def getCpuState(num):
    global cpu_q
    state_list = list(cpu_q.queue)[-1 * num:]
    cpu_state = float('%.2f' % (sum(state_list) / len(state_list)))
    return cpu_state

#获取内存使用率（前1s平均利用率）
def getMemUsage():
    return psutil.virtual_memory().percent
def memQueue():
    global mem_q
    while True:
        if mem_q.full():
            mem_q.get()
        mem_q.put(getMemUsage())
        time.sleep(1)
def getMemState(num):
    global mem_q
    state_list = list(mem_q.queue)[-1 * num:]
    mem_state = float('%.2f' % (sum(state_list) / len(state_list)))
    return mem_state
#获取网络使用率
def getNetUsage():
    global net_last_in, net_last_out, net_last_time
    net_io = psutil.net_io_counters()
    current_in = net_io.bytes_recv
    current_out = net_io.bytes_sent
    current_time = time.time()
    if net_last_time == 0.0:
        net_last_in = current_in
        net_last_out = current_out
        net_last_time = current_time
        return 0.0, 0.0
    else:
        in_rate = (current_in - net_last_in) * 8 / (current_time - net_last_time) / 1024  # kbps
        out_rate = (current_out - net_last_out) * 8 / (current_time - net_last_time) / 1024  # kbps
        net_last_in = current_in
        net_last_out = current_out
        net_last_time = current_time
        return in_rate, out_rate
def netQueue():
    global net_q
    while True:
        if net_q.full():
            net_q.get()
        recv, tran = getNetUsage()
        net_q.put([recv, tran])
        time.sleep(1)
def getNetState(num):
    global net_q
    state_list = list(net_q.queue)[-1 * num:]
    in_states = []
    out_states = []
    for s in state_list:
        in_states.append(s[0])
        out_states.append(s[1])
    in_state = float('%.2f' % (sum(in_states) / len(in_states)))
    out_state = float('%.2f' % (sum(out_states) / len(out_states)))
    return in_state, out_state

#获取IO使用率
def getIORate():
    global io_last_in, io_last_out,io_last_time
    io_io = psutil.disk_io_counters()
    current_in = io_io.read_bytes
    current_out = io_io.write_bytes
    current_time = time.time()
    if io_last_time == 0.0:
        io_last_in = current_in
        io_last_out = current_out
        io_last_time = current_time
        return 0, 0
    else:
        in_rate = (current_in - io_last_in) * 8 / (current_time - io_last_time) / 1024  # kbps
        out_rate = (current_out - io_last_out) * 8 / (current_time - io_last_time) / 1024  # kbps
        io_last_in = current_in
        io_last_out = current_out
        io_last_time = current_time
        return in_rate, out_rate
def ioQueue():
    global io_q
    while True:
        if io_q.full():
            io_q.get()
        read, write = getIORate()
        io_q.put([read, write])
        time.sleep(1)
def getIOState(num):
    global io_q
    state_list = list(io_q.queue)[-1 * num:]
    in_states = []
    out_states = []
    for s in state_list:
        in_states.append(s[0])
        out_states.append(s[1])
    in_state = float('%.2f' % (sum(in_states) / len(in_states)))
    out_state = float('%.2f' % (sum(out_states) / len(out_states)))
    return in_state, out_state

@app.route('/metrics', methods=['GET'])
def getState():
    '''
    获取当前系统资源状态
    :return: cpu_state, mem_state, in_state, out_state, read_state, write_state, gpu_utils, gpu_mems
    '''
    cpu_state = getCpuState(avgtime)
    mem_state = getMemState(avgtime)
    in_state, out_state = getNetState(avgtime)
    read_state, write_state = getIOState(avgtime)
    # gpu_utils, gpu_mems = getGpuState(avgtime)  
    table = PrettyTable(["CPU Usage", "Memory Usage", "Traffic In", "Traffic Out", "Read Rate", "Write Rate"])
    table.add_row(["{}%".format(cpu_state), "{}%".format(mem_state), "{}KB/s".format(in_state), "{}KB/s".format(out_state), "{}KB/s".format(read_state), "{}KB/s".format(write_state)])
    print(table)
    return jsonify({
        'cpu_usage': cpu_state,
        'memory_usage': mem_state,
        'network_in': in_state,
        'network_out': out_state,
        'disk_read': read_state,
        'disk_write': write_state
        # 'gpu_usage': gpu_utils,
        # 'gpu_mem': gpu_mems
    })

def monitorInit():
    print('[INFO] Waiting for monitor initialization...')
    global cpu_q
    while(cpu_q.qsize() < avgtime or mem_q.qsize() < avgtime or net_q.qsize() < avgtime or io_q.qsize() < avgtime):
        time.sleep(1)
    print('[INFO] Monitor initialize over!')
    return


if __name__ == '__main__':
    cpuThread = MonitorThread("CPU-Monitor", cpuQueue)
    memThread = MonitorThread("MEM-Monitor", memQueue)
    netThread = MonitorThread("NET-Monitor", netQueue)
    ioThread = MonitorThread("IO-Monitor", ioQueue)
    # 添加GPU监控线程（如果GPU可用）
    # if GPU_AVAILABLE:
    #     gpuThread = MonitorThread("GPU-Monitor", gpuQueue)
    #     gpuThread.daemon = True
    #     gpuThread.start()

    # 设置为守护线程，确保程序能正常退出
    cpuThread.daemon = True
    memThread.daemon = True
    netThread.daemon = True
    ioThread.daemon = True

    cpuThread.start()
    memThread.start()
    netThread.start()
    ioThread.start()
   
    monitorInit()

    print("Starting server on port 5000...")
    serve(app, host='0.0.0.0', port=5000)