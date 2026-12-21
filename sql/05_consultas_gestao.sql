-- =====================================================================
-- Consultas de GESTÃO (GERINT e SIM) - ampliação das consultas básicas
-- Mesma convenção de 02_consultas_basicas.sql: cada consulta começa com
-- "-- name: nome" e os parâmetros aparecem como :nome (nunca concatenados).
-- Pré-requisitos: 03_transformacao.py, 05_carga_cid.py, sql/04_visoes.sql e,
-- para as consultas e_*, 04_vinculo_sintetico.py.
--
-- Blocos: g_ = demanda por internação (GERINT)   s_ = mortalidade (SIM)
--         c_ = comparação descritiva entre as bases (SEM causalidade)
--         v_ = resumo do vínculo (real ou sintético)   q_ = qualidade dos dados
--         e_ = rastreamento EXPERIMENTAL (usa o vínculo sintético)
-- Parâmetros: :limite (quantos itens), :minimo (volume mínimo por grupo),
--             :meses (janela em meses), :cobertura_minima (0 a 1).
-- =====================================================================


-- =====================================================================
-- BLOCO A - DEMANDA POR INTERNAÇÃO (GERINT)
-- =====================================================================

-- name: g_demanda_por_leito
-- Pergunta: quais tipos de leito concentram mais solicitações?
-- Serve para: dimensionar a procura por leito e ver o peso da urgência.
-- Cuidado: conta solicitações registradas, não leitos disponíveis.
SELECT
    s.tipo_leito,
    l.descricao                                         AS leito,
    COUNT(*)                                            AS solicitacoes,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)  AS percentual,
    COUNT(*) FILTER (WHERE s.carater = 'URGENCIA')      AS urgencias,
    ROUND(100.0 * COUNT(*) FILTER (WHERE s.carater = 'URGENCIA') / COUNT(*), 1) AS pct_urgencia
FROM solicitacao_internacao s
JOIN dom_tipo_leito l ON l.valor = s.tipo_leito
GROUP BY s.tipo_leito, l.descricao
ORDER BY solicitacoes DESC;


-- name: g_executantes
-- Pergunta: quais estabelecimentos executam (realizam) mais internações?
-- Serve para: ver para onde a demanda é encaminhada e quantas unidades diferentes enviam pacientes a cada uma.
-- Parâmetro: :limite
SELECT
    executante,
    COUNT(*)                                            AS solicitacoes,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)  AS percentual,
    COUNT(DISTINCT solicitante)                         AS unidades_solicitantes
FROM solicitacao_internacao
WHERE executante IS NOT NULL
GROUP BY executante
ORDER BY solicitacoes DESC, executante
LIMIT :limite;


-- name: g_fluxo_solicitante_executante
-- Pergunta: quais fluxos entre estabelecimentos são mais comuns (quem pede e quem executa)?
-- Serve para: identificar os principais caminhos de encaminhamento na rede.
-- Considera só os casos em que o solicitante é diferente do executante. Parâmetro: :limite
SELECT
    solicitante,
    executante,
    COUNT(*) AS solicitacoes
FROM solicitacao_internacao
WHERE executante IS NOT NULL AND solicitante <> executante
GROUP BY solicitante, executante
ORDER BY solicitacoes DESC, solicitante, executante
LIMIT :limite;


-- name: g_evolucao_mensal
-- Pergunta: como evolui o número de solicitações nos meses mais recentes?
-- Serve para: acompanhar a demanda no tempo. Parâmetro: :meses
-- Cuidado: a base concentra 93,6% das solicitações em 2025 (73% só em jun/2025);
-- use janelas curtas e leia com cautela.
SELECT
    CAST(DATE_TRUNC('month', data_solicitacao) AS date)  AS mes,
    COUNT(*)                                             AS solicitacoes,
    COUNT(*) FILTER (WHERE carater = 'URGENCIA')         AS urgencias,
    COUNT(*) FILTER (WHERE carater = 'ELETIVA')          AS eletivas,
    COUNT(*) FILTER (WHERE carater = 'TRANSFERENCIA')    AS transferencias
FROM solicitacao_internacao
WHERE data_solicitacao >= (SELECT MAX(data_solicitacao) FROM solicitacao_internacao)
                          - make_interval(months => :meses)
GROUP BY 1
ORDER BY 1;


