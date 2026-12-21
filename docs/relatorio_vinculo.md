# Relatório do vínculo sintético (EXPERIMENTAL)

Associações artificiais, geradas por regras, **sem identificador em comum**. Não comprovam que os registros sejam da mesma pessoa.

- Regra: `v1: sexo igual; 0 <= idade_obito - idade_solicitacao <= 5; data_obito_sintetica = data_solicitacao + 1 a 180 dias; semente 42; CID nao usado; EXPERIMENTAL`
- Pares gerados: 1000 (pedido: 1000); solicitações sem óbito compatível: 0
- Validação (tudo no banco): sexo diferente = 0; idade fora da tolerância = 0; data não posterior = 0; atraso fora do intervalo = 0; pacientes distintos = 1000; óbitos distintos = 1000
