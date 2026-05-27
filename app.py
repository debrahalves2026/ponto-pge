import streamlit as st
from streamlit_autorefresh import st_autorefresh
from datetime import datetime, timedelta, date
import pandas as pd
import calendar
import holidays
from database import conectar, criar_tabela

# st_autorefresh(interval=60000, key="relogio")

if "db_iniciado" not in st.session_state:
    criar_tabela()
    st.session_state.db_iniciado = True

conn = conectar()
cursor = conn.cursor()


# =========================
# FUNÇÕES BÁSICAS
# =========================

def registrar(nome, tipo):
    agora = datetime.now()
    data = agora.strftime("%Y-%m-%d")
    hora = agora.strftime("%H:%M:%S")

    cursor.execute("""
    INSERT INTO registros (nome, data, hora, tipo, status, observacao)
    VALUES (?, ?, ?, ?, ?, ?)
    """, (nome, data, hora, tipo, "Normal", ""))

    conn.commit()

    if tipo == "Saída":
        verificar_ocorrencia_carga(st.session_state["cpf"])

    st.success(f"{tipo} registrada às {hora}")
    st.rerun()


def buscar_pontos_do_dia(nome):
    data_hoje = datetime.now().strftime("%Y-%m-%d")

    cursor.execute("""
    SELECT tipo, hora FROM registros
    WHERE nome = ? AND data = ?
    ORDER BY id
    """, (nome, data_hoje))

    return cursor.fetchall()


def buscar_pontos_por_data(nome, data_busca):
    cursor.execute("""
    SELECT tipo, hora FROM registros
    WHERE nome = ? AND data = ?
    ORDER BY id
    """, (nome, data_busca))

    return cursor.fetchall()


def proximo_ponto(pontos):
    sequencia = ["Entrada", "Saída Almoço", "Retorno Almoço", "Saída"]
    tipos = [p[0] for p in pontos]

    for ponto in sequencia:
        if ponto not in tipos:
            return ponto

    return None


def calcular_carga_horaria(pontos):
    horarios = {tipo: hora for tipo, hora in pontos}

    if "Entrada" not in horarios:
        return timedelta()

    entrada = datetime.strptime(horarios["Entrada"], "%H:%M:%S")
    total = timedelta()

    if "Saída Almoço" in horarios:
        saida_almoco = datetime.strptime(horarios["Saída Almoço"], "%H:%M:%S")
        total += saida_almoco - entrada

    if "Retorno Almoço" in horarios and "Saída" in horarios:
        retorno = datetime.strptime(horarios["Retorno Almoço"], "%H:%M:%S")
        saida = datetime.strptime(horarios["Saída"], "%H:%M:%S")
        total += saida - retorno

    return total


def formatar_timedelta(td):
    total_segundos = int(td.total_seconds())
    horas = total_segundos // 3600
    minutos = (total_segundos % 3600) // 60
    segundos = total_segundos % 60
    return f"{horas:02d}:{minutos:02d}:{segundos:02d}"


def nome_completo_session():
    return f"{st.session_state['nome']} {st.session_state['sobrenome']}".strip()


def buscar_usuario_por_cpf(cpf):
    cursor.execute("""
    SELECT usuario, nome, sobrenome, cpf, funcao, data_nascimento
    FROM usuarios
    WHERE cpf = ?
    """, (cpf,))

    return cursor.fetchone()


def buscar_escala_por_cpf(cpf):
    cursor.execute("""
    SELECT entrada, saida_almoco, retorno_almoco, saida, carga_diaria
    FROM escalas
    WHERE cpf = ?
    """, (cpf,))

    return cursor.fetchone()


