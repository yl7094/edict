#!/bin/bash
#===============================================================================
# AutoResearchClaw 一键部署脚本 for M1 Mac 16GB
# 版本：v2.0 | 日期：2026-04-08
# 特性：凭证永久存储 | llama.cpp 推理 | Colima 容器 | 内存优化
#===============================================================================

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# 配置变量
INSTALL_DIR="${HOME}/.autoresearchclaw"
MODEL_DIR="${INSTALL_DIR}/models"
LOG_DIR="${INSTALL_DIR}/logs"
CONFIG_DIR="${INSTALL_DIR}/config"
COLIMA_MEMORY=6
COLIMA_CPU=4
PYTHON_VERSION="3.11"

#-------------------------------------------------------------------------------
# 工具函数
#-------------------------------------------------------------------------------
log_info() { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }
log_step() { echo -e "\n${BLUE}=== $1 ===${NC}\n"; }

check_command() {
    if ! command -v "$1" &> /dev/null; then
        log_error "缺少命令：$1"
        return 1
    fi
}

#-------------------------------------------------------------------------------
# 1. 环境检查
#-------------------------------------------------------------------------------
check_environment() {
    log_step "步骤 1: 环境检查"
    
    # 检查 macOS 版本
    MACOS_VERSION=$(sw_vers -productVersion | cut -d. -f1)
    if [ "$MACOS_VERSION" -lt 14 ]; then
        log_error "需要 macOS 14 (Sonoma) 或更高版本"
        exit 1
    fi
    log_info "macOS 版本：$(sw_vers -productVersion) ✅"
    
    # 检查芯片架构
    ARCH=$(uname -m)
    if [ "$ARCH" != "arm64" ]; then
        log_warn "检测到非 ARM 架构，某些优化可能不适用"
    else
        log_info "Apple Silicon 芯片检测通过 ✅"
    fi
    
    # 检查内存
    TOTAL_MEM=$(sysctl -n hw.memsize | awk '{print int($1/1024/1024/1024)}')
    log_info "系统内存：${TOTAL_MEM}GB"
    if [ "$TOTAL_MEM" -lt 16 ]; then
        log_warn "内存小于 16GB，建议使用更小模型"
    fi
    
    # 检查必要工具
    for cmd in brew git curl; do
        check_command "$cmd" || {
            log_error "请先安装 $cmd"
            exit 1
        }
    done
    log_info "基础工具检查通过 ✅"
}

#-------------------------------------------------------------------------------
# 2. 安装依赖
#-------------------------------------------------------------------------------
install_dependencies() {
    log_step "步骤 2: 安装依赖"
    
    # 安装 Homebrew 包
    log_info "安装系统依赖..."
    brew install --quiet \
        python@${PYTHON_VERSION} \
        llama.cpp \
        colima \
        docker \
        docker-compose \
        jq \
        coreutils \
        2>/dev/null || true
    
    # 安装 Python 包管理器
    if ! command -v uv &> /dev/null; then
        log_info "安装 uv (Python 包管理器)..."
        curl -LsSf https://astral.sh/uv/install.sh | sh
        export PATH="$HOME/.local/bin:$PATH"
    fi
    
    # 创建 Python 虚拟环境
    log_info "创建 Python 环境..."
    mkdir -p "${INSTALL_DIR}"
    cd "${INSTALL_DIR}"
    uv venv --python ${PYTHON_VERSION} .venv
    source .venv/bin/activate
    
    # 安装 Python 依赖
    log_info "安装 Python 依赖..."
    uv pip install \
        keyring \
        requests \
        pyyaml \
        schedule \
        fastapi \
        uvicorn \
        httpx \
        pillow \
        matplotlib \
        seaborn \
        pandas \
        numpy \
        jinja2 \
        python-multipart \
        websockets \
        2>/dev/null
    
    log_info "依赖安装完成 ✅"
}