-- name: g_perfil_sexo_faixa
-- Pergunta: qual o perfil (sexo e faixa etária) de quem solicita internação?
-- Serve para: caracterizar a demanda por perfil demográfico.
-- Cuidado: cerca de 2% das solicitações não têm sexo nem idade.
SELECT
    faixa_etaria,
    COALESCE(sexo, 'NÃO INFORMADO')                     AS sexo,
    COUNT(*)                                            AS solicitacoes,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)  AS percentual
FROM vw_tempo_espera
GROUP BY faixa_etaria, COALESCE(sexo, 'NÃO INFORMADO')
ORDER BY
    CASE faixa_etaria WHEN '0 a 17 anos' THEN 1 WHEN '18 a 59 anos' THEN 2
                      WHEN '60 anos ou mais' THEN 3 ELSE 4 END,
    sexo;


-- name: g_origem_territorial
-- Pergunta: de quais municípios vem a demanda por internação?
-- Serve para: mapear a origem territorial dos pacientes. Parâmetro: :limite
-- O percentual é sobre as solicitações com município de residência informado.
SELECT
    municipio_residencia,
    COUNT(*)                                            AS solicitacoes,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)  AS percentual
FROM solicitacao_internacao
WHERE municipio_residencia IS NOT NULL
GROUP BY municipio_residencia
ORDER BY solicitacoes DESC, municipio_residencia
LIMIT :limite;


-- name: g_origem_resumo
-- Pergunta: quanto da demanda vem de fora do município do estabelecimento solicitante?
-- Serve para: dimensionar o deslocamento de pacientes entre municípios.
SELECT
    COUNT(*)                                                         AS solicitacoes,
    COUNT(*) FILTER (WHERE municipio_residencia IS NULL)             AS sem_municipio_informado,
    COUNT(*) FILTER (WHERE municipio_residencia = municipio_solicitante) AS mesmo_municipio,
    COUNT(*) FILTER (WHERE municipio_residencia <> municipio_solicitante) AS outro_municipio,
    ROUND(100.0 * COUNT(*) FILTER (WHERE municipio_residencia <> municipio_solicitante)
          / NULLIF(COUNT(*) FILTER (WHERE municipio_residencia IS NOT NULL), 0), 1) AS pct_outro_municipio
FROM solicitacao_internacao;


-- name: g_ranking_cid
-- Pergunta: quais doenças (categorias do CID-10) mais motivam solicitações de internação?
-- Serve para: conhecer os motivos mais frequentes de demanda. Parâmetro: :limite
-- Cuidado: o CID do GERINT é o motivo da solicitação, não a causa de morte.
SELECT
    s.grupo_cid,
    d.descricao                                         AS doenca,
    c.numeral                                           AS capitulo,
    COUNT(*)                                            AS solicitacoes,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)  AS percentual
FROM solicitacao_internacao s
LEFT JOIN dom_cid_grupo d    ON d.valor = s.grupo_cid
LEFT JOIN dom_cid_capitulo c ON c.valor = d.capitulo
WHERE s.grupo_cid IS NOT NULL
GROUP BY s.grupo_cid, d.descricao, c.numeral
ORDER BY solicitacoes DESC, s.grupo_cid
LIMIT :limite;


-- name: g_espera_por_estabelecimento
-- Pergunta: quais estabelecimentos solicitantes têm autorizações mais demoradas?
-- Serve para: apontar unidades cujas solicitações demoram mais a ser autorizadas.
-- Parâmetros: :minimo (volume mínimo de solicitações por unidade) e :limite
SELECT
    solicitante,
    COUNT(*)                                            AS solicitacoes,
    ROUND(AVG(dias_ate_autorizacao), 2)                 AS media_dias,
    CAST(percentile_cont(0.5) WITHIN GROUP (ORDER BY dias_ate_autorizacao) AS numeric) AS mediana_dias,
    CAST(percentile_cont(0.9) WITHIN GROUP (ORDER BY dias_ate_autorizacao) AS numeric) AS p90_dias,
    MAX(dias_ate_autorizacao)                           AS maximo_dias
FROM vw_tempo_espera
WHERE NOT fila_inconsistente
GROUP BY solicitante
HAVING COUNT(*) >= :minimo
ORDER BY media_dias DESC, solicitacoes DESC
LIMIT :limite;


