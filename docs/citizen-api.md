# Citizen API v1

The existing portal uses the original /api prefix. The same handlers support /api/v1 for the new frontend. No database upgrade is required.

| Request | Success | Purpose |
| --- | --- | --- |
| POST /api/v1/predict | 200 | Get a routing suggestion without saving a request |
| POST /api/v1/complaints | 201 | Save a request and its original suggestion in one transaction |
| GET /api/v1/complaints/track/{reference} | 200 | Read current status, submission time, initial suggestion and dated status changes |

Send a JSON object. Only complaint_type is required. It accepts up to 150 characters after trimming and uppercasing. Optional text limits are 255 for descriptor, 100 each for location_type and borough, and 4000 for description. The model uses only the first four structured fields. Extra properties, including a supplied status or user ID, cannot set database fields.

Try a prediction without creating a record.

```bash
curl -sS http://127.0.0.1:5000/api/v1/predict -H 'Content-Type: application/json' -d '{"complaint_type":"ENCAMPMENT"}'
```

Expect human_review and a null recommended_agency. This flag describes the initial routing decision. Read the top-level complaint status for current progress. The status_history array contains status and changed_at for each recorded update. Use created_at for the separate submission event. An empty array means there are no recorded updates.

Errors include a JSON error string. Invalid input returns 400, unknown references return 404, and bodies larger than 64 KiB return 413. A 500 indicates processing failed. Avoid automatic submission retries because a lost response can conceal a successful write.

Anyone with a reference can see the category and progress. Keep references private. New references use 18 random hexadecimal characters after the date. Older references remain valid. Public tracking excludes notes, user names, locations and descriptions. Only system administrators can retrieve the full history via /api/admin/complaints/{id}/history. Actor names are resolved from current accounts. Null actors indicate missing attribution. Before deployment, redact tracking URLs from logs and add shared rate limiting.

## Routing policy 2

Both prediction and submission return a prediction object with an additional `reason` and `model_version`. For submission the object is nested under `prediction`. The category is still the only required input. An incomplete location can be submitted for review. Unknown categories and locations never receive an automatic suggestion.

| Status | Reason |
| --- | --- |
| predicted | model_suggestion or unrecognized_descriptor |
| human_review | sensitive_category, unknown_category, missing_location, unknown_location or model_unavailable |

A model outage can produce a successful submission with a null agency. Tracking retains its original response shape. The immediate reason is not saved in the current schema. See the [model card](model-card.md).