#-------------------------------------------------------------------------------
# 3. 配置凭证存储
#-------------------------------------------------------------------------------
setup_credentials() {
    log_step "步骤 3: 配置凭证存储"
    
    mkdir -p "${CONFIG_DIR}"
    
    # 创建凭证管理脚本
    cat > "${INSTALL_DIR}/credential_manager.py" << 'CRED_SCRIPT'
#!/usr/bin/env python3
"""
凭证管理器 - 使用 macOS Keychain 安全存储 API 凭证
"""
import keyring
import json
import sys
import os
from datetime import datetime, timedelta
from typing import Optional, Dict

SERVICE_NAME = "AutoResearchClaw"

class CredentialManager:
    """凭证管理类"""
    
    @staticmethod
    def store(service: str, account: str, credential: Dict) -> bool:
        """存储凭证到 Keychain"""
        try:
            credential['_updated'] = datetime.now().isoformat()
            keyring.set_password(
                f"{SERVICE_NAME}:{service}",
                account,
                json.dumps(credential)
            )
            print(f"✅ 凭证已存储：{service}/{account}")
            return True
        except Exception as e:
            print(f"❌ 存储失败：{e}")
            return False
    
    @staticmethod
    def get(service: str, account: str) -> Optional[Dict]:
        """从 Keychain 获取凭证"""
        try:
            data = keyring.get_password(f"{SERVICE_NAME}:{service}", account)
            if data:
                return json.loads(data)
            return None
        except Exception as e:
            print(f"❌ 获取失败：{e}")
            return None
    
    @staticmethod
    def delete(service: str, account: str) -> bool:
        """删除凭证"""
        try:
            keyring.delete_password(f"{SERVICE_NAME}:{service}", account)
            print(f"✅ 凭证已删除：{service}/{account}")
            return True
        except Exception as e:
            print(f"❌ 删除失败：{e}")
            return False
    
    @staticmethod
    def list_credentials() -> list:
        """列出所有凭证"""
        # macOS Keychain 不支持直接列出，返回已知服务
        known_services = ['deepseek', 'openai', 'claude', 'gateway']
        results = []
        for svc in known_services:
            cred = CredentialManager.get(svc, 'default')
            if cred:
                results.append({
                    'service': svc,
                    'account': 'default',
                    'updated': cred.get('_updated', 'unknown')
                })
        return results

def main():
    if len(sys.argv) < 2:
        print("用法：credential_manager.py <store|get|delete|list> [service] [account] [credential_json]")
        sys.exit(1)
    
    action = sys.argv[1]
    
    if action == 'list':
        creds = CredentialManager.list_credentials()
        print(json.dumps(creds, indent=2))
    
    elif action == 'store' and len(sys.argv) >= 5:
        service, account = sys.argv[2], sys.argv[3]
        try:
            credential = json.loads(sys.argv[4])
            CredentialManager.store(service, account, credential)
        except json.JSONDecodeError:
            print("❌ 凭证必须是有效的 JSON")
            sys.exit(1)
    
    elif action == 'get' and len(sys.argv) >= 4:
        service, account = sys.argv[2], sys.argv[3]
        cred = CredentialManager.get(service, account)
        if cred:
            print(json.dumps(cred, indent=2))
        else:
            print("❌ 未找到凭证")
            sys.exit(1)
    
    elif action == 'delete' and len(sys.argv) >= 4:
        service, account = sys.argv[2], sys.argv[3]
        CredentialManager.delete(service, account)
    
    else:
        print("❌ 参数不足")
        sys.exit(1)

if __name__ == '__main__':
    main()
CRED_SCRIPT

    chmod +x "${INSTALL_DIR}/credential_manager.py"
    log_info "凭证管理器创建完成 ✅"
    
    # 创建凭证初始化向导
    cat > "${INSTALL_DIR}/init_credentials.sh" << 'INIT_SCRIPT'
#!/bin/bash
echo "🔐 AutoResearchClaw 凭证初始化向导"
echo ""

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
CRED_MGR="${SCRIPT_DIR}/credential_manager.py"

# DeepSeek 凭证
read -p "输入 DeepSeek API Key (留空跳过): " DS_KEY
if [ -n "$DS_KEY" ]; then
    python3 "$CRED_MGR" store deepseek default "{\"api_key\": \"$DS_KEY\"}"
fi

# OpenAI 凭证
read -p "输入 OpenAI API Key (留空跳过): " OA_KEY
if [ -n "$OA_KEY" ]; then
    python3 "$CRED_MGR" store openai default "{\"api_key\": \"$OA_KEY\"}"
fi

# Gateway Token
read -p "输入 Gateway Token (留空使用默认): " GW_TOKEN
GW_TOKEN=${GW_TOKEN:-"researchclaw-gateway-2026"}
python3 "$CRED_MGR" store gateway default "{\"token\": \"$GW_TOKEN\"}"

echo ""
echo "✅ 凭证初始化完成"
echo "💡 使用 'python3 $CRED_MGR list' 查看已存储凭证"
INIT_SCRIPT

    chmod +x "${INSTALL_DIR}/init_credentials.sh"
    log_info "凭证初始化向导创建完成 ✅"
}