-- name: g_espera_multidimensional
-- Pergunta: em que perfis de solicitação a autorização é mais lenta?
-- Serve para: achar combinações com espera atípica (leito, caráter, sexo, faixa etária e CID),
-- que a média geral esconde. Usa GROUPING SETS e só mostra grupos com :minimo solicitações.
-- Colunas vazias significam "todos". Parâmetro: :minimo
SELECT
    CONCAT_WS(' x ',
        CASE WHEN GROUPING(tipo_leito)   = 0 THEN 'leito' END,
        CASE WHEN GROUPING(carater)      = 0 THEN 'caráter' END,
        CASE WHEN GROUPING(sexo_g)       = 0 THEN 'sexo' END,
        CASE WHEN GROUPING(faixa_etaria) = 0 THEN 'faixa etária' END,
        CASE WHEN GROUPING(cid_g)        = 0 THEN 'CID' END)   AS dimensoes,
    CASE WHEN GROUPING(tipo_leito)   = 0 THEN tipo_leito   END  AS tipo_leito,
    CASE WHEN GROUPING(carater)      = 0 THEN carater      END  AS carater,
    CASE WHEN GROUPING(sexo_g)       = 0 THEN sexo_g       END  AS sexo,
    CASE WHEN GROUPING(faixa_etaria) = 0 THEN faixa_etaria END  AS faixa_etaria,
    CASE WHEN GROUPING(cid_g)        = 0 THEN cid_g        END  AS grupo_cid,
    COUNT(*)                                                    AS solicitacoes,
    ROUND(AVG(dias_ate_autorizacao), 2)                         AS media_dias,
    CAST(percentile_cont(0.25) WITHIN GROUP (ORDER BY dias_ate_autorizacao) AS numeric) AS q1_dias,
    CAST(percentile_cont(0.5)  WITHIN GROUP (ORDER BY dias_ate_autorizacao) AS numeric) AS mediana_dias,
    CAST(percentile_cont(0.75) WITHIN GROUP (ORDER BY dias_ate_autorizacao) AS numeric) AS q3_dias,
    CAST(percentile_cont(0.9)  WITHIN GROUP (ORDER BY dias_ate_autorizacao) AS numeric) AS p90_dias
FROM (
    SELECT tipo_leito, carater, faixa_etaria, dias_ate_autorizacao,
           COALESCE(sexo, 'NÃO INFORMADO')      AS sexo_g,
           COALESCE(grupo_cid, 'SEM CID')       AS cid_g
    FROM vw_tempo_espera
    WHERE NOT fila_inconsistente
) t
GROUP BY GROUPING SETS (
    (),
    (tipo_leito), (carater), (sexo_g), (faixa_etaria), (cid_g),
    (tipo_leito, carater), (tipo_leito, sexo_g), (tipo_leito, faixa_etaria),
    (carater, faixa_etaria), (tipo_leito, cid_g)
)
HAVING COUNT(*) >= :minimo
ORDER BY GROUPING(tipo_leito, carater, sexo_g, faixa_etaria, cid_g) DESC,
         dimensoes, solicitacoes DESC;


-- name: g_tempo_efetivo
-- Pergunta: qual medida de tempo de espera os dados permitem usar hoje?
-- Serve para: escolher automaticamente entre o tempo até a INTERNAÇÃO (quando a data
-- de internação é coerente em pelo menos :cobertura_minima das solicitações) e o tempo
-- até a AUTORIZAÇÃO. Se a fonte passar a entregar datas corretas, a recomendação muda
-- sozinha, sem alterar o esquema. Parâmetro: :cobertura_minima (0 a 1, ex.: 0.8)
WITH base AS (
    SELECT COUNT(*) AS total,
           COUNT(*) FILTER (WHERE internacao_coerente) AS coerentes
    FROM vw_tempo_espera
), internacao AS (
    SELECT COUNT(*) AS n,
           ROUND(AVG(dias_ate_internacao), 2) AS media,
           CAST(percentile_cont(0.5) WITHIN GROUP (ORDER BY dias_ate_internacao) AS numeric) AS mediana,
           CAST(percentile_cont(0.9) WITHIN GROUP (ORDER BY dias_ate_internacao) AS numeric) AS p90
    FROM vw_tempo_espera
    WHERE internacao_coerente
), autorizacao AS (
    SELECT COUNT(*) AS n,
           ROUND(AVG(dias_ate_autorizacao), 2) AS media,
           CAST(percentile_cont(0.5) WITHIN GROUP (ORDER BY dias_ate_autorizacao) AS numeric) AS mediana,
           CAST(percentile_cont(0.9) WITHIN GROUP (ORDER BY dias_ate_autorizacao) AS numeric) AS p90
    FROM vw_tempo_espera
    WHERE NOT fila_inconsistente
)
SELECT
    b.total,
    b.coerentes                                              AS internacoes_coerentes,
    ROUND(100.0 * b.coerentes / b.total, 2)                  AS cobertura_internacao_pct,
    CASE WHEN 1.0 * b.coerentes / b.total >= :cobertura_minima
         THEN 'INTERNACAO' ELSE 'AUTORIZACAO' END            AS medida_recomendada,
    i.n AS n_internacao, i.media AS media_dias_internacao,
    i.mediana AS mediana_dias_internacao, i.p90 AS p90_dias_internacao,
    a.n AS n_autorizacao, a.media AS media_dias_autorizacao,
    a.mediana AS mediana_dias_autorizacao, a.p90 AS p90_dias_autorizacao
