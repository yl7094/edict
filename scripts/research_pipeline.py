#!/usr/bin/env python3
"""
研究阶段执行与审核协调脚本

功能：
1. 监听尚书省派发的阶段任务
2. 调用兵部技能（即调用 AutoResearchClaw）生成内容
3. 将生成内容提交给门下省 + 刑部审核
4. 根据审核结果决定继续或重做

Usage:
    python3 scripts/research_pipeline.py <task_id> <stage_json>
    
Example:
    python3 scripts/research_pipeline.py JJC-20260101-001 '{"stage": "literature_review", "topic": "LLM 推理优化", "audit_criteria": {...}}'
"""

import json
import subprocess
import sys
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any

# 配置
RESEARCH_OUTPUT_DIR = Path.home() / '.openclaw' / 'research_outputs'
MAX_RETRIES = 3
SCRIPTS_DIR = Path(__file__).parent


def log(message: str):
    """记录日志"""
    timestamp = datetime.now().isoformat()
    print(f"[{timestamp}] {message}", flush=True)


def get_kanban_script() -> Path:
    """获取 kanban_update.py 脚本路径"""
    # 尝试多个可能的位置
    candidates = [
        SCRIPTS_DIR / 'kanban_update.py',
        Path(__file__).parent.parent / 'scripts' / 'kanban_update.py',
        Path.cwd() / 'scripts' / 'kanban_update.py',
    ]
    
    for candidate in candidates:
        if candidate.exists():
            return candidate
    
    raise FileNotFoundError("未找到 kanban_update.py 脚本")


def update_kanban_state(task_id: str, state: str, description: str):
    """更新看板状态"""
    try:
        script = get_kanban_script()
        subprocess.run([
            'python3', str(script), 'state', task_id, state, description
        ], check=False, capture_output=True)
        log(f"📋 看板状态更新：{task_id} -> {state}")
    except Exception as e:
        log(f"⚠️ 看板状态更新失败：{e}")


def update_kanban_flow(task_id: str, from_dept: str, to_dept: str, remark: str):
    """更新看板流转"""
    try:
        script = get_kanban_script()
        subprocess.run([
            'python3', str(script), 'flow', task_id, from_dept, to_dept, remark
        ], check=False, capture_output=True)
        log(f"📋 看板流转：{from_dept} -> {to_dept}: {remark}")
    except Exception as e:
        log(f"⚠️ 看板流转更新失败：{e}")


def update_kanban_progress(task_id: str, current_action: str, plan: str):
    """更新看板进度"""
    try:
        script = get_kanban_script()
        subprocess.run([
            'python3', str(script), 'progress', task_id, current_action, plan
        ], check=False, capture_output=True)
    except Exception as e:
        log(f"⚠️ 看板进度更新失败：{e}")


def call_auto_research(stage_spec: Dict[str, Any], task_id: str) -> Dict[str, Any]:
    """
    调用 AutoResearchClaw 执行研究阶段生成
    
    Args:
        stage_spec: 阶段规格，包含 stage_name, topic, audit_criteria 等
        task_id: 任务 ID
    
    Returns:
        生成结果字典
    """
    stage_name = stage_spec.get('stage', 'unknown')
    topic = stage_spec.get('topic', 'research')
    output_dir = RESEARCH_OUTPUT_DIR / f"{task_id}_{topic.replace(' ', '_').replace('/', '_')}" / stage_name
    
    # 构建命令
    cmd = [
        'python3', '-m', 'auto_research_claw', 'generate',
        '--stage', stage_name,
        '--topic', topic,
        '--output-dir', str(output_dir),
        '--task-id', task_id
    ]
    
    # 如果指定了审核标准，传入
    if 'audit_criteria' in stage_spec and stage_spec['audit_criteria']:
        cmd.extend(['--audit-criteria', json.dumps(stage_spec['audit_criteria'])])
    
    # 如果指定了模型，覆盖默认配置
    if 'model' in stage_spec:
        cmd.extend(['--model', stage_spec['model']])
    
    log(f"🔬 调用 AutoResearchClaw: {' '.join(cmd)}")
    update_kanban_progress(task_id, f"正在调用 AutoResearchClaw 生成{stage_name}内容", 
                          "准备环境🔄|生成内容|保存产出|提交审核")
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=stage_spec.get('timeout', 3600)  # 默认 1 小时超时
        )
        
        if result.returncode == 0:
            # 尝试解析输出
            try:
                output = json.loads(result.stdout.strip())
            except json.JSONDecodeError:
                output = {'content': result.stdout}
            
            log(f"✅ 阶段 {stage_name} 生成成功")
            update_kanban_progress(task_id, f"{stage_name} 内容生成完成", 
                                  "准备环境✅|生成内容✅|保存产出✅|提交审核🔄")
            
            return {
                'status': 'success',
                'content': output,
                'output_path': str(output_dir),
                'stage': stage_name,
                'task_id': task_id
            }
        else:
            error_msg = result.stderr or result.stdout or "未知错误"
            log(f"❌ 阶段 {stage_name} 生成失败：{error_msg}")
            return {
                'status': 'failed',
                'error': error_msg,
                'stage': stage_name,
                'task_id': task_id
            }
    except subprocess.TimeoutExpired:
        log(f"❌ 阶段 {stage_name} 生成超时")
        return {
            'status': 'timeout',
            'error': 'Generation timeout',
            'stage': stage_name,
            'task_id': task_id
        }
    except Exception as e:
        log(f"❌ 阶段 {stage_name} 异常：{e}")
        return {
            'status': 'error',
            'error': str(e),
            'stage': stage_name,
            'task_id': task_id
        }


