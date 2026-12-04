# Revisão técnica do Sistema CIS

Revisão estática do código na branch `feat/cis-demo-database-schema`. As correções abaixo foram preparadas no GitHub, mas ainda precisam de validação de execução com um Supabase novo.

## Implementado nesta branch

- Login por Supabase Auth com perfil ativo em `app_perfis`.
- Papéis `admin` e `operador`; RLS limita operadores aos próprios caixas e estoque vinculado.
- Trigger impede operador de editar caixas fechados ou alterar dados de identificação do próprio caixa.
- Acesso administrativo às tabelas financeiras e RPCs financeiras restrito ao papel admin.
- Estornos, pagamentos de fornecedores, pagamento inicial e devoluções de investidores com operações transacionais.
- Histórico de devoluções de investidores.
- Paginação explícita em consultas selecionadas e consulta consolidada de estoque por caixa.
- Mensagem de suporte ajustada para não afirmar que o relatório foi enviado quando ele só é exibido.
- Workflow inicial de validação estática adicionado.

## Pendências técnicas conhecidas

1. Corrigir todos os relatórios para que valores de estorno sejam refletidos consistentemente. Alguns relatórios ainda podem exibir valores brutos.
2. Revisar as consultas restantes e completar paginação em todas as listagens e exportações.
3. Substituir cálculos monetários em `float` por `Decimal` no Python, com arredondamento explícito em duas casas.
4. Revisar as regras do estoque. O módulo registra lançamentos, mas ainda não representa claramente entradas, saídas, ajustes e saldo atual.
5. Tratar erros de unicidade e falhas de rede nas operações de abrir/fechar caixa e nas RPCs.
6. Criar testes automatizados para cálculos e fluxos financeiros.
7. Executar o schema e as RPCs em projeto Supabase isolado e testar com duas contas de operador e uma de administrador.
8. Revisar dependências e executar a aplicação Streamlit de ponta a ponta.

## Limites da validação

- O esquema é uma reconstrução inferida do código, não uma cópia do banco antigo.
- Nenhum SQL foi executado em um projeto Supabase nesta revisão.
- Nenhum teste integrado foi executado.
- A aplicação publicada não foi alterada.
- Use somente dados fictícios no ambiente demonstrativo.
