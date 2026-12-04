import streamlit as st
from supabase import create_client, Client
from datetime import datetime
from zoneinfo import ZoneInfo
import pandas as pd
import re
import time
import io
import logging

# --- Configuração da página ---
st.set_page_config(
    page_title="Sistema EventoCaixa",
    page_icon="💰",
    layout="wide"
)

# --- Conexão com Supabase ---


def init_supabase():
    """Cria um cliente isolado por sessão Streamlit."""
    client: Client = create_client(
        st.secrets["supabase"]["url"],
        st.secrets["supabase"]["key"]
    )
    access_token = st.session_state.get("auth_access_token")
    refresh_token = st.session_state.get("auth_refresh_token")
    if access_token and refresh_token:
        try:
            client.auth.set_session(access_token, refresh_token)
            sessao = client.auth.get_session()
            if sessao and sessao.access_token:
                st.session_state.auth_access_token = sessao.access_token
                st.session_state.auth_refresh_token = sessao.refresh_token
        except Exception:
            st.session_state.pop("auth_access_token", None)
            st.session_state.pop("auth_refresh_token", None)
            st.session_state.pop("auth_user_id", None)
            st.session_state.pop("auth_role", None)
    return client


supabase = init_supabase()

# --- Funções de horário de Brasília ---


def obter_horario_brasilia():
    """Retorna o horário atual no fuso de Brasília"""
    return datetime.now(ZoneInfo("America/Sao_Paulo"))


def formatar_hora_brasilia(dt=None):
    """Formata datetime para string no formato HH:MM:SS"""
    if dt is None:
        dt = obter_horario_brasilia()
    return dt.strftime("%H:%M:%S")

# --- Funções auxiliares ---


def formatar_moeda(valor):
    if valor == 0:
        return "R$ 0,00"
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def entrada_monetaria(label, key, valor_minimo=0.0):
    if key not in st.session_state:
        st.session_state[key] = ""

    valor_input = st.text_input(
        label,
        value=st.session_state[key],
        key=f"text_{key}",
        placeholder="0,00"
    )

    valor_processado = 0.0
    if valor_input:
        valor_limpo = re.sub(r'[^\d,.]', '', valor_input)

        if valor_limpo:
            if ',' in valor_limpo and '.' in valor_limpo:
                valor_limpo = valor_limpo.replace('.', '').replace(',', '.')
            elif ',' in valor_limpo:
                valor_limpo = valor_limpo.replace(',', '.')

            try:
                valor_processado = float(valor_limpo)
                if valor_processado < valor_minimo:
                    valor_processado = valor_minimo
            except ValueError:
                valor_processado = 0.0
                st.session_state[key] = ""
        else:
            valor_processado = 0.0
            st.session_state[key] = ""
    else:
        st.session_state[key] = ""

    return valor_processado

# --- Funções de acesso ao Supabase ---


def buscar_registros_paginados(query, tamanho_pagina=1000):
    """Recupera todos os registros de uma consulta usando paginação explícita."""
    registros = []
    inicio = 0
    while True:
        resposta = query.range(inicio, inicio + tamanho_pagina - 1).execute()
        pagina = resposta.data or []
        registros.extend(pagina)
        if len(pagina) < tamanho_pagina:
            break
        inicio += tamanho_pagina
    return registros


def executar_query(tabela, operacao="select", filtros=None, dados=None, id=None):
    filtros = filtros or {}
    try:
        if operacao == "select":
            query = supabase.table(tabela).select("*")
            for key, value in filtros.items():
                query = query.eq(key, value)
            dados = buscar_registros_paginados(query)
            return type("RespostaPaginada", (), {"data": dados})()
        elif operacao == "insert":
            return supabase.table(tabela).insert(dados).execute()
        elif operacao == "update":
            return supabase.table(tabela).update(dados).eq('id', id).execute()
        elif operacao == "delete":
            return supabase.table(tabela).delete().eq('id', id).execute()
    except Exception as e:
        logging.exception("Falha ao executar operação no banco de dados")
        st.error("Não foi possível concluir a operação no banco de dados. Tente novamente.")
        return None


def buscar_todos(tabela, ordenar_por="id", ascendente=True):
    try:
        return type("RespostaPaginada", (), {"data": buscar_registros_paginados(
            supabase.table(tabela).select("*").order(ordenar_por, ascending=ascendente)
        )})()
    except Exception as e:
        logging.exception("Falha ao buscar dados")
        st.error("Não foi possível carregar os dados. Tente novamente.")
        return None

# --- FUNÇÕES DE RASTREAMENTO DE PAGAMENTOS ---


def registrar_pagamento_fornecedor(fornecedor_id, valor_pago, origem_pagamento, observacao=None):
    """Registra pagamento e histórico em uma única transação no PostgreSQL."""
    try:
        valor_pago = round(float(valor_pago), 2)
        if valor_pago <= 0:
            st.error("O valor do pagamento deve ser maior que zero.")
            return False
        if not origem_pagamento or origem_pagamento == "Selecione...":
            st.error("Selecione a origem do pagamento.")
            return False

        supabase.rpc("registrar_pagamento_fornecedor_atomic", {
            "p_fornecedor_id": fornecedor_id,
            "p_valor_pago": valor_pago,
            "p_origem_pagamento": origem_pagamento,
            "p_observacao": observacao
        }).execute()
        return True

    except Exception as e:
        logging.exception("Falha ao registrar pagamento")
        st.error("Não foi possível registrar o pagamento. Confira os dados e tente novamente.")
        return False


def obter_historico_pagamentos(fornecedor_id):
    """Obtém histórico de pagamentos de um fornecedor"""
    try:
        query = supabase.table('historico_pagamentos').select(
            '*').eq('fornecedor_id', fornecedor_id).order('data_pagamento', desc=True)
        return buscar_registros_paginados(query)
    except Exception as e:
        logging.exception("Falha ao buscar histórico de pagamentos")
        st.error("Não foi possível carregar o histórico. Tente novamente.")
        return []

# --- FUNÇÕES DE ESTOQUE POR CAIXA ---


def buscar_estoque_por_caixa(caixa_id):
    """Busca itens de estoque relacionados a um caixa específico"""
    try:
        return buscar_registros_paginados(
            supabase.table('estoque').select('*').eq('caixa_id', caixa_id)
        )
    except Exception as e:
        logging.exception("Falha ao buscar estoque do caixa")
        st.error("Não foi possível carregar o estoque deste caixa.")
        return []


def buscar_caixas_com_estoque():
    """Busca caixas que têm estoque relacionado"""
    try:
        query_caixas = supabase.table('caixa').select(
            '*').not_.is_('hora_fechamento', None).order('data', desc=True)
        caixas = buscar_registros_paginados(query_caixas)
        todos_itens = buscar_registros_paginados(
            supabase.table('estoque').select('*')
        )
        estoque_por_caixa = {}
        for item in todos_itens:
            if item.get('caixa_id') is not None:
                estoque_por_caixa.setdefault(item['caixa_id'], []).append(item)

        caixas_com_estoque = []
        for caixa in caixas:
            estoque = estoque_por_caixa.get(caixa['id'], [])
            if estoque:
                caixa['itens_estoque'] = estoque
                caixa['total_itens'] = sum(item['quantidade'] for item in estoque)
                caixas_com_estoque.append(caixa)

        return aplicar_estornos_nos_caixas(caixas_com_estoque)
    except Exception as e:
        logging.exception("Falha ao buscar caixas com estoque")
        st.error("Não foi possível carregar os caixas com estoque.")
        return []


def obter_caixa_aberto_hoje(funcionaria_nome):
    """Obtém o caixa aberto hoje para uma funcionária"""
    try:
        data_hoje = obter_horario_brasilia().date().isoformat()
        response = supabase.table('caixa').select('id').eq('data', data_hoje).eq(
            'nome_funcionario', funcionaria_nome).is_('hora_fechamento', None).execute()
        return response.data[0] if response.data else None
    except Exception as e:
        logging.exception("Falha ao buscar caixa aberto")
        st.error("Não foi possível verificar o caixa aberto.")
        return None


def calcular_totais_investimentos():
    """Calcula totais relacionados aos investimentos"""
    try:
        investidores = buscar_registros_paginados(supabase.table('investidores').select(
            'valor_investido, valor_devolvido, devolvido'))
        total_investido = 0
        total_devolvido = 0
        total_a_devolver = 0

        for item in investidores:
            total_investido += item['valor_investido'] or 0
            total_devolvido += item['valor_devolvido'] or 0
            if not item['devolvido']:
                total_a_devolver += (item['valor_investido']
                                     or 0) - (item['valor_devolvido'] or 0)

        return {
            'total_investido': total_investido,
            'total_devolvido': total_devolvido,
            'total_a_devolver': total_a_devolver
        }
    except Exception as e:
        logging.exception("Falha ao calcular investimentos")
        st.error("Não foi possível calcular os totais de investimentos.")
        return {'total_investido': 0, 'total_devolvido': 0, 'total_a_devolver': 0}


def calcular_totais():
    """Calcula os totais financeiros descontando cada estorno uma única vez."""
    try:
        caixas = buscar_registros_paginados(supabase.table('caixa').select('*'))
        estornos = buscar_registros_paginados(supabase.table('estornos_caixa').select(
            'caixa_id, valor_estorno, tipo_lancamento'
        ))
        estornos_por_caixa = {}
        for estorno in estornos:
            caixa_id = estorno['caixa_id']
            totais = estornos_por_caixa.setdefault(
                caixa_id, {'dinheiro': 0.0, 'maquineta': 0.0, 'retiradas': 0.0}
            )
            tipo = estorno['tipo_lancamento']
            if tipo in totais:
                totais[tipo] += float(estorno['valor_estorno'] or 0)

        total_caixa = 0.0
        total_conta_bancaria = 0.0
        for caixa in caixas:
            if caixa['hora_fechamento'] is not None:
                estornos = estornos_por_caixa.get(
                    caixa['id'], {'dinheiro': 0.0, 'maquineta': 0.0, 'retiradas': 0.0}
                )
                dinheiro_liquido = max(0.0, float(caixa['dinheiro'] or 0) - estornos['dinheiro'])
                maquineta_liquida = max(0.0, float(caixa['maquineta'] or 0) - estornos['maquineta'])
                retiradas_liquidas = max(0.0, float(caixa['retiradas'] or 0) - estornos['retiradas'])
                total_caixa += dinheiro_liquido + maquineta_liquida - retiradas_liquidas
                total_conta_bancaria += float(caixa['conta_bancaria'] or 0)

        fornecedores = buscar_registros_paginados(
            supabase.table('fornecedor').select('valor, valor_pago'))
        total_fornecedores = sum(float(item['valor'] or 0) for item in fornecedores)
        total_pago = sum(float(item['valor_pago'] or 0) for item in fornecedores)
        total_a_pagar = total_fornecedores - total_pago
        totais_invest = calcular_totais_investimentos()
        saldo_disponivel = total_caixa + total_conta_bancaria - total_a_pagar - totais_invest['total_a_devolver']

        return {
            'total_caixa': total_caixa,
            'total_conta_bancaria': total_conta_bancaria,
            'total_fornecedores': total_fornecedores,
            'total_pago': total_pago,
            'total_a_pagar': total_a_pagar,
            'saldo_disponivel': saldo_disponivel,
            'total_investido': totais_invest['total_investido'],
            'total_devolvido': totais_invest['total_devolvido'],
            'total_a_devolver': totais_invest['total_a_devolver']
        }
    except Exception as e:
        logging.exception("Falha ao calcular totais")
        st.error("Não foi possível calcular os totais financeiros.")
        return {
            'total_caixa': 0, 'total_conta_bancaria': 0, 'total_fornecedores': 0,
            'total_pago': 0, 'total_a_pagar': 0, 'saldo_disponivel': 0,
            'total_investido': 0, 'total_devolvido': 0, 'total_a_devolver': 0
        }


