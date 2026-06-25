"""简历上传解析 — 仅 HR"""

import streamlit as st
from utils.permissions import require_page_access
from services.api_client import api_upload

require_page_access("resume")

st.title("📄 简历上传与解析")

# ── 简历列表（左侧） ──
col_upload, col_list = st.columns([2, 1])

with col_upload:
    uploaded_file = st.file_uploader(
        "上传简历文件",
        type=["pdf", "docx", "doc", "txt"],
        accept_multiple_files=False,
        help="支持 PDF、Word、TXT 格式，解析需要约 10-30 秒",
    )

    if uploaded_file:
        st.info(f"📎 已选择: {uploaded_file.name} ({uploaded_file.size / 1024:.1f} KB)")

        if st.button("🚀 开始解析", type="primary", use_container_width=True):
            with st.spinner("解析中，请稍候..."):
                try:
                    resp = api_upload(
                        "/api/resume/upload",
                        files={"file": (uploaded_file.name, uploaded_file.getvalue(),
                                        uploaded_file.type or "application/octet-stream")},
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        st.session_state["last_parse_result"] = data
                        st.success(f"✅ {data.get('message', '解析完成')}")
                        st.rerun()
                    else:
                        detail = resp.json().get("detail", "解析失败")
                        st.error(f"❌ {detail}")
                except Exception as e:
                    st.error(f"❌ 请求失败: {e}")

# ── 解析结果展示 ──
result = st.session_state.get("last_parse_result")
if result and result.get("parsed_data"):
    parsed = result["parsed_data"]
    basic = parsed.get("basic", {})
    skills = parsed.get("skills", [])
    experiences = parsed.get("experiences", [])
    educations = parsed.get("educations", [])
    projects = parsed.get("projects", [])

    st.divider()
    st.subheader(f"📋 解析结果 — {basic.get('name', '未知')}")

    # 基本信息
    st.markdown("### 📝 基本信息")
    cols = st.columns(4)
    cols[0].metric("姓名", basic.get("name") or "—")
    cols[1].metric("工作年限", f"{basic.get('total_years', 0) or 0} 年")
    cols[2].metric("职级", basic.get("current_level") or "—")
    cols[3].metric("语言", ", ".join(basic.get("languages", [])) or "—")
    st.caption(f"📧 {basic.get('email') or '—'} | 📱 {basic.get('phone') or '—'}")

    # 技能
    if skills:
        st.markdown("### 🛠 技能")
        skill_cols = st.columns(4)
        for i, s in enumerate(skills):
            with skill_cols[i % 4]:
                level_bar = "█" * s.get("level", 3) + "░" * (5 - s.get("level", 3))
                st.markdown(
                    f"**{s.get('name')}**  \n"
                    f"{s.get('category', '')}  \n"
                    f"`{level_bar}` {s.get('years', 0)}年"
                )

    # 工作经历
    if experiences:
        st.markdown("### 💼 工作经历")
        for exp in experiences:
            with st.expander(
                f"{exp.get('title')} @ {exp.get('company_name')} "
                f"({exp.get('start_date', '')} ~ {exp.get('end_date', '')})"
            ):
                st.caption(f"⏱ {exp.get('duration_months', 0)} 个月 | 角色: {exp.get('role', '—')}")
                st.text(exp.get("description", ""))

    # 教育
    if educations:
        st.markdown("### 🎓 教育经历")
        edu_cols = st.columns(len(educations))
        for i, edu in enumerate(educations):
            with edu_cols[i]:
                st.markdown(
                    f"**{edu.get('degree', '')}**  \n"
                    f"{edu.get('major', '')}  \n"
                    f"🏫 {edu.get('school', '')}  \n"
                    f"📅 {edu.get('start_year', '')} ~ {edu.get('end_year', '')}"
                )

    # 项目
    if projects:
        st.markdown("### 📂 项目经验")
        for proj in projects:
            with st.expander(f"{proj.get('name')} — {proj.get('role', '')}"):
                st.text(proj.get("description", ""))
                if proj.get("tech_stack"):
                    st.caption(f"技术栈: {', '.join(proj['tech_stack'])}")

    # 摘要
    if parsed.get("summary"):
        st.markdown("### 💡 AI 评估")
        st.info(parsed["summary"])

    # 候选ID
    st.caption(f"🆔 Candidate ID: `{result.get('candidate_id')}` | Resume ID: `{result.get('resume_id')}`")

elif result and not result.get("parsed_data"):
    st.warning("该简历暂无解析数据")
