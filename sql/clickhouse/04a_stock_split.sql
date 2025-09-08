-- 拆股事件表
-- 基于 event_csv/拆股.csv 的字段结构
-- 
-- 拆股与合股的区别：
-- - 拆股：1股拆成多股，股数增加，股价降低（如1:2表示1股拆成2股）
-- - 合股：多股合并成1股，股数减少，股价提高（如10:1表示10股合并成1股）
-- 
-- 拆股业务特点：
-- - 目的：增加流动性、降低股价门槛、提升交易活跃度
-- - 影响：股东持股比例不变，但股数增加、每股价值降低
-- - 风险：心理效应、交易成本变化、可能伴随后续融资

USE hkex_analysis;

CREATE TABLE IF NOT EXISTS hkex_analysis.stock_split (
    -- 基础信息
    stock_code String COMMENT '股票代码',
    company_name String COMMENT '公司名称',
    announcement_date Date COMMENT '公佈日',
    
    -- 临时櫃位
    temporary_counter String COMMENT '临时櫃位',
    
    -- 拆股比例 (如1:2表示1股拆成2股，与合股比例格式一致但含义相反)
    split_ratio String COMMENT '拆股比例',
    
    -- 生效日期
    effective_date Nullable(Date) COMMENT '生效日期',
    
    -- 其他股本活动
    other_corporate_actions String COMMENT '其他股本活动',
    
    -- 状态
    status String COMMENT '状态',
    
    -- 系统字段
    created_at DateTime DEFAULT now() COMMENT '创建时间',
    updated_at DateTime DEFAULT now() COMMENT '更新时间'
    
) ENGINE = MergeTree()
PARTITION BY toYYYYMM(announcement_date)
ORDER BY (stock_code, announcement_date)
PRIMARY KEY (stock_code, announcement_date)
SETTINGS index_granularity = 8192
COMMENT '拆股事件数据表 - 股份分拆操作记录';

-- 创建索引提升查询性能
CREATE INDEX IF NOT EXISTS idx_stock_split_code ON hkex_analysis.stock_split (stock_code) TYPE bloom_filter GRANULARITY 1;
CREATE INDEX IF NOT EXISTS idx_stock_split_status ON hkex_analysis.stock_split (status) TYPE bloom_filter GRANULARITY 1;
CREATE INDEX IF NOT EXISTS idx_stock_split_ratio ON hkex_analysis.stock_split (split_ratio) TYPE bloom_filter GRANULARITY 1;
CREATE INDEX IF NOT EXISTS idx_stock_split_effective_date ON hkex_analysis.stock_split (effective_date) TYPE minmax GRANULARITY 1;