def aplicar_estornos_nos_caixas(caixas):
    """Acrescenta valores líquidos por caixa sem alterar os valores originais."""
    if not caixas:
        return caixas

    # Operadores não têm permissão para consultar estornos; para a visão
    # operacional de estoque, os valores originais do caixa são suficientes.
    if st.session_state.get("auth_role") == "admin":
        estornos = buscar_registros_paginados(
            supabase.table('estornos_caixa').select(
                'caixa_id, valor_estorno, tipo_lancamento'
            )
        )
    else:
        estornos = []

    por_caixa = {}
    for estorno in estornos:
        totais = por_caixa.setdefault(
            estorno['caixa_id'],
            {'dinheiro': 0.0, 'maquineta': 0.0, 'retiradas': 0.0}
        )
        tipo = estorno['tipo_lancamento']
        if tipo in totais:
            totais[tipo] += float(estorno['valor_estorno'] or 0)

    for caixa in caixas:
        abatimentos = por_caixa.get(
            caixa['id'], {'dinheiro': 0.0, 'maquineta': 0.0, 'retiradas': 0.0}
        )
        caixa['dinheiro_liquido'] = max(
            0.0, float(caixa.get('dinheiro') or 0) - abatimentos['dinheiro']
        )
        caixa['maquineta_liquida'] = max(
            0.0, float(caixa.get('maquineta') or 0) - abatimentos['maquineta']
        )
        caixa['retiradas_liquidas'] = max(
            0.0, float(caixa.get('retiradas') or 0) - abatimentos['retiradas']
        )
        caixa['total_liquido'] = (
            caixa['dinheiro_liquido']
            + caixa['maquineta_liquida']
            - caixa['retiradas_liquidas']
        )
    return caixas


# --- FUNÇÃO PARA EXPORTAR DADOS ---


def exportar_dados(tabela, formato="csv"):
    """Exporta dados para CSV ou Excel"""
    try:
        registros = buscar_registros_paginados(
            supabase.table(tabela).select('*')
        )
        if not registros:
            return None

        df = pd.DataFrame(registros)

        if formato == "csv":
            return df.to_csv(index=False, encoding='utf-8-sig')
        else:
            output = io.BytesIO()
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                df.to_excel(writer, index=False)
            return output.getvalue()
    except Exception as e:
        logging.exception("Falha ao exportar dados")
        st.error("Não foi possível exportar os dados. Tente novamente.")
        return None

# --- FUNÇÕES DE ESTORNO ---


def registrar_estorno_caixa(caixa_id, valor_estorno, motivo_estorno, tipo_lancamento):
    """Registra estorno sem alterar o valor original, usando transação no banco."""
    try:
        valor_estorno = round(float(valor_estorno), 2)
        if tipo_lancamento not in ("dinheiro", "maquineta", "retiradas"):
            return False, "Tipo de lançamento inválido"
        if valor_estorno <= 0:
            return False, "O valor do estorno deve ser maior que zero"
        if not motivo_estorno or not motivo_estorno.strip():
            return False, "Informe o motivo do estorno"

        supabase.rpc("registrar_estorno_caixa_atomic", {
            "p_caixa_id": caixa_id,
            "p_valor_estorno": valor_estorno,
            "p_tipo_lancamento": tipo_lancamento,
            "p_motivo": motivo_estorno.strip()
        }).execute()
        return True, "Estorno registrado com sucesso"

    except Exception as e:
        logging.exception("Falha ao registrar estorno")
        return False, "Não foi possível registrar o estorno. Confira os dados e tente novamente."


def buscar_estornos_caixa(caixa_id=None):
    """Busca estornos registrados para um caixa específico ou todos"""
    try:
        query = supabase.table('estornos_caixa').select('*')
        if caixa_id:
            query = query.eq('caixa_id', caixa_id)

        query = query.order('data_estorno', desc=True).order(
            'hora_estorno', desc=True)
        return buscar_registros_paginados(query)
    except Exception as e:
        logging.exception("Falha ao buscar estornos")
        st.error("Não foi possível carregar os estornos.")
        return []


# --- Interface ---
st.title("💰 Sistema EventoCaixa")

# Autenticação obrigatória via Supabase Auth
if not st.session_state.get("auth_access_token"):
    st.subheader("🔐 Acesso ao Sistema")
    with st.form("form_login_supabase"):
        email_login = st.text_input("E-mail")
        senha_login = st.text_input("Senha", type="password")
        enviar_login = st.form_submit_button("Entrar", type="primary")
    if enviar_login:
        try:
            resultado = supabase.auth.sign_in_with_password({
                "email": email_login.strip(),
                "password": senha_login
            })
            sessao = resultado.session
            usuario = resultado.user
            if not sessao or not usuario:
                st.error("Não foi possível iniciar a sessão.")
                st.stop()
            st.session_state.auth_access_token = sessao.access_token
            st.session_state.auth_refresh_token = sessao.refresh_token
            st.session_state.auth_user_id = str(usuario.id)
            perfil_resp = supabase.table("app_perfis").select(
                "nome, role, ativo"
            ).eq("user_id", str(usuario.id)).maybe_single().execute()
            perfil = perfil_resp.data
            if not perfil or not perfil.get("ativo"):
                supabase.auth.sign_out()
                for chave in ("auth_access_token", "auth_refresh_token", "auth_user_id"):
                    st.session_state.pop(chave, None)
                st.error("Usuário sem perfil ativo. Solicite acesso ao administrador.")
                st.stop()
            st.session_state.auth_role = perfil["role"]
            st.session_state.auth_nome = perfil["nome"]
            st.rerun()
        except Exception:
            st.error("E-mail ou senha inválidos, ou perfil ainda não configurado.")
    st.stop()

# Validar perfil em cada sessão autenticada
try:
    perfil_resp = supabase.table("app_perfis").select(
        "nome, role, ativo"
    ).eq("user_id", st.session_state.auth_user_id).maybe_single().execute()
    perfil = perfil_resp.data
    if not perfil or not perfil.get("ativo"):
        raise RuntimeError("Perfil inativo ou removido.")
    st.session_state.auth_role = perfil["role"]
    st.session_state.auth_nome = perfil["nome"]
except Exception:
    st.error("Sessão inválida ou perfil desativado. Entre novamente.")
    st.session_state.clear()
    st.stop()

if st.button("🚪 Sair", key="btn_logout_global"):
    try:
        supabase.auth.sign_out()
    finally:
        for chave in list(st.session_state.keys()):
            if chave.startswith("auth_"):
                st.session_state.pop(chave, None)
    st.rerun()

st.caption(f"Acesso: {st.session_state.auth_nome} · Perfil: {st.session_state.auth_role}")

# Abas principais: Caixa, Admin e Suporte
abas_principais = st.tabs(["📋 Caixa", "👤 Admin", "🆘 Suporte"])

