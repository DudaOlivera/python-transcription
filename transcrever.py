import requests 
import time
from textwrap import fill
import os
import sys
from dotenv import load_dotenv

load_dotenv()

ASSEMBLYAI_API_KEY = os.getenv("ASSEMBLYAI_API_KEY")
PASTA_RESULTADOS = os.getenv("PASTA_RESULTADOS", "transcricoes_salvas") 

# Resumo feito localmente pelo Ollama (grátis, os dados não saem da máquina)
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1:8b-instruct-q4_K_M")
# Tempos limite (segundos)
TIMEOUT_UPLOAD = (10, 600)      # (conexão, leitura) do envio do áudio
TIMEOUT_API = (10, 30)          # (conexão, leitura) das demais chamadas à AssemblyAI
TIMEOUT_TRANSCRICAO = int(os.getenv("TIMEOUT_TRANSCRICAO", "1800"))  # espera total pela transcrição
INTERVALO_CONSULTA = 5
# Tamanho máximo de texto enviado ao Ollama por chamada (~1 token a cada 3 caracteres).
# 60000 caracteres ≈ 20 mil tokens, o que cabe na janela de 32768 com folga para instrução e resposta.
MAX_CHARS_POR_BLOCO = int(os.getenv("MAX_CHARS_POR_BLOCO", "60000"))
REGRA_NOMES = (
    "Refira-se aos participantes SEMPRE como Pessoa 1, Pessoa 2 etc., sem colocar nomes entre parênteses "
    "nem trocar o rótulo por um nome. Nomes que aparecem na conversa podem ser de terceiros, de quem é "
    "chamado ou de erros de transcrição, então não os associe a uma Pessoa. Só diga que uma Pessoa tem "
    "certo nome se ela mesma afirmar isso (por exemplo, 'meu nome é...'). Não invente informações."
)
LEMBRETE_NOMES = (
    "Lembrete: escreva apenas \"Pessoa 1\" e \"Pessoa 2\", nunca \"Pessoa 2 (nome)\". "
    "Não ligue nenhum nome próprio a uma Pessoa."
)
PROMPT_RESUMO = (
    "Resuma a conversa transcrita abaixo de forma objetiva, em português. "
    "Cada fala começa com o rótulo de quem falou (Pessoa 1, Pessoa 2...). "
    "Atribua cada ponto à pessoa correta. " + REGRA_NOMES
)
PROMPT_BLOCO = (
    "Este é um trecho de uma conversa transcrita longa. Cada fala começa com o rótulo de quem falou "
    "(Pessoa 1, Pessoa 2...). Resuma o trecho em português, de forma objetiva, "
    "atribuindo cada ponto à pessoa correta. " + REGRA_NOMES
)
PROMPT_JUNTAR = (
    "Abaixo estão resumos de trechos consecutivos de uma mesma conversa transcrita. "
    "Una-os em um único resumo objetivo, em português, mantendo quem disse o quê. " + REGRA_NOMES
)
# Upload do áudio
def upload_audio(file_path):
    print(f"🔼 Enviando áudio: {file_path}...")
    upload_url = "https://api.assemblyai.com/v2/upload" #caminho que os audios vão
    headers = {"authorization": ASSEMBLYAI_API_KEY}
    
    try:
        with open(file_path, "rb") as f:
            response = requests.post(upload_url, headers=headers, data=f, timeout=TIMEOUT_UPLOAD)
        response.raise_for_status() 
        return response.json()["upload_url"]
    except FileNotFoundError:
        print(f" Erro: Arquivo de áudio não encontrado em '{file_path}'")
        sys.exit(1)
    except Exception as e:
        print(f" Erro durante o upload: {e}")
        sys.exit(1)

# Criar transcrição 
def criar_transcricao(audio_url):
    print("📝 Criando transcrição...")
    endpoint = "https://api.assemblyai.com/v2/transcript"
    headers = {"authorization": ASSEMBLYAI_API_KEY, "content-type": "application/json"}
    data = {
        "audio_url": audio_url,
        "speaker_labels": True,
        "language_code": "pt",
    }
    try:
        response = requests.post(endpoint, headers=headers, json=data, timeout=TIMEOUT_API)
        response.raise_for_status()
        return response.json()["id"]
    except Exception as e:
        print(f"❌ Erro ao criar transcrição: {e}")
        sys.exit(1)


