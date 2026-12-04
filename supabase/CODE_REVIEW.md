# Revisão técnica do Sistema CIS

Revisão estática do código na branch `feat/cis-demo-database-schema`, complementada por consultas ao projeto Supabase demonstrativo `cis-demo`. Esta revisão não equivale a um teste funcional completo nem libera o aplicativo para produção.

## Implementado e verificado

- Login pelo Supabase Auth com perfil ativo em `app_perfis`.
- O cliente Supabase é criado por execução/sessão Streamlit e restaura a sessão com access token e refresh token; o perfil ativo é revalidado nas execuções autenticadas.
- Papéis `admin` e `operador`, com RLS para limitar operadores aos próprios caixas e ao estoque vinculado.
- Trigger para impedir que operadores alterem caixas fechados ou dados de identificação do caixa.
- RPCs financeiras transacionais para pagamentos, cadastro com pagamento inicial, estornos e devoluções; cada RPC financeira valida internamente o perfil de administrador.
- Funções `SECURITY DEFINER` usam `search_path = ''` e referências qualificadas.
- No banco demo, foi consultado o privilégio efetivo: as quatro RPCs financeiras e os helpers de perfil não são executáveis por `anon` nem por `PUBLIC`; são executáveis por `authenticated`. A função de trigger não é executável diretamente por esses papéis.
- RLS habilitado nas tabelas de negócio e em `app_perfis`.
- Seed com dados inteiramente fictícios.
- Validação estática do GitHub Actions aprovada no head `a88e2db8254d8faf177be982f6722173e54dadf7` (run `47424382469`): compilação/sintaxe Python e estrutura SQL concluídas com sucesso.
- O projeto Supabase demonstrativo foi criado separadamente, os SQLs de schema, transações e hardening foram aplicados, os perfis demo foram cadastrados e o seed foi executado.
- Testes de leitura simulando os papéis autenticados confirmaram o escopo esperado: operador vê seus registros operacionais, sem acesso às tabelas administrativas; admin vê os registros administrativos e o caixa demo.

## Pontos de atenção encontrados nesta revisão

1. As funções financeiras `SECURITY DEFINER` são intencionalmente chamáveis por `authenticated`, pois a aplicação usa RPCs e cada função valida `usuario_admin()`. O Supabase Advisor sinaliza essas funções e os helpers de perfil; o alerta deve ser interpretado considerando esse desenho, não resolvido removendo permissões indiscriminadamente.
2. A proteção contra senhas comprometidas do Supabase Auth continua desativada e deve ser habilitada nas configurações de Auth antes de uma demonstração com credenciais reutilizadas ou antes de qualquer uso real.
3. Os tratamentos de exceção da camada de acesso a dados e das operações financeiras foram ajustados para mostrar mensagens genéricas ao usuário e registrar detalhes técnicos com `logging.exception`, sem expor a mensagem bruta do banco na interface. Ainda é recomendável revisar mensagens de validação e fluxos menos usados durante os testes funcionais.
4. A aplicação ainda usa `float` e componentes numéricos de ponto flutuante em diversos cálculos e campos monetários. Uma migração completa para `Decimal` exige revisão de todos os cálculos, formulários, métricas e serialização para o Supabase; permanece pendente e deve ser testada antes de qualquer uso operacional.
5. Corrigido: `executar_query` agora usa `filtros=None` e inicializa o dicionário dentro da função, evitando argumento padrão mutável.
6. O seed seleciona o primeiro operador ativo por data de criação. Isso é determinístico na base demo atual, mas, em um ambiente com vários operadores, deve-se identificar explicitamente o perfil escolhido para evitar associação inesperada.

## Estado do ambiente demonstrativo

- Projeto Supabase: `cis-demo`, isolado do projeto antigo.
- SQLs aplicados: `schema.sql`, `transactions.sql` e `security_hardening.sql`.
- Usuários Auth e perfis demo: criados.
- Seed: executado com dados fictícios.
- RLS: habilitado e revisado por consultas de simulação de papéis.
- Configuração dos Secrets do Streamlit: ainda depende da inserção manual da URL e da chave pública/anon no painel do app.
- Teste de login real e fluxo completo no Streamlit: pendente.

