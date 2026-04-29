"""
AI 分析模块 - 调用 Claude API 分析金融数据
"""
import os
import json
import logging
from datetime import datetime
from pathlib import Path
import anthropic

logger = logging.getLogger(__name__)

# Claude 客户端使用全局单例缓存，避免每次请求都重新创建连接对象。
client = None

# 对话历史保存路径
CHAT_LOG_DIR = Path(__file__).parent.parent / 'ai_chat_logs'
CHAT_LOG_DIR.mkdir(exist_ok=True)


def save_chat_to_file(role: str, content: str, session_id: str = None):
    """
    保存对话记录到本地 Markdown 文件
    """
    try:
        # 按日期保存 Markdown，便于直接用编辑器查看当天对话记录。
        today = datetime.now().strftime('%Y-%m-%d')
        log_file = CHAT_LOG_DIR / f'chat_{today}.md'
        
        time_str = datetime.now().strftime('%H:%M:%S')
        
        # 根据角色设置不同的格式
        if role == 'user':
            entry = f"\n---\n\n### 🧑 用户 ({time_str})\n\n{content}\n"
        elif role == 'assistant':
            entry = f"\n### 🤖 AI助手 ({time_str})\n\n{content}\n"
        else:
            entry = f"\n### 📊 {role} ({time_str})\n\n{content}\n"
        
        # 如果文件不存在，先写入标题
        if not log_file.exists():
            with open(log_file, 'w', encoding='utf-8') as f:
                f.write(f"# AI 对话记录 - {today}\n\n")
        
        with open(log_file, 'a', encoding='utf-8') as f:
            f.write(entry)
            
    except Exception as e:
        logger.error(f"保存对话记录失败: {e}")

def get_client():
    global client
    if client is None:
        # API Key 和可选中转地址都从环境变量读取，避免硬编码密钥。
        api_key = os.environ.get('ANTHROPIC_AUTH_TOKEN')
        base_url = os.environ.get('ANTHROPIC_BASE_URL', 'https://api.anthropic.com')
        
        if not api_key:
            logger.warning("ANTHROPIC_AUTH_TOKEN not set, AI analysis will use fallback")
            return None
        
        client = anthropic.Anthropic(
            api_key=api_key,
            base_url=base_url
        )
    return client


# 支持的模型列表
SUPPORTED_MODELS = [
    'claude-sonnet-4-5-20250929',
    'claude-opus-4-5-20251101'
]
DEFAULT_MODEL = 'claude-sonnet-4-5-20250929'


def analyze_financial_data(data: dict) -> dict:
    """
    使用 Claude 分析金融数据
    
    Args:
        data: {
            'model': 'claude-sonnet-4-5-20250929',  # 可选，指定模型
            'symbols': [{'symbol': 'USDCNY=X', 'name': '美元/人民币'}, ...],
            'dates': ['2025-01-01', ...],
            'summary': {
                'avg_change': 0.5,
                'volatility': 1.2,
                'best_performer': {'name': '黄金', 'change': 2.0},
                'worst_performer': {'name': '原油', 'change': -1.5},
                'anomalies': 3
            }
        }
    """
    # 如果没有配置 API Key，get_client 会返回 None，后面自动走本地兜底分析。
    claude_client = get_client()
    
    # 获取请求的模型，默认使用 Sonnet
    requested_model = data.get('model', DEFAULT_MODEL)
    if requested_model not in SUPPORTED_MODELS:
        requested_model = DEFAULT_MODEL
    
    if not claude_client:
        return fallback_analysis(data)
    
    try:
        # 获取时间范围信息
        summary = data.get('summary', {})
        dates = data.get('dates', [])
        date_range = summary.get('date_range', f"{dates[0] if dates else '未知'} ~ {dates[-1] if dates else '未知'}")
        trading_days = summary.get('trading_days', len(dates))
        days_requested = summary.get('days_requested', trading_days)
        
        # 构建提示词：把前端传来的统计摘要组织成 AI 可以理解的上下文。
        prompt = f"""你是 Claude Sonnet 4.5，由 Anthropic 开发的 AI 助手。
你正在作为专业的金融分析师工作。请分析以下金融市场数据，给出简洁有力的分析报告。

数据摘要：
- 分析资产：{', '.join([s['name'] for s in data.get('symbols', [])])}
- 数据范围：最近 {days_requested} 天（{trading_days} 个交易日）
- 日期区间：{date_range}
- 平均涨跌幅：{summary.get('avg_change', 0):.2f}%
- 市场波动率：{summary.get('volatility', 0):.2f}%
- 表现最佳：{summary.get('best_performer', {}).get('name', '未知')} (+{summary.get('best_performer', {}).get('change', 0):.2f}%)
- 表现最弱：{summary.get('worst_performer', {}).get('name', '未知')} ({summary.get('worst_performer', {}).get('change', 0):.2f}%)
- 异常波动点：{data.get('summary', {}).get('anomalies', 0)} 个

请用中文回答，包含以下内容（每项1-2句话）：
1. 📊 市场概况
2. 🏆 亮点分析
3. ⚠️ 风险提示
4. 💡 操作建议

保持专业但易懂，使用 emoji 增加可读性。"""

        print(f"[AI Debug] 分析请求模型: {requested_model}")
        
        message = claude_client.messages.create(
            model=requested_model,
            max_tokens=500,
            messages=[
                {"role": "user", "content": prompt}
            ]
        )
        
        print(f"[AI Debug] 分析实际返回模型: {message.model}")
        
        # Anthropic SDK 返回的是内容块数组，这里取第一段文本。
        analysis_text = message.content[0].text
        
        # 保存对话记录
        save_chat_to_file('system', f'数据分析请求 (模型: {message.model})', 'analysis')
        save_chat_to_file('assistant', analysis_text, 'analysis')
        
        return {
            'success': True,
            'source': 'claude',
            'model': message.model,
            'analysis': analysis_text,
            'tokens_used': message.usage.input_tokens + message.usage.output_tokens if message.usage else 0
        }
        
    except Exception as e:
        logger.error(f"Claude API error: {e}")
        return fallback_analysis(data, error=str(e))


