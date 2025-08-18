-- 合股事件表
-- 基于 event_csv/合股.csv 的字段结构

USE hkex_analysis;

CREATE TABLE IF NOT EXISTS hkex_analysis.consolidation (
    -- 基础信息
    stock_code String COMMENT '股票代码',
    company_name String COMMENT '公司名称',
    announcement_date Date COMMENT '公佈日',
    
    -- 临时櫃位
    temporary_counter String COMMENT '临时櫃位',
    
    -- 合股比例
    consolidation_ratio String COMMENT '合股比例',
    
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
COMMENT '合股事件数据表';

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_consolidation_stock_code ON hkex_analysis.consolidation (stock_code) TYPE bloom_filter GRANULARITY 1;
CREATE INDEX IF NOT EXISTS idx_consolidation_status ON hkex_analysis.consolidation (status) TYPE bloom_filter GRANULARITY 1;
CREATE INDEX IF NOT EXISTS idx_consolidation_ratio ON hkex_analysis.consolidation (consolidation_ratio) TYPE bloom_filter GRANULARITY 1;
