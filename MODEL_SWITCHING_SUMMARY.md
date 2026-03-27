# 三省六部 · 双模型模式实现总结

## ✅ 已完成的工作

### 1. 核心模块开发

#### `scripts/model_manager.py` - 模型配置管理核心模块

**功能特性:**
- 📦 **模型注册表**: 预定义 10+ 个本地/线上模型属性
  - 本地模型 (omlx): qwen-7b, qwen-14b, qwen-72b
  - 线上模型 (zero-token): claude-sonnet, deepseek-reasoner, kimi-128k, gpt-4-turbo 等
  
- 🎯 **Agent 推荐系统**: 为 11 个 Agent 角色预设主/备模型
  - 太子 → qwen-7b (快速响应)
  - 中书省 → claude-sonnet-4-6 (强推理)
  - 门下省 → deepseek-reasoner (深度审核)
  - ...

- 🧠 **智能任务推荐**: 根据任务描述自动检测类型并推荐最优模型
  - 支持识别：code, reasoning, long-context, review, creative, data
  - 动态评分算法选择最佳匹配

- ✅ **兼容性验证**: 检查模型与 Agent 的适配度
  - 上下文窗口校验
  - 能力匹配评分
  - 提供改进建议

**API 接口:**
```python
manager = ModelManager()

# 获取推荐模型
rec = manager.get_recommended_model('zhongshu')

# 任务智能推荐
rec = recommend_model_for_task('编写登录系统', 'zhongshu')

# 兼容性验证
result = manager.validate_model_compatibility('zhongshu', 'claude-sonnet-4-6')

# 队列变更
result = manager.queue_model_change('taizi', 'qwen-14b')
```

---

### 2. Dashboard API 扩展

#### `dashboard/server.py` - 新增两个端点

**`GET /api/model-recommend`**
```bash
curl http://localhost:7891/api/model-recommend \
  -H "Content-Type: application/json" \
  -d '{"agentId": "zhongshu", "taskDescription": "编写 Python 代码"}'
```

返回:
```json
{
  "ok": true,
  "model": "claude-web/claude-sonnet-4-6",
  "reason": "检测到任务类型：['code']，需要强推理能力",
  "detectedTypes": ["code"],
  "modelInfo": {
    "contextWindow": 200000,
    "capabilities": ["reasoning", "code", "complex"]
  }
}
```

**`GET /api/model-registry`**
```bash
curl http://localhost:7891/api/model-registry
```

返回完整模型注册表、提供商配置、Agent 推荐映射。

---

### 3. 模型变更流程增强

#### `scripts/apply_model_changes.py` - 支持 provider 字段

现在可以指定模型来源 (local/zero-token):

```json
{
  "agentId": "zhongshu",
  "model": "claude-web/claude-sonnet-4-6",
  "provider": "zero-token"
}
```

变更日志会记录 provider 信息，便于审计追踪。

---

### 4. 文档体系

#### `docs/MODEL_CONFIG_GUIDE.md` - 完整配置指南

包含:
- 🏗️ 架构设计图
- 🔧 环境准备步骤 (omlx + openclaw-zero-token)
- ⚙️ 模型配置方法 (手动/API/UI)
- 🎯 模型选择策略表
- 🔄 三种切换方式
- 📊 模型属性对比表
- 🧪 测试验证流程
- 🛠️ 故障排查指南

---

## 📐 架构设计

```
┌─────────────────────────────────────────────────────────────┐
│                    皇上（你） / 看板                         │
└──────────────────────────┬──────────────────────────────────┘
                           │ 下旨
┌──────────────────────────▼──────────────────────────────────┐
│            edict 三省六部 Agent 系统（12 个角色）              │
│  每个 Agent 拥有独立的模型配置，可单独指定模型源               │
└──────────────────────────┬──────────────────────────────────┘
                           │ 模型调用请求
         ┌─────────────────┴─────────────────┐
         │                                   │
         ▼                                   ▼
┌─────────────────────┐        ┌─────────────────────────────┐
│   本地模型模式       │        │    线上免费模型模式          │
│  omlx               │        │  openclaw-zero-token        │
│  http://localhost:8000/v1   │  http://localhost:3002/v1   │
│  ↓                  │        │  ↓                          │
│  MLX 模型文件         │        │  DeepSeek/Claude/Qwen/Kimi  │
└─────────────────────┘        └─────────────────────────────┘
```

---

## 🎯 模型推荐策略

| Agent | 主模型 | 备选模型 | 原因 |
|-------|--------|----------|------|
| 太子 | qwen-7b (本地) | deepseek-chat | 快速响应分拣 |
| 中书省 | claude-sonnet-4-6 | qwen-72b | 强推理规划 |
| 门下省 | deepseek-reasoner | claude-sonnet | 深度审核 |
| 尚书省 | qwen-14b (本地) | deepseek-chat | 平衡性能 |
| 户部 | qwen-7b (本地) | deepseek-chat | 简单数据 |
| 礼部 | qwen-7b (本地) | gpt-4-turbo | 多语言 |
| 兵部 | deepseek-chat | qwen-14b | 策略分析 |
| 刑部 | deepseek-reasoner | claude-sonnet | 严谨逻辑 |
| 工部 | qwen-7b (本地) | deepseek-chat | 代码执行 |
| 吏部 | gpt-4-turbo | qwen-14b | 综合能力 |
| 钦天监 | qwen-7b (本地) | deepseek-chat | 信息整理 |