# --- ABA CAIXA ---
with abas_principais[0]:
    st.header("📋 Controle de Caixa")

    modo_caixa = st.radio("Modo de operação:", [
                          "Abrir Novo Caixa", "Editar Caixa Existente"], horizontal=True, key="modo_caixa")

    if modo_caixa == "Abrir Novo Caixa":
        col1, col2 = st.columns(2)

        with col1:
            nome_func = st.session_state.auth_nome
            st.text_input(
                "👤 Usuário autenticado",
                value=nome_func,
                disabled=True,
                key="nome_funcionaria_autenticada"
            )

            if nome_func:
                data_hoje = obter_horario_brasilia().date().isoformat()
                response = supabase.table('caixa').select('*').eq('data', data_hoje).eq(
                    'nome_funcionario', nome_func).is_('hora_fechamento', None).execute()
                caixa_aberto = response.data

                if not caixa_aberto:
                    if st.button("🟢 Abrir Caixa", type="primary", key="abrir_caixa"):
                        hora_abertura = formatar_hora_brasilia()
                        supabase.table('caixa').insert({
                            'data': data_hoje,
                            'hora_abertura': hora_abertura,
                            'nome_funcionario': nome_func,
                            'operador_id': st.session_state.auth_user_id,
                            'dinheiro': 0.0,
                            'maquineta': 0.0,
                            'conta_bancaria': 0.0,
                            'retiradas': 0.0
                        }).execute()
                        st.success(f"✅ Caixa aberto às {hora_abertura}!")
                        time.sleep(1)
                        st.rerun()
                else:
                    st.info("ℹ️ Você já tem a caixa aberto hoje")
            else:
                st.info("ℹ️ Digite seu nome para verificar caixas abertos")

        with col2:
            caixas_abertos = buscar_registros_paginados(
                supabase.table('caixa').select('*')
                .is_('hora_fechamento', None)
            )

            if caixas_abertos:
                st.subheader("Caixas Abertos")
                for caixa in caixas_abertos:
                    st.write(
                        f"{caixa['nome_funcionario']} - {caixa['data']} ({caixa['hora_abertura']})")
            else:
                st.info("ℹ️ Nenhum caixa aberto no momento")

        st.divider()

        if caixas_abertos:
            st.subheader("🔒 Fechamento de Caixa")
            caixa_selecionado = st.selectbox("Selecione o caixa para fechar",
                                             [f"{x['nome_funcionario']} - {x['data']}" for x in caixas_abertos],
                                             key="select_caixa")

            idx = None
            for caixa in caixas_abertos:
                if f"{caixa['nome_funcionario']} - {caixa['data']}" == caixa_selecionado:
                    idx = caixa['id']
                    break

            if idx is not None:
                col3, col4 = st.columns(2)

                with col3:
                    st.write("### 💰 Valores de Fechamento")
                    dinheiro = entrada_monetaria(
                        "💵 Valor em dinheiro", "dinheiro_input")
                    maquineta = entrada_monetaria(
                        "💳 Valor na maquineta", "maquineta_input")
                    retiradas = entrada_monetaria(
                        "↗️ Retiradas do caixa", "retiradas_input")

                    if dinheiro > 0 or maquineta > 0:
                        st.info(
                            f"**Valor digitado:** {formatar_moeda(dinheiro + maquineta - retiradas)}")

                with col4:
                    st.write("### 📊 Resumo")
                    if dinheiro > 0 or maquineta > 0:
                        col_a, col_b, col_c = st.columns(3)
                        with col_a:
                            st.metric("💵 Dinheiro", formatar_moeda(dinheiro))
                        with col_b:
                            st.metric("💳 Maquineta", formatar_moeda(maquineta))
                        with col_c:
                            st.metric("↗️ Retiradas",
                                      formatar_moeda(retiradas))

                        st.metric("💰 Total Líquido", formatar_moeda(dinheiro + maquineta - retiradas),
                                  delta=formatar_moeda(dinheiro + maquineta - retiradas))
                    else:
                        st.info("ℹ️ Digite os valores para ver o resumo")

                observacoes = st.text_area("📝 Observações", key="obs_caixa")

                if st.button("🔒 Fechar Caixa", type="primary", key="fechar_caixa"):
                    if dinheiro == 0 and maquineta == 0:
                        st.warning(
                            "⚠️ Valores zerados. Confirme se está correto.")
                    else:
                        hora_fechamento = formatar_hora_brasilia()
                        supabase.table('caixa').update({
                            'dinheiro': dinheiro,
                            'maquineta': maquineta,
                            'retiradas': retiradas,
                            'observacoes': observacoes,
                            'hora_fechamento': hora_fechamento
                        }).eq('id', idx).execute()

                        # Vincular estoque ao caixa
                        data_hoje = obter_horario_brasilia().date().isoformat()
                        itens_nao_vinculados = buscar_registros_paginados(
                            supabase.table('estoque').select('*')
                            .eq('data', data_hoje)
                            .eq('responsavel', nome_func)
                            .is_('caixa_id', None)
                        )

                        if itens_nao_vinculados:
                            for item in itens_nao_vinculados:
                                supabase.table('estoque').update(
                                    {'caixa_id': idx}).eq('id', item['id']).execute()

                        for key in ["dinheiro_input", "maquineta_input", "retiradas_input"]:
                            if key in st.session_state:
                                st.session_state[key] = ""

                        st.success(f"✅ Caixa fechado às {hora_fechamento}!")
                        time.sleep(1)
                        st.rerun()

    else:  # Modo Editar Caixa Existente
        if st.session_state.auth_role != "admin":
            st.info(
                "A edição de caixas existentes é exclusiva do administrador. "
                "Para encerrar seu caixa, use a opção 'Abrir Novo Caixa' e o fluxo de fechamento."
            )
        else:
            st.subheader("✏️ Editar Caixa Existente")
            nome_func_editar = st.text_input(
                "👤 Seu nome para buscar caixas", key="nome_editar")

            if nome_func_editar:
                caixas_funcionaria = buscar_registros_paginados(
                    supabase.table('caixa').select('*')
                    .eq('nome_funcionario', nome_func_editar)
                    .order('data', desc=True).order('hora_abertura', desc=True)
                )

                if caixas_funcionaria:
                    opcoes_caixas = [
                        f"{c['data']} - {c['hora_abertura']} - R$ {c['dinheiro'] + c['maquineta']:.2f} {'(Fechado)' if c['hora_fechamento'] else '(Aberto)'}" for c in caixas_funcionaria]
                    caixa_editar = st.selectbox(
                        "Selecione o caixa para editar", opcoes_caixas, key="select_editar_caixa_user")

                    idx = caixas_funcionaria[opcoes_caixas.index(
                        caixa_editar)]['id']
                    caixa_dados = caixas_funcionaria[opcoes_caixas.index(
                        caixa_editar)]

                    st.write("---")
                    st.write("### 📝 Editar Valores do Caixa")

                    col_edit1, col_edit2 = st.columns(2)

                    with col_edit1:
                        novo_dinheiro = st.number_input("💵 Valor em dinheiro", value=float(
                            caixa_dados['dinheiro']), format="%.2f", key="edit_dinheiro_user")
                        novo_maquineta = st.number_input("💳 Valor na maquineta", value=float(
                            caixa_dados['maquineta']), format="%.2f", key="edit_maquineta_user")
                        novas_retiradas = st.number_input("↗️ Retiradas do caixa", value=float(
                            caixa_dados['retiradas'] or 0), format="%.2f", key="edit_retiradas_user")

                    with col_edit2:
                        st.metric("💰 Total Atual", formatar_moeda(
                            caixa_dados['dinheiro'] + caixa_dados['maquineta'] - (caixa_dados['retiradas'] or 0)))
                        st.metric("💰 Total Novo", formatar_moeda(
                            novo_dinheiro + novo_maquineta - novas_retiradas))
                        st.metric("📆 Data", caixa_dados['data'])
                        st.metric("⏰ Hora Abertura", caixa_dados['hora_abertura'])
                        if caixa_dados['hora_fechamento']:
                            st.metric("🔒 Hora Fechamento",
                                      caixa_dados['hora_fechamento'])

                    nova_observacao = st.text_area(
                        "📝 Observações", value=caixa_dados['observacoes'] or "", key="edit_observacao_user")

                    col_btn_edit, col_btn_cancel = st.columns(2)
                    with col_btn_edit:
                        if st.button("💾 Salvar Alterações", type="primary", key="save_edit_caixa"):
                            supabase.table('caixa').update({
                                'dinheiro': novo_dinheiro,
                                'maquineta': novo_maquineta,
                                'retiradas': novas_retiradas,
                                'observacoes': nova_observacao
                            }).eq('id', idx).execute()
                            st.success("✅ Caixa atualizado com sucesso!")
                            time.sleep(1)
                            st.rerun()

                    with col_btn_cancel:
                        if st.button("❌ Cancelar Edição", key="cancel_edit_caixa"):
                            st.rerun()
                else:
                    st.info("ℹ️ Nenhum caixa encontrado para esta funcionária")


    st.divider()
    st.subheader("📦 Controle de Estoque")

    col5, col6 = st.columns(2)

    with col5:
        produto = st.text_input("📦 Nome do produto", key="produto_nome")
        quantidade = st.number_input(
            "🔢 Quantidade", 0, step=1, key="produto_qtd")

        if st.button("➕ Adicionar ao Estoque", key="add_estoque"):
            if produto and quantidade > 0:
                data_hoje = obter_horario_brasilia().date().isoformat()
                responsavel = st.session_state.auth_nome
                caixa_aberto = obter_caixa_aberto_hoje(responsavel)

                if not caixa_aberto:
                    st.error("Abra seu caixa antes de registrar itens no estoque.")
                else:
                    dados_estoque = {
                        'data': data_hoje,
                        'produto': produto.strip(),
                        'quantidade': quantidade,
                        'responsavel': responsavel,
                        'caixa_id': caixa_aberto['id']
                    }
                    supabase.table('estoque').insert(dados_estoque).execute()
                    st.success(
                        f"✅ {quantidade} unidades de {produto} adicionadas ao estoque!")
                    time.sleep(1)
                    st.rerun()
            else:
                st.error("❌ Preencha todos os campos")

    with col6:
        st.info("📊 Estoque Atual")
        estoque_atual = buscar_registros_paginados(supabase.table('estoque').select(
            'produto, quantidade'))

        if estoque_atual:
            df_estoque = pd.DataFrame(estoque_atual)
            df_agrupado = df_estoque.groupby(
                'produto')['quantidade'].sum().reset_index()

            for _, row in df_agrupado.iterrows():
                st.write(f"**{row['produto']}:** {row['quantidade']} unidades")
        else:
            st.info("ℹ️ Nenhum produto em estoque")

    st.divider()
    st.subheader("✏️ Editar Estoque")

    nome_resp_estoque = st.text_input(
        "👤 Seu nome para buscar itens do estoque", key="nome_estoque_edit")

    if nome_resp_estoque:
        itens_estoque = buscar_registros_paginados(
            supabase.table('estoque').select('*')
            .eq('responsavel', nome_resp_estoque).order('data', desc=True)
        )
        caixas_abertos_ids = set()
        if st.session_state.auth_role == "admin":
            caixas_abertos_ids = {item.get('caixa_id') for item in itens_estoque}
        else:
            caixas_abertos_ids = {
                caixa['id'] for caixa in buscar_registros_paginados(
                    supabase.table('caixa').select('id')
                    .eq('operador_id', st.session_state.auth_user_id)
                    .is_('hora_fechamento', None)
                )
            }

        if itens_estoque:
            for item in itens_estoque:
                with st.expander(f"{item['data']} - {item['produto']} - {item['quantidade']} unidades"):
                    col_item1, col_item2 = st.columns([3, 1])

                    with col_item1:
                        nova_qtd = st.number_input(
                            "Nova quantidade", value=item['quantidade'], min_value=0, key=f"edit_qtd_{item['id']}")

                    with col_item2:
                        st.write("")
                        st.write("")
                        pode_editar_item = (
                            st.session_state.auth_role == "admin"
                            or item.get('caixa_id') in caixas_abertos_ids
                        )
                        if pode_editar_item:
                            if st.button("💾 Atualizar", key=f"update_estoque_{item['id']}"):
                                supabase.table('estoque').update(
                                    {'quantidade': nova_qtd}).eq('id', item['id']).execute()
                                st.success("✅ Quantidade atualizada!")
                                time.sleep(1)
                                st.rerun()
                        else:
                            st.caption("Caixa fechado: item somente para consulta.")

            if st.session_state.auth_role == "admin":
                if st.button("🗑️ Limpar Todos os Itens", type="secondary", key="clear_all_estoque"):
                    for item in itens_estoque:
                        supabase.table('estoque').delete().eq(
                            'id', item['id']).execute()
                    st.success("✅ Todos os itens do estoque foram removidos!")
                    time.sleep(1)
                    st.rerun()
        else:
            st.info("ℹ️ Nenhum item encontrado para esta responsável")

