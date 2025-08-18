-- 供股事件表
-- 基于 event_csv/供股.csv 的字段结构

USE hkex_analysis;

CREATE TABLE IF NOT EXISTS hkex_analysis.rights_issue (
    -- 基础信息
    stock_code String COMMENT '股票代码',
    company_name String COMMENT '公司名称',
    announcement_date Date COMMENT '公佈日',
    
    -- 供股价格信息
    rights_price Decimal(10, 4) COMMENT '供股价（港币）',
    rights_price_premium_text String COMMENT '供股价溢价(折让)文本',
    rights_price_premium Decimal(8, 4) COMMENT '供股价溢价(折让)比例',
    
    -- 供股比例
    rights_ratio String COMMENT '供股比例',
    
    -- 现价信息
    current_price Decimal(10, 4) COMMENT '现价（港币）',
    current_price_premium_text String COMMENT '现价溢价(折让)文本',
    current_price_premium Decimal(8, 4) COMMENT '现价溢价(折让)比例',
    
    -- 股本变动
    stock_adjustment String COMMENT '合/拆/红股',
    
    -- 承销商
    underwriter String COMMENT '包销商',
    
    -- 重要日期
    ex_rights_date Nullable(Date) COMMENT '除权日',
    rights_trading_start Nullable(Date) COMMENT '供股权开始买卖',
    rights_trading_end Nullable(Date) COMMENT '供股权结束买卖', 
    final_payment_date Nullable(Date) COMMENT '最後付款',
    result_announcement_date Nullable(Date) COMMENT '公佈结果',
    allotment_date Nullable(Date) COMMENT '派送日',
    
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
COMMENT '供股事件数据表';

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_rights_stock_code ON hkex_analysis.rights_issue (stock_code) TYPE bloom_filter GRANULARITY 1;
CREATE INDEX IF NOT EXISTS idx_rights_status ON hkex_analysis.rights_issue (status) TYPE bloom_filter GRANULARITY 1;
CREATE INDEX IF NOT EXISTS idx_rights_company_name ON hkex_analysis.rights_issue (company_name) TYPE tokenbf_v1(32768, 3, 0) GRANULARITY 1;