# Esperar finalizar
def aguardar_transcricao(transcript_id):
    endpoint = f"https://api.assemblyai.com/v2/transcript/{transcript_id}"
    headers = {"authorization": ASSEMBLYAI_API_KEY}
    limite = time.monotonic() + TIMEOUT_TRANSCRICAO
    while True:
        try:
            response = requests.get(endpoint, headers=headers, timeout=TIMEOUT_API)
            response.raise_for_status()
            resultado = response.json()
            status = resultado["status"]
            if status == "completed":
                print("✅ Transcrição concluída.")
                return resultado
            elif status == "error":
                raise Exception(f"Erro na API AssemblyAI: {resultado['error']}")
        except Exception as e:
            print(f"❌ Erro ao aguardar transcrição: {e}")
            sys.exit(1)
        if time.monotonic() + INTERVALO_CONSULTA > limite:
            print(f"❌ A transcrição não terminou em {TIMEOUT_TRANSCRICAO}s (id: {transcript_id}). Desistindo.")
            sys.exit(1)
        print(f"⏳ Status: {status}... aguardando.")
        time.sleep(INTERVALO_CONSULTA)
# Cores do terminal, uma por pessoa (repete se houver mais pessoas que cores)
CORES_CONSOLE = ["\033[1;31m", "\033[1;34m", "\033[1;32m", "\033[1;33m", "\033[1;35m", "\033[1;36m"]


def numerar_falantes(resultado):
    """Mapeia os rótulos da AssemblyAI (A, B, C...) para 1, 2, 3... na ordem em que cada um fala pela primeira vez."""
    numeros = {}
    for item in resultado.get("utterances", []):
        numeros.setdefault(item["speaker"], len(numeros) + 1)
    return numeros


# Exibir falas formatadas 
def mostrar_falas_console(resultado):
    numeros = numerar_falantes(resultado)
    falas_formatadas = []
    for item in resultado.get("utterances", []):
        n = numeros[item["speaker"]]
        texto = fill(item["text"], width=90)
        cor = CORES_CONSOLE[(n - 1) % len(CORES_CONSOLE)]
        falas_formatadas.append(f"{cor}Pessoa {n}:\033[0m {texto}\n")
    return "\n".join(falas_formatadas)


# Obter falas formatadas 
def obter_falas_para_arquivo(resultado):
    """Gera o texto das falas formatado, mas sem códigos de cor."""
    numeros = numerar_falantes(resultado)
    falas_formatadas = []
    for item in resultado.get("utterances", []):
        n = numeros[item["speaker"]]
        texto = fill(item["text"], width=90)
        falas_formatadas.append(f"Pessoa {n}: {texto}\n")
    return "\n".join(falas_formatadas)



# Texto das falas com o rótulo de cada pessoa, para enviar ao LLM
def montar_texto_para_resumo(resultado):
    numeros = numerar_falantes(resultado)
    linhas = [f"Pessoa {numeros[u['speaker']]}: {u['text']}" for u in resultado.get("utterances", [])]
    if linhas:
        return "\n".join(linhas)
    return resultado.get("text", "")
def dividir_em_blocos(texto, limite):
    """Divide o texto em blocos de até `limite` caracteres, quebrando entre linhas (falas).
    Uma linha maior que o limite é cortada em pedaços."""
    blocos, atual, tamanho = [], [], 0
    for linha in texto.split("\n"):
        pedacos = [linha[k:k + limite] for k in range(0, len(linha), limite)] or [""]
        for pedaco in pedacos:
            if atual and tamanho + len(pedaco) + 1 > limite:
                blocos.append("\n".join(atual))
                atual, tamanho = [], 0
            atual.append(pedaco)
            tamanho += len(pedaco) + 1
    if atual:
        blocos.append("\n".join(atual))
    return blocos
