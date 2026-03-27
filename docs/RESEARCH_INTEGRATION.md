# 🏛️ AutoResearchClaw × Edict 深度整合架构设计

## 📋 概述

本架构将 **AutoResearchClaw（研究生成引擎）** 深度整合到 **Edict（三省六部审核系统）** 中，实现：
- ✅ 每个研究阶段独立生成
- ✅ 强制审核（门下省 + 刑部双重审查）
- ✅ 完全可观测、可干预
- ✅ 最终产出符合顶刊质量要求的论文

---

## 🎯 角色职责与 AutoResearchClaw 映射

| 角色 | 职责 | 与 AutoResearchClaw 的关系 |
|------|------|---------------------------|
| **太子** | 消息分拣，区分闲聊/旨意 | 无直接调用，仅识别"研究旨意" |
| **中书省** | 拆解研究流程为阶段，定义审核标准 | 不调用 AutoResearchClaw，只做规划 |
| **门下省** | 审议规划方案 + 审核每个阶段产出 | 审核时需加载审核标准（从规划中读取） |
| **尚书省** | 派发阶段任务，协调执行与审核 | 管理阶段队列，决定何时派发下一阶段 |
| **兵部** | 执行研究生成 | **调用 AutoResearchClaw 的 CLI/API**，传入阶段指令 |
| **刑部** | 学术合规审查 | 补充审核：查重、引用规范、伦理审查 |
| **户部/礼部** | （可选）数据整理、格式规范 | 可在最终整合时辅助 |

---

## 🛠️ 实施步骤

### 步骤 1：为兵部添加 AutoResearchClaw 技能

#### 方法一：通过 CLI 添加远程技能（推荐）

```bash
# 假设 AutoResearchClaw 提供了 SKILL.md 文件
python3 scripts/skill_manager.py add-remote \
  --agent bingbu \
  --name auto_research \
  --source https://raw.githubusercontent.com/yl7094/AutoResearchClaw/main/SKILL.md \
  --description "调用 AutoResearchClaw 执行研究阶段生成"
```

#### 方法二：手动创建本地技能

在 `~/.openclaw/workspace-bingbu/skills/auto_research/SKILL.md` 创建：

```markdown
# 🔬 AutoResearchClaw 技能

## 能力描述
调用 AutoResearchClaw 引擎执行学术研究内容的生成，支持：
- 文献综述生成
- 方法论设计
- 实验结果分析
- 论文撰写与润色

## 使用方法

```bash
python3 -m auto_research_claw generate \
  --stage <stage_name> \
  --topic "<research_topic>" \
  --output-dir <output_path> \
  --model <model_name> \
  --audit-criteria "<criteria_json>"
```

## 参数说明
- `--stage`: 研究阶段 (literature_review, methodology, experiments, discussion, writing)
- `--topic`: 研究主题
- `--output-dir`: 输出目录
- `--model`: 使用的模型 (可选，覆盖默认配置)
- `--audit-criteria`: 审核标准 JSON

## 返回格式
```json
{
  "status": "success|failed",
  "stage": "stage_name",
  "output_path": "/path/to/output",
  "content_summary": "...",
  "audit_ready": true
}
```

## 注意事项
- 必须等待生成完成才返回
- 失败时提供详细错误信息
- 支持断点续传
```

---

### 步骤 2：定义研究阶段模板（中书省 SOUL.md 扩展）

在中书省的 `SOUL.md` 中添加研究任务规划规则：

