CREATE TABLE IF NOT EXISTS tenant_orders (
  id bigserial PRIMARY KEY,
  tenant_id text NOT NULL,
  total numeric(12,2) NOT NULL
);

ALTER TABLE tenant_orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_orders FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_policy ON tenant_orders
  FOR ALL
  USING (tenant_id = current_setting('app.current_tenant_id', true))
  WITH CHECK (tenant_id = current_setting('app.current_tenant_id', true));
