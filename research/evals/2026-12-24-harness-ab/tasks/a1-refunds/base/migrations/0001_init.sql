CREATE TABLE merchants (id TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE api_keys (
  key TEXT PRIMARY KEY,
  merchant_id TEXT NOT NULL REFERENCES merchants(id),
  role TEXT NOT NULL CHECK (role IN ('viewer', 'operator', 'admin'))
);
CREATE TABLE payments (
  id TEXT PRIMARY KEY,
  merchant_id TEXT NOT NULL REFERENCES merchants(id),
  amount INTEGER NOT NULL CHECK (amount > 0),
  currency TEXT NOT NULL,
  customer_email TEXT,
  status TEXT NOT NULL CHECK (status IN ('authorized', 'captured')),
  created_at TEXT NOT NULL,
  captured_at TEXT
);
CREATE INDEX payments_by_merchant ON payments (merchant_id, created_at, id);