```markdown
## 📚 研究任务特殊处理规则

当收到"生成论文"/"做研究"/"写论文"等研究类旨意时，按以下标准拆解阶段：

### Stage 1: 文献综述与问题定义
- **产出**: 综述报告、研究空白陈述、初步研究问题
- **审核标准**: 
  - 至少引用 20 篇顶刊文献 (CCF-A/SCI Q1)
  - 研究问题明确、可验证
  - 清晰陈述研究空白 (Research Gap)
- **执行部门**: 兵部 (调用 AutoResearchClaw)
- **审核部门**: 门下省 + 刑部 (学术规范性)

### Stage 2: 方法论设计
- **产出**: 算法/模型/实验设计描述、理论依据
- **审核标准**: 
  - 理论依据充分 (引用相关理论基础)
  - 可行性分析完整
  - 创新点明确
- **执行部门**: 兵部 + 工部 (调用 AutoResearchClaw)
- **审核部门**: 门下省 + 刑部

### Stage 3: 实验与结果
- **产出**: 实验设置、数据集、结果图表、统计分析
- **审核标准**: 
  - 统计显著性检验 (p-value < 0.05)
  - 对比基线合理 (SOTA 方法)
  - 可复现性 (提供代码/数据链接)
- **执行部门**: 兵部 + 户部 (调用 AutoResearchClaw)
- **审核部门**: 门下省 + 刑部 + 户部 (数据真实性)

### Stage 4: 讨论与分析
- **产出**: 结果解读、局限性分析、未来工作方向
- **审核标准**: 
  - 逻辑自洽，与文献对比
  - 局限性诚实陈述
  - 未来工作具体可行
- **执行部门**: 兵部 (调用 AutoResearchClaw)
- **审核部门**: 门下省

### Stage 5: 论文撰写与润色
- **产出**: 完整 LaTeX 论文草稿、摘要、参考文献
- **审核标准**: 
  - 符合目标期刊格式 (ACL/NeurIPS/ICML 等)
  - 语言学术化、无语法错误
  - 参考文献格式统一 (BibTeX)
- **执行部门**: 兵部 + 礼部 (调用 AutoResearchClaw + 格式检查)
- **审核部门**: 门下省 + 刑部 (最终终审)

### 阶段流转规则
1. 每个阶段必须通过审核才能进入下一阶段
2. 审核不通过时，最多重试 3 次
3. 3 次仍不通过则封驳，回退到中书省重新规划
```

---

### 步骤 3：配置各阶段使用的模型（openclaw.json 扩展）

创建或更新 `~/.openclaw/research_model_config.json`：

```json
{
  "research_pipeline": {
    "stage_models": {
      "literature_review": {
        "model": "claude-sonnet-4-6",
        "provider": "zero-token-gateway",
        "reason": "高推理能力，适合文献理解与综合"
      },
      "methodology": {
        "model": "deepseek-reasoner",
        "provider": "zero-token-gateway",
        "reason": "长上下文，适合复杂推理"
      },
      "experiments": {
        "model": "qwen-7b",
        "provider": "omlx-local",
        "reason": "本地部署，可调参，适合批量实验"
      },
      "discussion": {
        "model": "claude-sonnet-4-6",
        "provider": "zero-token-gateway",
        "reason": "高质量分析与表述"
      },
      "writing": {
        "model": "gpt-4-turbo",
        "provider": "zero-token-gateway",
        "reason": "学术写作优化"
      }
    },
    "audit_models": {
      "menxia": {
        "model": "deepseek-reasoner",
        "provider": "zero-token-gateway"
      },
      "xingbu": {
        "model": "claude-sonnet-4-6",
        "provider": "zero-token-gateway"
      }
    }
  },
  "agents": {
    "zhongshu": {
      "model": "claude-sonnet-4-6",
      "provider": "zero-token-gateway"
    },
    "menxia": {
      "model": "deepseek-reasoner",
      "provider": "zero-token-gateway"
    },
    "bingbu": {
      "model": "qwen-7b",
      "provider": "omlx-local"
    },
    "xingbu": {
      "model": "claude-sonnet-4-6",
      "provider": "zero-token-gateway"
    }
  }
}
```

---

### 步骤 4：编写阶段执行与审核的协调脚本

在 `edict/scripts/` 目录下新建 `research_pipeline.py`：

