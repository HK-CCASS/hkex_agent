-- 分析结果表
-- 存储多Agent分析的结果

USE hkex_analysis;

CREATE TABLE IF NOT EXISTS hkex_analysis.analysis_results (
    -- 分析标识
    analysis_id String COMMENT '分析ID',
    session_id Nullable(String) COMMENT '会话ID',
    
    -- 查询信息
    user_query String COMMENT '用户查询',
    query_type String COMMENT '查询类型',
    stock_code Nullable(String) COMMENT '目标股票代码',
    event_type Nullable(String) COMMENT '事件类型',
    
    -- Agent分析结果
    agent_results String COMMENT 'Agent分析结果（JSON格式）',
    
    -- 最终推荐
    final_recommendation String COMMENT '最终推荐（JSON格式）',
    recommendation_type Enum8('strong_buy' = 1, 'buy' = 2, 'neutral' = 3, 'sell' = 4, 'strong_sell' = 5) COMMENT '推荐类型',
    
    -- 质量评分
    quality_scores String COMMENT '质量评分（JSON格式）',
    confidence_score Float32 COMMENT '整体置信度',
    
    -- 性能指标
    processing_time_ms UInt32 COMMENT '处理时间（毫秒）',
    tokens_used UInt32 COMMENT '使用的Token数量',
    
    -- 状态
    status Enum8('pending' = 1, 'processing' = 2, 'completed' = 3, 'failed' = 4) COMMENT '分析状态',
    error_message Nullable(String) COMMENT '错误信息',
    
    -- 系统字段
    created_at DateTime DEFAULT now() COMMENT '创建时间',
    updated_at DateTime DEFAULT now() COMMENT '更新时间',
    completed_at Nullable(DateTime) COMMENT '完成时间'
    
) ENGINE = MergeTree()
PARTITION BY toYYYYMM(created_at)
ORDER BY (analysis_id, created_at)
PRIMARY KEY analysis_id
SETTINGS index_granularity = 8192
COMMENT '分析结果表';

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_analysis_stock_code ON hkex_analysis.analysis_results (stock_code) TYPE bloom_filter GRANULARITY 1;
CREATE INDEX IF NOT EXISTS idx_analysis_event_type ON hkex_analysis.analysis_results (event_type) TYPE bloom_filter GRANULARITY 1;
CREATE INDEX IF NOT EXISTS idx_analysis_query_type ON hkex_analysis.analysis_results (query_type) TYPE bloom_filter GRANULARITY 1;
CREATE INDEX IF NOT EXISTS idx_analysis_status ON hkex_analysis.analysis_results (status) TYPE bloom_filter GRANULARITY 1;
CREATE INDEX IF NOT EXISTS idx_analysis_recommendation ON hkex_analysis.analysis_results (recommendation_type) TYPE bloom_filter GRANULARITY 1;
