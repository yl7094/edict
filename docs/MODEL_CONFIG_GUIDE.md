# 三省六部 · 双模型模式配置指南

## 📋 概述

本指南说明如何将"三省六部"Agent 系统配置为同时支持**本地模型** (omlx) 和**线上免费模型** (openclaw-zero-token) 两种模式，并根据模型性能、上下文长度、角色扮演等因素灵活切换。

## 🏗️ 架构设计

```
┌─────────────────────────────────────────────────────────────┐
│                    皇上（你） / 看板                         │
└──────────────────────────┬──────────────────────────────────┘
                           │ 下旨
┌──────────────────────────▼──────────────────────────────────┐
│            edict 三省六部 Agent 系统（12 个角色）              │
│  太子 · 中书 · 门下 · 尚书 · 六部 + 吏部 + 早朝官            │
│  └─ 每个 Agent 拥有独立的"模型配置"，可单独指定模型源          │
└──────────────────────────┬──────────────────────────────────┘
                           │ 模型调用请求
         ┌─────────────────┴─────────────────┐
         │                                   │
         ▼                                   ▼
┌─────────────────────┐        ┌─────────────────────────────┐
│   本地模型模式       │        │    线上免费模型模式          │
│  omlx (本地推理)    │        │ openclaw-zero-token        │
│  ↓                  │        │ (Web 登录免费用)            │
│ Cherry Studio API   │        │ ↓                           │
│ (OpenAI 兼容接口)    │        │ 各大模型 Web API              │
│ ↓                   │        │ (DeepSeek/Claude/Qwen 等)    │
│ 本地 MLX 模型文件      │        │                             │
└─────────────────────┘        └─────────────────────────────┘
```

## 🔧 环境准备

### 1. 安装 edict (若未安装)

```bash
cd /workspace
chmod +x install.sh && ./install.sh
```

### 2. 配置本地模型环境

#### 安装 omlx (macOS)

```bash
brew tap jundot/omlx https://github.com/jundot/omlx
brew install omlx

# 启动服务
omlx serve --model-dir ~/models --port 8000
```

#### 下载 MLX 模型

```bash
# 示例：下载 Qwen-7B
mkdir -p ~/models
cd ~/models
# 从 HuggingFace 或其他源下载 MLX 格式模型
```

#### 可选：Cherry Studio 集成

1. 安装 Cherry Studio
2. 添加自定义服务商：
   - API 地址：`http://localhost:8000/v1`
   - API Key: `none` (本地无需)

### 3. 配置线上免费模型环境

```bash
cd /workspace/openclaw-zero-token

# 安装依赖
pnpm install && pnpm build && pnpm ui:build

# 启动 Chrome Debug 模式 (保持终端运行)
./start-chrome-debug.sh

# 新终端执行：登录所需模型
./onboard.sh webauth

# 启动 Gateway
./server.sh
```

Gateway 默认监听：`http://localhost:3002/v1`

## ⚙️ 模型配置

### 使用 model_manager.py 生成配置

```bash
cd /workspace
python3 scripts/model_manager.py generate-config
```

### 手动配置 openclaw.json

在 `~/.openclaw/openclaw.json` 中添加：

```json
{
  "meta": {
    "version": "2.0",
    "description": "三省六部模型配置文件 - 支持本地/线上双模式"
  },
  "models": {
    "providers": {
      "omlx-local": {
        "baseUrl": "http://localhost:8000/v1",
        "api": "openai",
        "apiKey": "none",
        "type": "local",
        "description": "omlx 本地推理服务"
      },
      "zero-token-gateway": {
        "baseUrl": "http://localhost:3002/v1",
        "api": "openai",
        "apiKey": "your-gateway-token",
        "type": "online",
        "description": "openclaw-zero-token 线上免费模型网关"
      }
    }
  },
  "agents": {
    "defaults": {
      "model": {
        "primary": "qwen-7b",
        "fallback": "deepseek-web/deepseek-chat"
      }
    },
    "list": [
      {
        "id": "taizi",
        "model": "qwen-7b",
        "provider": "omlx-local"
      },
      {
        "id": "zhongshu",
        "model": "claude-web/claude-sonnet-4-6",
        "provider": "zero-token-gateway"
      },
      {
        "id": "menxia",
        "model": "deepseek-web/deepseek-reasoner",
        "provider": "zero-token-gateway"
      },
      {
        "id": "shangshu",
        "model": "qwen-14b",
        "provider": "omlx-local"
      },
      {
        "id": "hubu",
        "model": "qwen-7b",
        "provider": "omlx-local"
      },
      {
        "id": "libu",
        "model": "qwen-7b",
        "provider": "omlx-local"
      },
      {
        "id": "bingbu",
        "model": "deepseek-web/deepseek-chat",
        "provider": "zero-token-gateway"
      },
      {
        "id": "xingbu",
        "model": "deepseek-web/deepseek-reasoner",
        "provider": "zero-token-gateway"
      },
      {
        "id": "gongbu",
        "model": "qwen-7b",
        "provider": "omlx-local"
      },
      {
        "id": "libu_hr",
        "model": "chatgpt-web/gpt-4-turbo",
        "provider": "zero-token-gateway"
      },
      {
        "id": "zaochao",
        "model": "qwen-7b",
        "provider": "omlx-local"
      }
    ]
  }
}
```

## 🎯 模型选择策略

### 预定义推荐配置