def verificar_ocorrencia_carga(cpf):
    usuario = buscar_usuario_por_cpf(cpf)

    if not usuario:
        return

    _, nome, sobrenome, cpf, _, _ = usuario
    nome_completo = f"{nome} {sobrenome}".strip()
    data_hoje = datetime.now().strftime("%Y-%m-%d")

    escala = buscar_escala_por_cpf(cpf)

    if not escala:
        return

    carga_diaria = int(escala[4])
    carga_necessaria = timedelta(hours=carga_diaria)

    pontos = buscar_pontos_por_data(nome_completo, data_hoje)
    carga_feita = calcular_carga_horaria(pontos)

    if carga_feita < carga_necessaria:
        detalhe = (
            f"Carga incompleta em {data_hoje}. "
            f"Necessário: {carga_diaria}:00:00 | "
            f"Feito: {formatar_timedelta(carga_feita)}"
        )

        cursor.execute("""
        SELECT id FROM ocorrencias
        WHERE cpf = ? AND data = ? AND tipo_erro = ?
        """, (cpf, data_hoje, "Carga horária incompleta"))

        ja_existe = cursor.fetchone()

        if not ja_existe:
            cursor.execute("""
            INSERT INTO ocorrencias
            (cpf, nome, data, tipo_erro, detalhe, status)
            VALUES (?, ?, ?, ?, ?, ?)
            """, (
                cpf,
                nome_completo,
                data_hoje,
                "Carga horária incompleta",
                detalhe,
                "Aberta"
            ))

            conn.commit()


# =========================
# CALENDÁRIO
# =========================

def mostrar_calendario():
    hoje = date.today()

    st.subheader("📅 Calendário")

    meses = {
        1: "Janeiro", 2: "Fevereiro", 3: "Março", 4: "Abril",
        5: "Maio", 6: "Junho", 7: "Julho", 8: "Agosto",
        9: "Setembro", 10: "Outubro", 11: "Novembro", 12: "Dezembro"
    }

    col_mes, col_ano = st.columns(2)

    with col_mes:
        mes = st.selectbox(
            "Mês",
            options=list(meses.keys()),
            format_func=lambda x: meses[x],
            index=hoje.month - 1
        )

    with col_ano:
        ano = st.number_input("Ano", min_value=2020, max_value=2100, value=hoje.year)

    feriados_br = holidays.Brazil(years=int(ano))

    st.markdown(f"### {meses[mes]} / {ano}")

    cal = calendar.Calendar(firstweekday=6)
    semanas = cal.monthdayscalendar(int(ano), int(mes))
    dias_semana = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"]

    tabela = []

    for semana in semanas:
        linha = []
        for dia in semana:
            if dia == 0:
                linha.append("")
            else:
                data_dia = date(int(ano), int(mes), dia)

                if data_dia in feriados_br:
                    linha.append(f"🎉 {dia}")
                elif data_dia == hoje:
                    linha.append(f"📌 {dia}")
                else:
                    linha.append(str(dia))

        tabela.append(linha)

    st.table(pd.DataFrame(tabela, columns=dias_semana))

    st.markdown("### 🎉 Feriados do mês")

    feriados_mes = {
        data_feriado: nome_feriado
        for data_feriado, nome_feriado in feriados_br.items()
        if data_feriado.month == mes
    }

    if feriados_mes:
        for data_feriado, nome_feriado in sorted(feriados_mes.items()):
            st.success(f"{data_feriado.strftime('%d/%m/%Y')} - {nome_feriado}")
    else:
        st.info("Nenhum feriado nacional neste mês.")


# =========================
# LOGIN
# =========================

