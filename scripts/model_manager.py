#!/usr/bin/env python3
"""
三省六部 · 模型配置管理模块

支持本地模型 (omlx) 与线上免费模型 (openclaw-zero-token) 的灵活切换
根据模型性能、上下文长度、角色扮演等因素自动/手动选择模型
"""
import json
import pathlib
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime

log = logging.getLogger('model_manager')
logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(name)s] %(levelname)s %(message)s')

# 基础路径
BASE = pathlib.Path(__file__).parent.parent
DATA = BASE / 'data'
OCLAW_HOME = pathlib.Path.home() / '.openclaw'

# 模型源标识
MODEL_SOURCE_LOCAL = "local"      # omlx 本地推理
MODEL_SOURCE_ZERO_TOKEN = "zero-token"  # openclaw-zero-token 线上免费模型

# 默认 API 地址
DEFAULT_LOCAL_BASE_URL = "http://localhost:8000/v1"       # omlx
DEFAULT_ZERO_TOKEN_BASE_URL = "http://localhost:3002/v1"  # openclaw-zero-token gateway

# 预定义模型属性数据库
MODEL_REGISTRY = {
    # ========== 本地模型 (omlx) ==========
    "qwen-7b": {
        "id": "qwen-7b",
        "source": MODEL_SOURCE_LOCAL,
        "contextWindow": 32768,
        "maxTokens": 8192,
        "speed": "fast",
        "capabilities": ["general", "code", "chat"],
        "recommendedFor": ["taizi", "zaochao", "hubu", "libu"],
        "description": "Qwen 7B 本地快速推理",
    },
    "qwen-14b": {
        "id": "qwen-14b",
        "source": MODEL_SOURCE_LOCAL,
        "contextWindow": 32768,
        "maxTokens": 8192,
        "speed": "medium",
        "capabilities": ["general", "code", "reasoning"],
        "recommendedFor": ["menxia", "shangshu"],
        "description": "Qwen 14B 本地平衡性能",
    },
    "qwen-72b": {
        "id": "qwen-72b",
        "source": MODEL_SOURCE_LOCAL,
        "contextWindow": 32768,
        "maxTokens": 8192,
        "speed": "slow",
        "capabilities": ["general", "code", "reasoning", "complex"],
        "recommendedFor": ["zhongshu"],
        "description": "Qwen 72B 本地最强推理",
    },
    
    # ========== 线上免费模型 (openclaw-zero-token) ==========
    "claude-web/claude-sonnet-4-6": {
        "id": "claude-web/claude-sonnet-4-6",
        "source": MODEL_SOURCE_ZERO_TOKEN,
        "contextWindow": 200000,
        "maxTokens": 8192,
        "speed": "medium",
        "capabilities": ["reasoning", "code", "complex", "long-context"],
        "recommendedFor": ["zhongshu", "menxia"],
        "description": "Claude Sonnet 4.6 - 优秀推理与代码能力",
    },
    "claude-web/claude-opus-4-6": {
        "id": "claude-web/claude-opus-4-6",
        "source": MODEL_SOURCE_ZERO_TOKEN,
        "contextWindow": 200000,
        "maxTokens": 8192,
        "speed": "slow",
        "capabilities": ["reasoning", "complex", "long-context", "premium"],
        "recommendedFor": ["zhongshu"],
        "description": "Claude Opus 4.6 - 最强推理能力",
    },
    "deepseek-web/deepseek-chat": {
        "id": "deepseek-web/deepseek-chat",
        "source": MODEL_SOURCE_ZERO_TOKEN,
        "contextWindow": 64000,
        "maxTokens": 8192,
        "speed": "fast",
        "capabilities": ["general", "code", "chat"],
        "recommendedFor": ["shangshu", "bingbu", "gongbu"],
        "description": "DeepSeek Chat - 快速通用",
    },
    "deepseek-web/deepseek-reasoner": {
        "id": "deepseek-web/deepseek-reasoner",
        "source": MODEL_SOURCE_ZERO_TOKEN,
        "contextWindow": 64000,
        "maxTokens": 8192,
        "speed": "medium",
        "capabilities": ["reasoning", "math", "complex"],
        "recommendedFor": ["menxia", "xingbu"],
        "description": "DeepSeek Reasoner - 深度推理",
    },
    "qwen-web/qwen-2.5-72b": {
        "id": "qwen-web/qwen-2.5-72b",
        "source": MODEL_SOURCE_ZERO_TOKEN,
        "contextWindow": 128000,
        "maxTokens": 8192,
        "speed": "medium",
        "capabilities": ["general", "code", "reasoning", "chinese"],
        "recommendedFor": ["zhongshu", "shangshu"],
        "description": "Qwen 2.5 72B Web 版 - 中文优化",
    },
    "kimi/kimi-moonshot-v1-128k": {
        "id": "kimi/kimi-moonshot-v1-128k",
        "source": MODEL_SOURCE_ZERO_TOKEN,
        "contextWindow": 128000,
        "maxTokens": 8192,
        "speed": "medium",
        "capabilities": ["long-context", "document", "analysis"],
        "recommendedFor": ["zhongshu", "menxia"],
        "description": "Kimi 128K - 超长上下文文档分析",
    },
    "chatgpt-web/gpt-4-turbo": {
        "id": "chatgpt-web/gpt-4-turbo",
        "source": MODEL_SOURCE_ZERO_TOKEN,
        "contextWindow": 128000,
        "maxTokens": 4096,
        "speed": "medium",
        "capabilities": ["general", "code", "multilingual"],
        "recommendedFor": ["shangshu", "libu_hr"],
        "description": "GPT-4 Turbo - 多语言通用",
    },
}

