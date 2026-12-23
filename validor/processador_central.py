import sqlite3
import datetime
import time
import os
import shutil  # Para mover arquivos
import re      # Para ler o nome dos arquivos
from pydub import AudioSegment

# --- 1. CONFIGURAÇÃO ---
DB_FILE = "qa_audios_central.db"
DURACAO_MINIMA_SEGUNDOS = 20

# --- Pastas (Crie estas pastas onde o script for rodar) ---
# Onde você vai JOGAR os novos áudios
PASTA_NOVAS_LIGACOES = "audio_input/" 
# Onde o script vai guardar os áudios válidos
PASTA_VALIDAS = "audio_processado/validas/" 
# Onde o script vai guardar os áudios curtos/descartados
PASTA_DESCARTADAS = "audio_processado/descartadas/" 
# Onde vão os áudios que ele não entender
PASTA_ERROS = "audio_processado/erros/" 

# Padrão para ler o nome do arquivo.
# Ex: "ligacao_tarde_V1_C1001.mp3" -> Pega Vendedor 1 e Contato 1001
# (V = Vendedor, C = Contato)
FILENAME_PATTERN = re.compile(r"V(\d+)_C(\d+)", re.IGNORECASE)

# --- 2. FUNÇÕES DO BANCO DE DADOS ---
def criar_ambiente():
    """Cria o banco de dados e as pastas necessárias."""
    
    # Criar pastas
    os.makedirs(PASTA_NOVAS_LIGACOES, exist_ok=True)
    os.makedirs(PASTA_VALIDAS, exist_ok=True)
    os.makedirs(PASTA_DESCARTADAS, exist_ok=True)
    os.makedirs(PASTA_ERROS, exist_ok=True)
    
    # Criar banco e tabelas
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    # Tabelas Vendedores e Contatos (para referência)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS Vendedores (
        ID_Vendedor INTEGER PRIMARY KEY,
        Nome_Vendedor TEXT NOT NULL
    )''')
    cursor.execute("INSERT OR IGNORE INTO Vendedores (ID_Vendedor, Nome_Vendedor) VALUES (1, 'Carlos Silva')")
    
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS Contatos (
        ID_Contato INTEGER PRIMARY KEY,
        Nome_Contato TEXT NOT NULL
    )''')
    cursor.execute("INSERT OR IGNORE INTO Contatos (ID_Contato, Nome_Contato) VALUES (1001, 'Ana Costa')")

    # Tabela principal de Interações
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS Interacoes (
        ID_Interacao INTEGER PRIMARY KEY AUTOINCREMENT,
        ID_Vendedor INTEGER,
        ID_Contato INTEGER,
        Nome_Arquivo_Original TEXT NOT NULL, 
        Caminho_Arquivo_Processado TEXT,
        Duracao_Segundos INTEGER, 
        Status_Analise TEXT 
    )''')
    
    # Tabela de log da validação
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS Analise_Qualidade (
        ID_Analise INTEGER PRIMARY KEY AUTOINCREMENT,
        ID_Interacao INTEGER NOT NULL,
        Audio_Valido BOOLEAN NOT NULL,
        Motivo_Invalidade TEXT,
        Data_Analise TEXT
    )''')
    
    conn.commit()
    conn.close()
    print(f"Ambiente verificado. Monitorando a pasta: '{PASTA_NOVAS_LIGACOES}'")

