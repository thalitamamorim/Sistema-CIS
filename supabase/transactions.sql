-- Operações financeiras atômicas do Sistema CIS.
-- Aplicar somente depois de schema.sql em um projeto Supabase novo.
-- As funções usam SECURITY DEFINER com search_path fixo.
-- Execução concedida somente a usuários autenticados; o app atual ainda
-- precisa implementar autenticação Supabase antes de chamar estas RPCs.

create or replace function public.registrar_pagamento_fornecedor_atomic(
    p_fornecedor_id bigint,
    p_valor_pago numeric,
    p_origem_pagamento text,
    p_observacao text default null
)
returns void
language plpgsql
security definer
set search_path = ''
as $$$
declare
    v_fornecedor public.fornecedor%rowtype;
    v_novo_total numeric(12,2);
begin
    if not public.usuario_admin() then
        raise exception 'Apenas administradores podem executar esta operação';
    end if;

    if p_valor_pago is null or p_valor_pago <= 0 then
        raise exception 'O valor do pagamento deve ser maior que zero';
    end if;
    if p_origem_pagamento is null or btrim(p_origem_pagamento) = '' then
        raise exception 'A origem do pagamento é obrigatória';
    end if;

    select * into v_fornecedor
      from public.fornecedor
     where id = p_fornecedor_id
     for update;

    if not found then
        raise exception 'Fornecedor não encontrado';
    end if;

    v_novo_total := coalesce(v_fornecedor.valor_pago, 0) + p_valor_pago;
    if v_novo_total > v_fornecedor.valor then
        raise exception 'O pagamento excede o saldo pendente do fornecedor';
    end if;

    insert into public.historico_pagamentos
        (fornecedor_id, valor_pago, origem_pagamento, data_pagamento, observacao)
    values
        (p_fornecedor_id, p_valor_pago,
         btrim(p_origem_pagamento),
         (now() at time zone 'America/Sao_Paulo')::date,
         p_observacao);

    update public.fornecedor
       set valor_pago = v_novo_total,
           pago = (v_novo_total = valor),
           data_pagamento = case
               when v_novo_total = valor
               then (now() at time zone 'America/Sao_Paulo')::date
               else null
           end
     where id = p_fornecedor_id;
end;
$$;

create or replace function public.criar_fornecedor_com_pagamento_inicial(
    p_nome text,
    p_valor numeric,
    p_observacoes text default null,
    p_pagamento_inicial numeric default 0,
    p_origem_pagamento text default null,
    p_observacao_pagamento text default null
)
returns bigint
language plpgsql
security definer
set search_path = ''
as $$$
declare
    v_fornecedor_id bigint;
begin
    if not public.usuario_admin() then
        raise exception 'Apenas administradores podem executar esta operação';
    end if;

    if p_nome is null or btrim(p_nome) = '' then
        raise exception 'O nome do fornecedor é obrigatório';
    end if;
    if p_valor is null or p_valor <= 0 then
        raise exception 'O valor total deve ser maior que zero';
    end if;
    if coalesce(p_pagamento_inicial, 0) < 0
       or coalesce(p_pagamento_inicial, 0) > p_valor then
        raise exception 'O pagamento inicial deve estar entre zero e o valor total';
    end if;
    if coalesce(p_pagamento_inicial, 0) > 0
       and (p_origem_pagamento is null or btrim(p_origem_pagamento) = '') then
        raise exception 'A origem do pagamento inicial é obrigatória';
    end if;

    insert into public.fornecedor
        (nome, valor, observacoes, valor_pago, pago, data_pagamento)
    values
        (btrim(p_nome), p_valor, p_observacoes,
         coalesce(p_pagamento_inicial, 0),
         (coalesce(p_pagamento_inicial, 0) = p_valor and p_valor > 0),
         case when coalesce(p_pagamento_inicial, 0) = p_valor
              then (now() at time zone 'America/Sao_Paulo')::date
              else null end)
    returning id into v_fornecedor_id;

    if coalesce(p_pagamento_inicial, 0) > 0 then
        insert into public.historico_pagamentos
            (fornecedor_id, valor_pago, origem_pagamento, data_pagamento, observacao)
        values
            (v_fornecedor_id, p_pagamento_inicial, btrim(p_origem_pagamento),
             (now() at time zone 'America/Sao_Paulo')::date,
             p_observacao_pagamento);
    end if;

    return v_fornecedor_id;
end;
$$;

