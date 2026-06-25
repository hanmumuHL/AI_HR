-- AI-HR 招聘系统 — MySQL 初始化脚本
-- 数据库: recruitment

CREATE TABLE IF NOT EXISTS users (
    id            VARCHAR(36) PRIMARY KEY,
    username      VARCHAR(100) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role          ENUM('HR','LEADER','ADMIN') NOT NULL DEFAULT 'HR',
    department    VARCHAR(100),
    is_active     BOOLEAN NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_users_role (role),
    INDEX idx_users_department (department)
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
    source        VARCHAR(100) DEFAULT 'manual_upload',
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_candidates_status (status),
    INDEX idx_candidates_email (email),
    INDEX idx_candidates_embedding (embedding_id)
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
    updated_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_jobs_status (status),
    INDEX idx_jobs_department (department),
    INDEX idx_jobs_embedding (embedding_id),
    FOREIGN KEY (created_by) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS resumes (
    id            VARCHAR(36) PRIMARY KEY,
    candidate_id  VARCHAR(36) NOT NULL,
    file_name     VARCHAR(255),
    file_path     VARCHAR(500),
    file_size     INT,
    parsed_json   JSON,
    status        ENUM('uploaded','ocr_processing','parsing','parsed','failed') DEFAULT 'uploaded',
    error_message TEXT,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_resumes_candidate (candidate_id),
    INDEX idx_resumes_status (status),
    FOREIGN KEY (candidate_id) REFERENCES candidates(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS interviews (
    id            VARCHAR(36) PRIMARY KEY,
    candidate_id  VARCHAR(36) NOT NULL,
    job_id        VARCHAR(36) NOT NULL,
    round         INT DEFAULT 1,
    mode          ENUM('online','offline') NOT NULL DEFAULT 'online',
    status        ENUM('scheduled','in_progress','completed','evaluated') DEFAULT 'scheduled',
    questions     JSON,
    answers       JSON,
    score         DECIMAL(5,2),
    feedback      TEXT,
    access_token  VARCHAR(255),
    token_expires_at TIMESTAMP NULL,
    scheduled_at  TIMESTAMP NULL,
    completed_at  TIMESTAMP NULL,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_interviews_candidate (candidate_id),
    INDEX idx_interviews_job (job_id),
    INDEX idx_interviews_status (status),
    FOREIGN KEY (candidate_id) REFERENCES candidates(id),
    FOREIGN KEY (job_id) REFERENCES jobs(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS match_history (
    id            VARCHAR(36) PRIMARY KEY,
    candidate_id  VARCHAR(36) NOT NULL,
    job_id        VARCHAR(36) NOT NULL,
    score         DECIMAL(5,2) NOT NULL,
    vector_score  DECIMAL(5,2),
    graph_score   DECIMAL(5,2),
    llm_score     DECIMAL(5,2),
    reasoning     TEXT,
    graph_path    JSON,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_match_candidate (candidate_id),
    INDEX idx_match_job (job_id),
    INDEX idx_match_score (score DESC),
    FOREIGN KEY (candidate_id) REFERENCES candidates(id),
    FOREIGN KEY (job_id) REFERENCES jobs(id)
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
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_comm_candidate (candidate_id),
    INDEX idx_comm_status (status),
    FOREIGN KEY (candidate_id) REFERENCES candidates(id),
    FOREIGN KEY (job_id) REFERENCES jobs(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 默认管理员账号 (密码: admin123, bcrypt 加密)
INSERT INTO users (id, username, password_hash, role, department) VALUES
    (UUID(), 'admin', '$2b$12$LJ3m4ys3Lk0TSwHCpNqr4.W0qFqH8vxqXvGZqR3XvGZqR3XvGZqR3', 'ADMIN', '技术部')
ON DUPLICATE KEY UPDATE username=username;