#-------------------------------------------------------------------------------
# 4. 下载量化模型
#-------------------------------------------------------------------------------
download_models() {
    log_step "步骤 4: 下载量化模型"
    
    mkdir -p "${MODEL_DIR}"
    
    # 推荐模型列表（适配 16GB 内存）
    declare -A MODELS=(
        ["llama-3.2-3b"]="bartowski/Llama-3.2-3B-Instruct-GGUF:Llama-3.2-3B-Instruct-Q4_K_M.gguf"
        ["qwen2.5-7b"]="bartowski/Qwen2.5-7B-Instruct-GGUF:Qwen2.5-7B-Instruct-Q4_K_M.gguf"
        ["phi-3-mini"]="microsoft/Phi-3-mini-4k-instruct-gguf:Phi-3-mini-4k-instruct-q4.gguf"
    )
    
    log_info "可用模型:"
    echo "  1. llama-3.2-3b  (~2.0GB) - 快速推理，适合日常任务"
    echo "  2. qwen2.5-7b    (~4.5GB) - 更强推理能力，推荐主力模型"
    echo "  3. phi-3-mini    (~2.3GB) - 微软小模型，代码能力强"
    echo ""
    
    read -p "选择要下载的模型 (输入编号，多个用空格分隔，默认：2): " MODEL_CHOICE
    MODEL_CHOICE=${MODEL_CHOICE:-"2"}
    
    for choice in $MODEL_CHOICE; do
        case $choice in
            1) MODEL_KEY="llama-3.2-3b" ;;
            2) MODEL_KEY="qwen2.5-7b" ;;
            3) MODEL_KEY="phi-3-mini" ;;
            *) log_warn "无效选择：$choice"; continue ;;
        esac
        
        MODEL_SPEC="${MODELS[$MODEL_KEY]}"
        log_info "下载模型：$MODEL_KEY"
        
        # 使用 llama.cpp 下载模型
        llama-cli -hf "$MODEL_SPEC" --print-model-info 2>/dev/null || {
            # 备用方案：使用 huggingface-cli
            if command -v huggingface-cli &> /dev/null; then
                REPO=$(echo "$MODEL_SPEC" | cut -d: -f1)
                FILE=$(echo "$MODEL_SPEC" | cut -d: -f2)
                huggingface-cli download "$REPO" "$FILE" --local-dir "${MODEL_DIR}"
            else
                log_warn "请手动下载模型到 ${MODEL_DIR}"
                log_warn "命令：llama-cli -hf $MODEL_SPEC"
            fi
        }
    done
    
    log_info "模型下载完成 ✅"
}