| Agent | 主模型 | 备选模型 | 原因 |
|-------|--------|----------|------|
| 太子 | qwen-7b | deepseek-chat | 快速响应，分拣消息 |
| 中书省 | claude-sonnet-4-6 | qwen-72b | 强推理规划能力 |
| 门下省 | deepseek-reasoner | claude-sonnet | 深度推理审核 |
| 尚书省 | qwen-14b | deepseek-chat | 平衡性能与速度 |
| 户部 | qwen-7b | deepseek-chat | 简单数据处理 |
| 礼部 | qwen-7b | gpt-4-turbo | 多语言文化处理 |
| 兵部 | deepseek-chat | qwen-14b | 策略分析 |
| 刑部 | deepseek-reasoner | claude-sonnet | 严谨逻辑推理 |
| 工部 | qwen-7b | deepseek-chat | 代码执行优先 |
| 吏部 | gpt-4-turbo | qwen-14b | 综合人力资源 |
| 钦天监 | qwen-7b | deepseek-chat | 信息整理汇总 |

### 智能推荐 API

```bash
# 根据任务类型获取推荐
curl http://localhost:7891/api/model-recommend \
  -H "Content-Type: application/json" \
  -d '{"agentId": "zhongshu", "taskDescription": "编写一个用户登录系统"}'
```

返回示例：

```json
{
  "model": "claude-web/claude-sonnet-4-6",
  "reason": "检测到任务类型：['code', 'planning']，需要强推理能力",
  "detectedTypes": ["code", "planning"],
  "modelInfo": {
    "contextWindow": 200000,
    "capabilities": ["reasoning", "code", "complex"]
  }
}
```

## 🔄 模型切换方式

### 方式 1: 看板 UI 切换

1. 打开看板：`http://localhost:7891`
2. 进入"模型配置"面板
3. 选择 Agent → 选择新模型 → 确认
4. 系统自动重启 Gateway 应用配置

### 方式 2: API 切换

```bash
curl http://localhost:7891/api/set-model \
  -H "Content-Type: application/json" \
  -d '{"agentId": "zhongshu", "model": "claude-web/claude-opus-4-6"}'
```

### 方式 3: 旨意中临时指定

在旨意中使用 `@model:` 指令：

```
传旨 @model:claude-web 设计一个高并发的用户认证系统
```

## 📊 模型属性对比

| 模型 | 源 | 上下文 | 速度 | 擅长领域 |
|------|-----|--------|------|----------|
| qwen-7b | 本地 | 32K | 快 | 通用、聊天 |
| qwen-14b | 本地 | 32K | 中 | 通用、推理 |
| qwen-72b | 本地 | 32K | 慢 | 复杂推理 |
| claude-sonnet-4-6 | 线上 | 200K | 中 | 推理、代码 |
| claude-opus-4-6 | 线上 | 200K | 慢 | 最强推理 |
| deepseek-chat | 线上 | 64K | 快 | 通用、代码 |
| deepseek-reasoner | 线上 | 64K | 中 | 深度推理 |
| kimi-128k | 线上 | 128K | 中 | 长文档分析 |
| gpt-4-turbo | 线上 | 128K | 中 | 多语言 |

## 🧪 测试验证

### 单 Agent 测试

```bash
# 测试太子 (本地模型)
python3 scripts/test_agent.py taizi "你好，今天天气如何？"

# 测试中书省 (线上模型)
python3 scripts/test_agent.py zhongshu "设计一个电商网站的用户系统"
```

### 全流程测试

1. 下旨："开发一个带有权限管理的博客系统"
2. 观察流转：
   - 太子 → 分拣判定为正式旨意
   - 中书省 → Claude 规划架构
   - 门下省 → DeepSeek Reasoner 审核方案
   - 尚书省 → 派发任务给各部
   - 工部 → 本地模型快速编码
   - 回奏 → 太子汇总回复

### 切换测试

1. 在看板修改中书省模型：Claude → Qwen-72B
2. 确认 5 秒内生效
3. 下发新旨意验证

## 📈 监控与审计

### 查看模型使用统计

```bash
curl http://localhost:7891/api/model-stats
```

### 查看变更历史

```bash
curl http://localhost:7891/api/model-change-log
```

### 设置告警

在看板配置中设置：
- 线上模型超时阈值：> 30 秒
- 本地模型负载阈值：> 80%
- 告警渠道：飞书/钉钉/邮件

## 🛠️ 故障排查

### 问题 1: 本地模型无法连接

```bash
# 检查 omlx 状态
omlx status

# 重启服务
omlx restart

# 查看日志
tail -f ~/Library/Logs/omlx/server.log
```

### 问题 2: 线上模型凭证过期

```bash
# 重新登录
./onboard.sh webauth

# 验证凭证
curl http://localhost:3002/v1/models
```

### 问题 3: Gateway 无法启动

```bash
# 检查端口占用
lsof -i :3002

# 清理并重启
pkill -f openclaw
./server.sh
```

## 📝 最佳实践

1. **数据隐私优先**: 敏感数据处理使用本地模型
2. **性能平衡**: 简单任务本地，复杂任务线上
3. **成本控制**: 充分利用线上免费额度
4. **冗余备份**: 每个 Agent 配置备选模型
5. **监控告警**: 实时跟踪模型健康状态

## 🔗 相关资源

- [edict 项目](https://github.com/cft0808/edict)
- [omlx 文档](https://omlx.ai)
- [openclaw-zero-token](https://github.com/yl7094/openclaw-zero-token)
- [Cherry Studio](https://cherry-ai.com)

---

*最后更新：2024 年*