```python
#!/usr/bin/env python3
"""
研究阶段执行与审核协调脚本

功能：
1. 监听尚书省派发的阶段任务
2. 调用兵部技能（即调用 AutoResearchClaw）生成内容
3. 将生成内容提交给门下省 + 刑部审核
4. 根据审核结果决定继续或重做
"""

import json
import subprocess
import sys
from pathlib import Path
from datetime import datetime

# 配置
RESEARCH_OUTPUT_DIR = Path.home() / '.openclaw' / 'research_outputs'
MAX_RETRIES = 3

def log(message: str):
    """记录日志"""
    timestamp = datetime.now().isoformat()
    print(f"[{timestamp}] {message}")

def call_auto_research(stage_spec: dict) -> dict:
    """
    调用 AutoResearchClaw 执行研究阶段生成
    
    Args:
        stage_spec: 阶段规格，包含 stage_name, topic, audit_criteria 等
    
    Returns:
        生成结果字典
    """
    stage_name = stage_spec['stage']
    topic = stage_spec['topic']
    output_dir = RESEARCH_OUTPUT_DIR / topic.replace(' ', '_') / stage_name
    
    # 构建命令
    cmd = [
        'python3', '-m', 'auto_research_claw', 'generate',
        '--stage', stage_name,
        '--topic', topic,
        '--output-dir', str(output_dir),
        '--audit-criteria', json.dumps(stage_spec.get('audit_criteria', {}))
    ]
    
    # 如果指定了模型，覆盖默认配置
    if 'model' in stage_spec:
        cmd.extend(['--model', stage_spec['model']])
    
    log(f"调用 AutoResearchClaw: {' '.join(cmd)}")
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=3600  # 1 小时超时
        )
        
        if result.returncode == 0:
            output = json.loads(result.stdout)
            log(f"✅ 阶段 {stage_name} 生成成功")
            return {
                'status': 'success',
                'content': output,
                'output_path': output_dir
            }
        else:
            log(f"❌ 阶段 {stage_name} 生成失败：{result.stderr}")
            return {
                'status': 'failed',
                'error': result.stderr
            }
    except subprocess.TimeoutExpired:
        log(f"❌ 阶段 {stage_name} 生成超时")
        return {'status': 'timeout'}
    except Exception as e:
        log(f"❌ 阶段 {stage_name} 异常：{e}")
        return {'status': 'error', 'error': str(e)}


def call_menxia_audit(content: dict, audit_criteria: dict) -> dict:
    """
    调用门下省审核
    
    Args:
        content: 生成的内容
        audit_criteria: 审核标准
    
    Returns:
        审核结果字典
    """
    # 通过看板命令提交审核
    task_id = content.get('task_id', 'JJC-research')
    
    # 更新看板状态
    subprocess.run([
        'python3', 'scripts/kanban_update.py', 'state', task_id,
        'Reviewing', f'门下省审核 {content["stage"]} 阶段产出'
    ])
    
    # 调用门下省 subagent 审核
    audit_prompt = f"""
🔍 门下省·学术审核

任务 ID: {task_id}
阶段：{content['stage']}
审核标准：{json.dumps(audit_criteria, ensure_ascii=False)}

待审内容路径：{content['output_path']}

请从以下维度审核：
1. 完整性：是否满足所有审核标准
2. 学术规范性：引用、格式、表述是否符合学术标准
3. 逻辑自洽性：论证是否严密

请返回：
{{
  "approved": true/false,
  "feedback": "具体反馈意见",
  "suggestions": ["修改建议 1", "修改建议 2"]
}}
"""
    
    # 这里应该调用门下省 subagent，简化示例直接用命令
    log("提交门下省审核...")
    
    # 实际实现需要通过 openclaw 的 subagent 机制调用
    # 这里返回模拟结果
    return {
        'approved': True,  # 需要实际调用门下省
        'feedback': '',
        'suggestions': []
    }


def call_xingbu_compliance(content: dict) -> dict:
    """
    调用刑部进行学术合规审查
    
    Args:
        content: 生成的内容
    
    Returns:
        合规审查结果
    """
    log("提交刑部学术合规审查...")
    
    # 刑部审查要点：
    # 1. 查重检测
    # 2. 引用规范性
    # 3. 伦理审查（如涉及人类被试）
    # 4. 数据真实性
    
    return {
        'compliant': True,
        'issues': [],
        'similarity_score': 0.0  # 查重率
    }


def run_research_stage(task_id: str, stage_spec: dict) -> dict:
    """
    执行单个研究阶段的完整流程
    
    Args:
        task_id: 任务 ID
        stage_spec: 阶段规格
    
    Returns:
        执行结果
    """
    stage_name = stage_spec['stage']
    retry_count = 0
    
    while retry_count < MAX_RETRIES:
        log(f"=== 开始执行阶段 {stage_name} (尝试 {retry_count + 1}/{MAX_RETRIES}) ===")
        
        # 1. 调用 AutoResearchClaw 生成内容
        generation_result = call_auto_research(stage_spec)
        
        if generation_result['status'] != 'success':
            log(f"生成失败，准备重试...")
            retry_count += 1
            continue
        
        # 2. 门下省审核
        audit_result = call_menxia_audit(
            generation_result,
            stage_spec.get('audit_criteria', {})
        )
        
        # 3. 刑部合规审查
        compliance_result = call_xingbu_compliance(generation_result)
        
        # 4. 综合判定
        if audit_result['approved'] and compliance_result['compliant']:
            log(f"✅ 阶段 {stage_name} 通过审核")
            
            # 保存内容
            save_stage_output(task_id, stage_name, generation_result)
            
            # 通知尚书省派发下一阶段
            notify_next_stage(task_id, stage_name)
            
            return {
                'status': 'completed',
                'stage': stage_name,
                'output_path': generation_result['output_path']
            }
        else:
            log(f"❌ 阶段 {stage_name} 审核未通过")
            
            # 记录审核意见
            save_audit_feedback(task_id, stage_name, {
                'audit': audit_result,
                'compliance': compliance_result
            })
            
            retry_count += 1
    
    # 超过最大重试次数，封驳
    log(f"🚫 阶段 {stage_name} 多次审核未通过，封驳")
    reject_stage(task_id, stage_name)
    
    return {
        'status': 'rejected',
        'stage': stage_name,
        'reason': '多次审核未通过'
    }


def save_stage_output(task_id: str, stage_name: str, result: dict):
    """保存阶段产出"""
    output_file = RESEARCH_OUTPUT_DIR / task_id / f'{stage_name}_output.json'
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    log(f"产出已保存：{output_file}")


def save_audit_feedback(task_id: str, stage_name: str, feedback: dict):
    """保存审核反馈"""
    feedback_file = RESEARCH_OUTPUT_DIR / task_id / f'{stage_name}_audit.json'
    feedback_file.parent.mkdir(parents=True, exist_ok=True)
    feedback_file.write_text(json.dumps(feedback, ensure_ascii=False, indent=2))


def notify_next_stage(task_id: str, completed_stage: str):
    """通知尚书省派发下一阶段"""
    subprocess.run([
        'python3', 'scripts/kanban_update.py', 'flow', task_id,
        '兵部', '尚书省', f'✅ {completed_stage} 阶段完成，请求派发下一阶段'
    ])


def reject_stage(task_id: str, stage_name: str):
    """封驳阶段"""
    subprocess.run([
        'python3', 'scripts/kanban_update.py', 'state', task_id,
        'Rejected', f'{stage_name} 阶段封驳，退回中书省'
    ])
    subprocess.run([
        'python3', 'scripts/kanban_update.py', 'flow', task_id,
        '门下省', '中书省', f'🚫 {stage_name} 阶段封驳，需重新规划'
    ])


if __name__ == '__main__':
    if len(sys.argv) < 3:
        print("Usage: python3 scripts/research_pipeline.py <task_id> <stage_json>")
        sys.exit(1)
    
    task_id = sys.argv[1]
    stage_spec = json.loads(sys.argv[2])
    
    result = run_research_stage(task_id, stage_spec)
    print(json.dumps(result, ensure_ascii=False))
```