FROM base b, internacao i, autorizacao a;


-- =====================================================================
-- BLOCO B - MORTALIDADE (SIM)
-- Todas as consultas deste bloco descrevem a DISTRIBUIÇÃO dos óbitos, não o
-- risco de morrer (falta o denominador populacional).
-- =====================================================================

-- name: s_causas_por_sexo
-- Pergunta: quais as principais causas básicas de óbito em cada sexo?
-- Serve para: ver diferenças de perfil de mortalidade entre homens e mulheres. Parâmetro: :limite
WITH c AS (
    SELECT COALESCE(sexo, 'NÃO INFORMADO') AS grupo, grupo_cid, COUNT(*) AS obitos
    FROM obito
    WHERE grupo_cid IS NOT NULL
    GROUP BY COALESCE(sexo, 'NÃO INFORMADO'), grupo_cid
), r AS (
    SELECT grupo, grupo_cid, obitos,
           ROW_NUMBER() OVER (PARTITION BY grupo ORDER BY obitos DESC, grupo_cid) AS posicao,
           ROUND(100.0 * obitos / SUM(obitos) OVER (PARTITION BY grupo), 1)       AS percentual
    FROM c
)
SELECT r.grupo AS sexo, r.posicao, r.grupo_cid, d.descricao AS doenca, r.obitos, r.percentual
FROM r
LEFT JOIN dom_cid_grupo d ON d.valor = r.grupo_cid
WHERE r.posicao <= :limite
ORDER BY r.grupo, r.posicao;


-- name: s_causas_por_raca
-- Pergunta: quais as principais causas básicas de óbito em cada raça/cor?
-- Serve para: observar diferenças de perfil entre grupos. Parâmetro: :limite
-- Cuidado: grupos pequenos (amarela, indígena) são instáveis; compare percentuais com cautela.
WITH c AS (
    SELECT COALESCE(raca, 'NÃO INFORMADO') AS grupo, grupo_cid, COUNT(*) AS obitos
    FROM obito
    WHERE grupo_cid IS NOT NULL
    GROUP BY COALESCE(raca, 'NÃO INFORMADO'), grupo_cid
), r AS (
    SELECT grupo, grupo_cid, obitos,
           ROW_NUMBER() OVER (PARTITION BY grupo ORDER BY obitos DESC, grupo_cid) AS posicao,
           ROUND(100.0 * obitos / SUM(obitos) OVER (PARTITION BY grupo), 1)       AS percentual
    FROM c
)
SELECT r.grupo AS raca, r.posicao, r.grupo_cid, d.descricao AS doenca, r.obitos, r.percentual
FROM r
LEFT JOIN dom_cid_grupo d ON d.valor = r.grupo_cid
WHERE r.posicao <= :limite
ORDER BY r.grupo, r.posicao;


-- name: s_causas_por_faixa_etaria
-- Pergunta: quais as principais causas básicas de óbito em cada faixa etária?
-- Serve para: mostrar como as causas mudam ao longo da vida. Parâmetro: :limite
WITH c AS (
    SELECT
        CASE
            WHEN idade_obito IS NULL THEN 'NÃO INFORMADA'
            WHEN idade_obito < 5     THEN '0 a 4 anos'
            WHEN idade_obito < 20    THEN '5 a 19 anos'
            WHEN idade_obito < 40    THEN '20 a 39 anos'
            WHEN idade_obito < 60    THEN '40 a 59 anos'
            WHEN idade_obito < 80    THEN '60 a 79 anos'
            ELSE '80 anos ou mais'
        END AS grupo,
        grupo_cid, COUNT(*) AS obitos
    FROM obito
    WHERE grupo_cid IS NOT NULL
    GROUP BY 1, grupo_cid
), r AS (
    SELECT grupo, grupo_cid, obitos,
           ROW_NUMBER() OVER (PARTITION BY grupo ORDER BY obitos DESC, grupo_cid) AS posicao,
           ROUND(100.0 * obitos / SUM(obitos) OVER (PARTITION BY grupo), 1)       AS percentual
    FROM c
)
SELECT r.grupo AS faixa_etaria, r.posicao, r.grupo_cid, d.descricao AS doenca, r.obitos, r.percentual
FROM r
LEFT JOIN dom_cid_grupo d ON d.valor = r.grupo_cid
WHERE r.posicao <= :limite
ORDER BY CASE r.grupo WHEN '0 a 4 anos' THEN 1 WHEN '5 a 19 anos' THEN 2 WHEN '20 a 39 anos' THEN 3
                      WHEN '40 a 59 anos' THEN 4 WHEN '60 a 79 anos' THEN 5
                      WHEN '80 anos ou mais' THEN 6 ELSE 7 END, r.posicao;


