import requests 
import time
from openai import OpenAI
from textwrap import fill
import os
import sys
from dotenv import load_dotenv

load_dotenv()

ASSEMBLYAI_API_KEY = os.getenv("ASSEMBLYAI_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
PASTA_RESULTADOS = os.getenv("PASTA_RESULTADOS", "transcricoes_salvas") 

# Inicializa o cliente OpenAI
client = OpenAI(api_key=OPENAI_API_KEY)


# Upload do áudio
def upload_audio(file_path):
    print(f"🔼 Enviando áudio: {file_path}...")
    upload_url = "https://api.assemblyai.com/v2/upload" #caminho que os audios vão
    headers = {"authorization": ASSEMBLYAI_API_KEY}
    
    try:
        with open(file_path, "rb") as f:
            response = requests.post(upload_url, headers=headers, data=f)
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
    response = requests.post(endpoint, headers=headers, json=data)
    response.raise_for_status()
    return response.json()["id"]


# Esperar finalizar
def aguardar_transcricao(transcript_id):
    endpoint = f"https://api.assemblyai.com/v2/transcript/{transcript_id}"
    headers = {"authorization": ASSEMBLYAI_API_KEY}
    while True:
        try:
            response = requests.get(endpoint, headers=headers)
            response.raise_for_status()
            resultado = response.json()

            status = resultado["status"]
            if status == "completed":
                print("✅ Transcrição concluída.")
                return resultado
            elif status == "error":
                raise Exception(f"❌ Erro na API AssemblyAI: {resultado['error']}")
            else:
                print(f"⏳ Status: {status}... aguardando.")
                time.sleep(5)
        except Exception as e:
            print(f"❌ Erro ao aguardar transcrição: {e}")
            sys.exit(1)


# Exibir falas formatadas 
def mostrar_falas_console(resultado):
    falas_formatadas = []
    for item in resultado.get("utterances", []):
        speaker = item["speaker"]
        texto = fill(item["text"], width=90)
        nome = f"\033[1;31mSDR:\033[0m" if speaker == "A" else f"\033[1;34mCliente:\033[0m"
        falas_formatadas.append(f"{nome} {texto}\n")
    return "\n".join(falas_formatadas)


# Obter falas formatadas 
def obter_falas_para_arquivo(resultado):
    """Gera o texto das falas formatado, mas sem códigos de cor."""
    falas_formatadas = []
    for item in resultado.get("utterances", []):
        speaker = item["speaker"]
        texto = fill(item["text"], width=90)
        nome = f"SDR" if speaker == "A" else f"Cliente"
        falas_formatadas.append(f"{nome}: {texto}\n")
    return "\n".join(falas_formatadas)



# Gerar resumo com GPT 
def gerar_resumo(texto):
    print("\n🤖 Gerando resumo inteligente (GPT)...")
    try:
        resposta = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "Resuma a conversa telefônica abaixo de forma objetiva, em português."},
                {"role": "user", "content": texto}
            ]
        )
        print("✅ Resumo gerado.")
        return resposta.choices[0].message.content.strip() 
    except Exception as e:
        print(f"❌ Erro ao gerar resumo com OpenAI: {e}")
        return "Erro ao gerar resumo."


# Salvar resultado em TXT 
def salvar_em_arquivo(caminho_audio_original, transcricao_formatada, resumo_texto):
    """Salva a transcrição e o resumo em um arquivo .txt dentro da pasta PASTA_RESULTADOS."""
    print(f"\n💾 Salvando resultado...")

    # Pega o nome do arquivo original (ex: "teste1.mp3") e remove a extensão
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

    caminho_audio = "/home/duda/python_transcricao/teste/teste1.mp3"  
    # -----------------------------------------------------------

    if not os.path.exists(caminho_audio):
        print(f"❌ Erro: O arquivo de áudio especificado não existe.")
        print(f"   Caminho verificado: {caminho_audio}")
        print(f"   Por favor, edite o 'caminho_audio' no final do script.")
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
    texto_transcricao_completo = resultado.get("text", "")
    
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