#-------------------------------------------------------------------------------
# 5. 配置 Colima
#-------------------------------------------------------------------------------
setup_colima() {
    log_step "步骤 5: 配置 Colima 容器运行时"
    
    # 停止现有 Colima
    colima stop 2>/dev/null || true
    
    # 启动 Colima
    log_info "启动 Colima (CPU: ${COLIMA_CPU}, 内存：${COLIMA_MEMORY}GB)..."
    colima start \
        --cpu ${COLIMA_CPU} \
        --memory ${COLIMA_MEMORY} \
        --disk 20 \
        --arch arm64 \
        --runtime docker \
        --verbose
    
    # 等待 Colima 就绪
    sleep 3
    
    # 验证
    if colima status | grep -q "Running"; then
        log_info "Colima 启动成功 ✅"
    else
        log_error "Colima 启动失败"
        exit 1
    fi
    
    # 创建 docker-compose 配置
    mkdir -p "${CONFIG_DIR}"
    cat > "${CONFIG_DIR}/docker-compose.yml" << 'COMPOSE_FILE'
version: '3.8'

services:
  # 科研 Agent 服务
  research-agent:
    image: python:3.11-slim
    platform: linux/arm64
    container_name: researchclaw-agent
    volumes:
      - ${INSTALL_DIR:-/tmp}:/app
      - ${MODEL_DIR:-/tmp/models}:/models
    working_dir: /app
    environment:
      - PYTHONUNBUFFERED=1
      - MODEL_PATH=/models
    command: tail -f /dev/null
    deploy:
      resources:
        limits:
          memory: 2G
    restart: unless-stopped

  # Web UI 服务
  web-ui:
    image: node:20-alpine
    platform: linux/arm64
    container_name: researchclaw-ui
    ports:
      - "3000:3000"
    volumes:
      - ${INSTALL_DIR:-/tmp}/ui:/app
    working_dir: /app
    command: tail -f /dev/null
    deploy:
      resources:
        limits:
          memory: 512M
    restart: unless-stopped

  # Redis 缓存（可选）
  redis:
    image: redis:7-alpine
    platform: linux/arm64
    container_name: researchclaw-redis
    ports:
      - "6379:6379"
    command: redis-server --maxmemory 256mb --maxmemory-policy allkeys-lru
    deploy:
      resources:
        limits:
          memory: 256M
    restart: unless-stopped
COMPOSE_FILE

    log_info "Docker Compose 配置创建完成 ✅"
}

#-------------------------------------------------------------------------------
# 6. 创建推理服务
#-------------------------------------------------------------------------------
create_inference_service() {
    log_step "步骤 6: 创建推理服务"
    
    cat > "${INSTALL_DIR}/inference_server.py" << 'INFERENCE_SCRIPT'
#!/usr/bin/env python3
"""
llama.cpp 推理服务 - OpenAI 兼容 API
适配 M1 Mac 16GB 内存优化
"""
import subprocess
import os
import sys
import json
import signal
from pathlib import Path
from typing import Optional

class InferenceServer:
    """推理服务器管理类"""
    
    def __init__(self, model_path: str, port: int = 8080):
        self.model_path = model_path
        self.port = port
        self.process: Optional[subprocess.Popen] = None
        
        # M1 优化参数
        self.n_gpu_layers = 99  # 全部层卸载到 GPU
        self.n_ctx = 4096       # 上下文长度
        self.n_batch = 512      # 批处理大小
        self.n_threads = 4      # CPU 线程数
        
    def start(self) -> bool:
        """启动推理服务"""
        if not os.path.exists(self.model_path):
            print(f"❌ 模型文件不存在：{self.model_path}")
            return False
        
        # 构建 llama-server 命令
        cmd = [
            "llama-server",
            "--model", self.model_path,
            "--port", str(self.port),
            "--n-gpu-layers", str(self.n_gpu_layers),
            "--ctx-size", str(self.n_ctx),
            "--batch-size", str(self.n_batch),
            "--threads", str(self.n_threads),
            "--host", "0.0.0.0",
            "--no-mmap",  # 避免内存映射问题
        ]
        
        print(f"🚀 启动推理服务：{self.model_path}")
        print(f"   端口：{self.port}, GPU 层：{self.n_gpu_layers}, 上下文：{self.n_ctx}")
        
        try:
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1
            )
            
            # 等待服务就绪
            import time
            import requests
            for _ in range(30):
                try:
                    resp = requests.get(f"http://localhost:{self.port}/health", timeout=1)
                    if resp.status_code == 200:
                        print(f"✅ 推理服务就绪：http://localhost:{self.port}")
                        return True
                except:
                    pass
                time.sleep(0.5)
                if self.process.poll() is not None:
                    break
            
            print("❌ 推理服务启动超时")
            return False
            
        except Exception as e:
            print(f"❌ 启动失败：{e}")
            return False
    
    def stop(self):
        """停止推理服务"""
        if self.process:
            self.process.terminate()
            self.process.wait(timeout=5)
            print("✅ 推理服务已停止")
    
    def get_status(self) -> dict:
        """获取服务状态"""
        import requests
        try:
            resp = requests.get(f"http://localhost:{self.port}/health", timeout=2)
            return {
                "status": "running" if resp.status_code == 200 else "error",
                "port": self.port,
                "model": os.path.basename(self.model_path)
            }
        except:
            return {"status": "stopped", "port": self.port}

