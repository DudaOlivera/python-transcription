import sqlite3
import datetime
import time
import os
import shutil 
import re      
from pydub import AudioSegment # PARA VERIFICAR A DURAÇÃO DOS AUDIOS
import webrtcvad # BIBLIOTECA PARA DETECTAR VOZ/RUÍDO

DB_FILE = "qa_audios_tecnico.db"
DURACAO_MINIMA_SEGUNDOS = 20

PASTA_NOVAS_LIGACOES = "audio_input/" 
PASTA_VALIDAS = "audio_processado/validas/" 
PASTA_DESCARTADAS = "audio_processado/descartadas/" 
PASTA_ERROS = "audio_processado/erros/" 

FILENAME_PATTERN = re.compile(r"V(\d+)_C(\d+)", re.IGNORECASE)

# CONFIGURAÇÃO DO DETECTOR DE VOZ (VAD) ---
# Nível de agressividade do VAD (0 a 3). 3 é o mais agressivo em filtrar não-voz.
VAD_AGGRESSIVENESS = 3
# O VAD espera áudio em 16kHz, mono, 16-bit. Vamos converter para este formato.
VAD_SAMPLE_RATE = 16000
# Trechos de áudio que o VAD analisa (30ms é o recomendado)
VAD_FRAME_MS = 30
# % mínima de "voz" que o áudio precisa ter para ser "VÁLIDO"
# Se for menos que 15% voz, consideramos "ruído" ou "silêncio"
MIN_SPEECH_PERCENTAGE = 15.0

def criar_ambiente():
    """Cria o banco de dados e as pastas necessárias."""
    os.makedirs(PASTA_NOVAS_LIGACOES, exist_ok=True)
    os.makedirs(PASTA_VALIDAS, exist_ok=True)
    os.makedirs(PASTA_DESCARTADAS, exist_ok=True)
    os.makedirs(PASTA_ERROS, exist_ok=True)
    
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    cursor.execute("CREATE TABLE IF NOT EXISTS Vendedores (ID_Vendedor INTEGER PRIMARY KEY, Nome_Vendedor TEXT NOT NULL)")
    cursor.execute("INSERT OR IGNORE INTO Vendedores (ID_Vendedor, Nome_Vendedor) VALUES (1, 'Carlos Silva')")
    cursor.execute("CREATE TABLE IF NOT EXISTS Contatos (ID_Contato INTEGER PRIMARY KEY, Nome_Contato TEXT NOT NULL)")
    cursor.execute("INSERT OR IGNORE INTO Contatos (ID_Contato, Nome_Contato) VALUES (1001, 'Ana Costa')")

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS Interacoes (
        ID_Interacao INTEGER PRIMARY KEY AUTOINCREMENT,
        ID_Vendedor INTEGER, ID_Contato INTEGER,
        Nome_Arquivo_Original TEXT NOT NULL, 
        Caminho_Arquivo_Processado TEXT,
        Duracao_Segundos INTEGER, 
        Percentual_Voz REAL, -- Quanto de voz foi detectado
        Status_Analise TEXT 
    )''')
    
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS Analise_Qualidade_Tecnica (
        ID_Analise INTEGER PRIMARY KEY AUTOINCREMENT,
        ID_Interacao INTEGER NOT NULL,
        Audio_Valido BOOLEAN NOT NULL,
        Motivo_Invalidade TEXT,
        Data_Analise TEXT
    )''')
    
    conn.commit()
    conn.close()
    print(f"Ambiente verificado. Monitorando a pasta: '{PASTA_NOVAS_LIGACOES}'")

# ANÁLISE (DURAÇÃO + RUÍDO) ---