# --- ABA ADMIN ---
with abas_principais[1]:
    if st.session_state.auth_role != "admin":
        st.warning("Esta área é exclusiva para administradores.")
    else:
        st.header("👤 Área Administrativa")

        st.subheader("📊 Dashboard Financeiro")
        totais = calcular_totais()

        col_metric1, col_metric2, col_metric3, col_metric4 = st.columns(4)
        with col_metric1:
            st.metric("💰 Caixa", formatar_moeda(totais['total_caixa']))
            st.metric("🏦 Bancária", formatar_moeda(
                totais['total_conta_bancaria']))

        with col_metric2:
            st.metric("📋 Fornecedores", formatar_moeda(
                totais['total_fornecedores']))
            st.metric("⏳ A Pagar", formatar_moeda(
                totais['total_a_pagar']), delta=formatar_moeda(-totais['total_a_pagar']))

        with col_metric3:
            st.metric("🎯 A Devolver", formatar_moeda(
                totais['total_a_devolver']), delta=formatar_moeda(-totais['total_a_devolver']))
            st.metric("💵 Saldo", formatar_moeda(
                totais['saldo_disponivel']), delta=formatar_moeda(totais['saldo_disponivel']))

        with col_metric4:
            st.metric("📊 Total Investido", formatar_moeda(
                totais['total_investido']))
            st.metric("💵 Devolvido", formatar_moeda(totais['total_devolvido']))

        st.divider()
        # Abas para os diferentes módulos administrativos
        abas_admin = st.tabs(
            ["🏦 Bancário", "🎯 Investimentos",
                "📋 Fornecedores", "📊 Relatórios", "🔄 Estornos"]
        )

        # --- ABA BANCÁRIO ---
        with abas_admin[0]:
            st.subheader("🏦 Controle de Conta Bancária")

            data_selecionada = st.date_input(
                "Selecione a data:", datetime.now().date(), key="data_conta_bancaria")

            caixas_do_dia = buscar_registros_paginados(
                supabase.table('caixa').select('*')
                .eq('data', data_selecionada.isoformat())
            )

            if caixas_do_dia:
                st.write(f"**Caixas encontrados para {data_selecionada}:**")
                total_conta_dia = sum(
                    [caixa.get('conta_bancaria', 0) or 0 for caixa in caixas_do_dia])

                col_bank1, col_bank2 = st.columns(2)

                with col_bank1:
                    st.metric("💰 Total em Conta (Dia)",
                              formatar_moeda(total_conta_dia))
                    valor_conta = entrada_monetaria(
                        "💳 Valor a adicionar à conta bancária", "valor_conta_bancaria", valor_minimo=0.0)

                    if st.button("💾 Adicionar à Conta Bancária", key="add_conta_bancaria"):
                        valor_por_caixa = valor_conta / \
                            len(caixas_do_dia) if caixas_do_dia else 0
                        for caixa in caixas_do_dia:
                            novo_valor = (
                                caixa.get('conta_bancaria', 0) or 0) + valor_por_caixa
                            supabase.table('caixa').update({'conta_bancaria': novo_valor}).eq(
                                'id', caixa['id']).execute()
                        st.success(
                            f"✅ Valor de {formatar_moeda(valor_conta)} adicionado à conta bancária!")
                        time.sleep(1)
                        st.rerun()

                with col_bank2:
                    st.write("**Valores por caixa:**")
                    for caixa in caixas_do_dia:
                        st.write(
                            f"{caixa['nome_funcionario']}: {formatar_moeda(caixa.get('conta_bancaria', 0) or 0)}")
            else:
                st.warning(
                    f"Nenhum caixa encontrado para {data_selecionada}. Abra caixas primeiro para adicionar valores bancários.")

        # --- ABA INVESTIMENTOS ---
        with abas_admin[1]:
            st.subheader("🎯 Controle de Investimentos")
            col_inv1, col_inv2 = st.columns(2)

            with col_inv1:
                st.write("### 👥 Investidores")
                investidores_data = buscar_registros_paginados(
                    supabase.table('investidores').select(
                        'nome, valor_investido, valor_devolvido')
                )

                if investidores_data:
                    df_investidores = pd.DataFrame(investidores_data)
                    totais_investidores = df_investidores.groupby('nome').agg(
                        {'valor_investido': 'sum', 'valor_devolvido': 'sum'}).reset_index()

                    st.write("**📊 Totais por Investidor:**")
                    for _, total in totais_investidores.iterrows():
                        nome = total['nome']
                        total_investido = total['valor_investido']
                        total_devolvido = total['valor_devolvido']
                        restante = total_investido - total_devolvido

                        col_total1, col_total2, col_total3 = st.columns(3)
                        with col_total1:
                            st.metric(f"💰 {nome}", formatar_moeda(
                                total_investido))
                        with col_total2:
                            st.metric("💵 Devolvido",
                                      formatar_moeda(total_devolvido))
                        with col_total3:
                            st.metric("⏳ Restante", formatar_moeda(restante))

                    st.divider()
                    investidores = buscar_registros_paginados(
                        supabase.table('investidores').select(
                            '*').order('nome').order('id')
                    )

                    st.write("**📋 Investimentos Individuais:**")
                    for inv in investidores:
                        with st.expander(f"{inv['nome']} - {formatar_moeda(inv['valor_investido'])} - {formatar_moeda(inv['valor_devolvido'])} devolvido"):
                            st.write(
                                f"**Investido:** {formatar_moeda(inv['valor_investido'])}")
                            st.write(
                                f"**Devolvido:** {formatar_moeda(inv['valor_devolvido'])}")
                            st.write(
                                f"**Restante:** {formatar_moeda(inv['valor_investido'] - inv['valor_devolvido'])}")
                            st.write(
                                f"**Status:** {'✅ Devolvido' if inv['devolvido'] else '⏳ Pendente'}")

                            if inv['data_devolucao']:
                                st.write(
                                    f"**Data de devolução:** {inv['data_devolucao']}")

                            if not inv['devolvido']:
                                valor_restante = inv['valor_investido'] - \
                                    inv['valor_devolvido']
                                valor_devolucao = st.number_input("Valor a devolver", min_value=0.0, max_value=float(
                                    valor_restante), value=float(valor_restante), format="%.2f", key=f"devolucao_{inv['id']}")

                                if st.button("💵 Registrar Devolução", key=f"devolver_{inv['id']}"):
                                    try:
                                        supabase.rpc("registrar_devolucao_investidor_atomic", {
                                            "p_investidor_id": inv['id'],
                                            "p_valor_devolucao": round(float(valor_devolucao), 2),
                                            "p_observacao": None
                                        }).execute()
                                        st.success(
                                            f"✅ Devolução de {formatar_moeda(valor_devolucao)} registrada!")
                                    except Exception as e:
                                        logging.exception("Falha ao registrar devolução")
                                        st.error("Não foi possível registrar a devolução. Confira o saldo e tente novamente.")
                                    time.sleep(1)
                                    st.rerun()
                else:
                    st.info("ℹ️ Nenhum investidor cadastrado")

            with col_inv2:
                st.write("### ➕ Novo Investidor")
                nome_investidor = st.text_input(
                    "Nome do Investidor", key="novo_investidor_nome", placeholder="Ex: João Silva")
                valor_investido = entrada_monetaria(
                    "Valor Investido (R$)", "novo_investidor_valor_input", valor_minimo=0.01)

                if st.button("💾 Adicionar Investidor", type="primary", key="adicionar_investidor"):
                    if nome_investidor.strip() and valor_investido >= 0.01:
                        supabase.table('investidores').insert({
                            'nome': nome_investidor.strip(),
                            'valor_investido': valor_investido,
                            'valor_devolvido': 0,
                            'devolvido': False
                        }).execute()
                        st.success(
                            f"✅ {nome_investidor} adicionado com investimento de {formatar_moeda(valor_investido)}!")
                        time.sleep(1)
                        st.rerun()
                    else:
                        st.error("❌ Preencha todos os campos corretamente")
        # --- ABA FORNECEDORES ---
        with abas_admin[2]:
            st.subheader("📋 Contas a Pagar")
            fornecedores = buscar_registros_paginados(
                supabase.table('fornecedor').select(
                    '*').order('pago').order('nome')
            )

            if fornecedores:
                fornecedores_pagos = [f for f in fornecedores if f['pago']]
                fornecedores_pendentes = [
                    f for f in fornecedores if not f['pago']]

                if fornecedores_pendentes:
                    st.write("### ⏳ Pendentes de Pagamento")
                    for forn in fornecedores_pendentes:
                        with st.expander(f"{forn['nome']} - {formatar_moeda(forn['valor'])}", expanded=True):
                            col_f1, col_f2, col_f3 = st.columns([2, 2, 1])

                            with col_f1:
                                valor_restante = forn['valor'] - \
                                    (forn['valor_pago'] or 0)
                                st.write(
                                    f"**Valor total:** {formatar_moeda(forn['valor'])}")
                                st.write(
                                    f"**Já pago:** {formatar_moeda(forn['valor_pago'] or 0)}")
                                st.write(
                                    f"**Restante:** {formatar_moeda(valor_restante)}")

                                historico = obter_historico_pagamentos(
                                    forn['id'])
                                if historico:
                                    st.write("**📋 Histórico de Pagamentos:**")
                                    for pagamento in historico:
                                        st.write(
                                            f"- {formatar_moeda(pagamento['valor_pago'])} ({pagamento['origem_pagamento']}) - {pagamento['data_pagamento']}")

                            with col_f2:
                                valor_pagamento = st.number_input("Valor a pagar agora", min_value=0.0, max_value=float(
                                    valor_restante), value=float(valor_restante), format="%.2f", key=f"pagamento_{forn['id']}")
                                origem_pagamento = st.selectbox("Origem do pagamento:", [
                                                                "Selecione...", "Dinheiro", "Maquineta", "Conta Bancária", "Transferência", "Outro"], key=f"origem_{forn['id']}")
                                observacao_pagamento = st.text_input(
                                    "Observação:", placeholder="Ex: Pagamento parcial", key=f"obs_{forn['id']}")

                            with col_f3:
                                st.write("")
                                st.write("")
                                if st.button("💵 Registrar Pagamento", key=f"pagar_{forn['id']}"):
                                    if origem_pagamento != "Selecione...":
                                        sucesso = registrar_pagamento_fornecedor(
                                            forn['id'], valor_pagamento, origem_pagamento, observacao_pagamento)
                                        if sucesso:
                                            st.success(
                                                f"✅ Pagamento de {formatar_moeda(valor_pagamento)} registrado via {origem_pagamento}!")
                                            time.sleep(1)
                                            st.rerun()
                                    else:
                                        st.error(
                                            "❌ Selecione a origem do pagamento")

                            if forn['observacoes']:
                                st.write(
                                    f"*Observações:* {forn['observacoes']}")

                if fornecedores_pagos:
                    st.write("### ✅ Pagas")
                    for forn in fornecedores_pagos:
                        with st.expander(f"**{forn['nome']}** - {formatar_moeda(forn['valor'])} - 💰 Pago em {forn['data_pagamento']}"):
                            historico = obter_historico_pagamentos(forn['id'])
                            if historico:
                                st.write("**📊 Detalhes dos Pagamentos:**")
                                total_pago = 0
                                for pagamento in historico:
                                    st.write(
                                        f"- {formatar_moeda(pagamento['valor_pago'])} via {pagamento['origem_pagamento']} em {pagamento['data_pagamento']}")
                                    if pagamento['observacao']:
                                        st.write(
                                            f"  *Observação:* {pagamento['observacao']}")
                                    total_pago += pagamento['valor_pago']

                                if total_pago > forn['valor']:
                                    st.write(
                                        f"*Valor extra pago: {formatar_moeda(total_pago - forn['valor'])}*")
                            else:
                                st.write(
                                    "Sem histórico de pagamentos detalhado.")
            else:
                st.info("ℹ️ Nenhum fornecedor cadastrado")

            st.divider()
            st.subheader("➕ Novo Fornecedor")
            col_novo1, col_novo2 = st.columns(2)

            with col_novo1:
                nome_novo_fornecedor = st.text_input(
                    "Nome do Fornecedor", key="novo_fornecedor_nome")
                valor_novo_fornecedor = st.number_input(
                    "Valor Total", 0.0, step=0.01, format="%.2f", key="novo_fornecedor_valor")
                observacoes_novo_fornecedor = st.text_area(
                    "Observações", key="novo_fornecedor_obs")

            with col_novo2:
                pagamento_inicial = st.number_input(
                    "Pagamento Inicial (opcional)", 0.0, step=0.01, format="%.2f", key="pagamento_inicial")
                origem_pagamento_inicial = st.selectbox("Origem do Pagamento Inicial:", [
                                                        "Selecione...", "Dinheiro", "Maquineta", "Conta Bancária", "Transferência", "Outro"], key="origem_pagamento_inicial")
                obs_pagamento_inicial = st.text_input(
                    "Observação do Pagamento:", key="obs_pagamento_inicial")

            if st.button("💾 Salvar Novo Fornecedor", key="salvar_novo_fornecedor"):
                if nome_novo_fornecedor and valor_novo_fornecedor > 0:
                    if pagamento_inicial < 0 or pagamento_inicial > valor_novo_fornecedor:
                        st.error("O pagamento inicial deve estar entre zero e o valor total.")
                    elif pagamento_inicial > 0 and origem_pagamento_inicial == "Selecione...":
                        st.error("Selecione a origem do pagamento inicial.")
                    else:
                        try:
                            supabase.rpc("criar_fornecedor_com_pagamento_inicial", {
                                "p_nome": nome_novo_fornecedor.strip(),
                                "p_valor": round(float(valor_novo_fornecedor), 2),
                                "p_observacoes": observacoes_novo_fornecedor,
                                "p_pagamento_inicial": round(float(pagamento_inicial), 2),
                                "p_origem_pagamento": origem_pagamento_inicial if pagamento_inicial > 0 else None,
                                "p_observacao_pagamento": obs_pagamento_inicial
                            }).execute()
                            st.success("✅ Fornecedor cadastrado!")
                            time.sleep(1)
                            st.rerun()
                        except Exception as e:
                            logging.exception("Falha ao cadastrar fornecedor")
                            st.error("Não foi possível cadastrar o fornecedor. Confira os dados e tente novamente.")
                else:
                    st.error("❌ Preencha os campos obrigatórios")
        # --- ABA RELATÓRIOS ---
        with abas_admin[3]:
            st.subheader("📊 Relatórios Detalhados")
            tab_relatorios = st.tabs(
                ["Caixa", "Fornecedores", "Investimentos", "Fluxo de Caixa", "Estoque", "Bancário"])

            # --- RELATÓRIO DE CAIXA ---
            with tab_relatorios[0]:
                st.subheader("📊 Relatório de Caixa")
                col_filtro1, col_filtro2 = st.columns(2)
                with col_filtro1:
                    data_inicio = st.date_input("Data início:", datetime.now(
                    ).date().replace(day=1), key="data_inicio_caixa")
                with col_filtro2:
                    data_fim = st.date_input(
                        "Data fim:", datetime.now().date(), key="data_fim_caixa")

                if st.button("📈 Gerar Relatório de Caixa", key="btn_relatorio_caixa"):
                    caixas = aplicar_estornos_nos_caixas(
                        buscar_registros_paginados(
                            supabase.table('caixa').select('*')
                            .gte('data', data_inicio.isoformat())
                            .lte('data', data_fim.isoformat())
                            .order('data', desc=True)
                        )
                    )

                    if caixas:
                        df_caixa = pd.DataFrame(caixas)
                        df_caixa["Total"] = df_caixa["total_liquido"]
                        df_caixa["Total numérico"] = df_caixa["Total"]
                        df_caixa["Total Geral"] = df_caixa["Total"] + \
                            df_caixa["conta_bancaria"]

                        df_caixa["Dinheiro líquido"] = df_caixa["dinheiro_liquido"].apply(formatar_moeda)
                        df_caixa["Maquineta líquida"] = df_caixa["maquineta_liquida"].apply(formatar_moeda)
                        df_caixa["Retiradas líquidas"] = df_caixa["retiradas_liquidas"].apply(formatar_moeda)
                        for col in ['conta_bancaria', 'Total', 'Total Geral']:
                            df_caixa[col] = df_caixa[col].apply(formatar_moeda)

                        st.dataframe(df_caixa[['data', 'nome_funcionario', 'hora_abertura', 'hora_fechamento',
                                     'Dinheiro líquido', 'Maquineta líquida', 'Retiradas líquidas',
                                     'conta_bancaria', 'Total', 'Total Geral']], use_container_width=True, height=400)

                        st.subheader("📈 Estatísticas")
                        col_stat1, col_stat2, col_stat3, col_stat4 = st.columns(
                            4)

                        with col_stat1:
                            total_dinheiro = sum(
                                [c['dinheiro_liquido'] for c in caixas])
                            st.metric("💵 Total Dinheiro",
                                      formatar_moeda(total_dinheiro))

                        with col_stat2:
                            total_maquineta = sum(
                                [c['maquineta_liquida'] for c in caixas])
                            st.metric("💳 Total Maquineta",
                                      formatar_moeda(total_maquineta))

                        with col_stat3:
                            total_retiradas = sum(
                                [c['retiradas_liquidas'] for c in caixas])
                            st.metric("↗️ Total Retiradas",
                                      formatar_moeda(total_retiradas))

                        with col_stat4:
                            total_bancario = sum(
                                [float(c['conta_bancaria'] or 0) for c in caixas])
                            st.metric("🏦 Total Bancário",
                                      formatar_moeda(total_bancario))

                        df_caixa["Data"] = pd.to_datetime(df_caixa["data"])
                        df_diario = df_caixa.groupby(
                            "Data")["Total numérico"].sum().reset_index()
                        df_diario = df_diario.rename(
                            columns={"Total numérico": "Total"}
                        )
                        st.line_chart(df_diario, x="Data",
                                      y="Total", height=300)
                    else:
                        st.info(
                            "ℹ️ Nenhum caixa encontrado para o período selecionado")

            # --- RELATÓRIO DE FORNECEDORES ---
            with tab_relatorios[1]:
                st.subheader("📋 Relatório de Fornecedores")
                fornecedores = buscar_registros_paginados(
                    supabase.table('fornecedor').select('*')
                )

                if fornecedores:
                    fornecedores_completo = []
                    for forn in fornecedores:
                        historico = obter_historico_pagamentos(forn['id'])
                        forn['historico_pagamentos'] = historico
                        fornecedores_completo.append(forn)

                    df_fornecedores = pd.DataFrame(fornecedores_completo)
                    df_fornecedores["Restante"] = df_fornecedores["valor"] - \
                        df_fornecedores["valor_pago"]

                    for col in ['valor', 'valor_pago', 'Restante']:
                        df_fornecedores[col] = df_fornecedores[col].apply(
                            formatar_moeda)

                    st.dataframe(df_fornecedores[['nome', 'valor', 'valor_pago', 'Restante',
                                 'pago', 'data_pagamento']], use_container_width=True, height=400)

                    st.subheader("📊 Estatísticas de Pagamentos por Origem")
                    todas_origens = []
                    for forn in fornecedores_completo:
                        for pagamento in forn.get('historico_pagamentos', []):
                            todas_origens.append(pagamento)

                    if todas_origens:
                        df_origens = pd.DataFrame(todas_origens)
                        total_por_origem = df_origens.groupby('origem_pagamento')[
                            'valor_pago'].sum().reset_index()

                        col_orig1, col_orig2 = st.columns(2)

                        with col_orig1:
                            st.write("**💰 Total Pago por Origem:**")
                            for _, origem in total_por_origem.iterrows():
                                st.write(
                                    f"- {origem['origem_pagamento']}: {formatar_moeda(origem['valor_pago'])}")

                        with col_orig2:
                            st.bar_chart(total_por_origem.set_index(
                                'origem_pagamento'))
                    else:
                        st.info("ℹ️ Nenhum pagamento registrado com origem")
                else:
                    st.info("ℹ️ Nenhum fornecedor cadastrado")
            # --- RELATÓRIO DE INVESTIMENTOS ---
            with tab_relatorios[2]:
                st.subheader("📊 Relatório de Investimentos")
                investidores_data = buscar_registros_paginados(
                    supabase.table('investidores').select('*')
                )

                if investidores_data:
                    df_investidores = pd.DataFrame(investidores_data)
                    df_investidores["Restante"] = df_investidores["valor_investido"] - \
                        df_investidores["valor_devolvido"]
                    df_investidores["% Devolvido"] = (
                        df_investidores["valor_devolvido"] / df_investidores["valor_investido"]) * 100

                    for col in ['valor_investido', 'valor_devolvido', 'Restante']:
                        df_investidores[col] = df_investidores[col].apply(
                            formatar_moeda)

                    df_investidores["% Devolvido"] = df_investidores["% Devolvido"].round(
                        2).astype(str) + "%"

                    st.dataframe(df_investidores,
                                 use_container_width=True, height=400)

                    st.subheader("📈 Estatísticas de Investimentos")
                    col_istat1, col_istat2, col_istat3, col_istat4 = st.columns(
                        4)

                    with col_istat1:
                        total_investido = sum(
                            [i['valor_investido'] for i in investidores_data])
                        st.metric("💰 Total Investido",
                                  formatar_moeda(total_investido))

                    with col_istat2:
                        total_devolvido = sum(
                            [i['valor_devolvido'] for i in investidores_data])
                        st.metric("💵 Devolvido",
                                  formatar_moeda(total_devolvido))

                    with col_istat3:
                        total_restante = total_investido - total_devolvido
                        st.metric("⏳ A Devolver",
                                  formatar_moeda(total_restante))

                    with col_istat4:
                        percentual = (
                            total_devolvido / total_investido * 100) if total_investido > 0 else 0
                        st.metric("📊 % Devolvido", f"{percentual:.2f}%")

         # Gráfico de barras para status de devolução
                    # Verificar se a coluna existe antes de acessar
                    if "devolvido" in df_investidores.columns:
                        status_devolucao = df_investidores["devolvido"].value_counts(
                        )
                    else:
                        st.error(
                            "Coluna 'devolvido' não encontrada. Colunas disponíveis:")
                        st.write(df_investidores.columns.tolist())
                        status_devolucao = pd.Series()  # série vazia para evitar erro

                    if not status_devolucao.empty:
                        status_devolucao.index = status_devolucao.index.map(
                            {True: 'Devolvido', False: 'Pendente'})
                        st.bar_chart(status_devolucao)
                else:
                    st.info("ℹ️ Nenhum investidor cadastrado")

            # --- RELATÓRIO DE FLUXO DE CAIXA ---
            with tab_relatorios[3]:
                st.subheader("📈 Fluxo de Caixa Consolidado")
                col_periodo1, col_periodo2 = st.columns(2)
                with col_periodo1:
                    data_inicio_fluxo = st.date_input(
                        "Data início:", datetime.now().date().replace(day=1), key="data_inicio_fluxo")
                with col_periodo2:
                    data_fim_fluxo = st.date_input(
                        "Data fim:", datetime.now().date(), key="data_fim_fluxo")

                if st.button("📊 Gerar Fluxo de Caixa", key="btn_fluxo_caixa"):
                    caixas_periodo = aplicar_estornos_nos_caixas(
                        buscar_registros_paginados(
                            supabase.table('caixa').select('*')
                            .gte('data', data_inicio_fluxo.isoformat())
                            .lte('data', data_fim_fluxo.isoformat())
                        )
                    )

                    totais = calcular_totais()

                    st.subheader("💰 Situação Financeira")
                    col_fluxo1, col_fluxo2, col_fluxo3, col_fluxo4 = st.columns(
                        4)

                    with col_fluxo1:
                        st.metric("Entradas Caixa", formatar_moeda(
                            totais['total_caixa']))
                        st.metric("🏦 Conta Bancária", formatar_moeda(
                            totais['total_conta_bancaria']))

                    with col_fluxo2:
                        st.metric("Saídas (Pagas)", formatar_moeda(
                            totais['total_pago'] + totais['total_devolvido']))
                        st.metric("Obrigações Pendentes", formatar_moeda(
                            totais['total_a_pagar'] + totais['total_a_devolver']))

                    with col_fluxo3:
                        st.metric("Saldo Disponível", formatar_moeda(
                            totais['saldo_disponivel']))
                        disponivel_apos_obrigacoes = totais['saldo_disponivel'] - \
                            totais['total_a_pagar'] - \
                            totais['total_a_devolver']
                        st.metric("Saldo Final Projetado", formatar_moeda(
                            disponivel_apos_obrigacoes), delta=formatar_moeda(disponivel_apos_obrigacoes))

                    with col_fluxo4:
                        if caixas_periodo:
                            df_fluxo = pd.DataFrame(caixas_periodo)
                            df_fluxo['data'] = pd.to_datetime(df_fluxo['data'])
                            df_fluxo['total_dia'] = df_fluxo['total_liquido']
                            fluxo_medio = df_fluxo['total_dia'].mean()
                            st.metric("📊 Fluxo Médio Diário",
                                      formatar_moeda(fluxo_medio))

                            if fluxo_medio > 0 and (totais['total_a_pagar'] + totais['total_a_devolver']) > 0:
                                dias_zerar = (
                                    totais['total_a_pagar'] + totais['total_a_devolver']) / fluxo_medio
                                st.metric(
                                    "⏳ Dias para Zerar Obrigações", f"{dias_zerar:.1f}")

                    st.subheader("🔮 Projeção Financeira")
                    col_proj1, col_proj2 = st.columns(2)

                    with col_proj1:
                        st.info(f"""
                        **Situação atual:**
                        - 💰 Disponível: {formatar_moeda(totais['saldo_disponivel'])}
                        - ⏳ A pagar (fornecedores): {formatar_moeda(totais['total_a_pagar'])}
                        - 🎯 A devolver (investidores): {formatar_moeda(totais['total_a_devolver'])}
                        - 📊 Saldo final projetado: {formatar_moeda(totais['saldo_disponivel'] - totais['total_a_pagar'] - totais['total_a_devolver'])}
                        """)

                    with col_proj2:
                        st.warning(f"""
                        **Recomendações:**
                        - {'✅ Saldo positivo' if totais['saldo_disponivel'] > 0 else '⚠️ Saldo negativo'}
                        - {'✅ Obrigações cobertas' if totais['saldo_disponivel'] >= (totais['total_a_pagar'] + totais['total_a_devolver']) else '⚠️ Obrigações não cobertas'}
                        - {'✅ Fluxo saudável' if disponivel_apos_obrigacoes > 0 else '⚠️ Atenção ao fluxo'}
                        """)

                    if caixas_periodo:
                        st.subheader("📊 Composição do Fluxo")
                        composicao_data = {
                            'Categoria': ['Dinheiro', 'Maquineta', 'Bancário', 'Retiradas'],
                            'Valor': [
                                sum([c['dinheiro_liquido'] for c in caixas_periodo]),
                                sum([c['maquineta_liquida'] for c in caixas_periodo]),
                                sum([c['conta_bancaria']
                                    or 0 for c in caixas_periodo]),
                                sum([c['retiradas_liquidas'] for c in caixas_periodo]) * -1
                            ]
                        }
                        df_composicao = pd.DataFrame(composicao_data)
                        st.bar_chart(df_composicao.set_index('Categoria'))

            # --- RELATÓRIO DE ESTOQUE ---
            with tab_relatorios[4]:
                st.subheader("📦 Relatório de Estoque por Caixa")
                modo_visualizacao = st.radio("Modo de visualização:", [
                                             "Por Caixa", "Por Produto", "Por Data"], horizontal=True, key="modo_estoque")

                if modo_visualizacao == "Por Caixa":
                    st.write("### 📊 Estoque Organizado por Caixa")
                    caixas_com_estoque = buscar_caixas_com_estoque()

                    if caixas_com_estoque:
                        for caixa in caixas_com_estoque:
                            with st.expander(f"📦 Caixa {caixa['data']} - {caixa['nome_funcionario']} - {caixa['total_itens']} itens"):
                                col_caixa1, col_caixa2, col_caixa3 = st.columns([
                                                                                2, 1, 1])

                                with col_caixa1:
                                    st.write(f"**Data:** {caixa['data']}")
                                    st.write(
                                        f"**Funcionária:** {caixa['nome_funcionario']}")
                                    st.write(
                                        f"**Total de itens:** {caixa['total_itens']}")
                                    st.write(
                                        f"**Horário:** {caixa['hora_abertura']} - {caixa['hora_fechamento']}")

                                with col_caixa2:
                                    total_caixa = caixa['total_liquido']
                                    st.metric("💰 Total Caixa",
                                              formatar_moeda(total_caixa))

                                with col_caixa3:
                                    st.metric(
                                        "📦 Itens/Venda", f"R$ {total_caixa/caixa['total_itens']:.2f}" if caixa['total_itens'] > 0 else "N/A")

                                st.write("**📋 Itens do Estoque:**")
                                df_estoque = pd.DataFrame(
                                    caixa['itens_estoque'])
                                st.dataframe(df_estoque[['produto', 'quantidade', 'responsavel']],
                                             use_container_width=True, height=200)

                                if len(caixa['itens_estoque']) > 1:
                                    st.write("**📊 Distribuição de Produtos:**")
                                    df_produtos = pd.DataFrame(
                                        caixa['itens_estoque'])
                                    df_agrupado = df_produtos.groupby(
                                        'produto')['quantidade'].sum().reset_index()
                                    st.bar_chart(
                                        df_agrupado.set_index('produto'))
                    else:
                        st.info("ℹ️ Nenhum caixa com estoque registrado")

                elif modo_visualizacao == "Por Produto":
                    st.write("### 📊 Estoque Agrupado por Produto")
                    estoque_data = buscar_registros_paginados(supabase.table('estoque').select(
                        'produto, quantidade, data, caixa_id'))

                    if estoque_data:
                        df_estoque = pd.DataFrame(estoque_data)
                        df_agrupado = df_estoque.groupby('produto').agg(
                            {'quantidade': 'sum', 'data': 'count'}).reset_index()
                        df_agrupado.columns = [
                            'Produto', 'Quantidade Total', 'Nº de Registros']

                        st.dataframe(
                            df_agrupado, use_container_width=True, height=300)
                        st.bar_chart(df_agrupado.set_index(
                            'Produto')['Quantidade Total'])
                    else:
                        st.info("ℹ️ Nenhum produto em estoque")

                else:
                    st.write("### 📊 Estoque por Data")
                    datas_estoque = buscar_registros_paginados(supabase.table('estoque').select(
                        'data, produto, quantidade'))

                    if datas_estoque:
                        df_datas = pd.DataFrame(datas_estoque)
                        df_agrupado = df_datas.groupby('data').agg(
                            {'quantidade': 'sum', 'produto': 'count'}).reset_index()
                        df_agrupado.columns = [
                            'Data', 'Total Itens', 'Tipos de Produtos']

                        col_data1, col_data2 = st.columns(2)

                        with col_data1:
                            st.dataframe(
                                df_agrupado, use_container_width=True, height=300)

                        with col_data2:
                            st.line_chart(df_agrupado.set_index(
                                'Data')['Total Itens'])
                    else:
                        st.info("ℹ️ Nenhum registro de estoque por data")

                st.divider()
                st.subheader("📈 Estatísticas Gerais de Estoque")
                estoque_geral = buscar_registros_paginados(supabase.table('estoque').select(
                    'quantidade, produto, data, caixa_id'))

                if estoque_geral:
                    df_geral = pd.DataFrame(estoque_geral)

                    col_stat1, col_stat2, col_stat3, col_stat4 = st.columns(4)

                    with col_stat1:
                        total_itens = df_geral['quantidade'].sum()
                        st.metric("📦 Total de Itens", total_itens)

                    with col_stat2:
                        tipos_produtos = df_geral['produto'].nunique()
                        st.metric("🏷️ Tipos de Produtos", tipos_produtos)

                    with col_stat3:
                        dias_registrados = df_geral['data'].nunique()
                        st.metric("📅 Dias com Registro", dias_registrados)

                    with col_stat4:
                        caixas_com_estoque = df_geral['caixa_id'].nunique()
                        st.metric("💰 Caixas com Estoque", caixas_com_estoque)

            # --- RELATÓRIO BANCÁRIO ---
            with tab_relatorios[5]:
                st.subheader("📊 Relatório de Conta Bancária")
                col_periodo1, col_periodo2 = st.columns(2)
                with col_periodo1:
                    data_inicio = st.date_input("Data início:", datetime.now(
                    ).date().replace(day=1), key="data_inicio_bancario")
                with col_periodo2:
                    data_fim = st.date_input(
                        "Data fim:", datetime.now().date(), key="data_fim_bancario")

                if st.button("📈 Gerar Relatório Bancário", key="btn_relatorio_bancario"):
                    caixas_periodo = aplicar_estornos_nos_caixas(
                        buscar_registros_paginados(
                            supabase.table('caixa').select('*')
                            .gte('data', data_inicio.isoformat())
                            .lte('data', data_fim.isoformat())
                        )
                    )

                    if caixas_periodo:
                        df_bancario = pd.DataFrame(caixas_periodo)
                        df_bancario['data'] = pd.to_datetime(
                            df_bancario['data'])
                        df_agrupado = df_bancario.groupby('data').agg({
                            'conta_bancaria': 'sum',
                            'dinheiro_liquido': 'sum',
                            'maquineta_liquida': 'sum',
                            'retiradas_liquidas': 'sum'
                        }).reset_index()

                        total_bancario = df_agrupado['conta_bancaria'].sum()
                        total_dinheiro = df_agrupado['dinheiro_liquido'].sum()
                        total_maquineta = df_agrupado['maquineta_liquida'].sum()
                        total_retiradas = df_agrupado['retiradas_liquidas'].sum()
                        total_liquido = total_bancario + total_dinheiro + \
                            total_maquineta - total_retiradas

                        st.subheader("📈 Métricas do Período")
                        col_metric1, col_metric2, col_metric3, col_metric4 = st.columns(
                            4)
                        with col_metric1:
                            st.metric("🏦 Total Bancário",
                                      formatar_moeda(total_bancario))
                        with col_metric2:
                            st.metric("💵 Total Dinheiro",
                                      formatar_moeda(total_dinheiro))
                        with col_metric3:
                            st.metric("💳 Total Maquineta",
                                      formatar_moeda(total_maquineta))
                        with col_metric4:
                            st.metric("💰 Total Líquido",
                                      formatar_moeda(total_liquido))

                        st.subheader("📊 Evolução da Conta Bancária")
                        st.line_chart(df_agrupado.set_index(
                            'data')['conta_bancaria'])

                        st.subheader("📈 Análise de Tendência")
                        if len(df_agrupado) > 1:
                            df_agrupado['variação'] = df_agrupado['conta_bancaria'].pct_change() * 100
                        else:
                            df_agrupado['variação'] = None

                        df_agrupado['variação'] = df_agrupado['variação'].apply(
                            lambda valor: f"{valor:.2f}%" if pd.notna(valor) else "—"
                        )
                        st.subheader("📋 Detalhes por Data")
                        for col in ['conta_bancaria', 'dinheiro_liquido', 'maquineta_liquida', 'retiradas_liquidas']:
                            df_agrupado[col] = df_agrupado[col].apply(formatar_moeda)

                        st.dataframe(
                            df_agrupado, use_container_width=True, height=300)

                        if len(df_agrupado) > 1:
                            col_tend1, col_tend2 = st.columns(2)

                            with col_tend1:
                                media_diaria = df_bancario['conta_bancaria'].mean(
                                )
                                st.metric("📊 Média Diária",
                                          formatar_moeda(media_diaria))

                            with col_tend2:
                                maior_valor = df_bancario['conta_bancaria'].max(
                                )
                                st.metric("🚀 Maior Valor",
                                          formatar_moeda(maior_valor))

                            st.info("""
                            **💡 Recomendações:**
                            - Mantenha registros diários consistentes
                            - Compare com períodos anteriores
                            - Estabeleça metas de crescimento
                            """)
                        else:
                            st.info(
                                "ℹ️ Dados insuficientes para análise de tendência")
                    else:
                        st.info(
                            "Nenhum dado encontrado para o período selecionado.")
        # --- ABA ESTORNOS ---
        with abas_admin[4]:
            st.subheader("🔄 Sistema de Estornos")

            st.warning("""
            **⚠️ USE COM CAUTELA!**
            Esta funcionalidade deve ser utilizada apenas para corrigir lançamentos incorretos.
            Cada estorno fica registrado no histórico para auditoria.
            """)

            # Selecionar caixa para estorno
            caixas = aplicar_estornos_nos_caixas(
                buscar_registros_paginados(
                    supabase.table('caixa').select('*')
                    .order('data', desc=True).order('hora_abertura', desc=True)
                )
            )

            if caixas:
                opcoes_caixas = [
                    f"{c['data']} - {c['nome_funcionario']} - R$ {(c['dinheiro'] or 0) + (c['maquineta'] or 0):.2f}" for c in caixas]
                caixa_selecionado = st.selectbox(
                    "Selecione o caixa para estorno:",
                    opcoes_caixas,
                    key="select_caixa_estorno"
                )

                idx = None
                for i, caixa in enumerate(caixas):
                    if f"{caixa['data']} - {caixa['nome_funcionario']} - R$ {(caixa['dinheiro'] or 0) + (caixa['maquineta'] or 0):.2f}" == caixa_selecionado:
                        idx = caixa['id']
                        caixa_dados = caixa
                        break

                if idx:
                    st.write("---")
                    st.write("### 📝 Registrar Estorno")

                    col_est1, col_est2 = st.columns(2)

                    with col_est1:
                        tipo_estorno = st.selectbox(
                            "Tipo de lançamento a estornar:",
                            ["dinheiro", "maquineta", "retiradas"],
                            key="tipo_estorno"
                        )

                        valor_original = float(caixa_dados[tipo_estorno] or 0)
                        estornos_existentes = buscar_estornos_caixa(idx)
                        total_ja_estornado = sum(
                            float(item['valor_estorno'] or 0)
                            for item in estornos_existentes
                            if item['tipo_lancamento'] == tipo_estorno
                        )
                        valor_atual = max(0.0, valor_original - total_ja_estornado)
                        st.write(
                            f"**Valor ainda disponível para estorno em {tipo_estorno}:** {formatar_moeda(valor_atual)}")

                        valor_estorno = st.number_input(
                            "Valor a estornar:",
                            min_value=0.0,
                            max_value=float(valor_atual),
                            value=0.0,
                            format="%.2f",
                            key=f"valor_estorno_{idx}_{tipo_estorno}"
                        )

                    with col_est2:
                        motivo_estorno = st.text_area(
                            "Motivo do estorno:",
                            placeholder="Ex: Lançamento duplicado, valor digitado incorretamente...",
                            height=100,
                            key="motivo_estorno"
                        )

                        if valor_estorno > 0:
                            novo_valor = valor_atual - valor_estorno
                            st.metric("💰 Valor após estorno",
                                      formatar_moeda(novo_valor))
                            st.metric("📉 Valor estornado",
                                      formatar_moeda(-valor_estorno))

                    if st.button("🔄 Registrar Estorno", type="secondary", key="btn_registrar_estorno"):
                        if valor_estorno > 0 and motivo_estorno.strip():
                            sucesso, mensagem = registrar_estorno_caixa(
                                idx, valor_estorno, motivo_estorno, tipo_estorno
                            )
                            if sucesso:
                                st.success(f"✅ {mensagem}")
                                time.sleep(2)
                                st.rerun()
                            else:
                                st.error(f"❌ {mensagem}")
                        else:
                            st.error("❌ Preencha todos os campos corretamente")

                    st.write("---")
                    st.write("### 📋 Histórico de Estornos")

                    estornos = buscar_estornos_caixa(idx)
                    if estornos:
                        for estorno in estornos:
                            with st.expander(f"{estorno['data_estorno']} - {formatar_moeda(estorno['valor_estorno'])} - {estorno['tipo_lancamento']}"):
                                st.write(f"**Motivo:** {estorno['motivo']}")
                                st.write(
                                    f"**Valor:** {formatar_moeda(estorno['valor_estorno'])}")
                                st.write(
                                    f"**Tipo:** {estorno['tipo_lancamento']}")
                                st.write(
                                    f"**Data/Hora:** {estorno['data_estorno']} {estorno['hora_estorno']}")
                    else:
                        st.info("ℹ️ Nenhum estorno registrado para este caixa")

            else:
                st.info("ℹ️ Nenhum caixa encontrado para realizar estornos")