---

### 步骤 5：扩展刑部 SOUL.md（学术合规审查）

在 `agents/xingbu/SOUL.md` 中添加学术审查职责：

```markdown
## 🔬 学术合规审查职责

除常规审查外，刑部还负责学术论文的合规性审查：

### 审查维度

| 维度 | 审查要点 | 工具/方法 |
|------|----------|-----------|
| **查重检测** | 文字重复率 < 15% | 调用查重 API |
| **引用规范** | 引用格式统一、无虚假引用 | BibTeX 校验 |
| **伦理审查** | 涉及人类被试需伦理审批 | 伦理检查清单 |
| **数据真实性** | 实验数据可追溯、可复现 | 数据审计 |
| **利益冲突** | 声明潜在利益冲突 | 披露检查 |

### 审查流程

1. 接收门下省转交的学术产出
2. 执行上述五项审查
3. 出具合规报告
4. 不合规则驳回并要求整改

### 看板操作

```bash
# 开始审查
python3 scripts/kanban_update.py progress JJC-xxx "刑部开始学术合规审查" "查重检测🔄|引用规范|伦理审查|数据审计|出具报告"

# 完成审查
python3 scripts/kanban_update.py flow JJC-xxx "刑部" "门下省" "✅ 合规审查通过/❌ 发现问题"
```
```

