-- Dados inteiramente fictícios para a demonstração do Sistema CIS.
-- Execute uma única vez, depois de criar app_perfis e os usuários Auth.
-- O script exige exatamente um perfil operador ativo para evitar associação ambígua.
-- Este script deve ser executado pelo SQL Editor do Supabase (papel de proprietário).

begin;

do $$
declare
    v_operador_id uuid;
    v_operador_nome text;
    v_caixa_id bigint;
    v_fornecedor_id bigint;
    v_investidor_id bigint;
    v_operadores_ativos integer;
begin
    select count(*)
      into v_operadores_ativos
      from public.app_perfis
     where role = 'operador'
       and ativo = true;

    if v_operadores_ativos <> 1 then
        raise exception 'Mantenha exatamente um perfil operador ativo antes de executar o seed demonstrativo';
    end if;

    select user_id, nome
      into v_operador_id, v_operador_nome
      from public.app_perfis
     where role = 'operador'
       and ativo = true;

    if exists (
        select 1 from public.caixa
         where observacoes = 'Registro fictício para demonstração do portfólio'
    ) then
        raise exception 'O seed demonstrativo já foi aplicado; não execute novamente';
    end if;

    insert into public.caixa (
        data, hora_abertura, hora_fechamento, nome_funcionario, operador_id,
        dinheiro, maquineta, conta_bancaria, retiradas, observacoes
    ) values (
        current_date - 1, time '10:00', time '18:00',
        v_operador_nome, v_operador_id,
        400.00, 250.00, 120.00, 50.00,
        'Registro fictício para demonstração do portfólio'
    ) returning id into v_caixa_id;

    insert into public.estoque (data, produto, quantidade, responsavel, caixa_id)
    values
        (current_date - 1, 'Produto demonstração A', 24, v_operador_nome, v_caixa_id),
        (current_date - 1, 'Produto demonstração B', 12, v_operador_nome, v_caixa_id);

    insert into public.estornos_caixa (
        caixa_id, valor_estorno, tipo_lancamento, motivo, data_estorno, hora_estorno
    ) values (
        v_caixa_id, 50.00, 'dinheiro',
        'Ajuste fictício para validar relatório líquido',
        current_date - 1, time '18:15'
    );

    insert into public.fornecedor (nome, valor, valor_pago, pago, observacoes, data_pagamento)
    values (
        'Fornecedor Exemplo', 1200.00, 250.00, false,
        'Cadastro fictício de demonstração', null
    ) returning id into v_fornecedor_id;

    insert into public.historico_pagamentos (
        fornecedor_id, valor_pago, origem_pagamento, data_pagamento, observacao
    ) values (
        v_fornecedor_id, 250.00, 'PIX', current_date - 1,
        'Pagamento fictício de demonstração'
    );

    insert into public.investidores (
        nome, valor_investido, valor_devolvido, devolvido, data_devolucao
    ) values (
        'Investidor Exemplo', 2000.00, 500.00, false, null
    ) returning id into v_investidor_id;

    insert into public.historico_devolucoes_investidor (
        investidor_id, valor_devolucao, data_devolucao, observacao
    ) values (
        v_investidor_id, 500.00, current_date - 1,
        'Devolução fictícia de demonstração'
    );
end;
$$;

commit;
