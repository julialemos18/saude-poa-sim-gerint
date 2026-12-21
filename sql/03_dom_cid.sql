-- =====================================================================
-- Tabelas de TRADUCAO do CID-10 (codigo -> nome da doenca)
-- Podem ser rodadas varias vezes (CREATE IF NOT EXISTS). Nao alteram as
-- tabelas do esquema final. Depois de criar, carregue com:
--     python etl/05_carga_cid.py
--
-- Nomenclatura (atencao):
--   dom_cid_capitulo : os 22 capitulos do CID-10        (ex.: IX = aparelho circulatorio)
--   dom_cid_bloco    : intervalos de categorias          (ex.: I20-I25 = doencas isquemicas do coracao)
--   dom_cid_grupo    : categoria de 3 caracteres         (ex.: I21 = infarto agudo do miocardio)
-- "grupo" aqui e o mesmo valor guardado em grupo_cid nas tabelas
-- solicitacao_internacao e obito. Nao ha chave estrangeira de proposito:
-- um codigo ausente da lista oficial nao deve impedir a carga dos dados.
-- =====================================================================

CREATE TABLE IF NOT EXISTS dom_cid_capitulo (
    valor      SMALLINT PRIMARY KEY,          -- numero do capitulo (1 a 22)
    numeral    TEXT     NOT NULL,             -- numeral romano (I, II, ...)
    cat_inicio TEXT     NOT NULL,
    cat_fim    TEXT     NOT NULL,
    descricao  TEXT     NOT NULL
);

CREATE TABLE IF NOT EXISTS dom_cid_bloco (
    cat_inicio TEXT NOT NULL,
    cat_fim    TEXT NOT NULL,
    descricao  TEXT NOT NULL,
    capitulo   SMALLINT REFERENCES dom_cid_capitulo (valor),
    PRIMARY KEY (cat_inicio, cat_fim)
);

CREATE TABLE IF NOT EXISTS dom_cid_grupo (
    valor            TEXT PRIMARY KEY CHECK (valor ~ '^[A-Z][0-9]{2}$'),
    descricao        TEXT NOT NULL,
    capitulo         SMALLINT REFERENCES dom_cid_capitulo (valor),
    bloco_inicio     TEXT,
    bloco_fim        TEXT,
    FOREIGN KEY (bloco_inicio, bloco_fim) REFERENCES dom_cid_bloco (cat_inicio, cat_fim)
);
