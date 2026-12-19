-- Application role: IAM database authentication, not the table owner, cannot bypass RLS.
CREATE ROLE app_user LOGIN NOBYPASSRLS;
GRANT rds_iam TO app_user;
GRANT SELECT, INSERT, UPDATE, DELETE ON tenant_orders TO app_user;

-- Per request (inside a transaction):
--   SET LOCAL app.current_tenant_id = 'tenant_company_abc';
