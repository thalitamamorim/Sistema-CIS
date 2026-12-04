# Revisão técnica do Sistema CIS

Revisão estática do código na branch `feat/cis-demo-database-schema`. O GitHub Actions executa validações básicas de sintaxe Python e estrutura SQL; não é uma validação integrada do Supabase.

## Implementado nesta branch

- Login pelo Supabase Auth com perfil ativo em `app_perfis`.
- Papéis `admin` e `operador`, com RLS para limitar operadores aos próprios caixas e ao estoque vinculado.
- Trigger para impedir que operadores alterem caixas fechados ou seus dados de identificação.
- RPCs financeiras protegidas para administradores e transações atômicas para pagamentos, cadastro com pagamento inicial, estornos e devoluções.
- Histórico individual de devoluções de investidores.
- Estornos refletidos nos totais gerais, relatórios de caixa, fluxo, relatório bancário, relatório por caixa com estoque e resumo diário.
- Paginação em exportações e em várias consultas/listagens.
- Identidade do caixa vinculada ao usuário autenticado.
- Remoção, nesta branch, de arquivos antigos de configuração Streamlit; exemplo de Secrets contém apenas campos vazios.
- Documentação de instalação, dados fictícios e plano de testes.

## Pendências antes da demonstração

1. Criar um projeto Supabase isolado, aplicar os SQLs e executar `VERIFY_SETUP.sql`.
2. Criar contas Auth e perfis de administrador e operadores; executar `seed_demo.sql`.
3. Executar os casos em `TEST_PLAN.md` com duas contas de operador e uma de administrador.
4. Revisar as consultas que ainda usam `.execute()` direto, principalmente listagens curtas e consultas de busca.
5. Substituir o uso de `float` por `Decimal` em todos os cálculos monetários.
6. Revisar a semântica do estoque (lançamentos versus saldo, entradas, saídas e ajustes).
7. Tratar com mensagens amigáveis as falhas de conexão e violações de restrições no fluxo de abertura/fechamento.
8. Testar a aplicação Streamlit de ponta a ponta no ambiente demonstrativo.

## Limites

- O esquema é uma reconstrução inferida do código, não uma cópia do banco original.
- Nenhum SQL foi executado em um Supabase nesta revisão.
- Nenhum teste integrado foi executado.
- A aplicação publicada não foi alterada.
- Todos os dados do seed são fictícios.
