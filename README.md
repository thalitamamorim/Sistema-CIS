# Sistema CIS — Gestão Financeira e Operacional para Eventos

Projeto independente de uma aplicação web para apoiar rotinas financeiras e operacionais de eventos. Foi desenvolvido como proposta de solução e passou por testes durante o desenvolvimento; não foi implantado nem adotado por uma empresa.

> **Estado:** demonstração funcional em ambiente isolado, com dados fictícios. Não apresentar como sistema em produção.

## Funcionalidades

- Abertura e fechamento de caixa.
- Registro de valores, retiradas e estornos.
- Controle de lançamentos de estoque.
- Cadastro de fornecedores e histórico de pagamentos.
- Registro de investimentos e devoluções.
- Painéis, relatórios e exportação de dados.

## Tecnologias

Python, Streamlit, Supabase, Pandas.

## Executar localmente

```bash
git clone https://github.com/thalitamamorim/Sistema-CIS.git
cd Sistema-CIS
python -m venv .venv
source .venv/bin/activate
# Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
```

Crie `.streamlit/secrets.toml` com a URL e a chave pública do seu projeto Supabase:

```toml
[supabase]
url = "https://SEU-PROJETO.supabase.co"
key = "SUA_PUBLISHABLE_KEY"
```

Execute `streamlit run sistema_caixa.py`.

## Banco demonstrativo e perfis

Consulte [supabase/README.md](supabase/README.md) e [supabase/TEST_PLAN.md](supabase/TEST_PLAN.md). A estrutura desta branch é uma reconstrução inferida do código, implantada em um projeto Supabase separado e preenchida com dados fictícios.

- `admin`: acesso aos caixas e áreas administrativas.
- `operador`: abre e fecha os próprios caixas e acessa o estoque vinculado aos próprios caixas.

Use uma chave Publishable (`sb_publishable_...`) ou, para compatibilidade, a chave pública legada `anon` no Streamlit Secrets. **Nunca** use a chave `service_role` ou uma Secret Key no cliente, navegador, repositório ou variável pública. Não publique senhas ou tokens.

## Estado da demonstração e segurança

- Projeto Supabase separado do ambiente original; os registros existentes são fictícios.
- RLS habilitado nas oito tabelas do schema público, com políticas por perfil e vínculo de propriedade.
- Privilégios diretos revisados: `anon` sem acesso às tabelas; `authenticated` recebe somente os privilégios necessários ao fluxo atual do aplicativo.
- Operações financeiras privilegiadas passam por RPCs que verificam o perfil administrador.
- Login de administrador e operador, navegação de áreas por perfil e testes funcionais no aplicativo foram realizados; o responsável pela demonstração informou que os testes após a revisão de permissões foram concluídos sem problemas.
- Validação estática de Python e estrutura SQL no GitHub Actions concluída com sucesso na execução registrada durante a revisão.

### Limitações de segurança conhecidas

- O Supabase Advisor sinaliza funções `SECURITY DEFINER` executáveis por `authenticated`. As RPCs financeiras verificam internamente o papel de administrador e os helpers são usados nas políticas RLS; ainda assim, essas funções merecem revisão arquitetural futura.
- A proteção de senha comprometida/leaked-password protection não está disponível no plano Free utilizado.
- Não foi possível ajustar os default privileges do papel interno `supabase_admin` por falta de permissão. Os grants das oito tabelas já existentes foram verificados, mas privilégios padrão para objetos futuros permanecem como pendência.
- MFA obrigatório, CAPTCHA e políticas avançadas de sessão não foram impostos porque exigem configuração e testes adicionais para evitar bloquear os acessos da demonstração.
- A aplicação ainda usa `float` em alguns cálculos monetários. Migrar para `Decimal` e realizar regressão financeira é obrigatório antes de qualquer uso financeiro real.

Esta revisão não é uma certificação de segurança nem uma autorização para produção. Não conecte dados reais nem o ambiente original a esta reconstrução.

## Contexto para portfólio

Este é um projeto independente desenvolvido como estudo prático de Python, Streamlit, integração com banco de dados, regras de negócio e controle de acesso. Foi apresentado como proposta a um pequeno negócio, mas não houve implantação ou adoção pela empresa.