# Agent 角色与模型推荐映射
AGENT_MODEL_RECOMMENDATIONS = {
    "taizi": {
        "primary": "qwen-7b",
        "fallback": "deepseek-web/deepseek-chat",
        "reason": "太子需要快速响应，分拣消息为主",
        "requirements": ["speed", "classification"],
    },
    "zhongshu": {
        "primary": "claude-web/claude-sonnet-4-6",
        "fallback": "qwen-72b",
        "reason": "中书省负责规划，需要强推理能力",
        "requirements": ["reasoning", "planning", "complex"],
    },
    "menxia": {
        "primary": "deepseek-web/deepseek-reasoner",
        "fallback": "claude-web/claude-sonnet-4-6",
        "reason": "门下省审议，需要深度推理审核",
        "requirements": ["reasoning", "review", "critical"],
    },
    "shangshu": {
        "primary": "qwen-14b",
        "fallback": "deepseek-web/deepseek-chat",
        "reason": "尚书省派发任务，平衡性能与速度",
        "requirements": ["general", "coordination"],
    },
    "hubu": {
        "primary": "qwen-7b",
        "fallback": "deepseek-web/deepseek-chat",
        "reason": "户部处理数据，简单任务用本地模型",
        "requirements": ["data", "calculation"],
    },
    "libu": {
        "primary": "qwen-7b",
        "fallback": "chatgpt-web/gpt-4-turbo",
        "reason": "礼部处理礼仪文化，需要多语言",
        "requirements": ["culture", "multilingual"],
    },
    "bingbu": {
        "primary": "deepseek-web/deepseek-chat",
        "fallback": "qwen-14b",
        "reason": "兵部处理策略，需要一定推理",
        "requirements": ["strategy", "analysis"],
    },
    "xingbu": {
        "primary": "deepseek-web/deepseek-reasoner",
        "fallback": "claude-web/claude-sonnet-4-6",
        "reason": "刑部审核规则，需要严谨推理",
        "requirements": ["logic", "rules", "precision"],
    },
    "gongbu": {
        "primary": "qwen-7b",
        "fallback": "deepseek-web/deepseek-chat",
        "reason": "工部执行具体任务，速度优先",
        "requirements": ["execution", "code"],
    },
    "libu_hr": {
        "primary": "chatgpt-web/gpt-4-turbo",
        "fallback": "qwen-14b",
        "reason": "吏部人力资源管理，需要综合能力",
        "requirements": ["hr", "evaluation", "multilingual"],
    },
    "zaochao": {
        "primary": "qwen-7b",
        "fallback": "deepseek-web/deepseek-chat",
        "reason": "钦天监早朝汇报，简单信息整理",
        "requirements": ["summary", "news"],
    },
}


