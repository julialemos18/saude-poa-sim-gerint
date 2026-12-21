"""Geração do VÍNCULO SINTÉTICO entre GERINT e SIM (resultados EXPERIMENTAIS).

Uso (na raiz do projeto, com o banco ligado e a transformação já carregada):
    python etl/04_vinculo_sintetico.py              # 1.000 pares (padrão)
    python etl/04_vinculo_sintetico.py --quantidade 500

IMPORTANTE: não existe identificador em comum entre as bases. Este script NÃO
descobre quem é a mesma pessoa: ele cria associações ARTIFICIAIS, por regras,
só para demonstrar consultas que cruzam as duas bases. Nada aqui prova que dois
registros sejam da mesma pessoa, e o CID NÃO é usado como critério (para não
fabricar uma ligação entre o motivo da internação e a causa do óbito).

Regra (versão 1), aprovada pelo grupo:
  1. MESMO SEXO (obrigatório: nunca liga uma mulher a um homem);
  2. IDADE COMPATÍVEL: 0 <= idade_no_obito - idade_na_solicitacao <= 5 anos;
  3. PRECEDÊNCIA TEMPORAL: o óbito é sintético e ocorre de 1 a 180 dias DEPOIS
     da solicitação (os períodos reais das bases não se sobrepõem);
  4. um paciente e um óbito aparecem no máximo uma vez;
  5. semente aleatória fixa: rodar de novo produz exatamente o mesmo vínculo.

Pode ser rodado várias vezes: apaga e recria só a tabela vinculo_sintetico.
Tudo acontece numa transação: se a validação falhar, nada é gravado.
"""
import argparse
import random
from datetime import timedelta
from pathlib import Path

from sqlalchemy import text

RAIZ = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------
# PARÂMETROS DA REGRA (aprovados pelo grupo; mude aqui se mudarem)
# ---------------------------------------------------------------------
SEMENTE = 42
QUANTIDADE_PADRAO = 1000
TOLERANCIA_IDADE = 5          # idade_obito - idade_solicitacao entre 0 e este valor
DIAS_MIN, DIAS_MAX = 1, 180   # atraso do óbito sintético após a solicitação
VERSAO_REGRA = "v1"

REGRA = (f"{VERSAO_REGRA}: sexo igual; 0 <= idade_obito - idade_solicitacao <= {TOLERANCIA_IDADE}; "
         f"data_obito_sintetica = data_solicitacao + {DIAS_MIN} a {DIAS_MAX} dias; "
         f"semente {SEMENTE}; CID nao usado; EXPERIMENTAL")


def gerar_pares(solicitacoes, obitos, quantidade):
    """Devolve [(id_paciente, id_solicitacao, id_obito, data_sintetica)].

    solicitacoes: [(id_paciente, id_solicitacao, sexo, idade, data_solicitacao)]
    obitos:       [(id_obito, sexo, idade_obito)]
    """
    rng = random.Random(SEMENTE)

    # reservatórios de óbitos por (sexo, idade), em ordem fixa e depois embaralhados
    reservatorio = {}
    for id_obito, sexo, idade in sorted(obitos):
        reservatorio.setdefault((sexo, idade), []).append(id_obito)
    for chave in sorted(reservatorio):
        rng.shuffle(reservatorio[chave])

    ordem = sorted(solicitacoes, key=lambda s: s[1])  # ordem fixa pelo id_solicitacao
    rng.shuffle(ordem)

    pares, sem_candidato = [], 0
    for id_paciente, id_solicitacao, sexo, idade, data_sol in ordem:
        if len(pares) >= quantidade:
            break
        faixas = [(sexo, idade + d) for d in range(0, TOLERANCIA_IDADE + 1)]
        disponiveis = [k for k in faixas if reservatorio.get(k)]
        total = sum(len(reservatorio[k]) for k in disponiveis)
        if total == 0:
            sem_candidato += 1
            continue
        sorteio = rng.randrange(total)  # escolha uniforme entre os óbitos compatíveis
        for k in disponiveis:
            if sorteio < len(reservatorio[k]):
                id_obito = reservatorio[k].pop()
                break
            sorteio -= len(reservatorio[k])
        atraso = rng.randint(DIAS_MIN, DIAS_MAX)
        pares.append((id_paciente, id_solicitacao, id_obito,
                      data_sol + timedelta(days=atraso)))
    return pares, sem_candidato


