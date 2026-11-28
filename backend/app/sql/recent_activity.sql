-- recent_activity.sql
-- Purpose: Last N audit log entries joined to entity labels.
-- Uses: JOIN, ORDER BY, LIMIT
-- Parameters: :limit (INT), :date_from (DATE, nullable), :date_to (DATE, nullable)

SELECT
    al.id,
    al.entity_type,
    al.entity_id,
    al.action,
    al.actor_user_id,
    al.actor_type,
    u.full_name AS actor_name,
    al.before,
    al.after,
    al.metadata,
    al.created_at
FROM audit_logs al
LEFT JOIN users u ON u.id = al.actor_user_id
WHERE (:date_from::date IS NULL OR al.created_at::date >= :date_from::date)
    AND (:date_to::date IS NULL OR al.created_at::date <= :date_to::date)
ORDER BY al.created_at DESC
LIMIT :limit;