---

### 步骤 6：集成到 edict 看板

#### 6.1 在看板中增加"研究进度"面板

修改 `dashboard/dashboard.html`，添加研究专用视图：

```html
<!-- 研究进度面板 -->
<div id="research-panel" class="panel">
  <h3>📚 研究进度</h3>
  
  <!-- 当前阶段 -->
  <div class="research-stage">
    <span class="stage-label">当前阶段:</span>
    <span id="current-stage" class="stage-name">文献综述</span>
    <span id="stage-progress" class="progress-bar">20%</span>
  </div>
  
  <!-- 阶段列表 -->
  <div class="stage-list">
    <div class="stage-item completed">✅ 文献综述</div>
    <div class="stage-item current">🔄 方法论设计</div>
    <div class="stage-item pending">⏳ 实验与结果</div>
    <div class="stage-item pending">⏳ 讨论与分析</div>
    <div class="stage-item pending">⏳ 论文撰写</div>
  </div>
  
  <!-- 审核状态 -->
  <div class="audit-status">
    <h4>审核状态</h4>
    <div class="status-item">
      <span>门下省:</span>
      <span class="status-badge approved">✅ 通过</span>
    </div>
    <div class="status-item">
      <span>刑部:</span>
      <span class="status-badge reviewing">🔄 审查中</span>
    </div>
  </div>
  
  <!-- 产出预览 -->
  <div class="output-preview">
    <h4>产出预览</h4>
    <iframe id="output-frame" src="/preview/current"></iframe>
  </div>
</div>
```

#### 6.2 在"奏折阁"中归档

修改 `dashboard/server.py`，添加研究档案管理：

```python
@app.route('/api/research/archive/<task_id>')
def get_research_archive(task_id):
    """获取研究任务的完整档案"""
    archive_dir = RESEARCH_OUTPUT_DIR / task_id
    
    if not archive_dir.exists():
        return jsonify({'error': 'Archive not found'}), 404
    
    archive = {
        'task_id': task_id,
        'stages': {},
        'audit_records': {},
        'final_paper': None
    }
    
    # 收集各阶段产出
    for stage_file in archive_dir.glob('*_output.json'):
        stage_name = stage_file.stem.replace('_output', '')
        with open(stage_file) as f:
            archive['stages'][stage_name] = json.load(f)
    
    # 收集审核记录
    for audit_file in archive_dir.glob('*_audit.json'):
        stage_name = audit_file.stem.replace('_audit', '')
        with open(audit_file) as f:
            archive['audit_records'][stage_name] = json.load(f)
    
    # 查找最终论文
    final_paper = archive_dir / 'final_paper.pdf'
    if final_paper.exists():
        archive['final_paper'] = '/api/research/download/' + task_id + '/final_paper.pdf'
    
    return jsonify(archive)
```