# --- ABA SUPORTE ---
with abas_principais[2]:
    st.header("🆘 Suporte e Ajuda")
    tab_suporte = st.tabs(
        ["📞 Contatos", "📚 Tutoriais", "❓ FAQ", "🐛 Reportar Bug"])

    with tab_suporte[0]:
        col_contato1, col_contato2 = st.columns(2)

        with col_contato1:
            st.subheader("📞 Contato de Suporte")
            st.info("""
            **Thalita Amorim**  
            📧 thalita.muniz.amorim@gmail.com  
            📞 (98) 98110-4216  
            🕐 Horário: 9h às 17h (Segunda a Sexta)
            """)

            if st.button("📧 Copiar Email", key="btn_email"):
                st.success("Email thalita.muniz.amorim@gmail.com copiado!")

            if st.button("📱 Copiar Telefone", key="btn_ligar"):
                st.success("Número (98) 98110-4216 copiado!")

        with col_contato2:
            st.subheader("🚨 Suporte Emergencial")
            st.warning("""
            **Para problemas urgentes durante o evento:**
            - 📞 Ligação prioritária
            - 📱 WhatsApp com resposta rápida
            - 🆘 Plantão para emergências
            - ⏰ Plantão 24h para críticas
            """)

            st.error("""
            **⛔ Problemas Críticos:**
            - Sistema fora do ar
            - Perda de dados
            - Erros graves de cálculo
            """)

    with tab_suporte[1]:
        st.subheader("📚 Tutoriais e Guias Passo a Passo")
        col_tutorial1, col_tutorial2 = st.columns(2)

        with col_tutorial1:
            with st.expander("📋 Como Abrir e Fechar Caixa", expanded=True):
                st.write("""
                **🔹 ABRIR CAIXA:**
                1. Vá para a aba 'Caixa'
                2. Seu nome é preenchido automaticamente a partir do perfil autenticado
                3. Clique em 'Abrir Caixa'
                4. O sistema registra automaticamente data e hora
                
                **🔹 FECHAR CAIXA:**
                1. Preencha os valores ao final do dia:
                   - 💵 Valor em dinheiro
                   - 💳 Valor na maquineta  
                   - ↗️ Retiradas do caixa
                2. Adicione observações se necessário
                3. Clique em 'Fechar Caixa'
                4. Confirme os valores antes de finalizar
                
                **⚠️ IMPORTANTE:** Só é possível fechar caixas abertos no mesmo dia
                """)

            with st.expander("📦 Controle de Estoque"):
                st.write("""
                **🔹 ADICIONAR PRODUTO:**
                1. Digite o nome do produto
                2. Informe la quantidade
                3. Clique em 'Adicionar ao Estoque'
                
                **🔹 EDITAR ESTOQUE:**
                1. Acesse a seção de estoque com sua conta autenticada
                2. Expanda o item desejado
                3. Ajuste a quantidade
                4. Clique em 'Atualizar'
                
                **👀 MONITORAMENTO:**
                - Visualize o estoque atual no painel direito
                - Acompanhe por responsável
                - Verifique histórico por data
                """)

        with col_tutorial2:
            with st.expander("👤 Área Administrativa"):
                st.write("""
                **🔹 ACESSO ADMIN:**
                - Cada pessoa entra com sua própria conta criada no Supabase Auth
                - O papel `admin` ou `operador` é atribuído no perfil `app_perfis`
                - Não configure senhas em Streamlit Secrets nem compartilhe credenciais
                
                **🔹 RELATÓRIOS COMPLETOS:**
                1. Acesse a aba 'Admin'
                2. Entre com a conta Supabase Auth que possui perfil `admin`
                3. Navegue pelas abas de relatórios:
                   - 🏦 Bancário
                   - 🎯 Investimentos  
                   - 📋 Fornecedores
                   - 📊 Relatórios
                   - 🔄 Estornos
                
                **🔹 EXPORTAR DADOS:**
                - Use o menu lateral para exportar
                - Escolha entre CSV ou Excel
                - Selecione a tabela desejada
                """)

            with st.expander("📊 Como Gerar Relatórios"):
                st.write("""
                **🔹 RELATÓRIOS DETALHADOS:**
                1. Acesse 'Admin' → 'Relatórios'
                2. Selecione o tipo de relatório:
                   - Caixa: Controle diário de entradas/saídas
                   - Fornecedores: Contas a pagar
                   - Investimentos: Devoluções e saldos
                   - Fluxo de Caixa: Visão consolidada
                   - Estoque: Controle de produtos
                   - Bancário: Movimentação financeira
                
                **🔹 FILTROS POR PERÍODO:**
                - Selecione datas inicial e final
                - Aplique filtros específicos
                - Visualize gráficos e estatísticas
                
                **📈 DICAS:**
                - Use períodos mensais para análise
                - Compare com meses anteriores
                - Exporte dados para planilhas
                """)

    with tab_suporte[2]:
        st.subheader("❓ Perguntas Frequentes")
        faq_items = [
            {"pergunta": "Digitei um valor errado no caixa, e agora?",
                "resposta": "A edição de caixas existentes é restrita ao administrador. Solicite a correção ao responsável pelo sistema."},
            {"pergunta": "Registrei a quantidade errada no estoque?",
                "resposta": "Acesse a seção de estoque com sua conta autenticada e ajuste as quantidades dos itens permitidos."},
            {"pergunta": "Posso editar caixas de outros dias?",
                "resposta": "Somente o administrador pode editar caixas existentes, inclusive os de outros dias."},
            {"pergunta": "Como visualizar relatórios completos?",
                "resposta": "Acesse a área Admin → Relatórios para uma visão detalhada de todos os dados."},
            {"pergunta": "Esqueci minhas credenciais administrativas?",
                "resposta": "Solicite ao administrador que redefina sua senha pelo Supabase Auth. Não compartilhe sua senha com o suporte."},
            {"pergunta": "Como fechar o caixa corretamente?",
                "resposta": "Preencha todos os valores (dinheiro, maquineta, retiradas) e confirme antes de finalizar."},
            {"pergunta": "O que fazer se o sistema travar?",
                "resposta": "Recarregue a página e verifique se os dados foram salvos. Em caso de perda, contate o suporte."}
        ]

        for faq in faq_items:
            with st.expander(f"❔ {faq['pergunta']}"):
                st.write(f"**✅ Resposta:** {faq['resposta']}")

    with tab_suporte[3]:
        st.subheader("🐛 Reportar Problema")
        col_bug1, col_bug2 = st.columns(2)

        with col_bug1:
            st.write("**Descreva o problema detalhadamente:**")
            problema = st.text_area(
                "Descrição:", placeholder="Ex: Ao tentar editar o caixa, o sistema apresentou erro...\n\nPassos para reproduzir:\n1. ...\n2. ...\n3. ...", height=150, key="problema_desc")
            tipo_problema = st.selectbox("Tipo de problema:", [
                                         "Selecione...", "Erro no sistema", "Dúvida funcional", "Melhoria", "Outro"], key="tipo_problema")

        with col_bug2:
            st.write("**Seus dados para contato:**")
            contato_nome = st.text_input("Seu nome:", key="contato_nome")
            contato_email = st.text_input("Seu e-mail:", key="contato_email")
            contato_telefone = st.text_input(
                "Seu telefone:", key="contato_telefone")
            urgencia = st.slider("Nível de urgência:", 1, 5, 3,
                                 help="1 = Pouco urgente, 5 = Muito urgente", key="urgencia")

        if st.button("📨 Enviar Relatório de Problema", type="primary", key="btn_report_bug"):
            if problema and contato_email and tipo_problema != "Selecione...":
                st.warning(
                    "O relatório ainda não foi enviado. Esta versão apenas prepara o resumo; "
                    "copie as informações abaixo e encaminhe ao suporte.")
                st.info(f"""
                **📋 Resumo do Report:**
                - **Tipo:** {tipo_problema}
                - **Urgência:** {urgencia}/5
                - **Contato:** {contato_nome} | {contato_email} | {contato_telefone}
                - **Descrição:** {problema[:100]}...
                """)
                st.session_state.problema_desc = ""
                st.session_state.contato_nome = ""
                st.session_state.contato_email = ""
                st.session_state.contato_telefone = ""
            else:
                st.error("❌ Preencha todos os campos obrigatórios.")

