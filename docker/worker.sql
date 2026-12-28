\set ON_ERROR_STOP on
\getenv worker_password WORKER_PASSWORD
SELECT 'CREATE ROLE worker LOGIN' WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname='worker') \gexec
ALTER ROLE worker PASSWORD :'worker_password';
ALTER ROLE worker SET search_path = public;
GRANT CONNECT ON DATABASE core TO worker;
\connect core
GRANT USAGE ON SCHEMA public TO worker;