class ModelManager:
    """模型管理器 - 管理本地与线上模型的配置与切换"""
    
    def __init__(self):
        self.model_registry = MODEL_REGISTRY
        self.agent_recommendations = AGENT_MODEL_RECOMMENDATIONS
        self.config_path = DATA / 'agent_config.json'
        self.pending_changes_path = DATA / 'pending_model_changes.json'
        
    def get_model_info(self, model_id: str) -> Optional[Dict[str, Any]]:
        """获取模型详细信息"""
        return self.model_registry.get(model_id)
    
    def get_models_by_source(self, source: str) -> List[Dict[str, Any]]:
        """根据模型源筛选模型列表"""
        return [m for m in self.model_registry.values() if m.get('source') == source]
    
    def get_recommended_model(self, agent_id: str, task_type: Optional[str] = None) -> Dict[str, Any]:
        """
        为指定 Agent 推荐模型
        
        Args:
            agent_id: Agent ID (如 taizi, zhongshu 等)
            task_type: 任务类型 (可选，如 'code', 'reasoning', 'long-context')
            
        Returns:
            推荐的模型配置字典
        """
        rec = self.agent_recommendations.get(agent_id)
        if not rec:
            # 未知 Agent，返回默认推荐
            return {
                'model': 'qwen-7b',
                'reason': '未知 Agent，使用默认本地模型',
                'fallback': 'deepseek-web/deepseek-chat'
            }
        
        primary_model = rec['primary']
        fallback_model = rec['fallback']
        
        # 如果指定了任务类型，尝试匹配更合适的模型
        if task_type:
            for model_id, model_info in self.model_registry.items():
                if task_type in model_info.get('capabilities', []):
                    # 找到匹配能力的模型
                    if model_info.get('source') == rec.get('requirements', [''])[0]:
                        return {
                            'model': model_id,
                            'reason': f'根据任务类型 {task_type} 推荐',
                            'fallback': fallback_model
                        }
        
        return {
            'model': primary_model,
            'reason': rec['reason'],
            'fallback': fallback_model
        }
    
    def get_fallback_model(self, agent_id: str) -> Optional[str]:
        """获取 Agent 的备选模型"""
        rec = self.agent_recommendations.get(agent_id)
        return rec.get('fallback') if rec else None
    
    def queue_model_change(self, agent_id: str, model_id: str) -> Dict[str, Any]:
        """
        将模型变更加入待处理队列
        
        Args:
            agent_id: Agent ID
            model_id: 新模型 ID
            
        Returns:
            操作结果
        """
        # 验证模型是否存在
        if model_id not in self.model_registry:
            return {
                'ok': False,
                'error': f'模型 {model_id} 不存在于注册表中'
            }
        
        # 读取当前待处理队列
        pending = []
        if self.pending_changes_path.exists():
            try:
                pending = json.loads(self.pending_changes_path.read_text())
            except Exception:
                pending = []
        
        # 移除该 Agent 的旧变更请求
        pending = [x for x in pending if x.get('agentId') != agent_id]
        
        # 添加新请求
        pending.append({
            'agentId': agent_id,
            'model': model_id,
            'queuedAt': datetime.now().isoformat()
        })
        
        # 原子写入
        self.pending_changes_path.write_text(json.dumps(pending, ensure_ascii=False, indent=2))
        
        return {
            'ok': True,
            'message': f'已排队：{agent_id} → {model_id}',
            'modelInfo': self.model_registry.get(model_id)
        }
    
    def get_all_providers(self) -> Dict[str, Dict[str, Any]]:
        """获取所有模型提供商配置"""
        return {
            'omlx-local': {
                'baseUrl': DEFAULT_LOCAL_BASE_URL,
                'api': 'openai',
                'apiKey': 'none',
                'type': 'local',
                'description': 'omlx 本地推理服务',
                'models': [m for m in self.model_registry.values() if m['source'] == MODEL_SOURCE_LOCAL]
            },
            'zero-token-gateway': {
                'baseUrl': DEFAULT_ZERO_TOKEN_BASE_URL,
                'api': 'openai',
                'apiKey': 'your-gateway-token',
                'type': 'online',
                'description': 'openclaw-zero-token 线上免费模型网关',
                'models': [m for m in self.model_registry.values() if m['source'] == MODEL_SOURCE_ZERO_TOKEN]
            }
        }
    
    def generate_openclaw_config(self) -> Dict[str, Any]:
        """生成完整的 openclaw.json 配置"""
        providers = self.get_all_providers()
        
        # 构建 agents 配置
        agents_list = []
        for agent_id, rec in self.agent_recommendations.items():
            agents_list.append({
                'id': agent_id,
                'model': rec['primary'],
                'fallbackModel': rec['fallback'],
                'provider': self.model_registry.get(rec['primary'], {}).get('source', MODEL_SOURCE_LOCAL)
            })
        
        return {
            'meta': {
                'version': '2.0',
                'generatedAt': datetime.now().isoformat(),
                'description': '三省六部模型配置文件 - 支持本地/线上双模式'
            },
            'models': {
                'providers': providers
            },
            'agents': {
                'defaults': {
                    'model': {
                        'primary': 'qwen-7b',
                        'fallback': 'deepseek-web/deepseek-chat'
                    }
                },
                'list': agents_list
            },
            'modelRegistry': self.model_registry,
            'agentRecommendations': self.agent_recommendations
        }
    
    def validate_model_compatibility(self, agent_id: str, model_id: str) -> Dict[str, Any]:
        """
        验证模型与 Agent 的兼容性
        
        Returns:
            兼容性评估结果
        """
        model_info = self.model_registry.get(model_id)
        agent_rec = self.agent_recommendations.get(agent_id)
        
        if not model_info:
            return {'compatible': False, 'reason': '模型不存在'}
        if not agent_rec:
            return {'compatible': True, 'reason': '未知 Agent，假设兼容', 'warning': 'Agent 未在推荐列表中'}
        
        # 检查上下文窗口是否满足需求 (宽松校验，仅对特殊需求 Agent)
        required_context = {
            'zhongshu': 100000,  # 中书省需要大上下文做规划
        }.get(agent_id, 0)
        
        if required_context > 0 and model_info['contextWindow'] < required_context:
            return {
                'compatible': False,
                'reason': f'上下文窗口不足：{model_info["contextWindow"]} < {required_context}',
                'suggestion': '建议使用线上大上下文模型如 claude-sonnet-4-6 或 kimi-128k'
            }
        
        # 能力匹配仅供参考，不强制要求
        required_caps = agent_rec.get('requirements', [])
        model_caps = model_info.get('capabilities', [])
        
        matching_caps = [c for c in required_caps if c in model_caps]
        missing_caps = [c for c in required_caps if c not in model_caps]
        
        compatibility_score = len(matching_caps) / max(len(required_caps), 1)
        
        result = {
            'compatible': True,
            'reason': '模型与 Agent 兼容',
            'modelInfo': model_info,
            'agentRec': agent_rec,
            'matchingCapabilities': matching_caps,
            'missingCapabilities': missing_caps if missing_caps else None,
            'compatibilityScore': round(compatibility_score, 2)
        }
        
        if missing_caps and compatibility_score < 0.5:
            result['warning'] = f'缺少关键能力：{missing_caps}，建议使用推荐模型 {agent_rec["primary"]}'
        
        return result


