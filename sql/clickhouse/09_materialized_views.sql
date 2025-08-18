-- 物化视图
-- 用于快速查询和聚合分析

USE hkex_analysis;

-- 1. 供股事件汇总视图
CREATE MATERIALIZED VIEW IF NOT EXISTS hkex_analysis.mv_rights_issue_events
ENGINE = SummingMergeTree()
PARTITION BY toYYYYMM(announcement_date)
ORDER BY (stock_code, announcement_date)
AS SELECT
    stock_code,
    announcement_date,
    count() as event_count,
    sum(rights_price) as total_amount,
    avg(rights_price_premium) as avg_premium
FROM hkex_analysis.rights_issue
GROUP BY stock_code, announcement_date;

-- 2. 配股事件汇总视图
CREATE MATERIALIZED VIEW IF NOT EXISTS hkex_analysis.mv_placement_events
ENGINE = SummingMergeTree()
PARTITION BY toYYYYMM(announcement_date)
ORDER BY (stock_code, announcement_date)
AS SELECT
    stock_code,
    announcement_date,
    count() as event_count,
    sum(placement_price) as total_amount,
    avg(placement_price_premium) as avg_premium
FROM hkex_analysis.placement
GROUP BY stock_code, announcement_date;

-- 3. 合股事件汇总视图
CREATE MATERIALIZED VIEW IF NOT EXISTS hkex_analysis.mv_consolidation_events
ENGINE = SummingMergeTree()
PARTITION BY toYYYYMM(announcement_date)
ORDER BY (stock_code, announcement_date)
AS SELECT
    stock_code,
    announcement_date,
    count() as event_count
FROM hkex_analysis.consolidation
GROUP BY stock_code, announcement_date;

-- 4. 每日分析统计视图
CREATE MATERIALIZED VIEW IF NOT EXISTS hkex_analysis.mv_daily_analysis_stats
ENGINE = SummingMergeTree()
PARTITION BY toYYYYMM(analysis_date)
ORDER BY (analysis_date, query_type, recommendation_type)
AS SELECT
    toDate(created_at) as analysis_date,
    query_type,
    recommendation_type,
    count() as analysis_count,
    avg(confidence_score) as avg_confidence,
    avg(processing_time_ms) as avg_processing_time,
    sum(tokens_used) as total_tokens
FROM hkex_analysis.analysis_results
WHERE status = 'completed'
GROUP BY toDate(created_at), query_type, recommendation_type;

-- 5. 股票活跃度视图
CREATE MATERIALIZED VIEW IF NOT EXISTS hkex_analysis.mv_stock_activity
ENGINE = SummingMergeTree()
PARTITION BY toYYYYMM(activity_date)
ORDER BY (stock_code, activity_date)
AS SELECT
    stock_code,
    toDate(created_at) as activity_date,
    count() as document_count,
    sum(page_count) as total_pages,
    sum(chunks_count) as total_chunks
FROM hkex_analysis.pdf_documents
WHERE processing_status = 'completed'
GROUP BY stock_code, toDate(created_at);

-- 6. 文档类型分布视图
CREATE MATERIALIZED VIEW IF NOT EXISTS hkex_analysis.mv_document_type_stats
ENGINE = SummingMergeTree()
PARTITION BY toYYYYMM(publish_date)
ORDER BY (document_type, document_category, publish_date)
AS SELECT
    document_type,
    document_category,
    publish_date,
    count() as document_count,
    sum(page_count) as total_pages,
    avg(page_count) as avg_pages
FROM hkex_analysis.pdf_documents
WHERE processing_status = 'completed'
GROUP BY document_type, document_category, publish_date;
