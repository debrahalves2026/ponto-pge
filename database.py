import sqlite3


def conectar():
    return sqlite3.connect("ponto.db", check_same_thread=False)


def criar_tabela():
    conn = conectar()
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS registros (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT,
        data TEXT,
        hora TEXT,
        tipo TEXT,
        status TEXT,
        observacao TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS usuarios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        usuario TEXT UNIQUE,
        senha TEXT,
        tipo TEXT,
        nome TEXT,
        sobrenome TEXT,
        data_nascimento TEXT,
        cpf TEXT UNIQUE,
        funcao TEXT,
        primeiro_acesso INTEGER
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ajustes_ponto (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        usuario TEXT,
        nome TEXT,
        sobrenome TEXT,
        cpf TEXT,
        data_ajuste TEXT,
        tipo_ponto TEXT,
        horario_correto TEXT,
        motivo TEXT,
        status TEXT,
        resposta_gestor TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS escalas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        cpf TEXT UNIQUE,
        entrada TEXT,
        saida_almoco TEXT,
        retorno_almoco TEXT,
        saida TEXT,
        carga_diaria INTEGER
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ocorrencias (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        cpf TEXT,
        nome TEXT,
        data TEXT,
        tipo_erro TEXT,
        detalhe TEXT,
        status TEXT
    )
    """)

    cursor.execute("""
    INSERT OR IGNORE INTO usuarios 
    (usuario, senha, tipo, nome, sobrenome, data_nascimento, cpf, funcao, primeiro_acesso)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        "gestor",
        "admin123",
        "gestor",
        "Gestor",
        "",
        "",
        "00000000000",
        "Gestor",
        0
    ))

    conn.commit()
    conn.close()