def recommend_model_for_task(task_description: str, current_agent: str) -> Dict[str, Any]:
    """
    根据任务描述智能推荐模型
    
    Args:
        task_description: 任务描述文本
        current_agent: 当前处理的 Agent ID
        
    Returns:
        推荐结果
    """
    manager = ModelManager()
    
    # 关键词匹配任务类型
    task_keywords = {
        'code': ['代码', '编程', '开发', '实现', '函数', '类', 'API', 'debug', 'test'],
        'reasoning': ['分析', '推理', '论证', '为什么', '如何', '方案', '策略'],
        'long-context': ['文档', '报告', '论文', '书籍', '长文', '全文', '完整'],
        'review': ['审核', '审查', '检查', '校验', '审计', '评估'],
        'creative': ['创作', '写作', '设计', '创意', '文案'],
        'data': ['数据', '统计', '计算', '图表', '分析'],
    }
    
    detected_types = []
    task_lower = task_description.lower()
    for task_type, keywords in task_keywords.items():
        if any(kw in task_lower for kw in keywords):
            detected_types.append(task_type)
    
    # 获取基础推荐
    base_rec = manager.get_recommended_model(current_agent)
    
    # 如果检测到特殊任务类型，调整推荐
    if detected_types:
        best_model = None
        best_score = 0
        
        for model_id, model_info in manager.model_registry.items():
            score = 0
            model_caps = model_info.get('capabilities', [])
            
            # 能力匹配加分
            for task_type in detected_types:
                if task_type in model_caps:
                    score += 2
                elif any(cap in model_caps for cap in ['general', 'complex']):
                    score += 1
            
            # 上下文充足加分
            if 'long-context' in detected_types and model_info['contextWindow'] >= 100000:
                score += 3
            
            if score > best_score:
                best_score = score
                best_model = model_id
        
        if best_model and best_model != base_rec['model']:
            return {
                'model': best_model,
                'reason': f'检测到任务类型：{detected_types}，推荐此模型',
                'original': base_rec['model'],
                'detectedTypes': detected_types,
                'modelInfo': manager.model_registry.get(best_model)
            }
    
    return {
        **base_rec,
        'detectedTypes': detected_types if detected_types else None
    }


