# AI 招聘系统 — 总体架构与实施方案

> 基于 **LangChain + LangGraph Multi-Agent** 框架，结合 **Neo4j 知识图谱** 与 **Milvus 向量检索**，通过 **LangSmith** 全链路监控，以 **Streamlit** 为前端、**Spring Boot** 为网关层、**FastAPI** 为 AI 模型侧，构建面向企业实际招聘场景的智能化系统。

---

## 1. 整体架构总览

```
┌──────────────────────────────────────────────────────────┐
│                    前端 (Streamlit → React)               │
│              HR视图 / 领导视图 (角色隔离)                    │
└──────────────────────┬───────────────────────────────────┘
                       │ HTTPS (JWT)
┌──────────────────────▼───────────────────────────────────┐
│              Spring Boot 网关层 (Java 17+)                 │
│  ┌──────────┐  ┌──────────┐  ┌──────────────────────┐    │
│  │ 认证鉴权  │  │ 路由转发  │  │ 用户 & 部门 & 权限管理 │    │
│  │ JWT+RBAC │  │ (API GW) │  │ (HR / Leader / Admin)│    │
│  └──────────┘  └──────────┘  └──────────────────────┘    │
└──────────────────────┬───────────────────────────────────┘
                       │ REST
┌──────────────────────▼───────────────────────────────────┐
│              Python AI 模型服务层 (FastAPI)                 │
│                                                          │
│  ┌─────────────────────────────────────────────────┐     │
│  │          LangGraph Multi-Agent 编排引擎            │     │
│  │  ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐ ┌───────┐  │     │
│  │  │简历解析│ │JD分析 │ │人岗匹配│ │面试评估│ │报表生成│  │     │
│  │  │Agent │ │Agent │ │Agent │ │Agent │ │Agent  │  │     │
│  │  └──┬───┘ └──┬───┘ └──┬───┘ └──┬───┘ └──┬────┘  │     │
│  │     │        │        │        │        │        │     │
│  │     └────────┴──┬─────┴────────┴────────┘        │     │
│  │                 │                                 │     │
│  │   ┌─────────────▼──────────────┐                 │     │
│  │   │      知识图谱引擎 (RAG)      │                 │     │
│  │   │   Neo4j + Milvus 向量检索   │                 │     │
│  │   └────────────────────────────┘                 │     │
│  └─────────────────────────────────────────────────┘     │
│                                                          │
│  ┌──────────────┐  ┌──────────┐  ┌──────────────────┐    │
│  │  LangSmith   │  │  Neo4j   │  │  Milvus 向量库    │    │
│  │  全链路监控   │  │  图数据库 │  │                  │    │
│  └──────────────┘  └──────────┘  └──────────────────┘    │
│                                                          │
│  ┌──────────────────────────────────────────────────┐    │
│  │  存储层: MySQL (业务数据) + MinIO (文件存储)         │    │
│  └──────────────────────────────────────────────────┘    │
└──────────────────────────────────────────────────────────┘
```

---

## 2. 核心痛点 → AI 解决映射

| 招聘痛点 | AI 解决方案 | 对应 Agent |
|---------|------------|-----------|
| 海量简历筛选效率低 | 自动解析 + 语义匹配 + 排序 | 简历解析 Agent + 匹配 Agent |
| 人岗匹配主观性强 | 知识图谱 + 向量相似度 + 技能图谱对齐 | 匹配 Agent + 知识图谱引擎 |
| 面试问题缺乏针对性 | 基于 JD-简历 Gap 自动生成面试题 | 面试评估 Agent |
| 候选人信息碎片化 | 知识图谱构建候选人全维度画像 | 知识图谱引擎 |
| 领导层缺乏数据决策支撑 | 自动生成招聘漏斗/效率/质量报表 | 报表 Agent |
| 招聘流程不透明 | LangSmith 全链路可追溯 | LangSmith 监控 |
| 历史人才库复用难 | 知识图谱关联 + 向量检索复用 | 匹配 Agent + 知识图谱 |

---

## 3. 技术决策确认

| 决策点 | 方案 |
|--------|------|
| **LLM** | DeepSeek (主) + Qwen (备)，纯 API 调用，含熔断机制 |
| **Embedding** | 纯 API 调用 (dashscope / openai)，不本地部署 |
| **关系数据库** | MySQL 8.0 |
| **图数据库** | Neo4j 5.x Enterprise/Community (WSL2 Docker) |
| **向量数据库** | Milvus 2.4 (WSL2 Docker) |
| **部署方式** | Benchmark 阶段本地 WSL2 Docker 自建 |
| **前端 (Phase 1)** | Streamlit |
| **前端 (Phase 2)** | React + TypeScript + Ant Design |
| **图算法** | 高级图算法 (GDS: Louvain, PageRank, Node Similarity) |
| **面试系统** | 对接第三方面试平台 (Phase 2) |
| **多语言** | 中英文混合处理 |
| **简历来源** | 手动上传 (Phase 1)，后续对接招聘平台 API |

---

## 4. 项目结构