def tela_login():
    st.title("🔐 Login - Ponto Eletrônico")

    aba_login, aba_esqueci = st.tabs(["Entrar", "Esqueci minha senha"])

    with aba_login:
        usuario = st.text_input("Usuário")
        senha = st.text_input("Senha", type="password")

        if st.button("Entrar"):
            usuario = usuario.lower().strip()

            cursor.execute("""
            SELECT usuario, senha, tipo, nome, sobrenome, cpf, funcao, primeiro_acesso
            FROM usuarios
            WHERE usuario = ?
            """, (usuario,))

            dados = cursor.fetchone()

            if dados and senha == dados[1]:
                st.session_state["logado"] = True
                st.session_state["usuario"] = dados[0]
                st.session_state["tipo"] = dados[2]
                st.session_state["nome"] = dados[3]
                st.session_state["sobrenome"] = dados[4]
                st.session_state["cpf"] = dados[5]
                st.session_state["funcao"] = dados[6]
                st.session_state["primeiro_acesso"] = dados[7]
                st.success("Login realizado com sucesso!")
                st.rerun()
            else:
                st.error("Usuário ou senha incorretos.")

    with aba_esqueci:
        st.subheader("Recuperar senha")

        etapa = st.session_state.get("etapa_recuperacao", 1)

        if etapa == 1:
            st.info("Digite o CPF sem pontos e sem traços. Exemplo: 12345678900")
            cpf = st.text_input("Confirmar CPF")

            if st.button("Validar CPF"):
                cursor.execute("SELECT cpf FROM usuarios WHERE cpf = ?", (cpf,))
                dados = cursor.fetchone()

                if dados:
                    st.session_state["cpf_recuperacao"] = cpf
                    st.session_state["etapa_recuperacao"] = 2
                    st.success("CPF encontrado.")
                    st.rerun()
                else:
                    st.error("CPF não encontrado.")

        elif etapa == 2:
            st.info("Digite a data de nascimento com barras. Exemplo: 12/07/2001")
            data_nasc = st.text_input("Data de nascimento")

            if st.button("Validar data"):
                cursor.execute("""
                SELECT data_nascimento FROM usuarios
                WHERE cpf = ?
                """, (st.session_state["cpf_recuperacao"],))

                dados = cursor.fetchone()

                if dados and data_nasc == dados[0]:
                    st.session_state["etapa_recuperacao"] = 3
                    st.success("Data confirmada.")
                    st.rerun()
                else:
                    st.error("Data de nascimento incorreta.")

        elif etapa == 3:
            nova_senha = st.text_input("Nova senha", type="password")
            confirmar_senha = st.text_input("Confirmar nova senha", type="password")

            if st.button("Salvar nova senha"):
                if nova_senha != confirmar_senha:
                    st.error("As senhas não são iguais.")
                elif len(nova_senha) < 6:
                    st.error("A senha precisa ter pelo menos 6 caracteres.")
                else:
                    cursor.execute("""
                    UPDATE usuarios
                    SET senha = ?, primeiro_acesso = 0
                    WHERE cpf = ?
                    """, (nova_senha, st.session_state["cpf_recuperacao"]))

                    conn.commit()

                    st.session_state.pop("etapa_recuperacao", None)
                    st.session_state.pop("cpf_recuperacao", None)

                    st.success("Senha alterada com sucesso! Agora faça login.")


def trocar_senha_primeiro_acesso():
    st.title("🔑 Alterar senha")

    st.warning("Você está usando a senha padrão. Crie uma nova senha para continuar.")

    nova_senha = st.text_input("Nova senha", type="password")
    confirmar_senha = st.text_input("Confirmar nova senha", type="password")

    if st.button("Salvar nova senha"):
        if nova_senha != confirmar_senha:
            st.error("As senhas não são iguais.")
        elif len(nova_senha) < 6:
            st.error("A senha precisa ter pelo menos 6 caracteres.")
        else:
            cursor.execute("""
            UPDATE usuarios
            SET senha = ?, primeiro_acesso = 0
            WHERE usuario = ?
            """, (nova_senha, st.session_state["usuario"]))

            conn.commit()
            st.session_state["primeiro_acesso"] = 0
            st.success("Senha alterada com sucesso!")
            st.rerun()


# =========================
# COLABORADOR
# =========================