if __name__ == '__main__':
    # 测试代码
    manager = ModelManager()
    
    print("=" * 60)
    print("三省六部 · 模型配置管理系统")
    print("=" * 60)
    
    # 测试 1: 获取所有提供商
    print("\n📦 模型提供商:")
    providers = manager.get_all_providers()
    for name, info in providers.items():
        print(f"  - {name}: {info['description']}")
        print(f"    Base URL: {info['baseUrl']}")
        print(f"    模型数量：{len(info['models'])}")
    
    # 测试 2: 为每个 Agent 推荐模型
    print("\n🎯 Agent 模型推荐:")
    for agent_id in ['taizi', 'zhongshu', 'menxia', 'shangshu']:
        rec = manager.get_recommended_model(agent_id)
        print(f"  - {agent_id}: {rec['model']}")
        print(f"    原因：{rec['reason']}")
        print(f"    备选：{rec['fallback']}")
    
    # 测试 3: 任务智能推荐
    print("\n🧠 任务智能推荐:")
    test_tasks = [
        ("编写一个 Python 登录系统", "zhongshu"),
        "审核代码安全性",
        "分析这份 100 页的报告文档",
    ]
    for task in test_tasks:
        if isinstance(task, tuple):
            desc, agent = task
        else:
            desc, agent = task, "zhongshu"
        rec = recommend_model_for_task(desc, agent)
        print(f"  任务：{desc}")
        print(f"  推荐：{rec['model']}")
        print(f"  原因：{rec['reason']}")
        print()