# --- RODAPÉ ---
st.divider()
footer_col1, footer_col2, footer_col3 = st.columns(3)

with footer_col1:
    st.caption("**Sistema EventoCaixa**")
    st.caption("Desenvolvido para gerenciamento de eventos")

with footer_col2:
    st.caption("**Suporte**")
    st.caption("📧 thalita.muniz.amorim@gmail.com")
    st.caption("📞 (98) 98110-4216")

with footer_col3:
    st.caption("**Versão**")
    st.caption("2.0 - Agosto 2025")
    st.caption("Última atualização: " +
               obter_horario_brasilia().strftime("%d/%m/%Y %H:%M"))

# --- BOTÕES DE AÇÃO RÁPIDA ---
if st.session_state.auth_role == "admin":
    st.sidebar.write("---")
    st.sidebar.subheader("⚡ Ações Rápidas")

    if st.sidebar.button("🔄 Atualizar Dados", key="btn_refresh"):
        st.rerun()

    if st.sidebar.button("📊 Ver Dashboard", key="btn_dashboard"):
        st.success("Navegando para o Dashboard...")

    if st.sidebar.button("📋 Relatório Hoje", key="btn_report_today"):
        data_hoje = obter_horario_brasilia().date().isoformat()
        caixas_hoje = aplicar_estornos_nos_caixas(
            buscar_registros_paginados(
                supabase.table('caixa').select('*').eq('data', data_hoje)
            )
        )

        if caixas_hoje:
            total_hoje = sum(c['total_liquido'] for c in caixas_hoje)
            st.sidebar.success(f"💰 Total hoje: {formatar_moeda(total_hoje)}")
        else:
            st.sidebar.info("ℹ️ Nenhum caixa hoje")