def solicitar_ajuste_ponto():
    aba_solicitar, aba_solicitados = st.tabs([
        "Solicitar ajuste",
        "Ajustes solicitados"
    ])

    with aba_solicitar:
        st.subheader("Solicitar ajuste de ponto")

        st.info("Use essa opção caso tenha esquecido ou batido algum ponto errado.")

        data_ajuste = st.date_input("Data do ponto")
        tipo_ponto = st.selectbox(
            "Tipo de ponto",
            ["Entrada", "Saída Almoço", "Retorno Almoço", "Saída"]
        )
        horario_correto = st.text_input("Horário correto. Exemplo: 08:00")
        motivo = st.text_area("Motivo do ajuste")

        if st.button("Enviar solicitação de ajuste"):
            if not horario_correto or not motivo:
                st.error("Preencha o horário correto e o motivo.")
            else:
                cursor.execute("""
                INSERT INTO ajustes_ponto
                (usuario, nome, sobrenome, cpf, data_ajuste, tipo_ponto, horario_correto, motivo, status, resposta_gestor)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    st.session_state["usuario"],
                    st.session_state["nome"],
                    st.session_state["sobrenome"],
                    st.session_state["cpf"],
                    str(data_ajuste),
                    tipo_ponto,
                    horario_correto,
                    motivo,
                    "Pendente",
                    ""
                ))

                conn.commit()
                st.success("Solicitação enviada para o gestor.")
                st.rerun()

    with aba_solicitados:
        st.subheader("Meus ajustes solicitados")

        df_meus_ajustes = pd.read_sql_query("""
        SELECT 
            data_ajuste AS 'Data',
            tipo_ponto AS 'Tipo de ponto',
            horario_correto AS 'Horário correto',
            motivo AS 'Motivo enviado',
            status AS 'Status',
            resposta_gestor AS 'Resposta do gestor'
        FROM ajustes_ponto
        WHERE cpf = ?
        ORDER BY id DESC
        """, conn, params=(st.session_state["cpf"],))

        if df_meus_ajustes.empty:
            st.info("Você ainda não solicitou nenhum ajuste.")
        else:
            st.dataframe(df_meus_ajustes)


def tela_colaborador():
    st.title("📌 Ponto Eletrônico")

    nome_completo = nome_completo_session()
    cpf = st.session_state["cpf"]

    st.sidebar.success(f"Logado como: {nome_completo}")
    st.sidebar.info(f"CPF: {cpf}")
    st.sidebar.info(f"Função: {st.session_state['funcao']}")

    if st.sidebar.button("Sair"):
        st.session_state.clear()
        st.rerun()

    aba_ponto, aba_ajuste = st.tabs(["Registrar ponto", "Ajuste de ponto"])

    with aba_ponto:
        st.header("Registrar Ponto")

        agora_tela = datetime.now().strftime("%H:%M:%S")
        st.markdown(f"### 🕒 Horário atual: `{agora_tela}`")

        escala = buscar_escala_por_cpf(cpf)

        if escala:
            st.info(
                f"📋 Sua escala: Entrada {escala[0]} | "
                f"Almoço {escala[1]} | Retorno {escala[2]} | "
                f"Saída {escala[3]} | Carga diária {escala[4]}h"
            )
        else:
            st.warning("Sua escala ainda não foi cadastrada pelo gestor.")

        pontos = buscar_pontos_do_dia(nome_completo)
        ponto_liberado = proximo_ponto(pontos)

        st.subheader("Pontos de hoje")

        if pontos:
            for tipo, hora in pontos:
                st.success(f"✅ {tipo} registrado às {hora}")
        else:
            st.info("Nenhum ponto registrado hoje.")

        carga = calcular_carga_horaria(pontos)
        st.info(f"⏱️ Carga horária registrada até agora: {formatar_timedelta(carga)}")

        if escala:
            carga_necessaria = timedelta(hours=int(escala[4]))

            if "Saída" in [p[0] for p in pontos]:
                if carga < carga_necessaria:
                    st.error(
                        f"❌ Carga do dia incompleta. "
                        f"Necessário: {escala[4]}:00:00 | "
                        f"Feito: {formatar_timedelta(carga)}"
                    )
                else:
                    st.success("✅ Carga horária do dia completa.")

        st.divider()

        st.subheader("Bater ponto")

        if ponto_liberado is None:
            st.success("Todos os pontos do dia já foram registrados ✅")
        else:
            st.info(f"Próximo ponto liberado: {ponto_liberado}")

        col1, col2 = st.columns(2)

        with col1:
            if st.button("Entrada", disabled=ponto_liberado != "Entrada"):
                registrar(nome_completo, "Entrada")

            if st.button("Saída Almoço", disabled=ponto_liberado != "Saída Almoço"):
                registrar(nome_completo, "Saída Almoço")

        with col2:
            if st.button("Retorno Almoço", disabled=ponto_liberado != "Retorno Almoço"):
                registrar(nome_completo, "Retorno Almoço")

            if st.button("Saída", disabled=ponto_liberado != "Saída"):
                registrar(nome_completo, "Saída")

        st.divider()
        mostrar_calendario()

    with aba_ajuste:
        solicitar_ajuste_ponto()


# =========================
# GESTOR
# =========================

def cadastrar_colaborador():
    st.subheader("Cadastrar novo colaborador")

    nome = st.text_input("Nome")
    sobrenome = st.text_input("Sobrenome")

    st.info("Digite a data de nascimento com barras. Exemplo: 12/07/2001")
    data_nascimento = st.text_input("Data de nascimento")

    st.info("Digite o CPF sem pontos e sem traços. Exemplo: 12345678900")
    cpf = st.text_input("CPF")

    funcao = st.text_input("Função")
    usuario = st.text_input("Usuário de acesso").lower().strip()

    senha_padrao = "Novocolab123"

    st.info(f"Senha padrão do colaborador: {senha_padrao}")

    if st.button("Cadastrar colaborador"):
        if not nome or not sobrenome or not data_nascimento or not cpf or not funcao or not usuario:
            st.error("Preencha todos os campos.")
        elif "/" not in data_nascimento:
            st.error("A data precisa estar no formato com barras. Exemplo: 12/07/2001")
        elif "." in cpf or "-" in cpf:
            st.error("Digite o CPF sem pontos e sem traços.")
        else:
            try:
                cursor.execute("""
                INSERT INTO usuarios
                (usuario, senha, tipo, nome, sobrenome, data_nascimento, cpf, funcao, primeiro_acesso)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    usuario,
                    senha_padrao,
                    "colaborador",
                    nome,
                    sobrenome,
                    data_nascimento,
                    cpf,
                    funcao,
                    1
                ))

                conn.commit()
                st.success("Colaborador cadastrado com sucesso!")
                st.info(f"Passe para o colaborador: usuário `{usuario}` e senha `{senha_padrao}`")

            except Exception as erro:
                st.error("Não foi possível cadastrar. Verifique se o usuário ou CPF já existe.")
                st.caption(str(erro))


