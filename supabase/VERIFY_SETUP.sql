-- Verificação estrutural pós-instalação do Sistema CIS.
-- Execute depois de schema.sql e transactions.sql no SQL Editor do Supabase.
do $$
declare
    tabela text;
    obrigatorias text[] := array[
        'caixa', 'estoque', 'fornecedor', 'historico_pagamentos',
        'investidores', 'historico_devolucoes_investidor',
        'estornos_caixa', 'app_perfis'
    ];
begin
    foreach tabela in array obrigatorias loop
        if to_regclass('public.' || tabela) is null then
            raise exception 'Tabela obrigatória ausente: public.%', tabela;
        end if;
    end loop;

    foreach tabela in array obrigatorias loop
        if not exists (
            select 1
              from pg_class c
              join pg_namespace n on n.oid = c.relnamespace
             where n.nspname = 'public'
               and c.relname = tabela
               and c.relrowsecurity
        ) then
            raise exception 'RLS não está habilitado em public.%', tabela;
        end if;
    end loop;

    if to_regprocedure('public.registrar_pagamento_fornecedor_atomic(bigint,numeric,text,text)') is null
       or to_regprocedure('public.criar_fornecedor_com_pagamento_inicial(text,numeric,text,numeric,text,text)') is null
       or to_regprocedure('public.registrar_estorno_caixa_atomic(bigint,numeric,text,text)') is null
       or to_regprocedure('public.registrar_devolucao_investidor_atomic(bigint,numeric,text)') is null then
        raise exception 'Uma ou mais RPCs financeiras não foram instaladas';
    end if;

    if not exists (
        select 1 from pg_trigger
         where tgname = 'trg_validar_atualizacao_caixa'
           and not tgisinternal
    ) then
        raise exception 'Trigger de proteção de fechamento de caixa ausente';
    end if;

    if not exists (
        select 1 from pg_policies
         where schemaname = 'public' and tablename = 'caixa'
           and policyname = 'caixa visivel ao dono ou admin'
    ) then
        raise exception 'Política RLS principal de caixa ausente';
    end if;

    raise notice 'Estrutura do CIS verificada: tabelas, RLS, RPCs e trigger encontrados.';
end;
$$;