def registrar_e_validar_no_banco(conn, id_vendedor, id_contato, nome_original, novo_caminho, duracao):
    """
    Função que faz a validação E o registro no banco de uma só vez.
    """
    cursor = conn.cursor()
    
    # --- A Lógica de Validação ---
    if duracao > DURACAO_MINIMA_SEGUNDOS:
        eh_valido = True
        motivo = f"Válida para análise (duração: {duracao}s)"
        novo_status = "Pronta_Para_Transcrever"
        caminho_destino_final = PASTA_VALIDAS
    else:
        eh_valido = False
        motivo = f"Descartada (duração: {duracao}s <= {DURACAO_MINIMA_SEGUNDOS}s)"
        novo_status = "Descartada_Duracao"
        caminho_destino_final = PASTA_DESCARTADAS
        
    caminho_arquivo_movido = os.path.join(caminho_destino_final, nome_original)
    
    # 1. Insere na tabela Interacoes
    cursor.execute("""
    INSERT INTO Interacoes (ID_Vendedor, ID_Contato, Nome_Arquivo_Original, Caminho_Arquivo_Processado, Duracao_Segundos, Status_Analise)
    VALUES (?, ?, ?, ?, ?, ?)
    """, (id_vendedor, id_contato, nome_original, caminho_arquivo_movido, duracao, novo_status))
    
    id_interacao = cursor.lastrowid # Pega o ID que acabou de ser criado
    
    # 2. Insere o log na Analise_Qualidade
    cursor.execute("""
    INSERT INTO Analise_Qualidade (ID_Interacao, Audio_Valido, Motivo_Invalidade, Data_Analise)
    VALUES (?, ?, ?, ?)
    """, (id_interacao, eh_valido, motivo, datetime.datetime.now().isoformat()))
    
    # Retorna o que precisa para mover o arquivo
    return caminho_arquivo_movido, novo_status

# --- 3. O LOOP PRINCIPAL ---
def processar_audios_pendentes():
    
    conn = sqlite3.connect(DB_FILE)
    
    # Lista todos os arquivos na pasta de entrada
    arquivos_na_pasta = os.listdir(PASTA_NOVAS_LIGACOES)
    
    if not arquivos_na_pasta:
        return # Pasta vazia, não faz nada
        
    print(f"Encontrados {len(arquivos_na_pasta)} arquivos para processar...")

    for nome_arquivo in arquivos_na_pasta:
        caminho_original = os.path.join(PASTA_NOVAS_LIGACOES, nome_arquivo)
        
        # Ignora se for subpasta
        if not os.path.isfile(caminho_original):
            continue
            
        caminho_destino_erro = os.path.join(PASTA_ERROS, nome_arquivo)
        
        # --- A. Validar Nome do Arquivo ---
        match = FILENAME_PATTERN.search(nome_arquivo)
        if not match:
            print(f"  [ERRO] '{nome_arquivo}' está fora do padrão (V<id>_C<id>). Movendo para erros.")
            shutil.move(caminho_original, caminho_destino_erro)
            continue
            
        id_vendedor = match.group(1)
        id_contato = match.group(2)

        # --- B. Medir Duração ---
        try:
            audio = AudioSegment.from_file(caminho_original)
            duracao = len(audio) // 1000 # Em segundos
        except Exception as e:
            print(f"  [ERRO] Não foi possível ler o áudio '{nome_arquivo}'. {e}. Movendo para erros.")
            shutil.move(caminho_original, caminho_destino_erro)
            continue
            
        # --- C. Validar Regra e Salvar no Banco ---
        try:
            caminho_destino_final, status = registrar_e_validar_no_banco(
                conn, id_vendedor, id_contato, nome_arquivo, PASTA_VALIDAS, duracao
            )
            
            # --- D. Mover o Arquivo ---
            shutil.move(caminho_original, caminho_destino_final)
            print(f"  [OK] '{nome_arquivo}' (V:{id_vendedor}, C:{id_contato}) Duração: {duracao}s. Status: {status}")

        except Exception as e:
            print(f"  [ERRO] Falha ao salvar no BD ou mover '{nome_arquivo}'. {e}")
            shutil.move(caminho_original, caminho_destino_erro)
            
    conn.commit()
    conn.close()


# --- 4. EXECUÇÃO ---
if __name__ == "__main__":
    criar_ambiente()
    print("Monitorando a pasta 'audio_input/'... (Pressione CTRL+C para parar)")
    
    try:
        while True:
            processar_audios_pendentes()
            # Espera 10 segundos antes de verificar a pasta novamente
            time.sleep(10)
    except KeyboardInterrupt:
        print("\nProcessador encerrado.")