-- name: s_perfil_sexo_faixa
-- Pergunta: como os óbitos se distribuem por sexo e faixa etária?
-- Serve para: caracterizar a mortalidade por perfil demográfico.
SELECT
    faixa_etaria,
    COUNT(*) FILTER (WHERE sexo = 'MASCULINO') AS masculino,
    COUNT(*) FILTER (WHERE sexo = 'FEMININO')  AS feminino,
    COUNT(*) FILTER (WHERE sexo IS NULL)       AS nao_informado,
    COUNT(*)                                   AS obitos
FROM (
    SELECT sexo,
        CASE
            WHEN idade_obito IS NULL THEN 'NÃO INFORMADA'
            WHEN idade_obito < 5     THEN '0 a 4 anos'
            WHEN idade_obito < 20    THEN '5 a 19 anos'
            WHEN idade_obito < 40    THEN '20 a 39 anos'
            WHEN idade_obito < 60    THEN '40 a 59 anos'
            WHEN idade_obito < 80    THEN '60 a 79 anos'
            ELSE '80 anos ou mais'
        END AS faixa_etaria
    FROM obito
) t
GROUP BY faixa_etaria
ORDER BY CASE faixa_etaria WHEN '0 a 4 anos' THEN 1 WHEN '5 a 19 anos' THEN 2 WHEN '20 a 39 anos' THEN 3
                           WHEN '40 a 59 anos' THEN 4 WHEN '60 a 79 anos' THEN 5
                           WHEN '80 anos ou mais' THEN 6 ELSE 7 END;


-- name: s_causas_externas_por_sexo
-- Pergunta: como se distribuem acidentes, homicídios e suicídios entre homens e mulheres?
-- Serve para: orientar políticas de prevenção de violência e acidentes.
-- Cuidado: a circunstância só existe para parte dos óbitos (nulo = não se aplica).
SELECT
    circunstancia_obito,
    COUNT(*) FILTER (WHERE sexo = 'MASCULINO') AS masculino,
    COUNT(*) FILTER (WHERE sexo = 'FEMININO')  AS feminino,
    COUNT(*)                                   AS obitos,
    ROUND(100.0 * COUNT(*) FILTER (WHERE sexo = 'MASCULINO') / NULLIF(COUNT(*), 0), 1) AS pct_masculino
FROM obito
WHERE circunstancia_obito IS NOT NULL
GROUP BY circunstancia_obito
ORDER BY obitos DESC;


-- name: s_causas_externas_por_faixa
-- Pergunta: em que faixas etárias se concentram acidentes, homicídios e suicídios?
-- Serve para: identificar os grupos etários mais expostos a causas externas.
SELECT
    faixa_etaria,
    COUNT(*) FILTER (WHERE circunstancia_obito = 'ACIDENTE')  AS acidentes,
    COUNT(*) FILTER (WHERE circunstancia_obito = 'HOMICÍDIO') AS homicidios,
    COUNT(*) FILTER (WHERE circunstancia_obito = 'SUICÍDIO')  AS suicidios
