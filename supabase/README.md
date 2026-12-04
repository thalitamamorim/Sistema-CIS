# Supabase — Sistema CIS

Este diretório contém o esquema inicial do banco para uma **instalação demonstrativa nova**, com dados fictícios.

## Arquivo

- `schema.sql`: cria as seis tabelas identificadas no código atual: `caixa`, `estoque`, `fornecedor`, `historico_pagamentos`, `investidores` e `estornos_caixa`.

## Como aplicar

1. Crie um projeto Supabase separado, destinado exclusivamente à demonstração.
2. Abra o **SQL Editor** desse projeto novo.
3. Revise o conteúdo de `schema.sql` e execute-o.
4. Confira em **Table Editor** se as seis tabelas foram criadas.
5. Não conecte ainda o aplicativo publicado a esse banco.

## Segurança — atenção

O script habilita Row Level Security (RLS) em todas as tabelas e não cria políticas de acesso. Isso é intencional: por padrão, o acesso via chave pública não deve ser liberado antes de existir uma estratégia de autenticação e autorização.

O aplicativo Streamlit atual faz operações de leitura e escrita diretamente usando o cliente Supabase. Portanto, **ele não ficará funcional apenas com a criação das tabelas**. Antes de conectar a aplicação, precisamos decidir e implementar uma estratégia segura para operações server-side, permissões e credenciais. Nunca coloque a chave `service_role` em código público, frontend, repositório ou logs.

## Revisões necessárias no aplicativo antes de uma demonstração

- **Estornos:** a função `registrar_estorno_caixa` reduz o valor na tabela `caixa` e também cria um registro em `estornos_caixa`. A função `calcular_totais` subtrai os estornos novamente. Definir uma única fonte de verdade para evitar dupla dedução.
- **Pagamento inicial de fornecedor:** o fluxo cadastra `valor_pago` no fornecedor e depois pode chamar `registrar_pagamento_fornecedor`, que soma o mesmo pagamento novamente. Corrigir antes de testar esse caminho.
- **Atomicidade:** o histórico de pagamento e a atualização do fornecedor são duas requisições separadas. Migrar para uma operação transacional no banco.
- **Validação:** revisar limites de valores, estados de caixa e consistência entre `pago`, `valor` e `valor_pago`, e entre `devolvido`, `valor_investido` e `valor_devolvido`.

## Limites desta versão

O esquema foi inferido do uso das tabelas e campos no arquivo `sistema_caixa.py`. É uma primeira versão para revisão, não uma cópia garantida do banco excluído. Tipos, restrições e relacionamentos foram definidos para apoiar os fluxos identificados; podem exigir ajustes depois de testes funcionais.

Nenhum dado antigo foi recuperado ou copiado. Use somente registros sintéticos na demonstração.
