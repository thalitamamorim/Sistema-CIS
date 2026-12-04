# Plano de testes — Sistema CIS demonstrativo

Use um projeto Supabase separado e somente os registros fictícios de `seed_demo.sql`.

## Contas de teste

Crie no Supabase Auth:
- 1 administrador;
- 2 operadores, com e-mails de teste distintos.

Cadastre os três UUIDs em `app_perfis`, com papéis `admin` e `operador`. Não compartilhe senhas entre usuários.

## Instalação

1. Execute `schema.sql`.
2. Execute `transactions.sql`.
3. Execute `security_hardening.sql`.
4. Execute `VERIFY_SETUP.sql`; o bloco deve terminar sem exceção.
5. Cadastre os perfis de teste.
6. Execute `seed_demo.sql` uma única vez.
7. Configure no Streamlit Secrets a URL e a chave pública/anon do projeto.
8. Inicie a aplicação e teste cada conta em uma sessão/navegador separado.

## Casos de teste

| Caso | Resultado esperado |
| --- | --- |
| Operador A faz login | Vê apenas o próprio perfil e os próprios caixas |
| Operador A consulta caixas do Operador B | Nenhuma linha do Operador B é retornada |
| Operador A tenta abrir caixa com operador_id de B via API | RLS bloqueia |
| Operador A fecha o próprio caixa aberto | Permitido |
| Operador A tenta alterar `conta_bancaria` diretamente | Trigger bloqueia |
| Operador A tenta editar caixa já fechado | Trigger/RLS bloqueia |
| Operador A insere estoque em caixa próprio aberto | Permitido |
| Operador A tenta inserir estoque em caixa fechado ou de outro operador | RLS bloqueia |
| Operador A acessa fornecedores, investidores ou estornos | RLS bloqueia |
| Operador B faz login | Não vê caixas de A |
| Administrador faz login | Vê caixas de A e B e áreas administrativas |
| Administrador registra pagamento parcial de fornecedor | Saldo e histórico atualizados juntos |
| Pagamento excede saldo do fornecedor | RPC rejeita sem alterar histórico/saldo |
| Administrador registra estorno | Histórico criado sem alterar valor original do caixa |
| Estorno excede valor restante | RPC rejeita |
| Administrador registra devolução de investidor | Acumulado e histórico atualizados juntos |
| Devolução excede saldo pendente | RPC rejeita |
| Relatórios de caixa/fluxo/bancário | Valores líquidos descontam estornos uma única vez |
| Exportação com mais de 1.000 linhas | Todos os registros são incluídos |

## Critério para liberar a demonstração

Não publicar até todos os casos acima serem verificados. O workflow do GitHub Actions verifica sintaxe Python e estrutura básica de delimitadores SQL; ele não substitui testes funcionais no Supabase.
