from prometheus_client import Counter

medication_notifications_total = Counter(
    "medication_notifications_total",
    "Total medication reminder notifications",
)
medication_responses_total = Counter(
    "medication_responses_total",
    "Medication response updates",
    ["status"],
)
event_notifications_total = Counter(
    "event_notifications_total",
    "Event reminder notifications",
    ["event_type"],
)
