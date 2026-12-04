# Supabase — Sistema CIS

Este diretório contém o esquema e as operações SQL para uma **instalação demonstrativa nova**, usando somente dados fictícios.

## Arquivos

- `schema.sql`: cria as seis tabelas e índices, incluindo a restrição contra dois caixas abertos para a mesma pessoa no mesmo dia.
- `transactions.sql`: cria operações financeiras transacionais para pagamentos, cadastro com pagamento inicial, estornos e devoluções de investidores.

## Ordem de aplicação

1. Crie um projeto Supabase separado, destinado exclusivamente à demonstração.
2. No SQL Editor, revise e execute `schema.sql`.
3. Em seguida, revise e execute `transactions.sql`.
4. Confira as tabelas e funções criadas.
5. **Não conecte ainda o aplicativo publicado.** O app atual usa uma chave configurada no Streamlit e não implementa autenticação Supabase.

## O que foi corrigido no código

- Estornos não alteram mais o valor original do fechamento. O total líquido desconta os registros de estorno uma única vez.
- O limite de novos estornos considera o total já estornado.
- Pagamentos de fornecedores passam a chamar RPCs transacionais que atualizam saldo e histórico no mesmo commit.
- O cadastro de fornecedor com pagamento inicial passa a ser uma única operação, evitando somar o pagamento duas vezes.
- As operações SQL validam valores e bloqueiam a linha do fornecedor, caixa ou investidor durante a transação.
- Devoluções de investidores passam a gerar histórico auditável.
- Consultas de exportação e alguns relatórios passaram a usar paginação explícita.
- Foi removido um rerun extra após o cadastro de fornecedor.

## Segurança — etapa obrigatória antes de executar

As tabelas usam Row Level Security (RLS) sem políticas permissivas. As RPCs foram concedidas somente ao papel `authenticated`, e não a `anon`/ `public`.

O aplicativo atual ainda não autentica usuários no Supabase. Portanto, essas chamadas RPC não funcionarão até implementar uma estratégia de autenticação e autorização adequada. Não resolva isso liberando as funções para `anon` nem colocando a chave `service_role` em código público, frontend, repositório ou logs.

O login administrativo que compara credenciais em Streamlit Secrets apenas controla a interface; ele não cria uma sessão autenticada no Supabase e não protege por si só as tabelas.

## Pendências antes de colocar no ar

- Implementar autenticação e autorização reais. O login administrativo atual é apenas uma verificação na sessão Streamlit e não protege as operações do banco.
- Definir o modelo de acesso do operador de caixa e do administrador. Não conceder acesso amplo ao papel `anon`.
- Corrigir e testar todos os relatórios para refletir estornos; alguns relatórios históricos ainda exibem somas brutas.
- Concluir paginação em todas as telas e ações, não somente nas consultas já adaptadas.
- Executar testes automatizados e testes integrados em ambiente Supabase separado.

## Limites

- O esquema foi inferido do código disponível; não é uma cópia garantida do banco antigo.
- A revisão foi estática. As funções SQL ainda precisam ser executadas e testadas em um projeto separado.
- Não foram recuperados dados antigos. Use apenas dados sintéticos na demonstração.