def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True, help="模型路径")
    parser.add_argument("--port", type=int, default=8080, help="服务端口")
    parser.add_argument("--action", choices=["start", "stop", "status"], default="start")
    args = parser.parse_args()
    
    server = InferenceServer(args.model, args.port)
    
    if args.action == "start":
        success = server.start()
        if success:
            # 保持运行
            try:
                while True:
                    if server.process.poll() is not None:
                        break
                    import time
                    time.sleep(1)
            except KeyboardInterrupt:
                server.stop()
        sys.exit(0 if success else 1)
    
    elif args.action == "stop":
        server.stop()
    
    elif args.action == "status":
        status = server.get_status()
        print(json.dumps(status, indent=2))

if __name__ == "__main__":
    main()
INFERENCE_SCRIPT

    chmod +x "${INSTALL_DIR}/inference_server.py"
    log_info "推理服务创建完成 ✅"
}

#-------------------------------------------------------------------------------
# 7. 创建科研流程引擎
#-------------------------------------------------------------------------------
create_research_engine() {
    log_step "步骤 7: 创建科研流程引擎"
    
    cat > "${INSTALL_DIR}/research_engine.py" << 'ENGINE_SCRIPT'
#!/usr/bin/env python3
"""
AutoResearchClaw 科研流程引擎
基于三省六部制简化设计，适配 M1 Mac 16GB
"""
import json
import os
import sys
import time
import requests
from datetime import datetime
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict
from enum import Enum

# 添加路径
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)

from credential_manager import CredentialManager

class ResearchPhase(Enum):
    """科研阶段枚举"""
    PLANNING = "planning"
    LITERATURE = "literature"
    METHOD = "method"
    EXPERIMENT = "experiment"
    CODE = "code"
    PLOTTING = "plotting"
    PAPER = "paper"

@dataclass
class ResearchTask:
    """科研任务定义"""
    id: str
    topic: str
    phase: ResearchPhase
    status: str = "pending"
    result: Optional[str] = None
    created_at: str = ""
    updated_at: str = ""
    
    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()
        self.updated_at = datetime.now().isoformat()