def call_menxia_audit(content: Dict[str, Any], audit_criteria: Dict[str, Any], task_id: str) -> Dict[str, Any]:
    """
    调用门下省审核
    
    注意：这里通过 subagent 机制调用门下省，实际实现需要 openclaw 支持
    
    Args:
        content: 生成的内容
        audit_criteria: 审核标准
        task_id: 任务 ID
    
    Returns:
        审核结果字典
    """
    stage_name = content.get('stage', 'unknown')
    
    log(f"🔍 提交门下省审核：{stage_name}")
    update_kanban_state(task_id, 'Reviewing', f'门下省审核 {stage_name} 阶段产出')
    update_kanban_progress(task_id, "门下省正在审核学术质量", 
                          "完整性审查🔄|规范性审查|逻辑审查|出具结论")
    
    # 构建审核提示
    audit_prompt = f"""
🔍 门下省·学术审核

任务 ID: {task_id}
阶段：{stage_name}
审核标准：{json.dumps(audit_criteria, ensure_ascii=False, indent=2)}

待审内容路径：{content.get('output_path', 'N/A')}

请从以下维度审核：
1. 完整性：是否满足所有审核标准
2. 学术规范性：引用、格式、表述是否符合学术标准
3. 逻辑自洽性：论证是否严密

请返回 JSON 格式：
{{
  "approved": true/false,
  "feedback": "具体反馈意见",
  "suggestions": ["修改建议 1", "修改建议 2"]
}}
"""
    
    # TODO: 实际实现需要通过 openclaw 的 subagent 机制调用门下省
    # 这里提供两种方案：
    
    # 方案 1: 如果有 menxia agent 可直接调用
    # result = call_subagent('menxia', audit_prompt)
    
    # 方案 2: 暂时模拟审核结果（用于测试）
    # 实际部署时应替换为真实调用
    log("⚠️ 注意：当前为模拟审核模式，实际部署需配置门下省 subagent 调用")
    
    # 模拟审核通过（仅用于测试！）
    return {
        'approved': True,
        'feedback': '模拟审核通过 - 实际部署需配置真实审核',
        'suggestions': []
    }


def call_xingbu_compliance(content: Dict[str, Any], task_id: str) -> Dict[str, Any]:
    """
    调用刑部进行学术合规审查
    
    Args:
        content: 生成的内容
        task_id: 任务 ID
    
    Returns:
        合规审查结果
    """
    stage_name = content.get('stage', 'unknown')
    
    log(f"⚖️ 提交刑部学术合规审查：{stage_name}")
    update_kanban_progress(task_id, "刑部正在进行合规审查", 
                          "查重检测🔄|引用规范|伦理审查|数据审计|出具报告")
    
    # 刑部审查要点：
    # 1. 查重检测
    # 2. 引用规范性
    # 3. 伦理审查（如涉及人类被试）
    # 4. 数据真实性
    
    # TODO: 实际实现需要调用刑部 subagent 或专门的查重工具
    
    # 模拟合规审查（仅用于测试！）
    return {
        'compliant': True,
        'issues': [],
        'similarity_score': 0.0,  # 查重率
        'citation_check': 'passed',
        'ethics_check': 'passed'
    }


def save_stage_output(task_id: str, stage_name: str, result: Dict[str, Any]):
    """保存阶段产出"""
    output_file = RESEARCH_OUTPUT_DIR / task_id / f'{stage_name}_output.json'
    output_file.parent.mkdir(parents=True, exist_ok=True)
    
    # 添加元数据
    output_with_meta = {
        **result,
        'saved_at': datetime.now().isoformat(),
        'task_id': task_id,
        'stage': stage_name
    }
    
    output_file.write_text(json.dumps(output_with_meta, ensure_ascii=False, indent=2))
    log(f"💾 产出已保存：{output_file}")


def save_audit_feedback(task_id: str, stage_name: str, feedback: Dict[str, Any]):
    """保存审核反馈"""
    feedback_file = RESEARCH_OUTPUT_DIR / task_id / f'{stage_name}_audit.json'
    feedback_file.parent.mkdir(parents=True, exist_ok=True)
    
    feedback_with_meta = {
        **feedback,
        'saved_at': datetime.now().isoformat(),
        'task_id': task_id,
        'stage': stage_name
    }
    
    feedback_file.write_text(json.dumps(feedback_with_meta, ensure_ascii=False, indent=2))
    log(f"💾 审核反馈已保存：{feedback_file}")


