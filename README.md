# Sistema CIS — Gestão Financeira e Operacional para Eventos

Projeto independente de uma aplicação web para apoiar rotinas financeiras e operacionais de eventos. Foi desenvolvido como proposta de solução e passou por testes realizados durante o desenvolvimento; **não foi implantado nem adotado por uma empresa**.

> **Estado do projeto:** protótipo funcional em desenvolvimento/testes. Não apresentar como sistema em produção.

## Funcionalidades implementadas

- Abertura e acompanhamento de caixa.
- Registro de movimentações, pagamentos e retiradas.
- Controle de estoque e movimentações de produtos.
- Cadastro e acompanhamento de fornecedores e pagamentos.
- Registro de investimentos e estornos.
- Acompanhamento de informações bancárias.
- Painéis e relatórios financeiros.
- Exportação de dados para CSV e Excel.

## Tecnologias

| Tecnologia | Uso |
| --- | --- |
| Python | Linguagem principal e regras da aplicação |
| Streamlit | Interface web |
| Supabase | Persistência e acesso aos dados |
| Pandas | Organização e processamento de dados |

As dependências Python estão listadas em `requirements.txt`.

## Estrutura atual

```text
Sistema-CIS/
├── sistema_caixa.py
├── requirements.txt
├── .gitignore
└── README.md
```

A aplicação está concentrada atualmente no arquivo principal `sistema_caixa.py`. Uma possível evolução é separar interface, regras de negócio e acesso a dados em módulos.

## Como executar localmente

1. Tenha Python instalado.
2. Clone este repositório e entre na pasta do projeto.
3. Crie e ative um ambiente virtual.
4. Instale as dependências.
5. Configure as credenciais em Streamlit Secrets.
6. Inicie a aplicação.

```bash
git clone https://github.com/thalitamamorim/Sistema-CIS.git
cd Sistema-CIS

python -m venv .venv
source .venv/bin/activate  # macOS/Linux
# No Windows: .venv\\Scripts\\activate

pip install -r requirements.txt
```

Crie o arquivo `.streamlit/secrets.toml` localmente (a pasta pode precisar ser criada) com esta estrutura:

```toml
[supabase]
url = "SUA_URL_DO_SUPABASE"
key = "SUA_CHAVE_PUBLICAVEL_DO_SUPABASE"

[admin]
username = "SEU_USUARIO_ADMIN"
password = "DEFINA_UMA_SENHA_FORTE"
```

Depois, execute:

```bash
streamlit run sistema_caixa.py
```

**Nunca** envie `.streamlit/secrets.toml`, senhas ou chaves privadas ao GitHub. O arquivo está listado no `.gitignore`. Para implantação no Streamlit Community Cloud, cadastre os mesmos campos na área de Secrets das configurações do aplicativo.

## Segurança — atenção antes de qualquer implantação

- Use somente a chave pública/anon (ou publishable key) do Supabase no campo `key`; nunca use a chave `service_role` no cliente da aplicação.
- Configure e valide políticas de Row Level Security (RLS) no Supabase para todas as tabelas acessadas.
- O login administrativo da interface é uma verificação da aplicação e **não substitui** autenticação e autorização no banco de dados.
- Use credenciais próprias e exclusivas para cada ambiente e troque qualquer senha que já tenha sido publicada no histórico do repositório.
- Não conecte uma demonstração pública a dados reais ou sensíveis.

## Contexto e objetivo

Este trabalho foi desenvolvido de forma independente como estudo prático de desenvolvimento de aplicações web, integração com banco de dados e organização de informações financeiras. A solução foi apresentada ao proprietário de um pequeno negócio como proposta, mas não houve implantação ou uso operacional pela empresa.

## Próximas melhorias possíveis

- Separar a aplicação em módulos menores.
- Criar testes automatizados para regras de negócio.
- Fortalecer autenticação, autorização e gestão de sessões.
- Revisar as políticas RLS e os fluxos de acesso ao Supabase.
- Adicionar imagens próprias da interface e documentação técnica.

---

Desenvolvido como projeto independente para fins de estudo e demonstração.