class ResearchEngine:
    """科研引擎主类"""
    
    def __init__(self, inference_url: str = "http://localhost:8080/v1"):
        self.inference_url = inference_url
        self.tasks: Dict[str, ResearchTask] = {}
        self.credential_mgr = CredentialManager()
        
        # 内存优化配置
        self.max_context = 4096
        self.temperature = 0.7
        
    def _call_model(self, prompt: str, max_tokens: int = 1024) -> Optional[str]:
        """调用推理模型"""
        try:
            response = requests.post(
                f"{self.inference_url}/chat/completions",
                json={
                    "model": "local-model",
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": max_tokens,
                    "temperature": self.temperature,
                    "stream": False
                },
                timeout=120
            )
            if response.status_code == 200:
                return response.json()["choices"][0]["message"]["content"]
            else:
                print(f"❌ 模型调用失败：{response.status_code}")
                return None
        except Exception as e:
            print(f"❌ 模型调用异常：{e}")
            return None
    
    def _get_phase_prompt(self, phase: ResearchPhase, context: str) -> str:
        """生成各阶段提示词"""
        prompts = {
            ResearchPhase.PLANNING: f"""
作为科研规划专家，请为以下研究主题制定详细计划：
主题：{context}

请输出：
1. 研究背景与意义
2. 关键研究问题
3. 预期成果
4. 技术路线
""",
            ResearchPhase.LITERATURE: f"""
基于以下研究计划，请总结相关文献：
{context}

请输出：
1. 核心文献列表
2. 现有方法优缺点
3. 研究空白
""",
            ResearchPhase.METHOD: f"""
基于文献分析，设计创新方法：
{context}

请输出：
1. 方法概述
2. 关键公式
3. 算法流程
""",
            ResearchPhase.EXPERIMENT: f"""
为以下方法设计实验方案：
{context}

请输出：
1. 实验设置
2. 评估指标
3. 对比基线
""",
            ResearchPhase.CODE: f"""
生成以下实验的代码实现：
{context}

请输出 Python 代码，包含：
1. 数据加载
2. 模型实现
3. 训练循环
4. 评估函数
""",
            ResearchPhase.PLOTTING: f"""
为以下实验结果生成可视化代码：
{context}

请输出 Matplotlib/Seaborn 绘图代码
""",
            ResearchPhase.PAPER: f"""
基于以下研究成果撰写论文：
{context}

请输出论文草稿，包含：
1. 摘要
2. 引言
3. 方法
4. 实验
5. 结论
"""
        }
        return prompts.get(phase, context)
    
    def execute_phase(self, task_id: str, phase: ResearchPhase, context: str) -> Optional[str]:
        """执行单个科研阶段"""
        print(f"🔬 执行阶段：{phase.value}")
        
        prompt = self._get_phase_prompt(phase, context)
        result = self._call_model(prompt, max_tokens=2048)
        
        if result:
            print(f"✅ 阶段完成：{phase.value}")
            if task_id in self.tasks:
                self.tasks[task_id].phase = phase
                self.tasks[task_id].result = result
                self.tasks[task_id].updated_at = datetime.now().isoformat()
        else:
            print(f"❌ 阶段失败：{phase.value}")
        
        return result
    
    def run_pipeline(self, topic: str) -> Optional[Dict]:
        """运行完整科研流程"""
        task_id = f"task_{int(time.time())}"
        task = ResearchTask(id=task_id, topic=topic, phase=ResearchPhase.PLANNING)
        self.tasks[task_id] = task
        
        print(f"\n{'='*60}")
        print(f"🚀 启动科研任务：{topic}")
        print(f"{'='*60}\n")
        
        context = topic
        phases = [
            ResearchPhase.PLANNING,
            ResearchPhase.LITERATURE,
            ResearchPhase.METHOD,
            ResearchPhase.EXPERIMENT,
            ResearchPhase.CODE,
            ResearchPhase.PLOTTING,
            ResearchPhase.PAPER
        ]
        
        results = {}
        for phase in phases:
            result = self.execute_phase(task_id, phase, context)
            if result:
                results[phase.value] = result
                context = f"{context}\n\n{phase.value}结果:\n{result[:500]}..."  # 截断避免内存溢出
            else:
                print(f"⚠️  阶段 {phase.value} 失败，继续下一阶段")
        
        task.status = "completed"
        task.updated_at = datetime.now().isoformat()
        
        # 保存结果
        self._save_results(task_id, results)
        
        print(f"\n{'='*60}")
        print(f"✅ 科研任务完成：{task_id}")
        print(f"{'='*60}\n")
        
        return results
    
    def _save_results(self, task_id: str, results: Dict):
        """保存科研结果"""
        output_dir = os.path.join(SCRIPT_DIR, "results")
        os.makedirs(output_dir, exist_ok=True)
        
        output_file = os.path.join(output_dir, f"{task_id}.json")
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump({
                "task_id": task_id,
                "results": results,
                "timestamp": datetime.now().isoformat()
            }, f, indent=2, ensure_ascii=False)
        
        print(f"💾 结果已保存：{output_file}")