def notify_next_stage(task_id: str, completed_stage: str):
    """通知尚书省派发下一阶段"""
    update_kanban_flow(task_id, '兵部', '尚书省', 
                      f'✅ {completed_stage} 阶段完成，请求派发下一阶段')
    log(f"📮 已通知尚书省派发下一阶段")


def reject_stage(task_id: str, stage_name: str, reason: str):
    """封驳阶段"""
    update_kanban_state(task_id, 'Rejected', f'{stage_name} 阶段封驳：{reason}')
    update_kanban_flow(task_id, '门下省', '中书省', 
                      f'🚫 {stage_name} 阶段封驳，需重新规划。原因：{reason}')
    log(f"🚫 阶段 {stage_name} 已封驳：{reason}")


def run_research_stage(task_id: str, stage_spec: Dict[str, Any]) -> Dict[str, Any]:
    """
    执行单个研究阶段的完整流程
    
    Args:
        task_id: 任务 ID
        stage_spec: 阶段规格
    
    Returns:
        执行结果
    """
    stage_name = stage_spec.get('stage', 'unknown')
    retry_count = 0
    
    while retry_count < MAX_RETRIES:
        log(f"\n{'='*60}")
        log(f"=== 开始执行阶段 {stage_name} (尝试 {retry_count + 1}/{MAX_RETRIES}) ===")
        log(f"{'='*60}\n")
        
        update_kanban_state(task_id, 'Doing', f'开始执行 {stage_name} 阶段')
        
        # 1. 调用 AutoResearchClaw 生成内容
        generation_result = call_auto_research(stage_spec, task_id)
        
        if generation_result['status'] != 'success':
            log(f"⚠️ 生成失败，准备重试...")
            retry_count += 1
            continue
        
        # 2. 门下省审核
        audit_criteria = stage_spec.get('audit_criteria', {})
        audit_result = call_menxia_audit(generation_result, audit_criteria, task_id)
        
        # 3. 刑部合规审查
        compliance_result = call_xingbu_compliance(generation_result, task_id)
        
        # 4. 综合判定
        if audit_result.get('approved', False) and compliance_result.get('compliant', False):
            log(f"✅ 阶段 {stage_name} 通过审核")
            update_kanban_progress(task_id, f"{stage_name} 审核通过", 
                                  "准备环境✅|生成内容✅|保存产出✅|提交审核✅")
            
            # 保存内容
            save_stage_output(task_id, stage_name, generation_result)
            
            # 通知尚书省派发下一阶段
            notify_next_stage(task_id, stage_name)
            
            return {
                'status': 'completed',
                'stage': stage_name,
                'output_path': generation_result['output_path'],
                'task_id': task_id
            }
        else:
            log(f"❌ 阶段 {stage_name} 审核未通过")
            
            # 记录审核意见
            save_audit_feedback(task_id, stage_name, {
                'audit': audit_result,
                'compliance': compliance_result
            })
            
            retry_count += 1
            
            if retry_count < MAX_RETRIES:
                log(f"🔄 准备第 {retry_count + 1} 次重试...")
    
    # 超过最大重试次数，封驳
    reason = '多次审核未通过'
    log(f"🚫 阶段 {stage_name} 多次审核未通过，封驳")
    reject_stage(task_id, stage_name, reason)
    
    return {
        'status': 'rejected',
        'stage': stage_name,
        'reason': reason,
        'task_id': task_id
    }


def main():
    """主函数"""
    if len(sys.argv) < 3:
        print("Usage: python3 scripts/research_pipeline.py <task_id> <stage_json>")
        print("")
        print("Arguments:")
        print("  task_id      - 任务 ID，如 JJC-20260101-001")
        print("  stage_json   - JSON 格式的阶段规格，包含以下字段:")
        print("    - stage: 阶段名称 (literature_review, methodology, experiments, discussion, writing)")
        print("    - topic: 研究主题")
        print("    - audit_criteria: 审核标准 (可选)")
        print("    - model: 使用的模型 (可选)")
        print("")
        print("Example:")
        print('  python3 scripts/research_pipeline.py JJC-20260101-001 \'{"stage": "literature_review", "topic": "LLM 推理优化"}\'')
        sys.exit(1)
    
    task_id = sys.argv[1]
    
    try:
        stage_spec = json.loads(sys.argv[2])
    except json.JSONDecodeError as e:
        print(f"❌ 无效的 JSON: {e}")
        sys.exit(1)
    
    # 验证必要字段
    if 'stage' not in stage_spec:
        print("❌ 缺少必要字段：stage")
        sys.exit(1)
    
    if 'topic' not in stage_spec:
        print("❌ 缺少必要字段：topic")
        sys.exit(1)
    
    # 确保输出目录存在
    RESEARCH_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    # 执行研究阶段
    result = run_research_stage(task_id, stage_spec)
    
    # 输出结果
    print("\n" + "="*60)
    print("执行结果:")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print("="*60)
    
    # 根据退出码
    if result['status'] == 'completed':
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == '__main__':
    main()