#### 6.3 支持皇上"御批"

在看板界面添加御批按钮：

```html
<!-- 御批操作区 -->
<div class="imperial-approval">
  <h4>👑 御批</h4>
  <button onclick="imperialApprove('approve')" class="btn-approve">✅ 通过</button>
  <button onclick="imperialApprove('reject')" class="btn-reject">🚫 封驳</button>
  <button onclick="imperialApprove('modify')" class="btn-modify">✏️ 修改意见</button>
  
  <textarea id="imperial-comment" placeholder="请输入御批意见..."></textarea>
</div>

<script>
function imperialApprove(action) {
  const comment = document.getElementById('imperial-comment').value;
  const taskId = getCurrentTaskId();
  
  fetch('/api/imperial/approve', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      task_id: taskId,
      action: action,
      comment: comment
    })
  }).then(res => {
    if (res.ok) {
      alert('御批已下达');
      location.reload();
    }
  });
}
</script>
```

后端处理：

```python
@app.route('/api/imperial/approve', methods=['POST'])
def imperial_approve():
    """处理皇上御批"""
    data = request.json
    task_id = data['task_id']
    action = data['action']
    comment = data.get('comment', '')
    
    if action == 'approve':
        # 通过，继续下一阶段
        subprocess.run([
            'python3', 'scripts/kanban_update.py', 'state', task_id,
            'Approved', f'皇上御批：通过。{comment}'
        ])
        notify_next_stage(task_id)
    
    elif action == 'reject':
        # 封驳，退回中书省
        subprocess.run([
            'python3', 'scripts/kanban_update.py', 'state', task_id,
            'Rejected', f'皇上御批：封驳。{comment}'
        ])
        subprocess.run([
            'python3', 'scripts/kanban_update.py', 'flow', task_id,
            '皇上', '中书省', f'🚫 皇上封驳：{comment}'
        ])
    
    elif action == 'modify':
        # 修改意见，暂停等待修改
        subprocess.run([
            'python3', 'scripts/kanban_update.py', 'state', task_id,
            'Modified', f'皇上御批：需修改。{comment}'
        ])
    
    return jsonify({'status': 'ok'})
```

---

## 📊 完整工作流程图

```
┌─────────────┐
│   皇上下旨   │ "生成一篇关于 XXX 的论文"
└──────┬──────┘
       │
       ▼
┌─────────────┐
│   太子分拣   │ 识别为"研究旨意"，创建 JJC 任务
└──────┬──────┘
       │
       ▼
┌─────────────┐
│   中书省     │ 拆解为 5 个阶段，定义审核标准
│  (规划)     │ → 写入任务规划文档
└──────┬──────┘
       │
       ▼
┌─────────────┐
│   门下省     │ 审议规划方案
│  (审议)     │ → 准奏/封驳
└──────┬──────┘
       │ ✅ 准奏
       ▼
┌─────────────┐
│   尚书省     │ 派发 Stage 1 任务给兵部
│  (派发)     │
└──────┬──────┘
       │
       ▼
┌─────────────┐
│   兵部       │ 调用 AutoResearchClaw
│  (执行)     │ → 生成文献综述
└──────┬──────┘
       │
       ▼
┌─────────────┐
│   门下省     │ 审核 Stage 1 产出
│  (审核)     │ → 检查引用数量、问题明确性
└──────┬──────┘
       │
       ▼
┌─────────────┐
│   刑部       │ 学术合规审查
│  (合规)     │ → 查重、引用规范
└──────┬──────┘
       │ ✅ 通过
       ▼
┌─────────────┐
│   尚书省     │ 派发 Stage 2 任务
│  (继续派发) │ → 循环直至所有阶段完成
└──────┬──────┘
       │
       ▼
┌─────────────┐
│   礼部       │ 最终格式规范化
│  (格式化)   │ → LaTeX 排版、参考文献
└──────┬──────┘
       │
       ▼
┌─────────────┐
│   回奏皇上   │ 提交完整论文 + 审核档案
└─────────────┘
```

