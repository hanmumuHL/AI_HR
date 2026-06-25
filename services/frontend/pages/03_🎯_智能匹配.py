"""智能匹配 — HR (写) + Leader (只读)"""

import streamlit as st
import pandas as pd
from utils.permissions import require_page_access
from services.api_client import api_get, api_post, api_upload

require_page_access("matching")

st.title("🎯 智能匹配")

# ══════════════════════════════════════════════════════════
# Tab 1: JD 上传解析
# Tab 2: 人岗匹配
# Tab 3: 历史记录
# ══════════════════════════════════════════════════════════

tab_jd, tab_match, tab_history = st.tabs(["📋 JD上传解析", "🎯 人岗匹配", "📜 历史记录"])

# ══════════════════════════════════════════════════════════
# Tab 1: JD 上传解析
# ══════════════════════════════════════════════════════════

with tab_jd:
    st.subheader("📋 上传职位描述")

    uploaded_jd = st.file_uploader(
        "上传 JD 文件",
        type=["pdf", "docx", "doc", "txt"],
        accept_multiple_files=False,
        help="支持 PDF、Word、TXT 格式",
        key="jd_uploader",
    )

    if uploaded_jd:
        st.info(f"📎 已选择: {uploaded_jd.name} ({uploaded_jd.size / 1024:.1f} KB)")

        if st.button("🚀 开始解析 JD", type="primary", use_container_width=True, key="btn_parse_jd"):
            with st.spinner("解析中，请稍候..."):
                try:
                    resp = api_upload(
                        "/api/jd/analyze",
                        files={"file": (uploaded_jd.name, uploaded_jd.getvalue(),
                                        uploaded_jd.type or "application/octet-stream")},
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        st.session_state["last_jd_result"] = data
                        st.success(f"✅ {data.get('message', '解析完成')}")
                        st.rerun()
                    else:
                        detail = resp.json().get("detail", "解析失败")
                        st.error(f"❌ {detail}")
                except Exception as e:
                    st.error(f"❌ 请求失败: {e}")

    # 显示解析结果
    jd_result = st.session_state.get("last_jd_result")
    if jd_result and jd_result.get("parsed_data"):
        parsed = jd_result["parsed_data"]

        st.divider()
        st.subheader(f"📋 解析结果 — {parsed.get('title', '未知岗位')}")

        # 基本信息
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("职位", parsed.get("title") or "—")
        col2.metric("部门", parsed.get("department") or "—")
        col3.metric("职级", parsed.get("level_required") or "—")
        col4.metric("薪资", parsed.get("salary_range") or "—")

        # 技能要求
        skills = parsed.get("required_skills", [])
        if skills:
            st.markdown("### 🛠 技能要求")
            skill_data = []
            for s in skills:
                skill_data.append({
                    "技能": s.get("name", ""),
                    "类别": s.get("category", ""),
                    "权重": s.get("weight", 1.0),
                    "必须": "✅" if s.get("mandatory") else "⚪",
                    "最低年限": f"{s.get('min_years', 0)}年",
                })
            st.dataframe(pd.DataFrame(skill_data), use_container_width=True, hide_index=True)

        # 学历要求
        educations = parsed.get("required_education", [])
        if educations:
            st.markdown("### 🎓 学历要求")
            edu_cols = st.columns(len(educations))
            for i, edu in enumerate(educations):
                with edu_cols[i]:
                    st.markdown(
                        f"**{edu.get('degree', '')}**  \n"
                        f"专业: {edu.get('major', '—')}  \n"
                        f"学校: {edu.get('school', '—')}"
                    )

        # 职责
        responsibilities = parsed.get("responsibilities", [])
        if responsibilities:
            st.markdown("### 📝 岗位职责")
            for r in responsibilities:
                st.markdown(f"- {r}")

        # 加分项
        nice_to_have = parsed.get("nice_to_have", [])
        if nice_to_have:
            st.markdown("### ⭐ 加分项")
            st.caption(" · ".join(nice_to_have))

        # 摘要
        if parsed.get("summary"):
            st.markdown("### 💡 AI 摘要")
            st.info(parsed["summary"])

        st.caption(f"🆔 Job ID: `{jd_result.get('job_id')}`")

# ══════════════════════════════════════════════════════════
# Tab 2: 人岗匹配
# ══════════════════════════════════════════════════════════

with tab_match:
    st.subheader("🎯 执行人岗匹配")

    # 获取岗位列表
    try:
        resp_jobs = api_get("/api/jd/")
        jobs_data = resp_jobs.json() if resp_jobs.status_code == 200 else {"jobs": []}
        jobs_list = jobs_data.get("jobs", [])
    except Exception:
        jobs_list = []

    # 获取候选人列表
    try:
        resp_candidates = api_get("/api/resume/")
        candidates_data = resp_candidates.json() if resp_candidates.status_code == 200 else {"candidates": []}
        candidates_list = candidates_data.get("candidates", [])
    except Exception:
        candidates_list = []

    col_left, col_right = st.columns([1, 1])

    with col_left:
        # 选择岗位
        match_mode = st.radio("匹配模式", ["按岗位匹配候选人", "按候选人匹配岗位"], horizontal=True)

        if match_mode == "按岗位匹配候选人":
            job_options = {f"{j.get('title', '')} ({j.get('id', '')[:8]}...)": j["id"] for j in jobs_list}
            selected_job_label = st.selectbox("选择岗位", list(job_options.keys()), key="select_job")
            selected_job_id = job_options.get(selected_job_label, "")

            # 也可以直接使用刚解析的 JD
            last_jd = st.session_state.get("last_jd_result", {})
            if last_jd and last_jd.get("job_id"):
                if st.checkbox("使用刚解析的 JD", value=True):
                    selected_job_id = last_jd["job_id"]
                    st.caption(f"使用: {last_jd.get('parsed_data', {}).get('title', '')} ({selected_job_id})")

            candidate_id = None
        else:
            candidate_options = {f"{c.get('name', '')} ({c.get('id', '')[:8]}...)": c["id"] for c in candidates_list}
            selected_candidate_label = st.selectbox("选择候选人", list(candidate_options.keys()), key="select_candidate")
            candidate_id = candidate_options.get(selected_candidate_label, "")
            selected_job_id = None

        top_k = st.slider("粗筛数量 (Top-K)", 10, 100, 50, step=10)

    with col_right:
        st.markdown("### ⚙️ 匹配 Pipeline")
        st.markdown("""
        **三步精排流程：**
        1. 🔍 **向量粗筛** — Milvus BGE-M3 混合检索
        2. 🕸️ **图谱精排** — Neo4j 多维度路径匹配
        3. 🧠 **LLM 精排** — DeepSeek 可解释推理
        """)

        pipeline_weights = st.expander("⚖️ 图谱权重调整", expanded=False)
        with pipeline_weights:
            w_skill = st.slider("直接技能", 0.0, 1.0, 0.5, 0.05, key="w_skill")
            w_trans = st.slider("传递技能", 0.0, 1.0, 0.2, 0.05, key="w_trans")
            w_exp = st.slider("经验匹配", 0.0, 1.0, 0.2, 0.05, key="w_exp")
            w_edu = st.slider("学历匹配", 0.0, 1.0, 0.1, 0.05, key="w_edu")

    st.divider()

    if st.button("🚀 开始匹配", type="primary", use_container_width=True):
        if not selected_job_id and not candidate_id:
            st.error("请先选择岗位或候选人")
        else:
            with st.spinner("匹配中，正在执行三步 Pipeline..."):
                try:
                    payload = {
                        "job_id": selected_job_id,
                        "candidate_id": candidate_id,
                        "top_k": top_k,
                    }
                    if selected_job_id:
                        payload["job_ids"] = [selected_job_id]

                    resp = api_post("/api/matching/run", json=payload)

                    if resp.status_code == 200:
                        data = resp.json()
                        st.session_state["last_match_result"] = data
                        st.success(f"✅ 匹配完成！共 {data.get('total_candidates', 0)} 位候选人")
                        st.rerun()
                    else:
                        detail = resp.json().get("detail", "匹配失败")
                        st.error(f"❌ {detail}")
                except Exception as e:
                    st.error(f"❌ 请求失败: {e}")

    # 显示匹配结果
    match_result = st.session_state.get("last_match_result")
    if match_result and match_result.get("results"):
        st.divider()
        st.subheader(f"📊 匹配结果 — {match_result.get('job_title', '')}")

        results = match_result["results"]
        pipeline_info = match_result.get("pipeline_info", {})

        # Pipeline 统计
        col1, col2, col3 = st.columns(3)
        col1.metric("匹配岗位", match_result.get("job_title", "—"))
        col2.metric("匹配候选人", match_result.get("total_candidates", 0))
        col3.metric("Pipeline", pipeline_info.get("pipeline", "三步精排"))

        st.divider()

        # 排名结果
        for i, r in enumerate(results):
            rec = r.get("recommendation") or (
                "strong_recommend" if r.get("total_score", 0) >= 80 else
                "recommend" if r.get("total_score", 0) >= 65 else
                "consider" if r.get("total_score", 0) >= 50 else "not_recommend"
            )
            rec_icon = {"strong_recommend": "🏆", "recommend": "👍", "consider": "🤔", "not_recommend": "👎"}.get(rec, "❓")
            rec_color = {"strong_recommend": "green", "recommend": "blue", "consider": "orange", "not_recommend": "red"}.get(rec, "grey")

            with st.expander(
                f"#{i+1} {rec_icon} {r.get('candidate_name', '未知')} — "
                f"总分: {r.get('total_score', 0):.1f} | "
                f"图谱: {r.get('graph_score', 0):.3f}",
                expanded=(i < 3),
            ):
                cols = st.columns([3, 1])
                with cols[0]:
                    # 分数明细
                    score_cols = st.columns(4)
                    score_cols[0].metric("综合分", f"{r.get('total_score', 0):.1f}")
                    score_cols[1].metric("图谱分", f"{r.get('graph_score', 0):.3f}")
                    score_cols[2].metric("向量分", f"{r.get('vector_score') or '—'}")
                    score_cols[3].metric("LLM分", f"{r.get('llm_score') or '—'}")

                    # 推理
                    if r.get("reasoning"):
                        st.markdown(f"**💬 推荐理由:** {r['reasoning']}")

                    # 技能缺口
                    skill_gap = r.get("skill_gap", [])
                    if skill_gap:
                        st.markdown(f"**⚠️ 技能缺口:** {', '.join(skill_gap)}")

                with cols[1]:
                    st.markdown(f"### :{rec_color}[{rec_icon} {rec}]")
                    st.caption(f"🆔 `{r.get('candidate_id', '')[:12]}...`")

                # 图谱路径详情
                graph_path = r.get("graph_path")
                if graph_path and isinstance(graph_path, dict):
                    with st.expander("🔍 图谱匹配详情", expanded=False):
                        direct = graph_path.get("direct_matches", [])
                        transitive = graph_path.get("transitive_matches", [])
                        edu_match = graph_path.get("education_matches", [])
                        total_years = graph_path.get("total_years", 0)

                        st.caption(f"工作经验: {total_years:.1f} 年")
                        if direct:
                            st.markdown("**直接技能匹配:**")
                            for d in direct:
                                st.caption(f"  • {d.get('skill', '')} (L{d.get('candidate_level', 3)}, "
                                          f"权重{d.get('job_weight', 1.0)}, "
                                          f"{'必须' if d.get('mandatory') else '优先'})")
                        if transitive:
                            st.markdown("**传递技能匹配:**")
                            for t in transitive:
                                st.caption(f"  • {t.get('candidate_skill', '')} → {t.get('required_skill', '')} "
                                          f"(相似度{t.get('skill_similarity', 0):.2f})")
                        if edu_match:
                            st.markdown("**学历匹配:**")
                            for e in edu_match:
                                st.caption(f"  • {e.get('candidate_degree', '')} vs {e.get('required_degree', '')}")

        # 导出
        if results:
            st.divider()
            df = pd.DataFrame([
                {
                    "排名": i+1,
                    "候选人": r.get("candidate_name", ""),
                    "综合分": r.get("total_score", 0),
                    "图谱分": r.get("graph_score", 0),
                    "推荐": rec,
                    "理由": r.get("reasoning", ""),
                }
                for i, r in enumerate(results)
            ])
            st.dataframe(df, use_container_width=True, hide_index=True)

# ══════════════════════════════════════════════════════════
# Tab 3: 历史记录
# ══════════════════════════════════════════════════════════

with tab_history:
    st.subheader("📜 历史匹配记录")

    # 获取岗位列表用于筛选
    try:
        resp_jobs = api_get("/api/jd/")
        jobs_data = resp_jobs.json() if resp_jobs.status_code == 200 else {"jobs": []}
        jobs_list = jobs_data.get("jobs", [])
    except Exception:
        jobs_list = []

    if jobs_list:
        job_options = {"全部": None}
        job_options.update({f"{j.get('title', '')} ({j['id'][:8]}...)": j["id"] for j in jobs_list})
        selected_label = st.selectbox("按岗位筛选", list(job_options.keys()), key="history_filter")
        filter_job_id = job_options[selected_label]

        if filter_job_id:
            try:
                resp = api_get(f"/api/matching/history/{filter_job_id}")
                if resp.status_code == 200:
                    data = resp.json()
                    matches = data.get("matches", [])
                    if matches:
                        df = pd.DataFrame([
                            {
                                "排名": i+1,
                                "候选人": m.get("candidate_name", ""),
                                "综合分": m.get("score", 0),
                                "图谱分": m.get("graph_score") or "—",
                                "LLM分": m.get("llm_score") or "—",
                                "理由": m.get("reasoning", "")[:80] + "..." if len(m.get("reasoning", "")) > 80 else m.get("reasoning", ""),
                                "时间": m.get("created_at", "")[:19],
                            }
                            for i, m in enumerate(matches)
                        ])
                        st.dataframe(df, use_container_width=True, hide_index=True)
                    else:
                        st.info("该岗位暂无匹配记录")
            except Exception as e:
                st.error(f"获取历史失败: {e}")
        else:
            st.info("请选择一个岗位查看匹配历史")
    else:
        st.info("暂无岗位数据，请先上传 JD")