VALIDACAO = text("""
    SELECT COUNT(*)                                                      AS total,
           COUNT(*) FILTER (WHERE s.sexo <> o.sexo)                      AS sexo_diferente,
           COUNT(*) FILTER (WHERE o.idade_obito - s.idade NOT BETWEEN 0 AND :tol) AS idade_fora_da_tolerancia,
           COUNT(*) FILTER (WHERE v.data_obito_sintetica <= s.data_solicitacao)   AS data_nao_posterior,
           COUNT(*) FILTER (WHERE v.data_obito_sintetica - s.data_solicitacao
                                  NOT BETWEEN :dmin AND :dmax)           AS atraso_fora_do_intervalo,
           COUNT(DISTINCT v.id_paciente)                                 AS pacientes_distintos,
           COUNT(DISTINCT v.id_obito)                                    AS obitos_distintos
    FROM vinculo_sintetico v
    JOIN solicitacao_internacao s ON s.id_solicitacao = v.id_solicitacao
    JOIN obito o                  ON o.id_obito = v.id_obito
""")


def main(engine=None, quantidade=QUANTIDADE_PADRAO):
    if engine is None:
        from db import get_engine
        engine = get_engine()

    with engine.begin() as conn:  # uma transação só
        # uma solicitação por paciente (a mais recente), com sexo e idade informados
        solicitacoes = [tuple(r) for r in conn.execute(text("""
            SELECT DISTINCT ON (id_paciente)
                   id_paciente, id_solicitacao, sexo, idade, data_solicitacao
            FROM solicitacao_internacao
            WHERE sexo IS NOT NULL AND idade IS NOT NULL
            ORDER BY id_paciente, data_solicitacao DESC, id_solicitacao DESC"""))]
        obitos = [tuple(r) for r in conn.execute(text(
            "SELECT id_obito, sexo, idade_obito FROM obito "
            "WHERE sexo IS NOT NULL AND idade_obito IS NOT NULL"))]
        print(f"Elegíveis: {len(solicitacoes)} solicitações (GERINT) e {len(obitos)} óbitos (SIM)")

        pares, sem_candidato = gerar_pares(solicitacoes, obitos, quantidade)

        conn.execute(text("TRUNCATE vinculo_sintetico RESTART IDENTITY"))
        conn.execute(text(
            "INSERT INTO vinculo_sintetico "
            "(id_paciente, id_solicitacao, id_obito, regra, data_obito_sintetica) "
            "VALUES (:p, :s, :o, :r, :d)"),
            [{"p": p, "s": s, "o": o, "r": REGRA, "d": d} for p, s, o, d in pares])

        # Validação: qualquer violação desfaz tudo
        v = conn.execute(VALIDACAO, {"tol": TOLERANCIA_IDADE,
                                     "dmin": DIAS_MIN, "dmax": DIAS_MAX}).one()
        assert v.total == len(pares), "contagem diferente da esperada"
        assert v.sexo_diferente == 0, "há par com sexos diferentes"
        assert v.idade_fora_da_tolerancia == 0, "há par com idade fora da tolerância"
        assert v.data_nao_posterior == 0, "há óbito sintético não posterior à solicitação"
        assert v.atraso_fora_do_intervalo == 0, "atraso fora do intervalo definido"
        assert v.pacientes_distintos == v.total, "paciente usado mais de uma vez"
        assert v.obitos_distintos == v.total, "óbito usado mais de uma vez"

    linhas = [
        "# Relatório do vínculo sintético (EXPERIMENTAL)\n",
        "Associações artificiais, geradas por regras, **sem identificador em comum**. "
        "Não comprovam que os registros sejam da mesma pessoa.\n",
        f"- Regra: `{REGRA}`",
        f"- Pares gerados: {v.total} (pedido: {quantidade}); solicitações sem óbito compatível: {sem_candidato}",
        "- Validação (tudo no banco): "
        f"sexo diferente = {v.sexo_diferente}; idade fora da tolerância = {v.idade_fora_da_tolerancia}; "
        f"data não posterior = {v.data_nao_posterior}; atraso fora do intervalo = {v.atraso_fora_do_intervalo}; "
        f"pacientes distintos = {v.pacientes_distintos}; óbitos distintos = {v.obitos_distintos}",
    ]
    docs = RAIZ / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "relatorio_vinculo.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print("\n".join(linhas))
    print("\nOK. Relatório em docs/relatorio_vinculo.md")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Gera o vínculo sintético (experimental).")
    ap.add_argument("--quantidade", type=int, default=QUANTIDADE_PADRAO,
                    help=f"número de pares (padrão {QUANTIDADE_PADRAO})")
    main(quantidade=ap.parse_args().quantidade)