FROM (
    SELECT circunstancia_obito,
        CASE
            WHEN idade_obito IS NULL THEN 'NÃO INFORMADA'
            WHEN idade_obito < 5     THEN '0 a 4 anos'
            WHEN idade_obito < 20    THEN '5 a 19 anos'
            WHEN idade_obito < 40    THEN '20 a 39 anos'
            WHEN idade_obito < 60    THEN '40 a 59 anos'
            WHEN idade_obito < 80    THEN '60 a 79 anos'
            ELSE '80 anos ou mais'
        END AS faixa_etaria
    FROM obito
    WHERE circunstancia_obito IS NOT NULL
) t
GROUP BY faixa_etaria
ORDER BY CASE faixa_etaria WHEN '0 a 4 anos' THEN 1 WHEN '5 a 19 anos' THEN 2 WHEN '20 a 39 anos' THEN 3
                           WHEN '40 a 59 anos' THEN 4 WHEN '60 a 79 anos' THEN 5
                           WHEN '80 anos ou mais' THEN 6 ELSE 7 END;


-- name: s_materno_infantil_anual
-- Pergunta: como evoluem, por ano, os óbitos fetais, prematuros e de mulheres em idade fértil?
-- Serve para: acompanhar indicadores materno-infantis ao longo do tempo.
SELECT
    CAST(EXTRACT(year FROM data_obito) AS integer)                        AS ano,
    COUNT(*)                                                              AS obitos,
    COUNT(*) FILTER (WHERE tipo_obito = 'FETAL')                          AS fetais,
    COUNT(*) FILTER (WHERE obito_prematuro)                               AS prematuros,
    COUNT(*) FILTER (WHERE obito_mulher_idade_fertil)                     AS mulheres_idade_fertil,
    ROUND(100.0 * COUNT(*) FILTER (WHERE tipo_obito = 'FETAL') / COUNT(*), 2)        AS pct_fetais,
    ROUND(100.0 * COUNT(*) FILTER (WHERE obito_prematuro) / COUNT(*), 2)             AS pct_prematuros,
    ROUND(100.0 * COUNT(*) FILTER (WHERE obito_mulher_idade_fertil) / COUNT(*), 2)   AS pct_mulheres_idade_fertil
FROM obito
GROUP BY 1
ORDER BY 1;


-- name: s_gestacao_gravidez
-- Pergunta: como se distribuem os óbitos associados a gestação, por duração e tipo de gravidez?
-- Serve para: caracterizar os óbitos fetais e perinatais.
-- Cuidado: nulo em gestação/gravidez é interpretado como "não se aplica" (a confirmar).
SELECT
    gestacao,
    COALESCE(gravidez, 'NÃO INFORMADA') AS gravidez,
    COUNT(*)                            AS obitos
FROM obito
WHERE gestacao IS NOT NULL
GROUP BY gestacao, COALESCE(gravidez, 'NÃO INFORMADA')
ORDER BY obitos DESC;


-- name: s_evolucao_anual_comparada
-- Pergunta: algum ano fugiu do padrão dos anos anteriores?
-- Serve para: detectar variações atípicas na série (por exemplo, o efeito da pandemia em 2020 e 2021).
-- Usa função de janela: compara cada ano com a média de TODOS os anos anteriores e com o ano anterior.
WITH a AS (
    SELECT CAST(EXTRACT(year FROM data_obito) AS integer) AS ano, COUNT(*) AS obitos
    FROM obito
    GROUP BY 1
), b AS (
    SELECT ano, obitos,
           ROUND(AVG(obitos) OVER (ORDER BY ano ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)) AS media_anos_anteriores,
           LAG(obitos) OVER (ORDER BY ano) AS ano_anterior
    FROM a
)
SELECT
    ano, obitos, media_anos_anteriores,
    ROUND(100.0 * (obitos - media_anos_anteriores) / NULLIF(media_anos_anteriores, 0), 1) AS variacao_pct_vs_media,
    ano_anterior,
    ROUND(100.0 * (obitos - ano_anterior) / NULLIF(ano_anterior, 0), 1)                   AS variacao_pct_vs_ano_anterior
FROM b
ORDER BY ano;


-- =====================================================================
-- BLOCO C - COMPARAÇÃO DESCRITIVA ENTRE AS BASES (SEM CAUSALIDADE)
-- O CID do GERINT é o motivo da solicitação; o do SIM é a causa básica do
-- óbito. Comparamos apenas frequências. Não há ID em comum: nada aqui
-- afirma que são as mesmas pessoas nem que uma coisa causou a outra.
-- =====================================================================