def cadastrar_escala():
    st.subheader("Cadastrar ou atualizar escala do colaborador")

    st.info("Pesquise o colaborador pelo CPF, sem pontos e sem traços.")

    cpf = st.text_input("CPF do colaborador")

    if cpf:
        usuario = buscar_usuario_por_cpf(cpf)

        if not usuario:
            st.error("Colaborador não encontrado.")
            return

        _, nome, sobrenome, cpf_encontrado, funcao, _ = usuario
        nome_completo = f"{nome} {sobrenome}".strip()

        st.success(f"Colaborador encontrado: {nome_completo} | Função: {funcao}")

        escala_atual = buscar_escala_por_cpf(cpf_encontrado)

        entrada_padrao = escala_atual[0] if escala_atual else "08:00"
        saida_almoco_padrao = escala_atual[1] if escala_atual else "12:00"
        retorno_almoco_padrao = escala_atual[2] if escala_atual else "13:00"
        saida_padrao = escala_atual[3] if escala_atual else "17:00"
        carga_padrao = int(escala_atual[4]) if escala_atual else 8

        entrada = st.text_input("Horário de entrada", value=entrada_padrao)
        saida_almoco = st.text_input("Horário de almoço", value=saida_almoco_padrao)
        retorno_almoco = st.text_input("Horário de retorno", value=retorno_almoco_padrao)
        saida = st.text_input("Horário de saída", value=saida_padrao)

        carga_diaria = st.selectbox(
            "Carga diária",
            [4, 6, 8, 12],
            index=[4, 6, 8, 12].index(carga_padrao) if carga_padrao in [4, 6, 8, 12] else 2
        )

        if st.button("Salvar escala"):
            cursor.execute("""
            INSERT INTO escalas
            (cpf, entrada, saida_almoco, retorno_almoco, saida, carga_diaria)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(cpf) DO UPDATE SET
                entrada = excluded.entrada,
                saida_almoco = excluded.saida_almoco,
                retorno_almoco = excluded.retorno_almoco,
                saida = excluded.saida,
                carga_diaria = excluded.carga_diaria
            """, (
                cpf_encontrado,
                entrada,
                saida_almoco,
                retorno_almoco,
                saida,
                carga_diaria
            ))

            conn.commit()
            st.success("Escala salva com sucesso.")


