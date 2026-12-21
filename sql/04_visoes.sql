-- =====================================================================
-- VISÕES (views) de apoio às consultas de gestão
-- Não alteram nenhuma tabela. Rode DEPOIS de 03_transformacao.py e de
-- 05_carga_cid.py:   python etl/aplicar_sql.py sql/04_visoes.sql
-- Pode ser rodado várias vezes (CREATE OR REPLACE).
-- ATENÇÃO: 01_esquema.sql apaga as tabelas com CASCADE, o que também apaga
-- estas visões; se rodar o esquema de novo, rode este arquivo outra vez.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. TEMPO DE ESPERA
-- Hoje a medida confiável é o tempo até a AUTORIZAÇÃO (dias_ate_autorizacao).
-- O tempo até a INTERNAÇÃO só é calculado quando a data de internação é
-- coerente (não anterior à solicitação). Se a fonte corrigir os dados,
-- mais linhas passam a ser coerentes e as consultas passam a usar essa
-- medida automaticamente (ver consulta g_tempo_efetivo), sem mudar o esquema.
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_tempo_espera AS
SELECT
    s.id_solicitacao,
    s.id_paciente,
    s.data_solicitacao,
    s.data_autorizacao,
    s.data_internacao,
    s.tipo_leito,
    s.carater,
    s.solicitante,
    s.executante,
    s.sexo,
    s.idade,
    CASE
        WHEN s.idade IS NULL THEN 'NÃO INFORMADA'
        WHEN s.idade < 18    THEN '0 a 17 anos'
        WHEN s.idade < 60    THEN '18 a 59 anos'
        ELSE '60 anos ou mais'
    END AS faixa_etaria,
    s.grupo_cid,
    s.dias_ate_autorizacao,
    s.fila_inconsistente,
    (s.data_internacao IS NOT NULL
     AND s.data_internacao >= s.data_solicitacao) AS internacao_coerente,
    CASE WHEN s.data_internacao >= s.data_solicitacao
         THEN s.data_internacao - s.data_solicitacao
    END AS dias_ate_internacao
FROM solicitacao_internacao s;


-- ---------------------------------------------------------------------
-- 2. COMPARAÇÃO DESCRITIVA DE CID ENTRE AS BASES (sem causalidade)
-- Posição e percentual de cada categoria (grupo_cid) em cada base.
-- O CID do GERINT é o motivo da solicitação; o do SIM é a causa básica do
-- óbito. A comparação é apenas de frequência, não de relação entre eles.
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_comparacao_cid AS
WITH g AS (
    SELECT grupo_cid, COUNT(*) AS n,
           RANK() OVER (ORDER BY COUNT(*) DESC) AS posicao,
           ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS percentual
    FROM solicitacao_internacao
    WHERE grupo_cid IS NOT NULL
    GROUP BY grupo_cid
), s AS (
    SELECT grupo_cid, COUNT(*) AS n,
           RANK() OVER (ORDER BY COUNT(*) DESC) AS posicao,
           ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS percentual
    FROM obito
    WHERE grupo_cid IS NOT NULL
    GROUP BY grupo_cid
)
SELECT
    COALESCE(g.grupo_cid, s.grupo_cid)           AS grupo_cid,
    d.descricao                                  AS doenca,
    d.capitulo,
    g.n          AS solicitacoes_gerint,
    g.percentual AS pct_gerint,
    g.posicao    AS posicao_gerint,
    s.n          AS obitos_sim,
    s.percentual AS pct_sim,
    s.posicao    AS posicao_sim
FROM g
FULL JOIN s ON s.grupo_cid = g.grupo_cid
LEFT JOIN dom_cid_grupo d ON d.valor = COALESCE(g.grupo_cid, s.grupo_cid);


-- Mesma comparação, agregada por capítulo do CID-10.
CREATE OR REPLACE VIEW vw_comparacao_capitulo AS
WITH g AS (
    SELECT d.capitulo, COUNT(*) AS n
    FROM solicitacao_internacao t
    JOIN dom_cid_grupo d ON d.valor = t.grupo_cid
    GROUP BY d.capitulo
), s AS (
    SELECT d.capitulo, COUNT(*) AS n
    FROM obito t
    JOIN dom_cid_grupo d ON d.valor = t.grupo_cid
    GROUP BY d.capitulo
)
SELECT
    c.valor    AS capitulo,
    c.numeral,
    c.descricao AS area,
    COALESCE(g.n, 0) AS solicitacoes_gerint,
    ROUND(100.0 * COALESCE(g.n, 0) / NULLIF(SUM(g.n) OVER (), 0), 2) AS pct_gerint,
    COALESCE(s.n, 0) AS obitos_sim,
    ROUND(100.0 * COALESCE(s.n, 0) / NULLIF(SUM(s.n) OVER (), 0), 2) AS pct_sim
FROM dom_cid_capitulo c
LEFT JOIN g ON g.capitulo = c.valor
LEFT JOIN s ON s.capitulo = c.valor;


-- ---------------------------------------------------------------------
-- 3. VÍNCULO: real (ID confiável em comum) OU sintético (experimental)
-- Hoje não há ID em comum e a tabela vinculo_sintetico está vazia, então
-- a visão devolve 0 linhas. Se as bases passarem a compartilhar IDs, o
-- trecho REAL passa a funcionar sem nenhuma mudança.
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_vinculo AS
SELECT 'REAL'::text AS tipo_vinculo,
       sol.id_solicitacao,
       o.id_obito,
       NULL::text AS regra,
       NULL::date AS data_obito_sintetica
