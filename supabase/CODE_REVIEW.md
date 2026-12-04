# Revisão técnica do Sistema CIS

Revisão estática de `sistema_caixa.py` na branch `feat/cis-demo-database-schema`.
Esta revisão não executa a aplicação nem altera os fluxos Python. Os pontos abaixo devem ser corrigidos e testados antes de conectar um banco de demonstração.

## Status após as correções na branch\n\nAs correções de estornos, pagamento inicial e transações de fornecedores foram implementadas em `sistema_caixa.py` e `transactions.sql`. A restrição de caixa aberto duplicado foi adicionada ao `schema.sql`. Ainda dependem de aplicação e testes em um Supabase novo; não foram executadas nesta revisão. A autenticação Supabase e as permissões gerais da aplicação continuam pendentes.\n\n## Achados prioritários

### Crítico — autenticação administrativa somente na interface

O login compara usuário e senha com Streamlit Secrets e grava o resultado em `st.session_state`. Isso controla a exibição da aba administrativa, mas não constitui autorização no banco. O cliente Supabase é inicializado no escopo global e as operações são executadas diretamente por ele.

**Correção:** manter operações privilegiadas no servidor, nunca expor `service_role`, validar a sessão/autorização em cada operação sensível e aplicar RLS/políticas mínimas. A chave `anon` também não deve ser tratada como autorização de administrador.

### Corrigido no código — estorno descontado duas vezes

Em `registrar_estorno_caixa`, o código insere uma linha em `estornos_caixa` e também reduz o campo correspondente em `caixa`. Em `calcular_totais`, o código lê o valor já reduzido e subtrai novamente os registros de estorno.

**Correção recomendada:** escolher uma única fonte de verdade. Para preservar auditoria, manter o valor original do fechamento em `caixa` e calcular o líquido subtraindo os estornos uma única vez; calcular o saldo ainda disponível para novos estornos considerando os estornos anteriores. Idealmente, registrar o estorno e validar o limite em uma função SQL transacional.

### Corrigido no código — pagamento inicial de fornecedor contabilizado em duplicidade

No cadastro de fornecedor, o insert já grava `valor_pago = pagamento_inicial`. Em seguida, quando há pagamento inicial e origem selecionada, o fluxo chama `registrar_pagamento_fornecedor`, que soma novamente o valor ao `valor_pago` e cria o histórico.

**Correção:** gravar o fornecedor inicialmente com `valor_pago = 0` e registrar o pagamento uma única vez por operação transacional; ou criar fornecedor e histórico juntos em uma RPC SQL. Não manter as duas estratégias simultaneamente.

### Corrigido na implementação SQL — pagamento pode ficar parcialmente registrado

`registrar_pagamento_fornecedor` insere o histórico e depois atualiza o fornecedor em chamadas separadas. Se a segunda chamada falhar, o histórico e o saldo divergem. Também não há proteção contra duas atualizações concorrentes usando o mesmo saldo antigo.

**Correção:** migrar para uma função PostgreSQL/RPC transacional que bloqueie a linha do fornecedor, valide o valor restante e atualize saldo e histórico no mesmo commit.

## Outros riscos funcionais

### Restrição adicionada ao schema — caixa aberto duplicado

A aplicação consulta se há caixa aberto para a pessoa/data e depois insere. Duas sessões simultâneas podem passar pela consulta e criar dois caixas abertos.

**Correção:** índice único parcial no banco para a chave de negócio (data + funcionário normalizado) enquanto `hora_fechamento IS NULL`, após definir a regra de normalização de nomes. Tratar a violação de unicidade na interface.

### Valores monetários em ponto flutuante

A aplicação usa `float` para valores monetários. Ponto flutuante binário pode gerar diferenças de arredondamento.

**Correção:** usar `Decimal` no Python para cálculos monetários e `numeric(12,2)` no PostgreSQL; validar e quantizar entradas em duas casas decimais.

### Corrigido parcialmente — devoluções de investidores sem histórico

A devolução atualiza somente os acumulados em `investidores`. Não há tabela de histórico de cada devolução, portanto não há trilha de auditoria por parcela.

**Implementado:** tabela `historico_devolucoes_investidor` e RPC transacional `registrar_devolucao_investidor_atomic`. Ainda precisa de teste integrado.

### Corrigido parcialmente — exportação e consultas podem truncar dados

As funções `exportar_dados` e diversas consultas usam `select('*')` sem paginação. A API pode limitar a quantidade retornada; exportações podem ficar incompletas em bases maiores. `buscar_caixas_com_estoque` também faz uma consulta de estoque por caixa (padrão N+1).

**Implementado parcialmente:** helper de paginação e consolidação da consulta de estoque por caixa. Revisar todas as consultas e exportações restantes.

### Estoque é um histórico de lançamentos, não saldo consolidado

A tabela registra quantidades e responsáveis, mas o código não demonstra uma regra completa de entradas, saídas, ajustes e saldo atual por produto.

**Correção:** definir se o módulo representa movimentações ou posição atual. Para movimentações, adicionar tipo de movimento, quantidade positiva, data/hora e trilha de ajuste; calcular saldo a partir do histórico.

### Mensagens de sucesso sem envio real

A tela de suporte informa que o relatório de bug foi enviado, mas o código apenas mostra o resumo na interface; não há integração de envio/persistência visível.

**Correção:** alterar a mensagem para indicar que o relatório foi apenas preparado, ou implementar um canal real de envio.

## Pendências que continuam abertas

1. Autenticação e autorização Supabase adequadas para operador e administrador.
2. Corrigir os relatórios de caixa, fluxo e bancário para descontar estornos em todas as visualizações.
3. Completar paginação de todas as consultas.
4. Revisar operações de abertura/fechamento de caixa, movimentação bancária e estoque quanto a concorrência e atomicidade.
5. Executar testes automatizados e integrados em Supabase de demonstração.

## Ordem recomendada de correção

1. Definir autenticação/autorização e RLS antes de conectar qualquer banco.
2. Corrigir estorno e pagamento inicial duplicado.
3. Criar RPCs transacionais para pagamentos, estornos e devoluções.
4. Impedir caixas abertos duplicados no banco.
5. Padronizar dinheiro com `Decimal`.
6. Implementar paginação, revisar estoque e exportações.
7. Criar testes automatizados dos cálculos e dos fluxos transacionais.

## Escopo e limitações

- Revisão estática do arquivo `sistema_caixa.py`; não foram executados testes automatizados nem conectados serviços.
- Os achados descrevem o comportamento do código lido, não confirmam incidentes ocorridos em uso real.
- O banco novo deve ser preenchido somente com dados sintéticos.
- O esquema SQL inicial é provisório e deverá ser atualizado junto com as RPCs, índices e políticas de segurança.