```
AI_HR/
├── docker/                          # Docker 编排
│   ├── docker-compose.yml           # 本地完整服务编排
│   ├── neo4j/
│   │   └── plugins/                 # APOC / GDS 插件
│   ├── mysql/
│   │   └── init.sql                 # 初始化建表脚本
│   └── nginx/
│       └── nginx.conf
│
├── services/
│   ├── gateway/                     # Spring Boot 网关
│   │   ├── pom.xml
│   │   └── src/main/java/com/recruit/gateway/
│   │       ├── GatewayApplication.java
│   │       ├── config/
│   │       │   ├── SecurityConfig.java        # Spring Security + JWT
│   │       │   └── CorsConfig.java
│   │       ├── auth/
│   │       │   ├── JwtTokenProvider.java
│   │       │   ├── JwtAuthFilter.java
│   │       │   └── AuthController.java
│   │       ├── rbac/
│   │       │   ├── Role.java                   # HR, LEADER, ADMIN
│   │       │   ├── PermissionEvaluator.java
│   │       │   └── DepartmentContext.java
│   │       ├── user/
│   │       │   ├── UserController.java
│   │       │   ├── UserService.java
│   │       │   └── UserRepository.java
│   │       └── proxy/
│   │           └── AiServiceRouter.java
│   │
│   ├── ai-service/                  # Python AI 核心服务 (FastAPI)
│   │   ├── pyproject.toml
│   │   ├── Dockerfile
│   │   ├── alembic/                 # 数据库迁移
│   │   └── app/
│   │       ├── main.py              # FastAPI 入口
│   │       ├── core/
│   │       │   ├── config.py        # 配置管理 (pydantic-settings)
│   │       │   ├── llm_factory.py   # LLM 工厂 + 熔断器
│   │       │   ├── circuit_breaker.py
│   │       │   └── langsmith_config.py
│   │       ├── api/                 # REST 接口
│   │       │   ├── resume.py
│   │       │   ├── jd.py
│   │       │   ├── matching.py
│   │       │   ├── interview.py
│   │       │   ├── report.py
│   │       │   └── communication.py
│   │       ├── agents/              # LangGraph Multi-Agent
│   │       │   ├── supervisor.py
│   │       │   ├── resume_parser.py
│   │       │   ├── jd_analyzer.py
│   │       │   ├── matcher.py
│   │       │   ├── interviewer.py
│   │       │   ├── reporter.py
│   │       │   └── communicator.py
│   │       ├── graph/               # Neo4j 知识图谱操作
│   │       │   ├── client.py
│   │       │   ├── candidate_ops.py
│   │       │   ├── job_ops.py
│   │       │   ├── matching_ops.py
│   │       │   └── similarity.py    # GDS 图算法
│   │       ├── rag/                 # 向量检索
│   │       │   ├── embedding.py
│   │       │   ├── milvus_client.py
│   │       │   └── retriever.py
│   │       ├── models/              # Pydantic 模型
│   │       │   ├── candidate.py
│   │       │   ├── job.py
│   │       │   ├── match.py
│   │       │   ├── interview.py
│   │       │   └── report.py
│   │       └── tools/               # Agent 工具
│   │           ├── db_tools.py
│   │           ├── graph_tools.py
│   │           └── file_tools.py
│   │
│   └── frontend/                    # Streamlit 前端 (Phase 1)
│       ├── Dockerfile
│       ├── requirements.txt
│       ├── app.py                   # 入口 + 路由
│       ├── pages/
│       │   ├── 01_📋_招聘看板.py
│       │   ├── 02_📄_简历上传解析.py
│       │   ├── 03_🎯_智能匹配.py
│       │   ├── 04_💬_面试管理.py
│       │   ├── 05_📊_报表中心.py
│       │   └── 06_⚙️_系统管理.py
│       ├── components/
│       │   ├── auth.py              # 登录组件
│       │   ├── candidate_card.py
│       │   ├── match_result.py
│       │   ├── graph_viz.py         # 知识图谱可视化 (pyvis)
│       │   └── report_charts.py     # 报表图表
│       ├── services/
│       │   ├── api_client.py        # 调用 Spring Gateway API
│       │   └── ai_client.py         # 调用 Python AI 服务
│       └── utils/
│           ├── session.py
│           └── lang.py              # 中英文切换
│
├── tests/                           # 测试
│   ├── unit/
│   └── integration/
│
└── docs/                            # 方案文档
    ├── architecture.md
    ├── api-spec.yaml                # OpenAPI 3.0
    └── knowledge-graph-schema.md
```

---

## 5. Docker Compose 本地环境

```yaml
version: '3.8'

services:
  # ── 基础设施 ──
  mysql:
    image: mysql:8.0
    environment:
      MYSQL_ROOT_PASSWORD: recruit123
      MYSQL_DATABASE: recruitment
      MYSQL_USER: recruit
      MYSQL_PASSWORD: recruit123
    ports:
      - "3306:3306"
    volumes:
      - mysqldata:/var/lib/mysql
      - ./mysql/init.sql:/docker-entrypoint-initdb.d/init.sql
    command: --character-set-server=utf8mb4 --collation-server=utf8mb4_unicode_ci

  neo4j:
    image: neo4j:5.21-enterprise
    environment:
      NEO4J_AUTH: neo4j/recruit123
      NEO4J_PLUGINS: '["apoc", "graph-data-science"]'
      NEO4J_server_memory_heap_initial__size: 1g
      NEO4J_server_memory_heap_max__size: 2g
    ports:
      - "7474:7474"
      - "7687:7687"
    volumes:
      - neo4jdata:/data
      - ./neo4j/plugins:/plugins

  etcd:
    image: quay.io/coreos/etcd:v3.5.5
    environment:
      ETCD_AUTO_COMPACTION_MODE: revision
      ETCD_AUTO_COMPACTION_RETENTION: "1000"
      ETCD_QUOTA_BACKEND_BYTES: "4294967296"

  minio:
    image: minio/minio:latest
    environment:
      MINIO_ROOT_USER: minioadmin
      MINIO_ROOT_PASSWORD: minioadmin
    ports:
      - "9000:9000"
      - "9001:9001"
    volumes:
      - miniodata:/data
    command: server /data --console-address ":9001"

  milvus:
    image: milvusdb/milvus:v2.4.0
    depends_on:
      - etcd
      - minio
    environment:
      ETCD_ENDPOINTS: etcd:2379
      MINIO_ADDRESS: minio:9000
    ports:
      - "19530:19530"
      - "9091:9091"

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"

  # ── 业务服务 ──
  gateway:
    build: ../services/gateway
    ports:
      - "8080:8080"
    depends_on:
      - mysql
      - redis
    environment:
      SPRING_PROFILES_ACTIVE: dev

  ai-service:
    build: ../services/ai-service
    ports:
      - "8000:8000"
    depends_on:
      - mysql
      - neo4j
      - milvus
      - redis
    environment:
      DEEPSEEK_API_KEY: ${DEEPSEEK_API_KEY}
      QWEN_API_KEY: ${QWEN_API_KEY}
      LANGSMITH_API_KEY: ${LANGSMITH_API_KEY}

  streamlit:
    build: ../services/frontend
    ports:
      - "8501:8501"
    depends_on:
      - gateway
      - ai-service

  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf
    depends_on:
      - streamlit
      - gateway

volumes:
  mysqldata:
  neo4jdata:
  miniodata:
```

