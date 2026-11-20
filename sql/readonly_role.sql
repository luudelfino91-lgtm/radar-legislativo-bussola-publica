-- Usuario SOMENTE LEITURA para compartilhar o banco (README / avaliador / Power BI).
-- Rode no SQL Editor do Supabase. Troque <DEFINA_UMA_SENHA> por uma senha so sua; NAO commite a senha.
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'radar_leitura') THEN
        CREATE ROLE radar_leitura LOGIN PASSWORD '<DEFINA_UMA_SENHA>';
    END IF;
END $$;

GRANT USAGE ON SCHEMA public TO radar_leitura;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO radar_leitura;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO radar_leitura;
-- Para ocultar os vetores (pesados) do usuario de leitura, use apenas as views:
--   REVOKE SELECT ON fact_proposicoes, dim_temas_oficiais FROM radar_leitura;