def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--topic", required=True, help="研究主题")
    parser.add_argument("--inference-url", default="http://localhost:8080/v1", help="推理服务 URL")
    args = parser.parse_args()
    
    engine = ResearchEngine(args.inference_url)
    results = engine.run_pipeline(args.topic)
    
    if results:
        print("\n📋 科研结果摘要:")
        for phase, result in results.items():
            print(f"\n--- {phase} ---")
            print(result[:200] + "..." if len(result) > 200 else result)

if __name__ == "__main__":
    main()
ENGINE_SCRIPT

    chmod +x "${INSTALL_DIR}/research_engine.py"
    log_info "科研流程引擎创建完成 ✅"
}

#-------------------------------------------------------------------------------
# 8. 创建启动脚本
#-------------------------------------------------------------------------------
create_launcher() {
    log_step "步骤 8: 创建启动脚本"
    
    cat > "${INSTALL_DIR}/start.sh" << 'START_SCRIPT'
#!/bin/bash
#===============================================================================
# AutoResearchClaw 启动脚本
#===============================================================================

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
source "${SCRIPT_DIR}/.venv/bin/activate" 2>/dev/null || true

MODEL_DIR="${SCRIPT_DIR}/models"
LOG_DIR="${SCRIPT_DIR}/logs"
mkdir -p "$LOG_DIR"

show_menu() {
    echo ""
    echo "🔬 AutoResearchClaw 科研系统"
    echo "=============================="
    echo "1. 启动推理服务"
    echo "2. 启动科研流程"
    echo "3. 查看系统状态"
    echo "4. 管理凭证"
    echo "5. 停止所有服务"
    echo "0. 退出"
    echo ""
}

start_inference() {
    echo "📦 可用模型:"
    ls -1 "$MODEL_DIR"/*.gguf 2>/dev/null | while read model; do
        size=$(du -h "$model" | cut -f1)
        echo "  - $(basename "$model") ($size)"
    done
    echo ""
    
    read -p "输入模型文件名：" MODEL_FILE
    MODEL_PATH="${MODEL_DIR}/${MODEL_FILE}"
    
    if [ ! -f "$MODEL_PATH" ]; then
        echo "❌ 模型文件不存在"
        return
    fi
    
    echo "🚀 启动推理服务..."
    python3 "${SCRIPT_DIR}/inference_server.py" \
        --model "$MODEL_PATH" \
        --port 8080 &
    
    echo $! > "${LOG_DIR}/inference.pid"
    echo "✅ 推理服务启动中..."
}

start_research() {
    read -p "输入研究主题：" TOPIC
    if [ -z "$TOPIC" ]; then
        echo "❌ 主题不能为空"
        return
    fi
    
    echo "🔬 启动科研流程..."
    python3 "${SCRIPT_DIR}/research_engine.py" --topic "$TOPIC"
}

show_status() {
    echo "📊 系统状态:"
    echo ""
    
    # 推理服务状态
    if [ -f "${LOG_DIR}/inference.pid" ] && kill -0 $(cat "${LOG_DIR}/inference.pid") 2>/dev/null; then
        echo "  ✅ 推理服务：运行中"
        curl -s http://localhost:8080/health 2>/dev/null | jq -r '.status // "unknown"' || echo "unknown"
    else
        echo "  ❌ 推理服务：未运行"
    fi
    
    # Colima 状态
    if colima status 2>/dev/null | grep -q "Running"; then
        echo "  ✅ Colima: 运行中"
    else
        echo "  ❌ Colima: 未运行"
    fi
    
    # 内存使用
    echo ""
    echo "  💾 内存使用:"
    memory_pressure=$(vm_stat | grep "Pages free" | awk '{print $3}')
    echo "     系统可用内存：${memory_pressure}"
    
    # 凭证状态
    echo ""
    echo "  🔐 凭证状态:"
    python3 "${SCRIPT_DIR}/credential_manager.py" list 2>/dev/null || echo "     无法读取凭证"
}

manage_credentials() {
    "${SCRIPT_DIR}/init_credentials.sh"
}

stop_all() {
    echo "🛑 停止所有服务..."
    
    if [ -f "${LOG_DIR}/inference.pid" ]; then
        kill $(cat "${LOG_DIR}/inference.pid") 2>/dev/null || true
        rm -f "${LOG_DIR}/inference.pid"
        echo "  ✅ 推理服务已停止"
    fi
    
    colima stop 2>/dev/null || true
    echo "  ✅ Colima 已停止"
}

# 主循环
while true; do
    show_menu
    read -p "选择操作：" CHOICE
    
    case $CHOICE in
        1) start_inference ;;
        2) start_research ;;
        3) show_status ;;
        4) manage_credentials ;;
        5) stop_all ;;
        0) echo "👋 再见!"; exit 0 ;;
        *) echo "❌ 无效选择" ;;
    esac
done
START_SCRIPT

    chmod +x "${INSTALL_DIR}/start.sh"
    log_info "启动脚本创建完成 ✅"
}

#-------------------------------------------------------------------------------
# 9. 创建卸载脚本
#-------------------------------------------------------------------------------
create_uninstaller() {
    cat > "${INSTALL_DIR}/uninstall.sh" << 'UNINSTALL_SCRIPT'
#!/bin/bash
echo "⚠️  即将卸载 AutoResearchClaw"
read -p "确认卸载？(y/N): " CONFIRM

if [ "$CONFIRM" = "y" ] || [ "$CONFIRM" = "Y" ]; then
    SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
    
    # 停止服务
    "${SCRIPT_DIR}/start.sh" 5 2>/dev/null || true
    
    # 删除安装目录
    rm -rf "$SCRIPT_DIR"
    
    # 停止 Colima
    colima stop 2>/dev/null || true
    
    echo "✅ 卸载完成"
else
    echo "❌ 取消卸载"
fi
UNINSTALL_SCRIPT

    chmod +x "${INSTALL_DIR}/uninstall.sh"
}

#-------------------------------------------------------------------------------
# 主流程
#-------------------------------------------------------------------------------
main() {
    echo ""
    echo "╔════════════════════════════════════════════════════════════════╗"
    echo "║     AutoResearchClaw 一键部署 for M1 Mac 16GB                 ║"
    echo "║     版本：v2.0 | 凭证永久存储 | llama.cpp 推理 | 内存优化      ║"
    echo "╚════════════════════════════════════════════════════════════════╝"
    echo ""
    
    check_environment
    install_dependencies
    setup_credentials
    download_models
    setup_colima
    create_inference_service
    create_research_engine
    create_launcher
    create_uninstaller
    
    log_step "部署完成!"
    
    echo ""
    echo "╔════════════════════════════════════════════════════════════════╗"
    echo "║  🎉 AutoResearchClaw 部署成功!                                ║"
    echo "╠════════════════════════════════════════════════════════════════╣"
    echo "║  安装目录：${INSTALL_DIR}                           ║"
    echo "║                                                                ║"
    echo "║  🚀 快速开始：                                                  ║"
    echo "║     cd ${INSTALL_DIR}                              ║"
    echo "║     ./init_credentials.sh    # 初始化 API 凭证                   ║"
    echo "║     ./start.sh               # 启动系统                        ║"
    echo "║                                                                ║"
    echo "║  📚 文档：                                                      ║"
    echo "║     - 推理服务：inference_server.py                           ║"
    echo "║     - 科研引擎：research_engine.py                            ║"
    echo "║     - 凭证管理：credential_manager.py                         ║"
    echo "║                                                                ║"
    echo "║  💡 提示：                                                      ║"
    echo "║     - 使用 Qwen2.5-7B-Q4 作为主力模型 (~4.5GB)                ║"
    echo "║     - 系统总内存占用 < 12GB，预留 4GB 给 macOS                   ║"
    echo "║     - 凭证安全存储在 macOS Keychain                           ║"
    echo "╚════════════════════════════════════════════════════════════════╝"
    echo ""
}

# 执行主流程
main "$@"
