-- FinLab MySQL Initialization Script
-- 创建数据库和用户

CREATE DATABASE IF NOT EXISTS finlab 
    CHARACTER SET utf8mb4 
    COLLATE utf8mb4_unicode_ci;

-- 授权（用于 Docker 环境）
GRANT ALL PRIVILEGES ON finlab.* TO 'finlab'@'%';
FLUSH PRIVILEGES;