def fallback_analysis(data: dict, error: str = None) -> dict:
    """
    当 OpenAI 不可用时的本地分析
    """
    summary = data.get('summary', {})
    avg_change = summary.get('avg_change', 0)
    volatility = summary.get('volatility', 0)
    best = summary.get('best_performer', {})
    worst = summary.get('worst_performer', {})
    anomalies = summary.get('anomalies', 0)
    
    # 生成规则分析文本；没有 AI 服务时，前端仍能看到可用的基础报告。
    trend = "上涨" if avg_change > 0.3 else "下跌" if avg_change < -0.3 else "横盘"
    vol_level = "高" if volatility > 2 else "中等" if volatility > 1 else "低"
    
    analysis = f"""📊 **市场概况**
当前市场呈现{trend}态势，平均涨跌幅 {avg_change:.2f}%，{vol_level}波动环境。

🏆 **亮点分析**
{best.get('name', '未知')} 表现最佳，涨幅 +{best.get('change', 0):.2f}%，领跑市场。

⚠️ **风险提示**
{worst.get('name', '未知')} 表现较弱 ({worst.get('change', 0):.2f}%)。"""
    
    if anomalies > 0:
        analysis += f"\n检测到 {anomalies} 个异常波动点，需关注极端风险。"
    
    if avg_change > 1 and volatility < 1.5:
        analysis += "\n\n💡 **操作建议**\n稳健上涨+低波动，可考虑持有或加仓。"
    elif avg_change < -1 and volatility > 2:
        analysis += "\n\n💡 **操作建议**\n下跌+高波动环境，建议谨慎观望，控制仓位。"
    else:
        analysis += "\n\n💡 **操作建议**\n市场震荡，建议灵活操作，注意止盈止损。"
    
    return {
        'success': True,
        'source': 'local',
        'model': 'rule-based',
        'analysis': analysis,
        'error': error
    }


def chat_with_ai(data: dict) -> dict:
    """
    AI 对话功能
    """
    # data 中包含当前问题、页面上下文和最近几轮历史对话。
    claude_client = get_client()
    question = data.get('question', '')
    context = data.get('context', {})
    history = context.get('history', [])
    
    # 获取请求的模型
    requested_model = data.get('model', DEFAULT_MODEL)
    if requested_model not in SUPPORTED_MODELS:
        requested_model = DEFAULT_MODEL
    
    if not claude_client:
        return {'success': True, 'source': 'local', 'answer': '抱歉，AI 服务暂不可用。'}
    
    try:
        # 构建对话消息。Claude messages API 使用 role/content 组成的数组。
        messages = []
        
        # 只带最近 6 条历史，既保留上下文，也避免 prompt 过长。
        for msg in history[-6:]:
            messages.append({
                "role": msg.get('role', 'user'),
                "content": msg.get('content', '')
            })
        
        # 添加当前问题
        symbols_info = ', '.join([s.get('name', s.get('symbol', '')) for s in context.get('symbols', [])])
        # 获取时间范围信息
        date_range = context.get('date_range', '')
        trading_days = context.get('trading_days', 0)
        days_requested = context.get('days_requested', trading_days)
        
        # 获取各资产表现数据
        asset_performance = context.get('asset_performance', [])
        performance_text = '\n'.join([
            f"  - {a.get('name', '未知')}: 期间均涨幅 {a.get('avg_change', 0)}%, 最近涨幅 {a.get('last_change', 0)}%"
            for a in asset_performance
        ]) if asset_performance else '暂无数据'
        
        # 把页面上已有的真实数据塞进上下文，约束 AI 不要凭空编造。
        system_context = f"""你是专业的金融分析助手。请严格基于以下真实数据来回答用户问题，不要编造数据。

【当前数据上下文】
- 数据范围：最近 {days_requested} 天（{trading_days} 个交易日）
- 日期区间：{date_range}
- 各资产实际表现：
{performance_text}

【回答要求】
1. 必须引用上述真实数据来支撑你的观点
2. 如果用户问的资产不在数据中，明确告知没有该数据
3. 不要给出没有数据支撑的预测
4. 用简洁专业的中文回答"""
        
        messages.append({
            "role": "user", 
            "content": f"{system_context}\n\n用户问题：{question}"
        })
        
        print(f"[AI Debug] 对话请求模型: {requested_model}")
        
        message = claude_client.messages.create(
            model=requested_model,
            max_tokens=500,
            messages=messages
        )
        
        # 打印实际模型信息
        print(f"[AI Debug] 对话实际返回模型: {message.model}")
        
        answer = message.content[0].text
        
        # 保存对话记录
        save_chat_to_file('user', question, 'chat')
        save_chat_to_file('assistant', answer, 'chat')
        
        return {
            'success': True,
            'source': 'claude',
            'answer': answer
        }
        
    except Exception as e:
        logger.error(f"Chat API error: {e}")
        return {'success': True, 'source': 'local', 'answer': f'抱歉，请求失败：{str(e)}'}