-- name: c_comparacao_cid
-- Pergunta: quais doenças estão entre as mais frequentes em cada base, e onde divergem?
-- Serve para: observar convergências e divergências entre o que mais gera internação e o que mais causa óbito.
-- Parâmetro: :limite (tamanho do ranking de cada base)
SELECT
    grupo_cid, doenca,
    posicao_gerint, pct_gerint,
    posicao_sim,    pct_sim,
    CASE
        WHEN posicao_gerint <= :limite AND posicao_sim <= :limite THEN 'ENTRE OS MAIS FREQUENTES NAS DUAS BASES'
        WHEN posicao_gerint <= :limite THEN 'ENTRE OS MAIS FREQUENTES SÓ NO GERINT'
        ELSE 'ENTRE OS MAIS FREQUENTES SÓ NO SIM'
    END AS destaque
FROM vw_comparacao_cid
WHERE posicao_gerint <= :limite OR posicao_sim <= :limite
ORDER BY LEAST(COALESCE(posicao_gerint, 999999), COALESCE(posicao_sim, 999999)), grupo_cid;


-- name: c_sobreposicao_ranking
-- Pergunta: quantas doenças aparecem entre as mais frequentes das duas bases ao mesmo tempo?
-- Serve para: medir, de forma simples, o quanto os dois rankings se parecem. Parâmetro: :limite
SELECT
    :limite                                                                AS tamanho_do_ranking,
    COUNT(*) FILTER (WHERE posicao_gerint <= :limite)                      AS no_ranking_gerint,
    COUNT(*) FILTER (WHERE posicao_sim <= :limite)                         AS no_ranking_sim,
    COUNT(*) FILTER (WHERE posicao_gerint <= :limite AND posicao_sim <= :limite) AS nos_dois_rankings
FROM vw_comparacao_cid;


-- name: c_comparacao_capitulo
-- Pergunta: que áreas da saúde (capítulos do CID-10) pesam mais em cada base?
-- Serve para: comparar o perfil de demanda com o perfil de mortalidade em nível agregado.
-- diferenca_pp = pct_sim - pct_gerint, em pontos percentuais.
SELECT
    numeral, area,
    solicitacoes_gerint, pct_gerint,
    obitos_sim, pct_sim,
    ROUND(COALESCE(pct_sim, 0) - COALESCE(pct_gerint, 0), 2) AS diferenca_pp
FROM vw_comparacao_capitulo
WHERE solicitacoes_gerint > 0 OR obitos_sim > 0
ORDER BY GREATEST(COALESCE(pct_gerint, 0), COALESCE(pct_sim, 0)) DESC;


-- =====================================================================
-- BLOCO D - VÍNCULO E QUALIDADE
-- =====================================================================

-- name: v_vinculo_resumo
-- Pergunta: quantos vínculos reais e sintéticos existem hoje?
-- Serve para: mostrar de forma transparente o que é real e o que é experimental.
-- Hoje: 0 reais (nenhum ID em comum) e 0 sintéticos (vínculo ainda não gerado).
SELECT t.tipo_vinculo, COUNT(v.id_solicitacao) AS vinculos
FROM (VALUES ('REAL'), ('SINTETICO')) AS t (tipo_vinculo)
LEFT JOIN vw_vinculo v ON v.tipo_vinculo = t.tipo_vinculo
GROUP BY t.tipo_vinculo
ORDER BY t.tipo_vinculo;


-- name: q_qualidade_dados
-- Pergunta: o quanto cada análise merece confiança?
-- Serve para: dar ao gestor a cobertura de cada campo e de cada medida antes de interpretar os resultados.
SELECT base, indicador, total, registros, percentual, leitura
FROM vw_qualidade_dados
ORDER BY base, indicador;


-- =====================================================================
-- BLOCO E - RASTREAMENTO (EXPERIMENTAL)
-- Usa o vínculo SINTÉTICO (etl/04_vinculo_sintetico.py). Os pares são
-- artificiais: mesmo sexo, idade compatível (0 a 5 anos) e óbito sintético
-- de 1 a 180 dias após a solicitação. NÃO provam que os registros sejam da
-- mesma pessoa, e o CID não é usado no pareamento. Os resultados servem para
-- demonstrar as consultas, nunca como evidência sobre pacientes reais.
-- =====================================================================

-- name: e_vinculo_amostra
-- Pergunta: como é um par vinculado (solicitação do GERINT e óbito do SIM)?
-- Serve para: inspecionar o vínculo e a regra que o gerou. Parâmetro: :limite
-- EXPERIMENTAL: a data do óbito é sintética.
SELECT
    'EXPERIMENTAL'                                          AS rotulo,
    v.id_solicitacao,
    t.data_solicitacao,
    t.sexo,
    t.idade                                                 AS idade_solicitacao,
    ds.descricao                                            AS cid_da_solicitacao,
    v.id_obito,
    o.idade_obito,
    do_.descricao                                           AS causa_basica_do_obito,
    v.data_obito_sintetica,
    v.data_obito_sintetica - t.data_solicitacao             AS dias_ate_obito_sintetico
