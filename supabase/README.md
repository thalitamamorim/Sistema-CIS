# Supabase — Sistema CIS

Este diretório prepara uma instalação demonstrativa nova, com dados inteiramente fictícios.

## Ordem de instalação

1. Crie um projeto Supabase exclusivo para demonstração.
2. Execute `schema.sql` no SQL Editor.
3. Execute `transactions.sql` no SQL Editor.
4. Execute `security_hardening.sql` no SQL Editor para otimizar as políticas RLS e restringir a função interna do trigger.
5. Em Authentication → Users, crie manualmente uma conta para o administrador e uma para cada operador.
6. Copie os UUIDs e cadastre os perfis em `public.app_perfis`, pelo SQL Editor:

```sql
insert into public.app_perfis (user_id, nome, role, ativo)
values
  ('UUID-DO-ADMIN', 'Administrador', 'admin', true),
  ('UUID-DO-OPERADOR-1', 'Operador 1', 'operador', true),
  ('UUID-DO-OPERADOR-2', 'Operador 2', 'operador', true);
```

Substitua os UUIDs pelos IDs reais criados no Supabase Auth. Use uma conta individual por pessoa e nunca coloque senhas no repositório.

7. Execute `VERIFY_SETUP.sql`. O script deve terminar sem exceção.
8. Execute `seed_demo.sql` uma única vez para inserir registros fictícios.
9. Siga o roteiro em `TEST_PLAN.md` usando duas sessões de operador e uma de administrador.

## Configuração do Streamlit

Em Streamlit Secrets, configure somente a URL e a chave pública/anon do projeto:

```toml
[supabase]
url = "https://SEU-PROJETO.supabase.co"
key = "SUA_CHAVE_PUBLICA_ANON"
```

Não use a chave `service_role`. O aplicativo autentica cada pessoa pelo Supabase Auth e aplica políticas RLS com base no perfil ativo.

## Perfis e permissões

- **operador:** abre caixas vinculados à própria conta, fecha apenas os próprios caixas ainda abertos e acessa o estoque vinculado a eles. Após o fechamento, só o administrador pode alterar o caixa.
- **admin:** acessa todos os caixas e as áreas administrativas, incluindo relatórios, fornecedores, investidores, pagamentos e estornos.
- Perfis são atribuídos manualmente pelo administrador no banco. Não existe cadastro público nem opção de o usuário escolher o próprio papel.
- Desative um acesso definindo `ativo = false` em `app_perfis`.

## Arquivos

- `schema.sql`: tabelas, índices, RLS, papéis e trigger de proteção do caixa.
- `transactions.sql`: RPCs financeiras atômicas.
- `security_hardening.sql`: otimizações RLS e permissões da função de trigger.
- `VERIFY_SETUP.sql`: verifica tabelas, RLS, RPCs e trigger.
- `seed_demo.sql`: dados fictícios para preencher a demonstração (execute uma vez).
- `TEST_PLAN.md`: roteiro manual de validação.

## Limitações

O esquema é uma reconstrução inferida do código, não uma cópia do banco original. Não conecte a aplicação publicada nem use dados reais antes de concluir todos os testes em ambiente separado. O workflow do GitHub Actions verifica sintaxe Python e estrutura básica dos blocos SQL; não substitui testes integrados.
