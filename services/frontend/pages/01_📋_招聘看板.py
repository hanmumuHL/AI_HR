"""招聘看板 — HR + Leader 可见"""

import streamlit as st
from utils.permissions import require_page_access
from services.api_client import api_get

require_page_access("dashboard")

st.title("📋 招聘看板")

# ── 统计指标 ──
try:
    resp_jobs = api_get("/api/jd/")
    if resp_jobs.status_code == 200:
        jobs_data = resp_jobs.json()
        total_jobs = jobs_data.get("total", 0)
        open_jobs = sum(1 for j in jobs_data.get("jobs", []) if j.get("status") == "open")
    else:
        total_jobs = open_jobs = 0
except Exception:
    total_jobs = open_jobs = 0

try:
    resp_candidates = api_get("/api/resume/")
    if resp_candidates.status_code == 200:
        candidates_data = resp_candidates.json()
        total_candidates = candidates_data.get("total", 0)
        new_candidates = sum(1 for c in candidates_data.get("candidates", []) if c.get("status") == "new")
    else:
        total_candidates = new_candidates = 0
except Exception:
    total_candidates = new_candidates = 0

col1, col2, col3, col4 = st.columns(4)
col1.metric("在招岗位", open_jobs)
col2.metric("候选人总数", total_candidates)
col3.metric("新入库候选人", new_candidates)
col4.metric("岗位总数", total_jobs)

st.divider()

# ── 在招岗位列表 ──
st.subheader("📌 在招岗位")
try:
    if total_jobs > 0:
        for job in jobs_data.get("jobs", [])[:10]:
            cols = st.columns([3, 1, 1, 1])
            cols[0].markdown(f"**{job.get('title', '—')}**  \n{job.get('department', '')}")
            cols[1].caption(f"职级: {job.get('level_required', '—')}")
            cols[2].caption(f"薪资: {job.get('salary_range', '—')}")
            status_map = {"open": "🟢 开放", "closed": "🔴 关闭", "filled": "✅ 已招到", "cancelled": "⚫ 取消"}
            cols[3].caption(status_map.get(job.get('status', ''), job.get('status', '')))
    else:
        st.info("暂无岗位数据，请先上传 JD")
except Exception:
    st.info("暂无岗位数据")

st.divider()

# ── 最近候选人 ──
st.subheader("👥 最近候选人")
try:
    if total_candidates > 0:
        for c in candidates_data.get("candidates", [])[:10]:
            cols = st.columns([3, 1, 1, 1])
            cols[0].markdown(f"**{c.get('name', '—')}**  \n{c.get('email', '') or c.get('phone', '') or ''}")
            cols[1].caption(f"工作: {c.get('total_years', '—')}年")
            cols[2].caption(f"职级: {c.get('current_level', '—')}")
            status_map = {"new": "🆕 新入库", "contacted": "📞 已联系", "interviewing": "💬 面试中",
                          "offered": "📨 已Offer", "hired": "✅ 已入职", "rejected": "❌ 已淘汰"}
            cols[3].caption(status_map.get(c.get('status', ''), c.get('status', '')))
    else:
        st.info("暂无候选人数据，请先上传简历")
except Exception:
    st.info("暂无候选人数据")
