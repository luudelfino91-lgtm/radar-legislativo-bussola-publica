-- Fecha o acesso pela API REST do Supabase (chave publica anon / usuarios logados).
-- Por padrao o Supabase concede todos os privilegios do schema public a anon e authenticated.
-- O projeto nao usa a API REST: a ingestao e o n8n usam o papel postgres e o Power BI usa radar_leitura,
-- que nao sao afetados. Aplicado em 02/12/2026.
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon, authenticated;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM anon, authenticated;
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM anon, authenticated;
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON SEQUENCES FROM anon, authenticated;