---

## 6. MySQL 初始化脚本

```sql
-- docker/mysql/init.sql

CREATE TABLE IF NOT EXISTS users (
    id            VARCHAR(36) PRIMARY KEY,
    username      VARCHAR(100) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role          ENUM('HR','LEADER','ADMIN') NOT NULL,
    department    VARCHAR(100),
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS candidates (
    id            VARCHAR(36) PRIMARY KEY,
    name          VARCHAR(100),
    email         VARCHAR(200),
    phone         VARCHAR(50),
    total_years   DECIMAL(4,1),
    current_level VARCHAR(20),
    languages     JSON,
    embedding_id  VARCHAR(36),
    graph_node_id VARCHAR(100),
    status        ENUM('new','contacted','interviewing','offered','hired','rejected') DEFAULT 'new',
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS jobs (
    id            VARCHAR(36) PRIMARY KEY,
    title         VARCHAR(200) NOT NULL,
    department    VARCHAR(100),
    level_required VARCHAR(50),
    salary_range  VARCHAR(100),
    description   TEXT,
    requirements  JSON,
    embedding_id  VARCHAR(36),
    graph_node_id VARCHAR(100),
    status        ENUM('open','closed','filled','cancelled') DEFAULT 'open',
    created_by    VARCHAR(36),
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS resumes (
    id            VARCHAR(36) PRIMARY KEY,
    candidate_id  VARCHAR(36) NOT NULL,
    file_name     VARCHAR(255),
    file_path     VARCHAR(500),
    parsed_json   JSON,
    status        ENUM('uploaded','parsing','parsed','failed') DEFAULT 'uploaded',
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS interviews (
    id            VARCHAR(36) PRIMARY KEY,
    candidate_id  VARCHAR(36) NOT NULL,
    job_id        VARCHAR(36) NOT NULL,
    round         INT DEFAULT 1,
    status        ENUM('scheduled','in_progress','completed','evaluated') DEFAULT 'scheduled',
    questions     JSON,
    answers       JSON,
    score         DECIMAL(5,2),
    feedback      TEXT,
    scheduled_at  TIMESTAMP NULL,
    completed_at  TIMESTAMP NULL,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS match_history (
    id            VARCHAR(36) PRIMARY KEY,
    candidate_id  VARCHAR(36) NOT NULL,
    job_id        VARCHAR(36) NOT NULL,
    score         DECIMAL(5,2) NOT NULL,
    reasoning     TEXT,
    graph_path    JSON,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS communications (
    id            VARCHAR(36) PRIMARY KEY,
    candidate_id  VARCHAR(36) NOT NULL,
    job_id        VARCHAR(36),
    type          ENUM('interview_invite','offer','rejection','follow_up') NOT NULL,
    content       TEXT NOT NULL,
    language      VARCHAR(10) DEFAULT 'zh-CN',
    status        ENUM('draft','sent','failed') DEFAULT 'draft',
    sent_at       TIMESTAMP NULL,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

---

## 7. Multi-Agent 设计 (LangGraph)

### 7.1 Agent 角色与职责

```
                    ┌─────────────┐
                    │ Supervisor  │  ← 顶层调度，根据用户意图路由
                    │   Agent     │
                    └──────┬──────┘
           ┌───────┬───────┼───────┬───────┬───────┐
           ▼       ▼       ▼       ▼       ▼       ▼
       ┌──────┐┌──────┐┌──────┐┌──────┐┌──────┐┌──────┐
       │简历解析││JD解析││人岗匹配││面试  ││报表  ││沟通  │
       │Agent ││Agent ││Agent ││Agent ││Agent ││Agent │
       └──────┘└──────┘└──────┘└──────┘└──────┘└──────┘
```

| Agent | 核心能力 | 输入 | 输出 |
|-------|---------|------|------|
| **Supervisor Agent** | 意图识别、任务分解、Agent 调度 | 用户自然语言请求 | 子任务分配 |
| **简历解析 Agent** | PDF/DOCX 解析 → 结构化提取 (技能/学历/经历/项目) | 简历文件 | 结构化 Candidate 实体 |
| **JD 解析 Agent** | 职位描述 → 需求拆解 (硬技能/软技能/经验/学历) | JD 文本 | 结构化 Job 实体 |
| **人岗匹配 Agent** | 向量相似度 + 知识图谱推理 → 匹配打分 + 排序 | Candidate + Job | 匹配报告 + 评分 |
| **面试评估 Agent** | Gap 分析 → 生成个性化面试题 → 评估答案 | 匹配结果 + 候选人回答 | 面试评分 + 评估报告 |
| **报表 Agent** | 招聘全流程数据聚合 → 可视化数据生成 | 时间范围 + 维度 | 招聘漏斗/效率/质量报表 |
| **沟通 Agent** | 自动生成面试邀请/拒信/Offer 通知 | 模板 + 候选人信息 | 个性化沟通文案 |

### 7.2 LangGraph 状态图设计

```python
# agents/state.py
from typing import TypedDict, Annotated, List
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage


class RecruitmentState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    intent: str                            # 用户意图
    user_role: str                         # HR / LEADER / ADMIN (来自 JWT)
    department: str                        # 部门 (来自网关)
    candidates: List[dict]                 # 候选人列表
    jobs: List[dict]                       # 岗位列表
    match_results: List[dict]              # 匹配结果
    interview_questions: List[dict]        # 面试题目
    interview_answers: List[dict]          # 候选人作答
    report_data: dict                      # 报表数据
    communication_text: str                # 沟通文案
    status: str                            # running / completed / error
    error_info: str                        # 错误信息
    next_agent: str                        # 下一个 Agent 名称
```

```python
# agents/routes.py
from langgraph.graph import StateGraph, END

from .state import RecruitmentState
from .agents import (
    supervisor_node,
    resume_parser_node,
    jd_analyzer_node,
    matcher_node,
    interviewer_node,
    reporter_node,
    communicator_node,
)


