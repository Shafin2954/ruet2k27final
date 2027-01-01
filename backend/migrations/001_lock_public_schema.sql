-- Supabase lets the browser's public key read and write every new table in "public".
-- Only our backend may touch the data, so new tables must not be granted to browser roles.
alter default privileges for role postgres in schema public
  revoke all on tables from anon, authenticated;
alter default privileges for role postgres in schema public
  revoke all on sequences from anon, authenticated;
alter default privileges for role postgres in schema public
  revoke execute on functions from anon, authenticated;