# --- ESTILOS CSS ---
st.markdown("""
<style>
.stDataFrame {font-size: 14px;}
.stButton > button {
    border-radius: 8px; border: 1px solid #ccc; padding: 10px 20px; font-weight: 500;
}
.stButton > button:hover {border-color: #007bff; background-color: #f8f9fa;}
.stTabs [data-baseweb="tab-list"] {gap: 8px;}
.stTabs [data-baseweb="tab"] {
    height: 50px; white-space: pre-wrap; background-color: #f8f9fa;
    border-radius: 8px 8px 0px 0px; gap: 8px; padding: 10px 16px;
}
.stTabs [aria-selected="true"] {background-color: #007bff; color: white;}
[data-testid="stMetric"] {
    background-color: #f8f9fa; padding: 15px; border-radius: 10px; border: 1px solid #e9ecef;
}
[data-testid="stMetricValue"] {font-size: 1.5rem; font-weight: bold;}
[data-testid="stMetricLabel"] {font-size: 1rem; color: #6c757d;}
</style>
""", unsafe_allow_html=True)

# --- BOTÃO VOLTAR AO TOPO ---
if st.button("⬆️ Voltar ao Topo", key="btn_top"):
    st.write("""
    <script>window.scrollTo(0, 0);</script>
    """, unsafe_allow_html=True)