create or replace function public.registrar_estorno_caixa_atomic(
    p_caixa_id bigint,
    p_valor_estorno numeric,
    p_tipo_lancamento text,
    p_motivo text
)
returns void
language plpgsql
security definer
set search_path = ''
as $$$
declare
    v_caixa public.caixa%rowtype;
    v_valor_original numeric(12,2);
    v_total_estornado numeric(12,2);
begin
    if not public.usuario_admin() then
        raise exception 'Apenas administradores podem executar esta operação';
    end if;

    if p_valor_estorno is null or p_valor_estorno <= 0 then
        raise exception 'O valor do estorno deve ser maior que zero';
    end if;
    if p_tipo_lancamento not in ('dinheiro', 'maquineta', 'retiradas') then
        raise exception 'Tipo de lançamento inválido';
    end if;
    if p_motivo is null or btrim(p_motivo) = '' then
        raise exception 'O motivo do estorno é obrigatório';
    end if;

    select * into v_caixa
      from public.caixa
     where id = p_caixa_id
     for update;

    if not found then
        raise exception 'Caixa não encontrado';
    end if;
    if v_caixa.hora_fechamento is null then
        raise exception 'Não é permitido estornar um caixa ainda aberto';
    end if;

    v_valor_original := case p_tipo_lancamento
        when 'dinheiro' then v_caixa.dinheiro
        when 'maquineta' then v_caixa.maquineta
        when 'retiradas' then v_caixa.retiradas
    end;

    select coalesce(sum(valor_estorno), 0)
      into v_total_estornado
      from public.estornos_caixa
     where caixa_id = p_caixa_id
       and tipo_lancamento = p_tipo_lancamento;

    if v_total_estornado + p_valor_estorno > v_valor_original then
        raise exception 'O estorno excede o valor ainda disponível para correção';
    end if;

    insert into public.estornos_caixa
        (caixa_id, valor_estorno, tipo_lancamento, motivo, data_estorno, hora_estorno)
    values
        (p_caixa_id, p_valor_estorno, p_tipo_lancamento, btrim(p_motivo),
         (now() at time zone 'America/Sao_Paulo')::date,
         (now() at time zone 'America/Sao_Paulo')::time);
end;
$$;


create or replace function public.registrar_devolucao_investidor_atomic(
    p_investidor_id bigint,
    p_valor_devolucao numeric,
    p_observacao text default null
)
returns void
language plpgsql
security definer
set search_path = ''
as $$$
declare
    v_investidor public.investidores%rowtype;
    v_novo_total numeric(12,2);
begin
    if not public.usuario_admin() then
        raise exception 'Apenas administradores podem executar esta operação';
    end if;
    if p_valor_devolucao is null or p_valor_devolucao <= 0 then
        raise exception 'O valor da devolução deve ser maior que zero';
    end if;

    select * into v_investidor
      from public.investidores
     where id = p_investidor_id
     for update;

    if not found then
        raise exception 'Investidor não encontrado';
    end if;

    v_novo_total := coalesce(v_investidor.valor_devolvido, 0) + p_valor_devolucao;
    if v_novo_total > v_investidor.valor_investido then
        raise exception 'A devolução excede o saldo pendente';
    end if;

    insert into public.historico_devolucoes_investidor
        (investidor_id, valor_devolucao, data_devolucao, observacao)
    values
        (p_investidor_id, p_valor_devolucao,
         (now() at time zone 'America/Sao_Paulo')::date,
         p_observacao);

    update public.investidores
       set valor_devolvido = v_novo_total,
           devolvido = (v_novo_total = valor_investido),
           data_devolucao = case
               when v_novo_total = valor_investido
               then (now() at time zone 'America/Sao_Paulo')::date
               else null
           end
     where id = p_investidor_id;
end;
$$;

revoke all on function public.registrar_devolucao_investidor_atomic(bigint,numeric,text) from public, anon;
grant execute on function public.registrar_devolucao_investidor_atomic(bigint,numeric,text) to authenticated;

revoke all on function public.registrar_pagamento_fornecedor_atomic(bigint,numeric,text,text) from public, anon;
revoke all on function public.criar_fornecedor_com_pagamento_inicial(text,numeric,text,numeric,text,text) from public, anon;
revoke all on function public.registrar_estorno_caixa_atomic(bigint,numeric,text,text) from public, anon;

grant execute on function public.registrar_pagamento_fornecedor_atomic(bigint,numeric,text,text) to authenticated;
grant execute on function public.criar_fornecedor_com_pagamento_inicial(text,numeric,text,numeric,text,text) to authenticated;
grant execute on function public.registrar_estorno_caixa_atomic(bigint,numeric,text,text) to authenticated;
