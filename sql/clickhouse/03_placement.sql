-- 配股事件表
-- 基于 event_csv/配股.csv 的字段结构

USE hkex_analysis;

CREATE TABLE IF NOT EXISTS hkex_analysis.placement (
    -- 基础信息
    stock_code String COMMENT '股票代码',
    company_name String COMMENT '公司名称', 
    announcement_date Date COMMENT '公佈日',
    
    -- 配股价格信息
    placement_price Decimal(10, 4) COMMENT '配股价（港币）',
    placement_price_premium_text String COMMENT '配股价溢价(折让)文本',
    placement_price_premium Decimal(8, 4) COMMENT '配股价溢价(折让)比例',
    
    -- 新股比例
    new_shares_ratio Decimal(8, 4) COMMENT '新股比例（%）',
    
    -- 现价信息
    current_price Decimal(10, 4) COMMENT '现价（港币）',
    current_price_premium_text String COMMENT '现价溢价(折让)文本',
    current_price_premium Decimal(8, 4) COMMENT '现价溢价(折让)比例',
    
    -- 配售信息
    placement_agent String COMMENT '配售代理',
    authorization_method String COMMENT '授权方式',
    placement_method String COMMENT '配售方式',
    completion_date Nullable(Date) COMMENT '完成配售日期',
    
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
COMMENT '配股事件数据表';

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_placement_stock_code ON hkex_analysis.placement (stock_code) TYPE bloom_filter GRANULARITY 1;
CREATE INDEX IF NOT EXISTS idx_placement_status ON hkex_analysis.placement (status) TYPE bloom_filter GRANULARITY 1;
CREATE INDEX IF NOT EXISTS idx_placement_agent ON hkex_analysis.placement (placement_agent) TYPE bloom_filter GRANULARITY 1;
CREATE INDEX IF NOT EXISTS idx_placement_method ON hkex_analysis.placement (placement_method) TYPE bloom_filter GRANULARITY 1;