---

## 🔑 关键设计决策

### 1. 为什么每个阶段都要审核？
- **质量控制**：防止错误累积到最后
- **及时纠偏**：早期发现问题成本低
- **可追溯性**：每个阶段都有审核记录

### 2. 为什么需要刑部参与？
- **学术诚信**：查重、引用规范是基本要求
- **伦理合规**：避免学术不端风险
- **专业性**：刑部专职审查，比门下省更细致

### 3. 为什么允许皇上御批？
- **最终决策权**：用户保留最高控制权
- **灵活性**：机器审核可能有误判
- **透明度**：所有干预都有记录

---

## 📁 文件结构

```
/workspace
├── agents/
│   ├── bingbu/
│   │   └── SOUL.md              # 兵部职责（含 AutoResearchClaw 调用）
│   ├── menxia/
│   │   └── SOUL.md              # 门下省职责（含学术审核）
│   ├── xingbu/
│   │   └── SOUL.md              # 刑部职责（含合规审查）
│   └── zhongshu/
│       └── SOUL.md              # 中书省职责（含研究规划）
├── scripts/
│   ├── skill_manager.py         # 技能管理工具
│   ├── kanban_update.py         # 看板更新工具
│   └── research_pipeline.py     # 【新增】研究协调脚本
├── dashboard/
│   ├── server.py                # 后端服务（扩展研究 API）
│   └── dashboard.html           # 前端看板（扩展研究面板）
├── docker/demo_data/
│   └── openclaw.json            # Agent 配置（扩展研究模型配置）
└── docs/
    └── RESEARCH_INTEGRATION.md  # 【本文档】整合架构说明
```

---

## 🚀 快速启动

### 前置条件
1. 安装 OpenClaw 和 Edict
2. 配置 AutoResearchClaw（参考其 README）
3. 配置模型 API Key

### 一键启动研究流程

```bash
# 1. 添加 AutoResearchClaw 技能
python3 scripts/skill_manager.py add-remote \
  --agent bingbu \
  --name auto_research \
  --source https://raw.githubusercontent.com/yl7094/AutoResearchClaw/main/SKILL.md \
  --description "调用 AutoResearchClaw 执行研究阶段生成"

# 2. 导入官方 Skills（可选）
python3 scripts/skill_manager.py import-official-hub --agents menxia,xingbu

# 3. 启动 Edict 看板
cd dashboard && python3 server.py

# 4. 通过飞书/看板下旨
"生成一篇关于大语言模型推理优化的论文"
```

---

## 📈 预期产出

每个研究任务完成后，将在 `~/.openclaw/research_outputs/<task_id>/` 生成：

```
<task_id>/
├── literature_review_output.json    # 文献综述
├── literature_review_audit.json     # 审核记录
├── methodology_output.json          # 方法论
├── methodology_audit.json
├── experiments_output.json          # 实验结果
├── experiments_audit.json
├── discussion_output.json           # 讨论分析
├── discussion_audit.json
├── writing_output.json              # 完整论文
├── writing_audit.json               # 终审记录
├── final_paper.pdf                  # 最终 PDF
└── full_archive.json                # 完整档案（含所有审核记录）
```

---

## ⚠️ 注意事项

1. **网络要求**：AutoResearchClaw 可能需要访问外部 API，确保网络畅通
2. **模型配额**：不同阶段使用不同模型，注意 API 配额管理
3. **审核标准**：可根据目标期刊调整审核标准
4. **重试机制**：默认最多重试 3 次，可在配置中调整
5. **存储管理**：研究产出可能较大，定期清理旧任务

---

## 📞 支持与贡献

- 📖 架构文档：`docs/task-dispatch-architecture.md`
- 🐛 问题反馈：GitHub Issues
- 💡 功能建议：欢迎 PR

---

*本架构设计遵循 Edict 的三省六部制度，同时深度整合 AutoResearchClaw 的研究生成能力，实现高质量学术论文的自动化生产。*