def analisar_pendencias():
    st.subheader("Solicitações de ajuste de ponto")

    df = pd.read_sql_query("""
    SELECT 
        id,
        nome,
        sobrenome,
        cpf,
        data_ajuste,
        tipo_ponto,
        horario_correto,
        motivo,
        status,
        resposta_gestor
    FROM ajustes_ponto
    ORDER BY id DESC
    """, conn)

    if df.empty:
        st.info("Nenhuma solicitação de ajuste encontrada.")
        return

    st.dataframe(df)

    st.subheader("Validar solicitação")

    st.info("Informe o CPF do colaborador e depois o ID da solicitação.")

    cpf = st.text_input("CPF do colaborador para validação")

    if cpf:
        df_cpf = df[df["cpf"] == cpf]

        if df_cpf.empty:
            st.warning("Nenhuma solicitação encontrada para este CPF.")
        else:
            st.dataframe(df_cpf)

            id_ajuste = st.number_input("ID da solicitação", step=1)
            acao = st.selectbox("Decisão do gestor", ["Aprovar", "Reprovar"])

            resposta = st.text_area(
                "Resposta do gestor",
                placeholder="Digite aqui o motivo da aprovação ou da recusa..."
            )

            if st.button("Salvar validação"):
                novo_status = "Aprovado" if acao == "Aprovar" else "Reprovado"

                if not resposta:
                    st.error("Digite uma resposta explicando o motivo da decisão.")
                else:
                    cursor.execute("""
                    UPDATE ajustes_ponto
                    SET status = ?, resposta_gestor = ?
                    WHERE id = ? AND cpf = ?
                    """, (novo_status, resposta, id_ajuste, cpf))

                    conn.commit()
                    st.success("Validação salva com sucesso.")
                    st.rerun()


def listar_colaboradores():
    st.subheader("Lista de colaboradores")

    df_usuarios = pd.read_sql_query("""
    SELECT 
        nome,
        sobrenome,
        data_nascimento,
        cpf,
        funcao,
        usuario,
        tipo
    FROM usuarios
    ORDER BY nome
    """, conn)

    st.dataframe(df_usuarios)


def consultar_perfil_colaborador():
    st.subheader("Consultar colaborador por CPF")

    cpf = st.text_input("Digite o CPF do colaborador")

    if not cpf:
        return

    usuario = buscar_usuario_por_cpf(cpf)

    if not usuario:
        st.error("Colaborador não encontrado.")
        return

    usuario_login, nome, sobrenome, cpf, funcao, data_nascimento = usuario
    nome_completo = f"{nome} {sobrenome}".strip()

    st.success(f"Colaborador: {nome_completo}")
    st.write(f"**CPF:** {cpf}")
    st.write(f"**Função:** {funcao}")
    st.write(f"**Data de nascimento:** {data_nascimento}")
    st.write(f"**Usuário:** {usuario_login}")

    escala = buscar_escala_por_cpf(cpf)

    st.divider()
    st.subheader("Escala cadastrada")

    if escala:
        st.info(
            f"Entrada: {escala[0]} | Almoço: {escala[1]} | "
            f"Retorno: {escala[2]} | Saída: {escala[3]} | "
            f"Carga diária: {escala[4]}h"
        )
    else:
        st.warning("Este colaborador ainda não possui escala cadastrada.")

    st.divider()
    st.subheader("Pontos registrados")

    df_pontos = pd.read_sql_query("""
    SELECT data, hora, tipo, status, observacao
    FROM registros
    WHERE nome = ?
    ORDER BY data DESC, hora DESC
    """, conn, params=(nome_completo,))

    if df_pontos.empty:
        st.info("Nenhum ponto registrado.")
    else:
        st.dataframe(df_pontos)

    st.divider()
    st.subheader("Ocorrências acumuladas")

    df_ocorrencias = pd.read_sql_query("""
    SELECT data, tipo_erro, detalhe, status
    FROM ocorrencias
    WHERE cpf = ?
    ORDER BY data DESC
    """, conn, params=(cpf,))

    if df_ocorrencias.empty:
        st.success("Nenhuma ocorrência encontrada para este colaborador.")
    else:
        st.dataframe(df_ocorrencias)

    st.divider()
    st.subheader("Ajustes solicitados")

    df_ajustes = pd.read_sql_query("""
    SELECT data_ajuste, tipo_ponto, horario_correto, motivo, status, resposta_gestor
    FROM ajustes_ponto
    WHERE cpf = ?
    ORDER BY id DESC
    """, conn, params=(cpf,))

    if df_ajustes.empty:
        st.info("Nenhum ajuste solicitado.")
    else:
        st.dataframe(df_ajustes)