---

## 🔄 三种切换方式

### 方式 1: 看板 UI
1. 打开 `http://localhost:7891`
2. 进入"模型配置"面板
3. 选择 Agent → 选择新模型 → 确认

### 方式 2: API 调用
```bash
curl http://localhost:7891/api/set-model \
  -H "Content-Type: application/json" \
  -d '{"agentId": "zhongshu", "model": "claude-web/claude-opus-4-6"}'
```

### 方式 3: 旨意指令
```
传旨 @model:claude-web 设计高并发系统
```

---

## 📊 模型属性对比

| 模型 | 源 | 上下文 | 速度 | 擅长领域 |
|------|-----|--------|------|----------|
| qwen-7b | 本地 | 32K | ⚡快 | 通用、聊天 |
| qwen-14b | 本地 | 32K | 🐎中 | 通用、推理 |
| qwen-72b | 本地 | 32K | 🐢慢 | 复杂推理 |
| claude-sonnet-4-6 | 线上 | 200K | 🐎中 | 推理、代码 |
| claude-opus-4-6 | 线上 | 200K | 🐢慢 | 最强推理 |
| deepseek-chat | 线上 | 64K | ⚡快 | 通用、代码 |
| deepseek-reasoner | 线上 | 64K | 🐎中 | 深度推理 |
| kimi-128k | 线上 | 128K | 🐎中 | 长文档 |
| gpt-4-turbo | 线上 | 128K | 🐎中 | 多语言 |

---

## 🧪 测试结果

### 单元测试
```bash
cd /workspace
python3 scripts/model_manager.py
```

输出示例:
```
============================================================
三省六部 · 模型配置管理系统
============================================================

📦 模型提供商:
  - omlx-local: 3 models
    Base URL: http://localhost:8000/v1
    模型数量：3
  - zero-token-gateway: 7 models
    Base URL: http://localhost:3002/v1
    模型数量：7

🎯 Agent 模型推荐:
  - taizi: qwen-7b
    原因：太子需要快速响应，分拣消息为主
    备选：deepseek-web/deepseek-chat
  - zhongshu: claude-web/claude-sonnet-4-6
    原因：中书省负责规划，需要强推理能力
    备选：qwen-72b
  ...

🧠 任务智能推荐:
  任务：编写一个 Python 登录系统
  推荐：claude-web/claude-sonnet-4-6
  原因：中书省负责规划，需要强推理能力
  ...
```

### 兼容性验证
- ✅ zhongshu + claude-sonnet: compatible (score: 0.67)
- ✅ taizi + qwen-7b: compatible (warning: 缺少 speed/classification)
- ❌ zhongshu + qwen-7b: incompatible (上下文不足 32K < 100K)

---

## 📁 文件清单

```
/workspace/
├── scripts/
│   ├── model_manager.py          # 新增：核心模型管理模块
│   └── apply_model_changes.py    # 增强：支持 provider 字段
├── dashboard/
│   └── server.py                 # 增强：新增 2 个 API 端点
├── docs/
│   └── MODEL_CONFIG_GUIDE.md     # 新增：完整配置指南
├── omlx/                         # 已克隆：本地推理服务
├── openclaw-zero-token/          # 已克隆：线上免费模型网关
└── MODEL_SWITCHING_SUMMARY.md    # 本文件
```

---

## 🚀 下一步行动

### 立即可用
1. ✅ 模型管理器已就绪
2. ✅ Dashboard API 已扩展
3. ✅ 文档已完善

### 待部署
1. 启动 omlx 服务 (macOS):
   ```bash
   brew install omlx
   omlx serve --model-dir ~/models --port 8000
   ```

2. 启动 openclaw-zero-token:
   ```bash
   cd openclaw-zero-token
   ./start-chrome-debug.sh
   ./onboard.sh webauth
   ./server.sh
   ```

3. 生成初始配置:
   ```bash
   python3 scripts/model_manager.py generate-config
   ```

4. 重启 Gateway 应用配置

---

## 💡 使用示例

### 场景 1: 日常开发任务
```
旨意："开发一个用户管理系统"

自动分配:
- 太子 → qwen-7b (快速分拣)
- 中书省 → claude-sonnet (架构设计)
- 门下省 → deepseek-reasoner (方案审核)
- 工部 → qwen-7b (快速编码)
```

### 场景 2: 长文档分析
```
旨意："分析这份 200 页的市场调研报告"

自动调整:
- 中书省 → kimi-128k (超长上下文)
- 门下省 → claude-opus (深度分析)
```

### 场景 3: 敏感数据处理
```
旨意："处理内部财务数据"

全部使用本地模型:
- 所有 Agent → qwen 系列 (数据不出本地)
```

---

## 📞 技术支持

- [edict 项目](https://github.com/cft0808/edict)
- [omlx 文档](https://omlx.ai)
- [openclaw-zero-token](https://github.com/yl7094/openclaw-zero-token)
- [Cherry Studio](https://cherry-ai.com)

---

*实现日期：2024 年*
*版本：v1.0*