def validar_audio_tecnico(caminho_arquivo):
    """
    Faz a DUPLA validação: Duração (pydub) e Ruído (webrtcvad).
    Retorna (duracao, percentual_voz, eh_valido, motivo_invalidade)
    """
    
    # Validação de Duração (com Pydub) ---
    try:
        audio = AudioSegment.from_file(caminho_arquivo)
    except Exception as e:
        return 0, 0, False, f"Erro ao ler arquivo (pydub/ffmpeg): {e}"

    duracao_total_s = len(audio) / 1000.0
    
    if duracao_total_s <= DURACAO_MINIMA_SEGUNDOS:
        return duracao_total_s, 0, False, f"Descartada_Duracao ({duracao_total_s:.1f}s)"

    # Validação de Ruído (com WebRTCVAD) ---
    try:
        # O VAD exige um formato específico. Convertemos o áudio na memória.
        audio = audio.set_frame_rate(VAD_SAMPLE_RATE)
        audio = audio.set_sample_width(2) 
        audio = audio.set_channels(1)    
        
        vad = webrtcvad.Vad(VAD_AGGRESSIVENESS)

        # Tamanho do trecho de áudio em bytes (16000 amostras/s * 30ms * 2 bytes/amostra)
        bytes_per_frame = int(VAD_SAMPLE_RATE * (VAD_FRAME_MS / 1000.0) * 2)
        audio_data = audio.raw_data
        
        num_frames_total = 0
        num_frames_voz = 0
        
        # Analisa o áudio em "fatias" de 30ms
        for i in range(0, len(audio_data), bytes_per_frame):
            frame = audio_data[i:i + bytes_per_frame]
            
            # Se o último frame for menor, ignora
            if len(frame) < bytes_per_frame:
                break
                
            num_frames_total += 1
            if vad.is_speech(frame, VAD_SAMPLE_RATE):
                num_frames_voz += 1
        
        if num_frames_total == 0:
            return duracao_total_s, 0, False, "Descartada_Ruido (Audio vazio ou erro VAD)"
            
        percentual_voz = (num_frames_voz / num_frames_total) * 100.0
        
        if percentual_voz < MIN_SPEECH_PERCENTAGE:
            return duracao_total_s, percentual_voz, False, f"Descartada_Ruido (Voz detectada: {percentual_voz:.1f}%)"
        
        # Se passou nos dois testes:
        return duracao_total_s, percentual_voz, True, "Pronta_Para_Analise"

    except Exception as e:
        return duracao_total_s, 0, False, f"Erro na analise VAD: {e}"

def processar_audios_pendentes():
    
    conn = sqlite3.connect(DB_FILE)
    
    arquivos_na_pasta = os.listdir(PASTA_NOVAS_LIGACOES)
    
    if not arquivos_na_pasta:
        return 

    print(f"Encontrados {len(arquivos_na_pasta)} arquivos para processar...")

    for nome_arquivo in arquivos_na_pasta:
        caminho_original = os.path.join(PASTA_NOVAS_LIGACOES, nome_arquivo)
        
        if not os.path.isfile(caminho_original):
            continue
            
        caminho_destino_erro = os.path.join(PASTA_ERROS, nome_arquivo)
        
        # Validar Nome do Arquivo ---
        match = FILENAME_PATTERN.search(nome_arquivo)
        if not match:
            print(f"  [ERRO] '{nome_arquivo}' está fora do padrão (V<id>_C<id>). Movendo para erros.")
            shutil.move(caminho_original, caminho_destino_erro)
            continue
            
        id_vendedor = match.group(1)
        id_contato = match.group(2)

        # Executar a Dupla Validação (Duração + Ruído) ---
        duracao, perc_voz, valido, motivo = validar_audio_tecnico(caminho_original)

        # Salvar no Banco e Mover Arquivo ---
        try:
            cursor = conn.cursor()
            
            if valido:
                novo_status = "Pronta_Para_Analise"
                caminho_destino_final = os.path.join(PASTA_VALIDAS, nome_arquivo)
            else:
                novo_status = motivo
                caminho_destino_final = os.path.join(PASTA_DESCARTADAS, nome_arquivo)

            cursor.execute("""
            INSERT INTO Interacoes (ID_Vendedor, ID_Contato, Nome_Arquivo_Original, Caminho_Arquivo_Processado, Duracao_Segundos, Percentual_Voz, Status_Analise)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (id_vendedor, id_contato, nome_arquivo, caminho_destino_final, duracao, perc_voz, novo_status))
            
            id_interacao = cursor.lastrowid
            
            cursor.execute("""
            INSERT INTO Analise_Qualidade_Tecnica (ID_Interacao, Audio_Valido, Motivo_Invalidade, Data_Analise)
            VALUES (?, ?, ?, ?)
            """, (id_interacao, valido, motivo, datetime.datetime.now().isoformat()))
            
            shutil.move(caminho_original, caminho_destino_final)
            print(f"  [OK] '{nome_arquivo}' (V:{id_vendedor}, C:{id_contato}) Duração: {duracao:.1f}s. Voz: {perc_voz:.1f}%. Status: {novo_status}")

        except Exception as e:
            print(f"  [ERRO] Falha ao salvar no BD ou mover '{nome_arquivo}'. {e}")
            if os.path.exists(caminho_original):
                shutil.move(caminho_original, caminho_destino_erro)
            
    conn.commit()
    conn.close()

if __name__ == "__main__":
    criar_ambiente()
    print("Monitorando a pasta 'audio_input/'... (Validação: Duração > 20s E Voz > 15%)")
    
    try:
        while True:
            processar_audios_pendentes()
            time.sleep(10)
    except KeyboardInterrupt:
        print("\nProcessador encerrado.")