## Pendências antes de liberar a demonstração

1. Configurar os Secrets do Streamlit com a URL e a chave pública/anon do projeto demo. Nunca usar `service_role` no app cliente nem compartilhar segredos no chat.
2. Executar o plano em `TEST_PLAN.md` com duas contas de operador e uma de administrador, em sessões separadas.
3. Testar login, logout, abertura/fechamento de caixa, estoque, pagamentos, estornos, devoluções, relatórios e exportações.
4. Migrar cálculos e entradas monetárias de `float` para `Decimal`, com testes de arredondamento e totais.
5. Concluir a revisão das mensagens e dos fluxos de erro em teste funcional.
6. Habilitar a proteção contra senhas comprometidas e revisar novamente o Supabase Advisor.

## Limites desta revisão

- O esquema é uma reconstrução inferida do código, não uma cópia do banco original.
- O CIS foi usado em contexto real por um caixa, mas esta versão reconstruída é demonstrativa; não deve ser descrita como implantação oficial de uma empresa.
- Os registros atualmente carregados no ambiente demo são fictícios.
- A revisão estática e os testes de RLS não substituem o teste funcional de ponta a ponta.
- A aplicação publicada não foi alterada.
- O Pull Request permanece aberto como draft; não foi mesclado.


## Auditoria complementar — 04/12/2026

- O head atual da branch foi conferido após esta atualização documental; o hash final consta no histórico do GitHub.
- O workflow mais recente nesse head terminou com sucesso; as etapas de compilação Python e validação estrutural SQL passaram.
- O script `VERIFY_SETUP.sql` foi executado novamente no projeto demo em 04/12/2026 e terminou sem exceção. A conferência de contagem confirmou 2 perfis, 1 caixa, 2 itens de estoque e 1 registro em cada tabela demonstrativa de fornecedores, pagamentos, investidores, devoluções e estornos.
- As permissões efetivas no banco foram consultadas diretamente: as quatro RPCs financeiras e os helpers `usuario_admin()`/`usuario_operador()` não são executáveis por `anon` nem por `PUBLIC`; são executáveis por `authenticated`. A função de trigger não é executável diretamente por esses papéis.
- As policies efetivas foram conferidas: operador só insere/atualiza estoque associado ao próprio caixa aberto; a leitura de estoque pode incluir caixas próprios já fechados; tabelas administrativas permanecem restritas ao admin.
- O Advisor ainda retorna um aviso de proteção contra senhas comprometidas desativada e seis avisos de funções `SECURITY DEFINER` executáveis por `authenticated`. As permissões de RPCs e helpers são necessárias no desenho atual e possuem verificações internas/policies; não foram removidas para silenciar o Advisor.
- A aplicação usa `float` em entradas e cálculos monetários em vários pontos. A migração para `Decimal` permanece pendente porque precisa abranger formulários, agregações, DataFrames e chamadas RPC de forma consistente; não foi feita uma conversão parcial.
- O PR #4 teve sua descrição atualizada para refletir o ambiente Supabase já criado e as pendências reais. Continua aberto em draft e não foi mesclado.


## Revisão de autenticação e seed — 04/12/2026

- A leitura estática confirmou que o cliente Supabase é criado dentro da execução da sessão Streamlit, restaura `access_token`/`refresh_token` com `set_session`, atualiza os tokens após a restauração e revalida o perfil ativo em cada execução autenticada.
- Login consulta o perfil vinculado ao UUID retornado pelo Supabase Auth; logout chama `sign_out` e remove as chaves `auth_*` do estado da sessão. Falhas na restauração ou validação encerram o acesso e limpam o estado.
- Não foi possível validar login real no navegador nem isolamento funcional entre duas sessões; isso permanece no plano de teste.
- O seed foi endurecido no GitHub: agora exige exatamente um operador ativo e detecta a execução anterior por uma marca textual estável, em vez de depender da data relativa. Essa alteração é preventiva e não foi reexecutada no banco demo, pois os dados fictícios já estão carregados.
