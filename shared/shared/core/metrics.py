from prometheus_client import Counter, Gauge, Histogram

jobs_collected = Counter("jobintel_jobs_collected_total", "Jobs collected by connector", ["source"])
jobs_duplicates = Counter("jobintel_jobs_duplicates_total", "Duplicate jobs detected", ["source"])
jobs_new = Counter("jobintel_jobs_new_total", "New jobs stored", ["source"])
jobs_failed = Counter("jobintel_jobs_failed_total", "Jobs failing collection", ["source"])

processing_enqueued = Counter(
    "jobintel_processing_enqueued_total", "Jobs enqueued for AI processing"
)
processing_completed = Counter(
    "jobintel_processing_completed_total", "Jobs processed by AI pipeline"
)
processing_failed = Counter("jobintel_processing_failed_total", "Jobs failing AI processing")
processing_queue_depth = Gauge(
    "jobintel_processing_queue_depth", "AI processing queue depth", ["status"]
)

matches_computed = Counter("jobintel_matches_computed_total", "Match scores computed")
notifications_prepared = Counter(
    "jobintel_notifications_prepared_total", "Notifications prepared", ["channel"]
)
notifications_sent = Counter("jobintel_notifications_sent_total", "Notifications sent", ["channel"])

scrape_runs_total = Counter("jobintel_scrape_runs_total", "Scrape runs", ["source", "status"])
scrape_duration = Histogram("jobintel_scrape_duration_seconds", "Scrape run duration", ["source"])
poll_latency = Histogram("jobintel_poll_latency_seconds", "Career page poll latency")