def build_graph() -> StateGraph:
    graph = StateGraph(RecruitmentState)

    # 注册节点
    graph.add_node("supervisor", supervisor_node)
    graph.add_node("resume_parser", resume_parser_node)
    graph.add_node("jd_analyzer", jd_analyzer_node)
    graph.add_node("matcher", matcher_node)
    graph.add_node("interviewer", interviewer_node)
    graph.add_node("reporter", reporter_node)
    graph.add_node("communicator", communicator_node)

    # 入口
    graph.set_entry_point("supervisor")

    # 意图路由
    graph.add_conditional_edges(
        "supervisor",
        route_by_intent,
        {
            "parse_resume": "resume_parser",
            "analyze_jd": "jd_analyzer",
            "match": "matcher",
            "interview": "interviewer",
            "report": "reporter",
            "communicate": "communicator",
        }
    )

    # 所有子 Agent 完成后回到 supervisor
    for node in ["resume_parser", "jd_analyzer", "matcher",
                 "interviewer", "reporter", "communicator"]:
        graph.add_edge(node, "supervisor")

    # supervisor 结束条件
    graph.add_conditional_edges(
        "supervisor",
        lambda state: END if state["status"] == "completed" else "supervisor",
        {"__end__": END, "supervisor": "supervisor"},
    )

    return graph.compile()
```

### 7.3 Agent 工具集成

每个 Agent 拥有独立工具集：

| Agent | 工具 |
|-------|------|
| **ResumeParser** | `parse_pdf` / `parse_docx` / `extract_entities` / `write_to_neo4j` / `embed_to_milvus` |
| **JDAnalyzer** | `skill_normalization` / `extract_requirements` / `write_to_neo4j` / `embed_to_milvus` |
| **Matcher** | `vector_search` / `graph_path_match` / `skill_similarity_gds` / `llm_rank` |
| **Interviewer** | `gap_analysis` / `generate_questions` / `evaluate_answers` / `write_interview` |
| **Reporter** | `sql_aggregate` / `chart_data_builder` / `generate_insights` |
| **Communicator** | `template_render` / `multi_language_polish` / `write_communication` |

---

## 8. 知识图谱设计 (Neo4j)

### 8.1 实体与关系

```
实体:
  Candidate      ─ 候选人
  Job            ─ 招聘岗位
  Skill          ─ 技能 (编程语言/工具/软技能)
  Education      ─ 教育经历
  Experience     ─ 工作经历
  Company        ─ 公司
  Project        ─ 项目经验
  Interview      ─ 面试记录
  Certificate    ─ 证书/资质
  Department     ─ 部门

关系:
  (Candidate)-[:HAS_SKILL {level, years}]->(Skill)
  (Candidate)-[:HAS_EDUCATION]->(Education)
  (Candidate)-[:HAS_EXPERIENCE {duration_months}]->(Experience)
  (Candidate)-[:WORKED_ON {role}]->(Project)
  (Candidate)-[:APPLIED_FOR {timestamp}]->(Job)
  (Candidate)-[:MATCHED_TO {score, reasoning, matched_at}]->(Job)
  (Candidate)-[:HAS_INTERVIEW]->(Interview)-[:FOR_JOB]->(Job)
  (Candidate)-[:HAS_CERTIFICATE]->(Certificate)
  (Candidate)-[:SIMILAR_TO {score}]->(Candidate)

  (Experience)-[:AT_COMPANY]->(Company)
  (Project)-[:USES_TECH]->(Skill)

  (Job)-[:REQUIRES_SKILL {weight, mandatory, min_years}]->(Skill)
  (Job)-[:REQUIRES_EDUCATION {degree}]->(Education)
  (Job)-[:BELONGS_TO]->(Department)

  (Skill)-[:RELATED_TO {similarity}]->(Skill)
```

### 8.2 节点属性定义

```cypher
// Candidate
(:Candidate {
    id: String,
    name: String,
    email: String,
    phone: String,
    total_years: Float,
    current_level: String,          // junior / mid / senior / staff
    languages: [String],            // ["zh-CN", "en-US"]
    embedding_id: String,           // 指向 Milvus 的向量 ID
    created_at: DateTime
})

// Job
(:Job {
    id: String,
    title: String,
    department: String,
    level_required: String,
    salary_range: String,
    status: String,                 // open / closed / filled
    embedding_id: String,
    created_at: DateTime
})

// Skill
(:Skill {
    name: String,                   // "Python", "Spring Boot"
    category: String,               // programming / framework / soft / domain
    aliases: [String]               // ["JS", "JavaScript", "ECMAScript"]
})

// Education
(:Education {
    school: String,
    major: String,
    degree: String,                 // bachelor / master / phd
    start_year: Integer,
    end_year: Integer
})

// Experience
(:Experience {
    company: String,
    title: String,
    start_date: Date,
    end_date: Date,
    description: String
})

// Project
(:Project {
    name: String,
    description: String,
    tech_stack: [String],
    role: String
})

// Interview
(:Interview {
    id: String,
    round: Integer,                 // 初筛 / 技术面 / HR面 / 终面
    status: String,                 // scheduled / completed / evaluated
    score: Float,
    feedback: String,
    scheduled_at: DateTime
})
```

---

## 9. 高级图算法 (Neo4j GDS)

### 9.1 算法清单

| 算法 | 用途 | GDS 函数 |
|------|------|----------|
| **Node Similarity (Jaccard)** | 技能关联度计算 | `gds.nodeSimilarity` |
| **Louvain Community Detection** | 候选人社区发现 | `gds.louvain` |
| **PageRank** | 岗位-技能影响力排序 | `gds.pageRank` |
| **Path Scoring** | 人岗匹配精排 | Cypher + 加权路径 |

### 9.2 技能相似度传播

```
Skill ──[RELATED_TO]── Skill