FROM vw_vinculo v
JOIN vw_tempo_espera t         ON t.id_solicitacao = v.id_solicitacao
JOIN obito o                   ON o.id_obito = v.id_obito
LEFT JOIN dom_cid_grupo ds     ON ds.valor = t.grupo_cid
LEFT JOIN dom_cid_grupo do_    ON do_.valor = o.grupo_cid
WHERE v.tipo_vinculo = 'SINTETICO'
ORDER BY v.id_solicitacao
LIMIT :limite;


-- name: e_vinculo_janela_30_dias
-- Pergunta: entre as solicitações vinculadas, as de espera alta (tempo até a autorização acima do P90)
-- têm óbito associado em até 30 dias com mais frequência que as demais?
-- Serve para: demonstrar a consulta com função de janela (PERCENT_RANK) e a janela de 30 dias.
-- EXPERIMENTAL e SEM valor de evidência: a data do óbito é sorteada de 1 a 180 dias, independente da espera;
-- por construção, não deve haver associação. Se aparecer diferença grande, é acaso de amostra pequena.
WITH limiar AS (
    SELECT percentile_cont(0.9) WITHIN GROUP (ORDER BY dias_ate_autorizacao) AS p90
    FROM vw_tempo_espera
    WHERE NOT fila_inconsistente
), casos AS (
    SELECT
        t.dias_ate_autorizacao,
        (t.dias_ate_autorizacao > l.p90)                        AS espera_alta,
        PERCENT_RANK() OVER (ORDER BY t.dias_ate_autorizacao)   AS percentil_da_espera,
        v.data_obito_sintetica - t.data_solicitacao             AS dias_ate_obito_sintetico
    FROM vw_vinculo v
    JOIN vw_tempo_espera t ON t.id_solicitacao = v.id_solicitacao
    CROSS JOIN limiar l
    WHERE v.tipo_vinculo = 'SINTETICO' AND NOT t.fila_inconsistente
)
SELECT
    'EXPERIMENTAL'                                              AS rotulo,
    CASE WHEN espera_alta THEN 'espera alta (acima do P90)' ELSE 'demais solicitações' END AS grupo,
    COUNT(*)                                                    AS vinculos,
    COUNT(*) FILTER (WHERE dias_ate_obito_sintetico <= 30)      AS obito_sintetico_em_ate_30_dias,
    ROUND(100.0 * COUNT(*) FILTER (WHERE dias_ate_obito_sintetico <= 30) / COUNT(*), 1) AS pct_em_ate_30_dias
FROM casos
GROUP BY espera_alta
ORDER BY espera_alta DESC;


-- name: e_vinculo_comparacao_cid
-- Pergunta: nos pares vinculados, o CID da solicitação coincide com a causa básica do óbito?
-- Serve para: demonstrar a comparação entre os dois códigos, preservando a distinção entre eles.
-- Mostra, por capítulo do CID, quantos pares têm o mesmo capítulo nos dois lados.
-- EXPERIMENTAL: como o CID não entra no pareamento, a coincidência reflete o acaso e a frequência de cada capítulo.
SELECT
    'EXPERIMENTAL'                                                     AS rotulo,
    COUNT(*)                                                           AS vinculos,
    COUNT(*) FILTER (WHERE t.grupo_cid = o.grupo_cid)                  AS mesma_categoria_cid,
    COUNT(*) FILTER (WHERE ds.capitulo = do_.capitulo)                 AS mesmo_capitulo,
    ROUND(100.0 * COUNT(*) FILTER (WHERE t.grupo_cid = o.grupo_cid) / COUNT(*), 1) AS pct_mesma_categoria,
    ROUND(100.0 * COUNT(*) FILTER (WHERE ds.capitulo = do_.capitulo) / COUNT(*), 1) AS pct_mesmo_capitulo
FROM vw_vinculo v
JOIN vw_tempo_espera t      ON t.id_solicitacao = v.id_solicitacao
JOIN obito o                ON o.id_obito = v.id_obito
LEFT JOIN dom_cid_grupo ds  ON ds.valor = t.grupo_cid
LEFT JOIN dom_cid_grupo do_ ON do_.valor = o.grupo_cid
WHERE v.tipo_vinculo = 'SINTETICO';
