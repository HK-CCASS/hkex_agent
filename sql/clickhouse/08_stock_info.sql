-- 股票基础信息表
-- 存储股票的基本信息

USE hkex_analysis;

CREATE TABLE IF NOT EXISTS hkex_analysis.stock_info (
    -- 股票标识
    stock_code String COMMENT '股票代码',
    company_name String COMMENT '公司名称',
    company_name_en Nullable(String) COMMENT '公司英文名称',
    
    -- 基本信息
    industry String COMMENT '行业',
    sector String COMMENT '板块',
    listing_date Date COMMENT '上市日期',
    listing_board String COMMENT '上市板块（主板/创业板等）',
    
    -- 市场数据
    market_cap Nullable(Decimal(18, 2)) COMMENT '市值（港币）',
    shares_outstanding Nullable(UInt64) COMMENT '已发行股份数',
    free_float_shares Nullable(UInt64) COMMENT '可流通股份数',
    
    -- 财务数据
    latest_price Nullable(Decimal(10, 4)) COMMENT '最新价格',
    pe_ratio Nullable(Decimal(8, 2)) COMMENT '市盈率',
    pb_ratio Nullable(Decimal(8, 2)) COMMENT '市净率',
    dividend_yield Nullable(Decimal(6, 4)) COMMENT '股息率',
    
    -- 状态
    trading_status Enum8('active' = 1, 'suspended' = 2, 'delisted' = 3) DEFAULT 'active' COMMENT '交易状态',
    is_active Bool DEFAULT 1 COMMENT '是否活跃',
    
    -- 系统字段
    created_at DateTime DEFAULT now() COMMENT '创建时间',
    updated_at DateTime DEFAULT now() COMMENT '更新时间',
    data_date Date COMMENT '数据日期'
    
) ENGINE = ReplacingMergeTree(updated_at)
ORDER BY stock_code
PRIMARY KEY stock_code
SETTINGS index_granularity = 8192
COMMENT '股票基础信息表';

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_stock_company_name ON hkex_analysis.stock_info (company_name) TYPE tokenbf_v1(32768, 3, 0) GRANULARITY 1;
CREATE INDEX IF NOT EXISTS idx_stock_industry ON hkex_analysis.stock_info (industry) TYPE bloom_filter GRANULARITY 1;
CREATE INDEX IF NOT EXISTS idx_stock_sector ON hkex_analysis.stock_info (sector) TYPE bloom_filter GRANULARITY 1;
CREATE INDEX IF NOT EXISTS idx_stock_listing_board ON hkex_analysis.stock_info (listing_board) TYPE bloom_filter GRANULARITY 1;
CREATE INDEX IF NOT EXISTS idx_stock_trading_status ON hkex_analysis.stock_info (trading_status) TYPE bloom_filter GRANULARITY 1;