用途: "Java → Spring Boot → 微服务" 技能树推理
匹配时不仅看直接技能匹配，还看技能关联链路的传递匹配
```

```python
# graph/similarity.py
async def compute_skill_similarity():
    """
    基于 GDS Node Similarity 计算技能关联度，
    写入 (s1)-[:RELATED_TO {similarity}]->(s2) 关系
    """
    query = """
    MATCH (s:Skill)
    WITH collect(s) AS skills
    CALL gds.graph.project(
        'skill-graph',
        'Skill',
        { RELATED_TO: { orientation: 'UNDIRECTED' } }
    )
    YIELD graphName
    CALL gds.nodeSimilarity.stream('skill-graph', {
        similarityCutoff: 0.3,
        degreeCutoff: 1
    })
    YIELD node1, node2, similarity
    RETURN gds.util.asNode(node1).name AS skill1,
           gds.util.asNode(node2).name AS skill2,
           similarity
    """
```

### 9.3 候选人社区发现

```
Candidate ──[SIMILAR_TO]── Candidate

用途: 识别候选人聚类 (后端/前端/AI/数据)，
     为 HR 推荐同类候选人
```

```python
# graph/similarity.py
async def detect_candidate_communities():
    """
    使用 Louvain 算法发现候选人社区，
    标注 community_id
    """
    query = """
    CALL gds.graph.project(
        'candidate-graph',
        ['Candidate', 'Skill'],
        { HAS_SKILL: { orientation: 'UNDIRECTED' } }
    )
    CALL gds.louvain.stream('candidate-graph')
    YIELD nodeId, communityId
    WHERE gds.util.asNode(nodeId).labels[0] = 'Candidate'
    RETURN gds.util.asNode(nodeId).id AS candidate_id, communityId
    """
```

### 9.4 人岗匹配核心算法

```
分 3 步:
  1. 向量检索粗筛: Milvus 中 Top-N 候选人
  2. 图路径精排:
     - 技能直接匹配 (HAS_SKILL ←→ REQUIRES_SKILL) 权重 × 年限
     - 技能传递匹配 (HAS_SKILL → RELATED_TO → REQUIRES_SKILL) 权重 × 衰减因子
     - 学历匹配 (HAS_EDUCATION ←→ REQUIRES_EDUCATION)
     - 经验年限匹配
  3. 生成可解释报告: LLM 根据图谱路径生成匹配理由
```

```python
# graph/matching_ops.py
async def graph_path_match(candidate_id: str, job_id: str) -> dict:
    """
    核心匹配 Cypher 查询
    """

    # 直接技能匹配: (c)-[:HAS_SKILL]->(s)<-[:REQUIRES_SKILL]-(j)
    direct_match = """
    MATCH (c:Candidate {id: $candidate_id})-[hc:HAS_SKILL]->(s:Skill)
          <-[rj:REQUIRES_SKILL]-(j:Job {id: $job_id})
    RETURN s.name AS skill,
           hc.level AS candidate_level,
           hc.years AS candidate_years,
           rj.weight AS job_weight,
           rj.mandatory AS mandatory,
           (CASE WHEN hc.years >= rj.min_years THEN 1.0
                 ELSE hc.years * 1.0 / rj.min_years END) AS year_match_score,
           rj.weight * hc.level AS direct_score
    """

    # 传递技能匹配: (c)-[:HAS_SKILL]->(s1)-[:RELATED_TO {similarity}]->(s2)
    #                 <-[:REQUIRES_SKILL]-(j)
    transitive_match = """
    MATCH (c:Candidate {id: $candidate_id})-[hc:HAS_SKILL]->(s1:Skill)
          -[r:RELATED_TO]->(s2:Skill)<-[rj:REQUIRES_SKILL]
          -(j:Job {id: $job_id})
    WHERE NOT (c)-[:HAS_SKILL]->(s2)  // 排除已有直接匹配
    RETURN s2.name AS required_skill,
           s1.name AS candidate_skill,
           r.similarity AS skill_similarity,
           hc.level * r.similarity * rj.weight * 0.7 AS transitive_score
    """

    # 学历匹配
    education_match = """
    MATCH (c:Candidate {id: $candidate_id})-[:HAS_EDUCATION]->(e:Education)
          <-[:REQUIRES_EDUCATION]-(j:Job {id: $job_id})
    ...
    """
```

### 9.5 PageRank 排序增强

```python
# graph/similarity.py
async def compute_skill_pagerank():
    """
    计算技能在岗位需求图谱中的中心度，
    帮助识别核心技能
    """
    query = """
    CALL gds.graph.project(
        'skill-pagerank',
        'Skill',
        'REQUIRES_SKILL'
    )
    CALL gds.pageRank.stream('skill-pagerank')
    YIELD nodeId, score
    RETURN gds.util.asNode(nodeId).name AS skill, score
    ORDER BY score DESC
    """
```

---

## 10. LLM 熔断机制

```
策略: 主备切换 + 熔断器 + Redis 状态共享

         ┌─────────────────────────────┐
         │      LLM Factory            │
         │  ┌───────────────────────┐  │
         │  │  CircuitBreakerPool   │  │
         │  │                       │  │
         │  │  DeepSeek ──[熔断]──▶ Qwen    │
         │  │  (primary)         (fallback) │
         │  │                       │  │
         │  │  第3备选: GLM-4 / Moonshot  │  │
         │  │         (仅极端情况)        │  │
         │  │                       │  │
         │  └───────────────────────┘  │
         └─────────────────────────────┘

所有 LLM 调用均为远程 API，零本地模型部署
```

```python
# core/circuit_breaker.py
from enum import Enum
from datetime import datetime, timedelta
from dataclasses import dataclass, field


class CircuitState(Enum):
    CLOSED = "closed"          # 正常
    OPEN = "open"              # 熔断
    HALF_OPEN = "half_open"    # 半开探测


