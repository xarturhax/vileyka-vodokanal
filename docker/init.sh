#!/usr/bin/env bash
set -euo pipefail

psql -X --username "$POSTGRES_USER" --dbname postgres --set ON_ERROR_STOP=1 <<'SQL'
\getenv core_owner CORE_OWNER_PASSWORD
\getenv citizens_owner CITIZENS_OWNER_PASSWORD
\getenv staff_password STAFF_WEB_PASSWORD
\getenv public_password PUBLIC_WEB_PASSWORD

CREATE ROLE core_owner LOGIN PASSWORD :'core_owner';
CREATE ROLE citizens_owner LOGIN PASSWORD :'citizens_owner';
CREATE ROLE staff_web LOGIN PASSWORD :'staff_password';
CREATE ROLE public_web LOGIN PASSWORD :'public_password';
CREATE ROLE catalog_reader NOLOGIN;
CREATE DATABASE core OWNER core_owner;
CREATE DATABASE citizens OWNER citizens_owner;
REVOKE ALL ON DATABASE postgres, template1, core, citizens FROM PUBLIC;
GRANT CONNECT ON DATABASE core TO staff_web;
GRANT CONNECT ON DATABASE citizens TO public_web;

ALTER ROLE staff_web SET search_path = public;
ALTER ROLE public_web SET search_path = public;

\connect core
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO staff_web;
ALTER DEFAULT PRIVILEGES FOR ROLE core_owner REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;

\connect citizens
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO public_web;
ALTER DEFAULT PRIVILEGES FOR ROLE citizens_owner REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
SQL
