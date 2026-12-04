# Supabase — Sistema CIS

Este diretório prepara uma instalação demonstrativa nova, com dados fictícios.

## Arquivos e ordem de aplicação

1. Crie um projeto Supabase exclusivo para demonstração.
2. Execute `schema.sql` no SQL Editor.
3. Execute `transactions.sql` no SQL Editor.
4. Em Authentication → Users, crie manualmente um usuário para o administrador e um para cada operador.\n5. Execute `VERIFY_SETUP.sql` após instalar as tabelas e RPCs.\n6. Cadastre os perfis e execute `seed_demo.sql` para inserir dados fictícios (uma única vez).\n7. Siga os casos descritos em `TEST_PLAN.md`.
5. Copie o UUID de cada usuário e cadastre seu perfil na tabela `public.app_perfis`, usando o SQL Editor:

```sql
insert into public.app_perfis (user_id, nome, role, ativo)
values
  ('UUID-DO-ADMIN', 'Administrador', 'admin', true),
  ('UUID-DO-OPERADOR', 'Operador 1', 'operador', true);
```

Substitua os UUIDs e nomes pelos usuários realmente criados. Nunca compartilhe senhas em planilhas ou no repositório. Crie uma conta individual por pessoa.

## Configuração do Streamlit

Em Streamlit Secrets, configure somente a URL e a chave pública/anon do projeto:

```toml
[supabase]
url = "https://SEU-PROJETO.supabase.co"
key = "SUA_CHAVE_PUBLICA_ANON"
```

Não use a chave `service_role`. O aplicativo autentica cada pessoa pelo Supabase Auth e aplica políticas RLS com base no perfil ativo.

## Perfis e permissões

- **operador:** abre caixas vinculados à própria conta, fecha apenas caixas próprios ainda abertos e acessa o estoque vinculado a eles. Após o fechamento, só o administrador pode alterar o caixa.
- **admin:** acessa todos os caixas e as áreas administrativas, incluindo relatórios, fornecedores, investidores, pagamentos e estornos.
- Perfis são atribuídos manualmente pelo administrador no banco. Não existe cadastro público de contas nem opção de o usuário escolher o próprio papel.
- Desative um acesso definindo `ativo = false` em `app_perfis`.

## Correções já implementadas no código

- Estornos preservam o valor original e são descontados uma única vez.
- Pagamentos de fornecedores, cadastro com pagamento inicial, estornos e devoluções de investidores usam RPCs transacionais.
- O histórico de devoluções de investidores é auditável.
- Consultas selecionadas usam paginação explícita.
- O acesso administrativo é controlado pelo perfil, e não por uma senha fixa na interface.

## Limitações e testes necessários

- O esquema é uma reconstrução inferida do código, não o banco original.
- Não execute em produção nem conecte a aplicação publicada antes de validar o fluxo em projeto separado.
- Teste com duas contas de operador e uma de administrador: cada operador só deve ver/alterar o próprio caixa; o administrador deve ver todos.
- Teste abertura, fechamento, estoque, pagamentos, estornos e devoluções com dados sintéticos.
- Revise relatórios históricos: algumas visualizações ainda podem apresentar valores brutos sem considerar estornos.
- A implementação ainda precisa de testes integrados no Supabase e validação do fluxo completo antes da publicação.