FROM paciente pg
JOIN paciente ps  ON ps.id_origem = pg.id_origem
                 AND pg.fonte = 'GERINT' AND ps.fonte = 'SIM'
                 AND pg.id_confiavel AND ps.id_confiavel
JOIN solicitacao_internacao sol ON sol.id_paciente = pg.id_paciente
JOIN obito o                    ON o.id_paciente   = ps.id_paciente
UNION ALL
SELECT 'SINTETICO'::text,
       v.id_solicitacao,
       v.id_obito,
       v.regra,
       v.data_obito_sintetica
FROM vinculo_sintetico v;


-- ---------------------------------------------------------------------
-- 4. QUALIDADE DOS DADOS: o quanto cada análise merece confiança
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_qualidade_dados AS
SELECT 'GERINT' AS base, 'Internação com data coerente (não anterior à solicitação)' AS indicador,
       COUNT(*) AS total,
       COUNT(*) FILTER (WHERE data_internacao >= data_solicitacao) AS registros,
       ROUND(100.0 * COUNT(*) FILTER (WHERE data_internacao >= data_solicitacao) / COUNT(*), 2) AS percentual,
       'Quanto maior, mais o tempo até a internação pode ser usado' AS leitura
FROM solicitacao_internacao
UNION ALL
SELECT 'GERINT', 'Solicitações com tempo até a autorização utilizável',
       COUNT(*), COUNT(*) FILTER (WHERE NOT fila_inconsistente),
       ROUND(100.0 * COUNT(*) FILTER (WHERE NOT fila_inconsistente) / COUNT(*), 2),
       'Base das consultas de espera'
FROM solicitacao_internacao
UNION ALL
SELECT 'GERINT', 'Pacientes com identificador confiável',
       COUNT(*), COUNT(*) FILTER (WHERE id_confiavel),
       ROUND(100.0 * COUNT(*) FILTER (WHERE id_confiavel) / COUNT(*), 2),
       'Condição para vínculo real entre bases'
FROM paciente WHERE fonte = 'GERINT'
UNION ALL
SELECT 'SIM', 'Pacientes com identificador confiável',
       COUNT(*), COUNT(*) FILTER (WHERE id_confiavel),
       ROUND(100.0 * COUNT(*) FILTER (WHERE id_confiavel) / COUNT(*), 2),
       'Condição para vínculo real entre bases'
FROM paciente WHERE fonte = 'SIM'
UNION ALL
SELECT 'GERINT', 'Solicitações com sexo informado',
       COUNT(*), COUNT(sexo), ROUND(100.0 * COUNT(sexo) / COUNT(*), 2),
       'Cobertura para análises por sexo'
FROM solicitacao_internacao
UNION ALL
SELECT 'GERINT', 'Solicitações com município de residência informado',
       COUNT(*), COUNT(municipio_residencia), ROUND(100.0 * COUNT(municipio_residencia) / COUNT(*), 2),
       'Cobertura para análise de origem territorial'
FROM solicitacao_internacao
UNION ALL
SELECT 'SIM', 'Óbitos com raça/cor informada',
       COUNT(*), COUNT(raca), ROUND(100.0 * COUNT(raca) / COUNT(*), 2),
       'Cobertura para análises por raça/cor'
FROM obito
UNION ALL
SELECT 'SIM', 'Óbitos com escolaridade conhecida (exclui IGNORADO e vazio)',
       COUNT(*), COUNT(*) FILTER (WHERE escolaridade IS NOT NULL AND escolaridade <> 'IGNORADO'),
       ROUND(100.0 * COUNT(*) FILTER (WHERE escolaridade IS NOT NULL AND escolaridade <> 'IGNORADO') / COUNT(*), 2),
       'Cobertura para análises por escolaridade'
FROM obito
UNION ALL
SELECT 'SIM', 'Óbitos com idade calculada',
       COUNT(*), COUNT(idade_obito), ROUND(100.0 * COUNT(idade_obito) / COUNT(*), 2),
       'Cobertura para análises por faixa etária'
FROM obito
UNION ALL
SELECT 'SIM', 'Óbitos com causa básica traduzida (CID na lista oficial)',
       COUNT(*) FILTER (WHERE o.grupo_cid IS NOT NULL),
       COUNT(*) FILTER (WHERE d.valor IS NOT NULL),
       ROUND(100.0 * COUNT(*) FILTER (WHERE d.valor IS NOT NULL) / NULLIF(COUNT(*) FILTER (WHERE o.grupo_cid IS NOT NULL), 0), 2),
       'Cobertura da tradução do CID'
FROM obito o LEFT JOIN dom_cid_grupo d ON d.valor = o.grupo_cid
UNION ALL
SELECT 'GERINT', 'Solicitações com CID traduzido (CID na lista oficial)',
       COUNT(*) FILTER (WHERE s.grupo_cid IS NOT NULL),
       COUNT(*) FILTER (WHERE d.valor IS NOT NULL),
       ROUND(100.0 * COUNT(*) FILTER (WHERE d.valor IS NOT NULL) / NULLIF(COUNT(*) FILTER (WHERE s.grupo_cid IS NOT NULL), 0), 2),
       'Cobertura da tradução do CID'
FROM solicitacao_internacao s LEFT JOIN dom_cid_grupo d ON d.valor = s.grupo_cid;
