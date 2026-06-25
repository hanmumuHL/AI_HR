"""
报表 Agent
SQL 聚合 + LLM 生成分析洞察
"""

from app.models.report import ReportData


async def generate_report_data(time_range: str, dimensions: list) -> ReportData:
    """生成报表数据 (Phase 4 实现)"""
    # TODO Phase 4
    return ReportData()