@dataclass
class CircuitBreaker:
    name: str
    failure_threshold: int = 5         # 5次失败触发熔断
    recovery_timeout: int = 60          # 60秒后半开探测
    half_open_max: int = 3              # 半开时最多3次探测

    failure_count: int = 0
    half_open_count: int = 0
    state: CircuitState = CircuitState.CLOSED
    last_failure_time: datetime = field(default_factory=datetime.now)

    def is_available(self) -> bool:
        if self.state == CircuitState.CLOSED:
            return True
        if self.state == CircuitState.OPEN:
            if (datetime.now() - self.last_failure_time).seconds > self.recovery_timeout:
                self.state = CircuitState.HALF_OPEN
                self.half_open_count = 0
                return True
            return False
        if self.state == CircuitState.HALF_OPEN:
            return self.half_open_count < self.half_open_max
        return False

    def record_failure(self):
        self.failure_count += 1
        self.last_failure_time = datetime.now()
        if self.failure_count >= self.failure_threshold:
            self.state = CircuitState.OPEN

    def record_success(self):
        self.failure_count = 0
        self.state = CircuitState.CLOSED
```

```python
# core/llm_factory.py
import os
from langchain_openai import ChatOpenAI


PROVIDER_CONFIGS = {
    "deepseek": {
        "model": "deepseek-chat",
        "base_url": os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1"),
        "api_key": os.getenv("DEEPSEEK_API_KEY"),
        "priority": 0,
    },
    "qwen": {
        "model": "qwen-max",
        "base_url": os.getenv("QWEN_BASE_URL",
                    "https://dashscope.aliyuncs.com/compatible-mode/v1"),
        "api_key": os.getenv("QWEN_API_KEY"),
        "priority": 1,
    },
    "fallback": {
        "model": "glm-4",
        "base_url": os.getenv("FALLBACK_BASE_URL",
                    "https://open.bigmodel.cn/api/paas/v4"),
        "api_key": os.getenv("FALLBACK_API_KEY"),
        "priority": 2,
    },
}


class LLMFactory:
    def __init__(self):
        self.breakers = {name: CircuitBreaker(name=name)
                         for name in PROVIDER_CONFIGS}
        self.clients = {}
        for name, cfg in PROVIDER_CONFIGS.items():
            if cfg["api_key"]:
                self.clients[name] = ChatOpenAI(
                    model=cfg["model"],
                    base_url=cfg["base_url"],
                    api_key=cfg["api_key"],
                )

    async def invoke(self, messages, **kwargs):
        sorted_providers = sorted(
            PROVIDER_CONFIGS.items(),
            key=lambda x: x[1]["priority"]
        )
        for name, _ in sorted_providers:
            if name not in self.clients:
                continue
            breaker = self.breakers[name]
            if breaker.is_available():
                try:
                    result = await self.clients[name].ainvoke(messages, **kwargs)
                    breaker.record_success()
                    return result
                except Exception as e:
                    breaker.record_failure()
                    continue
        raise RuntimeError("All LLM providers unavailable")
```

### Embedding 同样纯 API

```python
# rag/embedding.py
# 走 dashscope embedding API，不本地部署
EMBEDDING_MODEL = "text-embedding-v3"  # dashscope
# 或 openai text-embedding-3-large
```

---

## 11. Spring Boot 网关设计

### 11.1 API 路由规则

```
Spring Gateway :8080

