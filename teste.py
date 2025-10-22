import requests
import time
from openai import OpenAI
from textwrap import fill
import os  # <<< ADICIONADO: Necessário para manipular nomes de arquivos

# --- CONFIGURAÇÕES ---
ASSEMBLYAI_API_KEY ="0721de2a4db34b48b847ffa592f368e1"
OPENAI_API_KEY = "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"  # precisa de chave da OpenAI (GPT-4o-mini)

# Inicializa o cliente OpenAI
client = OpenAI(api_key=OPENAI_API_KEY)

# ---------------------------
# 1️⃣ Upload do áudio
# ---------------------------
def upload_audio(file_path):
    print("🔼 Enviando áudio...")
    upload_url = "https://api.assemblyai.com/v2/upload"
    headers = {"authorization": ASSEMBLYAI_API_KEY}
    with open(file_path, "rb") as f:
        response = requests.post(upload_url, headers=headers, data=f)
    response.raise_for_status()
    return response.json()["upload_url"]

# ---------------------------
# 2️⃣ Criar transcrição (PT-BR)
# ---------------------------
def criar_transcricao(audio_url):
    print("📝 Criando transcrição...")
    endpoint = "https://api.assemblyai.com/v2/transcript"
    headers = {"authorization": ASSEMBLYAI_API_KEY, "content-type": "application/json"}
    data = {
        "audio_url": audio_url,
        "speaker_labels": True,
        "language_code": "pt",
    }
    response = requests.post(endpoint, headers=headers, json=data)
    response.raise_for_status()
    return response.json()["id"]

# ---------------------------
# 3️⃣ Esperar finalizar
# ---------------------------
def aguardar_transcricao(transcript_id):
    endpoint = f"https://api.assemblyai.com/v2/transcript/{transcript_id}"
    headers = {"authorization": ASSEMBLYAI_API_KEY}
    while True:
        response = requests.get(endpoint, headers=headers)
        response.raise_for_status()
        resultado = response.json()

        status = resultado["status"]
        if status == "completed":
            return resultado
        elif status == "error":
            raise Exception(f"❌ Erro: {resultado['error']}")
        else:
            print("⏳ Processando... aguarde alguns segundos.")
            time.sleep(5)

# ---------------------------
# 4️⃣ Exibir falas formatadas (para Console)
# ---------------------------
def mostrar_falas_console(resultado):
    falas_formatadas = []
    for item in resultado.get("utterances", []):
        speaker = item["speaker"]
        texto = fill(item["text"], width=90)
        nome = "Hunter" if speaker == "A" else "Cliente"
        # Adiciona cores para visualização no terminal
        falas_formatadas.append(f"\033[1;36m{nome}:\033[0m {texto}\n")
    return "\n".join(falas_formatadas)

# ---------------------------
# 4.1️⃣ Obter falas formatadas (para Arquivo TXT) - NOVO
# ---------------------------
def obter_falas_para_arquivo(resultado):
    """Gera o texto das falas formatado, mas sem códigos de cor."""
    falas_formatadas = []
    for item in resultado.get("utterances", []):
        speaker = item["speaker"]
        texto = fill(item["text"], width=90)
        nome = "Hunter" if speaker == "A" else "Cliente"
        # Versão limpa, sem cores, para o arquivo
        falas_formatadas.append(f"{nome}: {texto}\n")
    return "\n".join(falas_formatadas)


# ---------------------------
# 5️⃣ Gerar resumo com GPT (garantido)
# ---------------------------
def gerar_resumo(texto):
    print("\n🤖 Gerando resumo inteligente (GPT)...")
    resposta = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "Resuma a conversa telefônica abaixo de forma objetiva, em português."},
            {"role": "user", "content": texto}
        ]
    )
    return resposta.choices[0].message.content.strip()

# ---------------------------
# 6️⃣ Salvar resultado em TXT - NOVO
# ---------------------------
def salvar_em_arquivo(caminho_audio_original, transcricao_formatada, resumo_texto):
    """Salva a transcrição e o resumo em um arquivo .txt."""
    print(f"\n💾 Salvando resultado...")
    
    # Cria um nome de arquivo baseado no áudio original
    # Ex: /path/to/audio.mp3 -> audio_resultado.txt
    base_name = os.path.splitext(os.path.basename(caminho_audio_original))[0]
    output_filename = f"{base_name}_transcricao_resumo.txt"

    try:
        with open(output_filename, "w", encoding="utf-8") as f:
            f.write("🎙️ TRANSCRIÇÃO POR FALANTE\n")
            f.write("───────────────────────────────────────────────────────────────────────────────\n")
            f.write(transcricao_formatada) # Já formatada e com quebras de linha
            f.write("\n\n")
            f.write("🧠 RESUMO GERAL DA CONVERSA\n")
            f.write("───────────────────────────────────────────────────────────────────────────────\n")
            f.write(fill(resumo_texto, width=100)) # 'fill' para formatar o resumo

        print(f"✅ Arquivo salvo com sucesso em: {output_filename}")
    except Exception as e:
        print(f"❌ Erro ao salvar arquivo: {e}")


# ---------------------------
# 7️⃣ Executar tudo (era 6)
# ---------------------------
if __name__ == "__main__":
    caminho_audio = "/home/duda/Documentos/projetos_ia/python_transcricao/teste/teste1.mp3"  # substitua pelo seu arquivo
    audio_url = upload_audio(caminho_audio)
    transcript_id = criar_transcricao(audio_url)
    resultado = aguardar_transcricao(transcript_id)

    print("\n🎙️ TRANSCRIÇÃO POR FALANTE:")
    print("───────────────────────────────────────────────────────────────────────────────")
    # Pega a versão com cores para o console
    falas_para_console = mostrar_falas_console(resultado)
    print(falas_para_console)
    
    # Pega a versão limpa para o arquivo
    falas_para_arquivo = obter_falas_para_arquivo(resultado)

    texto_transcricao = resultado.get("text", "")
    resumo = "" # Inicializa a variável
    
    if not texto_transcricao.strip():
        print("❌ Não foi possível obter texto da transcrição.")
    else:
        resumo = gerar_resumo(texto_transcricao)
        print("\n🧠 RESUMO GERAL DA CONVERSA:")
        print("───────────────────────────────────────────────────────────────────────────────")
        print(fill(resumo, width=100))

    # --- NOVO: Salva no arquivo ---
    # Salva mesmo se o resumo estiver vazio, pelo menos guarda a transcrição
    if falas_para_arquivo:
        salvar_em_arquivo(caminho_audio, falas_para_arquivo, resumo)
    else:
        print("\nℹ️ Nada para salvar no arquivo.")