def ocorrencias_do_dia():
    st.subheader("Pontos com erro")

    df = pd.read_sql_query("""
    SELECT id, cpf, nome, data, tipo_erro, detalhe, status
    FROM ocorrencias
    ORDER BY data DESC, id DESC
    """, conn)

    if df.empty:
        st.success("Nenhum erro de ponto registrado até agora.")
        return

    st.dataframe(df)

    st.divider()
    st.subheader("Atualizar status da ocorrência")

    cpf = st.text_input("CPF do colaborador da ocorrência")
    id_ocorrencia = st.number_input("ID da ocorrência", step=1)
    novo_status = st.selectbox("Status da ocorrência", ["Aberta", "Em análise", "Resolvida"])

    if st.button("Atualizar ocorrência"):
        cursor.execute("""
        UPDATE ocorrencias
        SET status = ?
        WHERE id = ? AND cpf = ?
        """, (novo_status, id_ocorrencia, cpf))

        conn.commit()
        st.success("Ocorrência atualizada.")
        st.rerun()


def tela_gestor():
    st.title("📌 Ponto Eletrônico")
    st.header("Painel do Gestor")

    st.sidebar.success("Logado como: Gestor")

    menu_gestor = st.sidebar.radio(
        "Menu do gestor",
        [
            "Cadastrar colaborador",
            "Consultar colaborador",
            "Lista de colaboradores",
            "Análise de ponto",
            "Solicitações de ajuste",
            "Pontos com erro"
        ]
    )

    if st.sidebar.button("Sair"):
        st.session_state.clear()
        st.rerun()

    if menu_gestor == "Cadastrar colaborador":
        aba_novo_colab, aba_escala_colab = st.tabs([
            "Cadastrar dados do colaborador",
            "Cadastrar escala do colaborador"
        ])

        with aba_novo_colab:
            cadastrar_colaborador()

        with aba_escala_colab:
            cadastrar_escala()

    elif menu_gestor == "Consultar colaborador":
        consultar_perfil_colaborador()

    elif menu_gestor == "Lista de colaboradores":
        listar_colaboradores()

    elif menu_gestor == "Análise de ponto":
        st.subheader("Análise de ponto")

        cpf_busca = st.text_input("Pesquisar colaborador pelo CPF")

        if cpf_busca:
            usuario = buscar_usuario_por_cpf(cpf_busca)

            if usuario:
                _, nome, sobrenome, cpf, funcao, _ = usuario
                nome_completo = f"{nome} {sobrenome}".strip()

                st.success(f"Colaborador encontrado: {nome_completo} | Função: {funcao}")

                df = pd.read_sql_query("""
                SELECT *
                FROM registros
                WHERE nome = ?
                ORDER BY data DESC, hora DESC
                """, conn, params=(nome_completo,))
            else:
                st.error("CPF não encontrado.")
                df = pd.DataFrame()
        else:
            df = pd.read_sql_query("SELECT * FROM registros ORDER BY data DESC, hora DESC", conn)

        if not df.empty:
            st.dataframe(df)

            st.subheader("Analisar registro")

            id_registro = st.number_input("ID do registro", step=1)

            novo_status = st.selectbox(
                "Status",
                ["Normal", "Incompleto", "Atrasado", "Corrigido"]
            )

            obs = st.text_input("Observação")

            if st.button("Atualizar registro"):
                cursor.execute("""
                UPDATE registros
                SET status = ?, observacao = ?
                WHERE id = ?
                """, (novo_status, obs, id_registro))

                conn.commit()
                st.success("Atualizado com sucesso!")
                st.rerun()
        else:
            st.warning("Nenhum registro encontrado.")

    elif menu_gestor == "Solicitações de ajuste":
        analisar_pendencias()

    elif menu_gestor == "Pontos com erro":
        ocorrencias_do_dia()


# =========================
# ROTEAMENTO
# =========================

if "logado" not in st.session_state:
    tela_login()
else:
    if st.session_state["primeiro_acesso"] == 1:
        trocar_senha_primeiro_acesso()
    elif st.session_state["tipo"] == "gestor":
        tela_gestor()
    else:
        tela_colaborador()