# Sistema CIS — Gestão Financeira e Operacional para Eventos

Projeto independente de uma aplicação web para apoiar rotinas financeiras e operacionais de eventos. Foi desenvolvido como proposta de solução e passou por testes durante o desenvolvimento; não foi implantado nem adotado por uma empresa.

> **Estado:** protótipo em preparação para demonstração. Não apresentar como sistema em produção.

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

Consulte [supabase/README.md](supabase/README.md). O schema e as RPCs desta branch são uma reconstrução inferida do código e devem ser testados em um projeto Supabase novo, usando dados fictícios.

- `admin`: acesso aos caixas e áreas administrativas.
- `operador`: abre e fecha os próprios caixas e acessa o estoque vinculado aos próprios caixas.

Use uma chave Publishable (`sb_publishable_...`) ou, para compatibilidade, a chave pública legada `anon` no Streamlit Secrets. **Nunca** use a chave `service_role` no cliente, navegador, repositório ou variável pública. Não publique senhas ou tokens.

## Contexto para portfólio

Este é um projeto independente desenvolvido como estudo prático de Python, Streamlit, integração com banco de dados, regras de negócio e controle de acesso. Foi apresentado como proposta a um pequeno negócio, mas não houve implantação ou adoção pela empresa.