def chamar_ollama(prompt_sistema, texto):
    # O Ollama corta o texto que passa do contexto sem avisar. Estima ~1 token
    # a cada 3 caracteres e reserva espaço para a instrução e para a resposta.
    num_ctx = min(32768, max(4096, (len(texto) + len(prompt_sistema)) // 3 + 2048))
    response = requests.post(
        f"{OLLAMA_URL}/api/chat",
        json={
            "model": OLLAMA_MODEL,
            "stream": False,
            "options": {"num_ctx": num_ctx, "temperature": 0.3},
            "messages": [
                {"role": "system", "content": prompt_sistema},
                {"role": "user", "content": texto + "\n\n---\n" + LEMBRETE_NOMES},
            ],
        },
        timeout=900,
    )
    response.raise_for_status()
    return response.json()["message"]["content"].strip()
# Gerar resumo com Ollama (local)
def gerar_resumo(texto):
    print(f"\n🤖 Gerando resumo com Ollama ({OLLAMA_MODEL})...")
    try:
        if len(texto) <= MAX_CHARS_POR_BLOCO:
            resumo = chamar_ollama(PROMPT_RESUMO, texto)
        else:
            # Transcrição maior que a janela de contexto: resume por blocos e depois junta os resumos.
            blocos = dividir_em_blocos(texto, MAX_CHARS_POR_BLOCO)
            print(f"   Transcrição longa: resumindo em {len(blocos)} blocos.")
            parciais = []
            for n, bloco in enumerate(blocos, 1):
                print(f"   Bloco {n}/{len(blocos)}...")
                parciais.append(chamar_ollama(PROMPT_BLOCO, bloco))
            resumo = "\n\n".join(parciais)
            # Se a soma dos resumos ainda não cabe, repete até caber em uma chamada.
            while len(resumo) > MAX_CHARS_POR_BLOCO:
                grupos = dividir_em_blocos(resumo, MAX_CHARS_POR_BLOCO)
                if len(grupos) >= len(parciais):
                    resumo = resumo[:MAX_CHARS_POR_BLOCO]
                    break
                parciais = [chamar_ollama(PROMPT_JUNTAR, g) for g in grupos]
                resumo = "\n\n".join(parciais)
            resumo = chamar_ollama(PROMPT_JUNTAR, resumo)
        print("✅ Resumo gerado.")
        return resumo
    except requests.exceptions.ConnectionError:
        print(f"❌ Não consegui conectar ao Ollama em {OLLAMA_URL}. Ele está rodando? (ollama serve)")
        return "Erro ao gerar resumo."
    except Exception as e:
        print(f"❌ Erro ao gerar resumo com Ollama: {e}")
        return "Erro ao gerar resumo."
# Salvar resultado em TXT 
def salvar_em_arquivo(caminho_audio_original, transcricao_formatada, resumo_texto):
    """Salva a transcrição e o resumo em um arquivo .txt dentro da pasta PASTA_RESULTADOS."""
    print(f"\n💾 Salvando resultado...")

    # Pega o nome do arquivo original (ex: "ligacao.mp3") e remove a extensão
    base_name = os.path.splitext(os.path.basename(caminho_audio_original))[0]
    output_filename = f"{base_name}_transcricao_resumo.txt"

    # Garante que o diretório de resultados exista
    try:
        os.makedirs(PASTA_RESULTADOS, exist_ok=True)
    except Exception as e:
        print(f" Erro ao criar diretório '{PASTA_RESULTADOS}': {e}")
        return 

    caminho_completo = os.path.join(PASTA_RESULTADOS, output_filename)

    try:
        with open(caminho_completo, "w", encoding="utf-8") as f:
            f.write("TRANSCRIÇÃO POR FALANTE\n")
            f.write("───────────────────────────────────────────────────────────────────────────────\n")
            f.write(transcricao_formatada) 
            f.write("\n\n")
            f.write("RESUMO GERAL DA CONVERSA\n")
            f.write("───────────────────────────────────────────────────────────────────────────────\n")
            f.write(fill(resumo_texto, width=100)) 

        print(f"✅ Arquivo salvo com sucesso em: {caminho_completo}")
    except Exception as e:
        print(f" Erro ao salvar arquivo em '{caminho_completo}': {e}")



# Executar tudo 
if __name__ == "__main__":

    # Uso: python transcrever.py [caminho_do_audio]
    caminho_audio = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "exemplos", "exemplo.mp3"
    )
    if not ASSEMBLYAI_API_KEY or not ASSEMBLYAI_API_KEY.strip() or ASSEMBLYAI_API_KEY == "sua_chave_da_assemblyai":
        print("❌ Erro: ASSEMBLYAI_API_KEY não configurada.")
        print("   Copie .env.example para .env e coloque sua chave da AssemblyAI.")
        sys.exit(1)
    ASSEMBLYAI_API_KEY = ASSEMBLYAI_API_KEY.strip()
    if not os.path.exists(caminho_audio):
        print(f"❌ Erro: O arquivo de áudio especificado não existe.")
        print(f"   Caminho verificado: {caminho_audio}")
        sys.exit(1)

    audio_url = upload_audio(caminho_audio)
    transcript_id = criar_transcricao(audio_url)
    resultado = aguardar_transcricao(transcript_id)

    print("\n\n--- TRANSCRIÇÃO POR FALANTE ---")
    print("───────────────────────────────────────────────────────────────────────────────")
    falas_para_console = mostrar_falas_console(resultado)
    print(falas_para_console)

    # Prepara as duas versões do texto
    falas_para_arquivo = obter_falas_para_arquivo(resultado)
    texto_transcricao_completo = montar_texto_para_resumo(resultado)
    
    resumo = "" # Inicializa a variável
    
    if not texto_transcricao_completo.strip():
        print("\n Aviso: Não foi possível obter o texto completo da transcrição. O resumo pode ficar vazio.")
    else:
        resumo = gerar_resumo(texto_transcricao_completo)
        print("\n--- RESUMO GERAL DA CONVERSA ---")
        print("───────────────────────────────────────────────────────────────────────────────")
        print(fill(resumo, width=100))

    # --- Salva no arquivo ---
    if falas_para_arquivo:
        salvar_em_arquivo(caminho_audio, falas_para_arquivo, resumo)
    else:
        print("\n Aviso: Transcrição por falantes estava vazia. Nada foi salvo no arquivo.")

    print("\n Processo finalizado.")