/api/auth/**        → 本地
  POST /login         登录 (返回 JWT)
  POST /refresh       刷新 Token
  GET  /me            当前用户信息

/api/users/**       → 本地 (仅 ADMIN)
  CRUD + 角色分配

/api/ai/**          → 代理到 AI 服务 :8000
  POST /resume/upload         上传简历
  POST /resume/parse          解析简历
  POST /jd/analyze            解析职位描述
  POST /matching/run          执行人岗匹配
  GET  /matching/result/:id   获取匹配结果
  POST /interview/generate    生成面试题
  POST /interview/evaluate    评估作答
  POST /report/generate       生成报表
  POST /communication/generate 生成沟通文案

/api/knowledge/**   → 代理到 AI 服务 :8000
  GET  /graph/search          图谱搜索
  GET  /graph/explore         图谱探索
```

### 11.2 JWT Payload

```json
{
  "sub": "user_uuid",
  "role": "HR",
  "department": "技术部",
  "exp": 1719000000
}
```

### 11.3 角色权限矩阵

| 功能 | HR | Leader | Admin |
|------|:--:|:------:|:-----:|
| 上传简历/解析 | ✅ | ❌ | ✅ |
| 查看候选人详情 | ✅ | ✅ | ✅ |
| 管理岗位 | ✅ | ❌ | ✅ |
| 智能匹配 | ✅ | ✅ (只读) | ✅ |
| 面试管理 | ✅ | ❌ | ✅ |
| 发送沟通 | ✅ | ❌ | ✅ |
| 查看报表 | ✅ | ✅ | ✅ |
| 导出全量数据 | ❌ | ✅ | ✅ |
| 用户管理 | ❌ | ❌ | ✅ |
| 系统配置 | ❌ | ❌ | ✅ |

### 11.4 Spring Security 核心配置

```java
// SecurityConfig.java
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
public class SecurityConfig {

    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s.sessionCreationPolicy(STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/auth/**").permitAll()
                .requestMatchers("/api/users/**").hasRole("ADMIN")
                .requestMatchers("/api/ai/report/**").hasAnyRole("HR", "LEADER", "ADMIN")
                .requestMatchers("/api/ai/**").hasAnyRole("HR", "ADMIN")
                .anyRequest().authenticated()
            )
            .addFilterBefore(jwtAuthFilter, UsernamePasswordAuthenticationFilter.class);
        return http.build();
    }
}
```

---

## 12. Streamlit 前端设计 (Phase 1)

### 12.1 页面结构

```
侧边栏导航:
┌────────────────────────────────────────┐
│  🔍 AI招聘系统 v0.1       [中/EN] [头像] │
├──────────┬─────────────────────────────┤
│          │                             │
│ 📋 看板   │      页面内容区              │
│ 📄 简历   │                             │
│ 🎯 匹配   │      - HR: 全功能           │
│ 💬 面试   │      - Leader: 看板+报表+查看 │
│ 📊 报表   │      - Admin: +管理页面      │
│ ⚙️ 管理   │                             │
│          │                             │
└──────────┴─────────────────────────────┘
```

| 页面 | 功能 | 权限 |
|------|------|------|
| **招聘看板** | 招聘漏斗、在招岗位数、候选人统计 | HR + Leader |
| **简历上传解析** | 批量上传 → AI 解析 → 入库 | HR |
| **智能匹配** | 岗位→匹配候选人排序，候选人→推荐岗位 | HR (写) + Leader (读) |
| **面试管理** | AI 生成面试题、面试记录、评估打分 | HR |
| **报表中心** | 招聘效率/质量/渠道分析报表 | Leader + HR |
| **系统管理** | 用户管理、部门管理、权限配置 | Admin |

### 12.2 技术栈

```
前端:    Streamlit
认证:    JWT (st.session_state 存储)
图谱可视化: pyvis (嵌入 HTML iframe)
图表:    Plotly / ECharts (st_echarts)
文件上传: st.file_uploader
进度:    st.progress
多语言:  I18n dict + st.selectbox
```

---

## 13. 核心数据流

### 流程1: 简历上传 → 智能匹配

```
HR 登录
  │
  ▼
Streamlit: st.file_uploader (PDF/DOCX)
  │
  ▼ File bytes (Base64)
Spring Gateway: POST /api/ai/resume/upload
  │ JWT → 提取 user_id, department
  │
  ▼ Multipart + metadata
FastAPI: /api/resume/upload
  │
  ▼
ResumeParserAgent:
  ├── 1. 文件解析 (PyPDF2 / python-docx → text)
  ├── 2. LLM 提取 (DeepSeek → Candidate 结构化字段)
  ├── 3. Neo4j 写入 (MERGE 节点 + 关系)
  │     (c:Candidate)-[:HAS_SKILL]->(s:Skill)
  │     (c)-[:HAS_EXPERIENCE]->(e:Experience)-[:AT_COMPANY]->(co:Company)
  │     (c)-[:HAS_EDUCATION]->(ed:Education)
  ├── 4. 向量写入 (Embedding → Milvus collection)
  ├── 5. MySQL 写入 (candidates 表)
  └── 6. LangSmith Trace 结束
  │
  ▼ 返回 Candidate ID + 解析结果
Streamlit: 展示解析结果 → 用户点击"匹配岗位"
  │
  ▼ POST /api/ai/matching/run {candidate_id, job_ids}
MatcherAgent:
  ├── 1. 向量粗筛 (Milvus 搜索 Top-100)
  ├── 2. 图路径精排 (Neo4j GDS Node Similarity + Path Scoring)
  ├── 3. LLM 可解释排序 (DeepSeek → 排序 + 匹配理由)
  ├── 4. Neo4j 写入 (c)-[:MATCHED_TO {score, reasoning}]→(j)
  └── 5. MySQL 写入 (match_history 表)
  │
  ▼ 返回排序结果 + 匹配理由
Streamlit: 表格展示 + 知识图谱可视化
```

### 流程2: 面试题生成 + 评估

```
HR 选择 (候选人 + 岗位 + 面试轮次)
  │
  ▼
InterviewerAgent:
  ├── 1. Gap 分析 (Neo4j: 候选人技能 vs 岗位要求)
  │     找出: 弱项技能 / 缺失技能 / 需验证经验
  ├── 2. LLM 生成面试题 (DeepSeek + Gap → 个性化题目)
  │     每道题: {题目, 考察点, 参考答案要点, 评分标准}
  ├── 3. MySQL 写入 (interviews 表)
  └── 4. Neo4j 写入 (c)-[:HAS_INTERVIEW]->(i:Interview)-[:FOR_JOB]->(j)
  │
  ▼ 返回题目列表
Streamlit: Q&A 交互界面
  │
  ▼ 候选人作答 → POST /api/ai/interview/evaluate
InterviewerAgent:
  ├── LLM 打分 + 评语
  ├── MySQL 更新 interviews 表 (score, feedback)
  └── Neo4j 更新 Interview 节点
  │
  ▼ 返回评估结果
Streamlit: 评分展示
```

### 流程3: 领导层看报表

```
Leader 登录 [前端] → Spring Gateway (ROLE_LEADER 鉴权)
  │
  ▼ POST /api/ai/report/generate {time_range, dimensions}
ReporterAgent:
  ├── SQL 聚合查询 (MySQL candidates + interviews + jobs)
  ├── Neo4j 图谱统计 (社区分布 / 热门技能)
  ├── LLM 生成分析洞察
  └── 返回结构化报表数据 (JSON)
  │
  ▼
Streamlit: ECharts 图表渲染
  - 招聘漏斗 (投递→筛选→面试→Offer→入职)
  - 部门需求分布
  - 候选人来源/质量分析
  - 招聘周期趋势
```

---

## 14. 面试系统对接设计 (Phase 2)

```
面试全流程:

┌─────────────┐    ┌──────────────┐    ┌────────────────┐
│ AI 生成面试题 │───▶│ 对接视频系统   │───▶│ AI 评估 + 打分  │
│ (Gap 分析)   │    │ (腾讯会议/    │    │ (图谱 + LLM)   │
│              │    │  Zoom/自建)  │    │                │
└─────────────┘    └──────────────┘    └────────────────┘

对接接口设计:

class InterviewPlatform(Protocol):
    async def create_room(candidate, job) -> RoomInfo: ...
    async def get_recording(room_id) -> bytes: ...
    async def get_transcript(room_id) -> str: ...
    async def schedule_interview(candidate, job, time) -> str: ...

Phase 1 实现: 纯文本面试
Phase 2 集成: 视频面试对接 + ASR 转写 + AI 实时评估
```

---

## 15. LangSmith 监控策略

```
监控维度:
  ├── Trace:      每次 Agent 调用的完整链路 (LLM调用→工具调用→响应)
  ├── Latency:    每个 Agent 节点的响应时间
  ├── Token Usage: 每次调用的 Token 消耗与成本
  ├── Accuracy:   匹配准确率 (离线评估 dataset)
  ├── Feedback:   用户对匹配结果/面试题质量的评分
  └── Error Rate: Agent 执行异常率 + 熔断切换事件

数据流:
  Python Agent → LangSmith SDK (自动插桩) → LangSmith Cloud
```

```python
# core/langsmith_config.py
import os
from langsmith import traceable


os.environ["LANGCHAIN_TRACING_V2"] = "true"
os.environ["LANGCHAIN_PROJECT"] = "recruitment-ai"
os.environ["LANGCHAIN_ENDPOINT"] = "https://api.smith.langchain.com"


# 自定义 trace 装饰器
@traceable(name="resume_parse", tags=["production", "resume_parser"])
async def parse_resume(file_bytes: bytes):
    ...

@traceable(name="candidate_match", tags=["production", "matcher"])
async def match_candidates(candidate_id: str, job_id: str):
    ...

@traceable(name="interview_generate", tags=["production", "interviewer"])
async def generate_interview(candidate_id: str, job_id: str):
    ...
```

---

## 16. 实施路线图

```
Phase 0: 基础设施搭建 (1-2天)
├── [ ] Docker Compose 打通: Neo4j + Milvus + MySQL + Redis
├── [ ] Python 项目骨架: FastAPI + LangChain/LangGraph 依赖
├── [ ] Spring Boot 项目初始化: 依赖 + 基础配置
├── [ ] LangSmith 账号配置 + 环境变量
└── [ ] LLM 熔断器实现

Phase 1: 简历解析 Agent (2-3天)
├── [ ] 文件解析器 (PDF / DOCX → text)
├── [ ] LLM 实体提取 Prompt 工程 (DeepSeek)
├── [ ] Candidate 知识图谱写入 (Neo4j)
├── [ ] 向量化写入 (Milvus)
├── [ ] MySQL 数据同步
├── [ ] LangSmith Trace 验证
└── [ ] Streamlit 上传解析页面

Phase 2: JD 解析 + 人岗匹配 (3-4天)
├── [ ] JD 解析 Agent
├── [ ] 向量相似度检索 (Milvus)
├── [ ] 图路径匹配算法 (Neo4j Cypher + GDS)
├── [ ] LLM 排序 + 可解释推理
├── [ ] Node Similarity 技能关联计算
└── [ ] Streamlit 匹配页面 + 图谱可视化 (pyvis)

Phase 3: 面试 Agent (2-3天)
├── [ ] Gap 分析 (Neo4j 图查询)
├── [ ] 面试题生成 Prompt
├── [ ] 答案评估 Prompt
├── [ ] 面试平台接口抽象层 (预留)
├── [ ] MySQL interviews 表操作
└── [ ] Streamlit 面试页面

Phase 4: 报表 + 沟通 Agent (2天)
├── [ ] SQL 聚合查询 + 招聘漏斗
├── [ ] 报表 LLM 生成
├── [ ] 沟通文案生成 + 多语言润色
└── [ ] Streamlit 报表页面 + 沟通页面

Phase 5: Spring Boot 网关 (2-3天)
├── [ ] JWT 认证 + 刷新 Token
├── [ ] RBAC (HR/Leader/Admin)
├── [ ] API 路由代理
├── [ ] 用户管理 CRUD
└── [ ] 与 Streamlit 联调

Phase 6: 高级图算法 + 多语言 (2-3天)
├── [ ] GDS Louvain 社区发现
├── [ ] PageRank 排序增强
├── [ ] 技能演化追踪
├── [ ] 中英混合处理 Pipeline
├── [ ] 全链路联调 + 压测
└── [ ] 文档完善

Phase 7: React 前端替换 (后续)
├── [ ] React 18 + TypeScript + Ant Design SPA
├── [ ] 知识图谱可视化 @antv/g6
└── [ ] 替换 Streamlit，API 层和 Agent 层零变动
```

---

## 17. 关键风险与对策

| 风险 | 对策 |
|------|------|
| Neo4j GDS 内存不足 | 限制图规模 + 增量计算 + community edition 够用则不用 enterprise |
| LLM Token 成本过高 | 简历解析批处理 + 缓存策略 + 精排只做 Top-N |
| DeepSeek + Qwen 同时不可用 | 增加第3个云端 API 备选 (GLM-4 / Moonshot) |
| 知识图谱数据膨胀 | 定期清理无效节点 + 归档策略 + TTL 机制 |
| 中英混合提取不准 | 语言检测前置 + 分语言 Prompt + 按字段语言标记 |
| Streamlit 性能瓶颈 | 异步加载 + st.cache_data + 后续迁移 React |
| MySQL 与 Neo4j 数据不一致 | 最终一致性 + 定期对账 + 关键路径事务包装 |

---

## 18. 环境变量模板

```bash
# .env — 项目根目录

# ── LLM API (纯 API，不本地部署) ──
DEEPSEEK_API_KEY=sk-xxxxxxxx
DEEPSEEK_BASE_URL=https://api.deepseek.com/v1
QWEN_API_KEY=sk-xxxxxxxx
QWEN_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
FALLBACK_API_KEY=sk-xxxxxxxx
FALLBACK_BASE_URL=https://open.bigmodel.cn/api/paas/v4

# ── Embedding ──
EMBEDDING_PROVIDER=dashscope         # dashscope | openai
EMBEDDING_MODEL=text-embedding-v3
EMBEDDING_API_KEY=sk-xxxxxxxx

# ── LangSmith ──
LANGSMITH_API_KEY=lsv2_pt_xxxxxxxx
LANGSMITH_PROJECT=recruitment-ai
LANGCHAIN_TRACING_V2=true

# ── Neo4j ──
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=recruit123

# ── Milvus ──
MILVUS_HOST=localhost
MILVUS_PORT=19530

# ── MySQL ──
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=recruit
MYSQL_PASSWORD=recruit123
MYSQL_DATABASE=recruitment

# ── MinIO ──
MINIO_ENDPOINT=localhost:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin

# ── Redis ──
REDIS_HOST=localhost
REDIS_PORT=6379

# ── JWT ──
JWT_SECRET=your_jwt_secret_here_change_in_production
JWT_EXPIRATION_HOURS=24
```

---

> 文档版本: v2.0
> 更新日期: 2026-06-22
> 状态: 待评审，准备进入 Phase 0 基础设施搭建
