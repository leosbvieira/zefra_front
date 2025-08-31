# WITH liquidacao_tb AS (
#     SELECT campo_chave, SUM(valor_nominal_baixa) AS valor_nominal_baixa
#     FROM public.liquidacao_manual
#     WHERE 1=1
#     AND DATE(data_baixa_custod) < '2025-06-30'::date 
#     GROUP BY campo_chave
# ),
# aquisicao_liquidacao_tb AS (
#     SELECT 
#         a.cnpj_fundo,
#         a.campo_chave,
#         a.data_aquisicao,
#         a.data_vencimento,
#         a.valor_nominal_original,
#         a.valor_aquisicao,
#         COALESCE(l.valor_nominal_baixa, 0) AS valor_nominal_baixa
#     FROM public.aquisicao_manual a
#     LEFT JOIN liquidacao_tb l USING (campo_chave)
#     WHERE 1=1
#     AND a.data_aquisicao < '2025-06-25'::date
# ),
# final_tb AS (
# SELECT DISTINCT 
#     t.cnpj_fundo,
#     t.campo_chave,
#     t.valor_aquisicao,
#     t.valor_nominal_original,
#     t.valor_nominal_baixa,
#     ((t.valor_nominal_original - t.valor_nominal_baixa) / 
#     ((t.valor_nominal_original / t.valor_aquisicao) ^ 
#     ((du1.dias_uteis)::float / NULLIF((du2.dias_uteis)::float, 0)))
#     ) AS valor_presente
# FROM aquisicao_liquidacao_tb t
# LEFT JOIN public.dias_uteis du1
# ON du1.data_inicio = LEAST('2025-06-25'::date, t.data_vencimento)
# AND du1.data_fim    = GREATEST('2025-06-25'::date, t.data_vencimento)
# LEFT JOIN public.dias_uteis du2
# ON du2.data_inicio = LEAST(t.data_aquisicao, t.data_vencimento)
# AND du2.data_fim    = GREATEST(t.data_aquisicao, t.data_vencimento)
# WHERE (du2.dias_uteis) > 0
# )
# SELECT  
#     cnpj_fundo,
#     SUM(valor_nominal_original) - SUM(valor_nominal_baixa) AS valor_nominal_atual,
#     SUM(valor_aquisicao) AS valor_aquisicao,
#     SUM(valor_presente) AS valor_presente,
#     SUM(valor_nominal_baixa) AS valor_nominal_baixa,
#     SUM(valor_nominal_original) AS valor_nominal_original,
#     COUNT(*) AS total_rows,
#     COUNT(DISTINCT campo_chave) AS unique_rows
# FROM final_tb 
# GROUP BY 1;