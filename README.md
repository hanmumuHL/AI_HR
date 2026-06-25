# 🔍 AI-HR 智能招聘系统

基于多 AI Agent 协作的智能招聘平台，覆盖 **JD 分析 → 简历解析 → 人岗匹配 → 面试管理 → 报表中心** 全流程。

## 🏗️ 技术架构

| 层级 | 技术栈 |
|------|--------|
| **后端框架** | FastAPI + Uvicorn |
| **AI Agent 编排** | LangGraph（多 Agent 协作） |
| **LLM** | DeepSeek / Qwen / GLM（多 Provider 容灾） |
| **向量检索** | Milvus + BGE-M3 本地 Embedding |
| **知识图谱** | Neo4j（候选人-技能-职位-部门关系） |
| **关系数据库** | MySQL 8.0 + SQLAlchemy (async) |
| **缓存** | Redis |
| **对象存储** | MinIO |
| **前端** | Streamlit |
| **容器化** | Docker Compose |

## 📁 项目结构

```
AI_HR/
├── docker/
│   ├── docker-compose.yml       # 一键启动所有服务
│   └── mysql/init.sql            # 数据库初始化
├── services/
│   ├── backend/                  # FastAPI 后端
│   │   ├── app/
│   │   │   ├── agents/           # AI Agent（面试官、匹配师、JD分析等）
│   │   │   ├── api/              # REST API 路由
│   │   │   ├── core/             # 核心配置、数据库、LLM工厂、熔断器
│   │   │   ├── graph/            # Neo4j 知识图谱操作
│   │   │   ├── models/           # Pydantic/SQLAlchemy 数据模型
│   │   │   ├── rag/              # RAG 检索（分块、Embedding、Milvus）
│   │   │   └── tools/            # Agent 工具集
│   │   └── pyproject.toml
│   └── frontend/                 # Streamlit 前端
│       ├── pages/                # 6 大功能页面
│       ├── components/           # UI 组件
│       ├── services/             # API 客户端
│       └── utils/                # 权限、会话、国际化
├── models/                       # 本地模型目录（BGE-M3 等）
├── docs/                         # 文档
└── tests/                        # 测试
```

## 🚀 快速启动

### 前置条件

- Docker & Docker Compose
- LLM API Key（DeepSeek 或 Qwen 或 GLM，至少一个）

### 1. 配置环境变量

```bash
cp .env.template .env   # 若模板文件名为 .env.template
# 编辑 .env 填入你的 API Key
```

### 2. 启动所有服务

```bash
cd docker
docker compose up -d
```

服务启动后：
- **后端 API**: http://localhost:8000
- **API 文档 (Swagger)**: http://localhost:8000/docs
- **前端界面**: http://localhost:8501
- **Neo4j Browser**: http://localhost:7475
- **MinIO Console**: http://localhost:9001

### 3. 停止服务

```bash
cd docker
docker compose down
```

## 🔌 API 模块

| 模块 | 路径 | 说明 |
|------|------|------|
| 认证 | `/api/auth` | JWT 登录/注册/权限 |
| 简历 | `/api/resume` | 上传、解析、入库 |
| JD | `/api/jd` | 职位描述分析与结构化 |
| 匹配 | `/api/matching` | 人岗智能匹配 |
| 面试 | `/api/interview` | AI 面试官对话与评估 |
| 报表 | `/api/report` | 招聘数据可视化 |
| 沟通 | `/api/communication` | 候选人沟通管理 |
| 知识图谱 | `/api/knowledge` | 关系图谱查询 |

## 🤖 AI Agent 协作流程

```
JD 分析 Agent → 简历解析 Agent → 匹配 Agent → 面试官 Agent → 报告 Agent
       │               │              │              │
       └───────────────┴──────────────┴──────────────┘
                           │
                    知识图谱 & 向量库
```

- **JD Analyzer**: 解析职位描述，提取技能、经验、学历等结构化要求
- **Resume Parser**: 多格式简历解析（PDF/Word/图片 OCR）
- **Matcher**: 基于向量相似度 + 知识图谱的多维度人岗匹配
- **Interviewer**: AI 面试官，自适应对话与评估打分
- **Reporter**: 招聘漏斗、效率分析等报表生成
- **Communicator**: 候选人沟通消息管理

## ⚙️ 核心特性

- **多 LLM Provider 容灾**: DeepSeek → Qwen → GLM 自动降级
- **熔断器**: API 调用异常自动熔断保护
- **RAG 检索增强**: 简历/职位知识库向量检索
- **知识图谱**: Neo4j 建模候选人-技能-职位多维关系
- **RBAC 权限**: 支持超级管理员/HR/面试官/部门经理等角色
- **国际化**: 前端支持中英文切换

## 📄 License

MIT
