import requests
import time
import json
import sys

# NÃO PRECISAMOS MAIS DO 'import google.generativeai'
# Isso mata o erro 'v1beta'

# ⬇️ Cole sua chave da AssemblyAI aqui
ASSEMBLYAI_API_KEY = "0721de2a4db34b48b847ffa592f368e1" 
# ⬇️⬇️⬇️ COLOQUE SUA *NOVA* CHAVE DO GOOGLE AQUI ⬇️⬇️⬇️
GOOGLE_API_KEY = "SUA_NOVA_CHAVE_DO_GOOGLE_GEMINI_AQUI" 

# ---------------------------
# Upload do áudio local (Mocado)
# ---------------------------
def upload_audio(file_path):
    upload_url = "https://api.assemblyai.com/v2/upload"
    headers = {"authorization": ASSEMBLYAI_API_KEY}

    def read_file(filename, chunk_size=5242880):
        with open(filename, "rb") as f:
            while True:
                data = f.read(chunk_size)
                if not data:
                    break
                yield data

    try:
        response = requests.post(upload_url, headers=headers, data=read_file(file_path))
        response.raise_for_status() 
        return response.json()["upload_url"]
    except Exception as e:
        print(f"🚨 Erro no Upload: {e}")
        sys.exit(1)


# ---------------------------
# Enviar para AssemblyAI transcrever
# ---------------------------
def transcrever_audio(audio_url):
    endpoint = "https://api.assemblyai.com/v2/transcript"
    headers = {"authorization": ASSEMBLYAI_API_KEY, "content-type": "application/json"}
    data = {"audio_url": audio_url, "speaker_labels": True, "language_code": "pt"}

    try:
        response = requests.post(endpoint, json=data, headers=headers)
        response.raise_for_status() 
    except requests.exceptions.HTTPError as e:
        print(f"🚨 Erro ao criar transcrição: {e.response.json()}")
        raise e

    transcript_id = response.json()["id"]
    status = ""
    while status != "completed" and status != "failed":
        poll = requests.get(f"{endpoint}/{transcript_id}", headers=headers)
        poll.raise_for_status()
        status = poll.json()["status"]
        if status == "failed":
            raise Exception(f"❌ Transcrição falhou: {poll.json().get('error')}")
        print(f"⏳ Processando... (ID: {transcript_id}) Status: {status}")
        time.sleep(5)

    print("✅ Transcrição concluída.")
    return poll.json()

# ---------------------------
# (NOVO) Resumir usando Google Gemini (API REST - Só com requests)
# ---------------------------
def resumir_com_gemini_rest(transcricao_data):
    """
    Pega o JSON da transcrição e envia para a API REST do Gemini resumir.
    Usa apenas a biblioteca 'requests'.
    """
    if not GOOGLE_API_KEY or GOOGLE_API_KEY == "SUA_NOVA_CHAVE_DO_GOOGLE_GEMINI_AQUI":
        print("🤖 A 'GOOGLE_API_KEY' não foi definida na linha 11. Pulando resumo.")
        return None

    print("🤖 Solicitando resumo com IA (Google Gemini via REST)...")
    
    # 1. Formata o texto para a IA
    texto_para_resumir = ""
    speaker_map = {"A": "Hunter", "B": "Cliente", "spk_0": "Hunter", "spk_1": "Cliente"}
    
    if "utterances" in transcricao_data and transcricao_data["utterances"]:
        for utt in transcricao_data["utterances"]:
            speaker_label = utt.get("speaker", "A") 
            nome = speaker_map.get(speaker_label, f"Falante {speaker_label}")
            text = utt.get("text", "")
            texto_para_resumir += f"{nome}: {text}\n"
    else:
        texto_para_resumir = transcricao_data.get("text", "")

    if not texto_para_resumir.strip():
        return "Não foi possível extrair texto da transcrição para resumir."

    # 2. Cria o Prompt
    prompt_completo = f"""
    Você é um assistente de vendas e sua tarefa é resumir a seguinte transcrição de uma ligação entre um 'Hunter' (vendedor) e um 'Cliente'.

    Seu resumo deve ser profissional, em português, e estruturado da seguinte forma:

    **1. Motivo da Ligação:**
    (Descreva o produto/serviço oferecido pelo Hunter e o motivo inicial do contato).

    **2. Posição do Cliente:**
    (Descreva o interesse do Cliente, suas principais dúvidas, como custo, e se ele já utiliza soluções parecidas).

    **3. Próximos Passos:**
    (Descreva o que foi combinado no final da ligação, como o envio de um link, agendamento de reunião, etc.).

    **Transcrição para Resumir:**
    ---
    {texto_para_resumir}
    ---
    """
    
    # 3. Configura a chamada REST
    # Este é o "ramal" novo, que usa 'v1' e não 'v1beta'
    url_rest = f"https://generativelanguage.googleapis.com/v1/models/gemini-pro:generateContent?key={GOOGLE_API_KEY}"
    
    # O formato do JSON é um pouco diferente pela API REST
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt_completo}
                ]
            }
        ]
    }
    
    headers = {"Content-Type": "application/json"}

    # 4. Faz a chamada com 'requests'
    try:
        response = requests.post(url_rest, headers=headers, json=payload, timeout=30)
        response.raise_for_status() # Se der erro (400, 404, 500), falha aqui
        
        resultado = response.json()
        
        # O caminho para o texto de resposta é este:
        resumo = resultado['candidates'][0]['content']['parts'][0]['text']
        print("✅ Resumo gerado.")
        return resumo

    except requests.exceptions.HTTPError as e:
        print(f"\n🚨🚨🚨 Erro ao chamar a API REST do Gemini 🚨🚨🚨")
        print(f"Erro: {e}")
        try:
            # Tenta mostrar o erro que a API mandou
            erro_json = e.response.json()
            print(f"Detalhes da API: {json.dumps(erro_json, indent=2)}")
            if erro_json.get("error", {}).get("code") == 400:
                 print("\nERRO 400: 'API key not valid'. Sua chave está errada, expirou ou você a expôs publicamente.")
        except:
            print(f"Resposta recebida (não-JSON): {e.response.text}")
        return None
    except Exception as e:
        print(f"🚨 Erro inesperado ao processar a resposta do Gemini: {e}")
        return None


# ---------------------------
# Montar transcrição completa estilizada E RESUMO
# ---------------------------
def transcricao_estilizada(transcricao_data, resumo_texto):
    """
    Formata a transcrição com nomes de falantes (Hunter/Cliente)
    e anexa o resumo no final.
    """
    speaker_map = {
        "spk_0": "Hunter",
        "spk_1": "Cliente",
        "A": "Hunter",
        "B": "Cliente"
    }

    texto_estilizado = "=== Transcrição da Chamada ===\n\n"
    
    if "utterances" in transcricao_data and transcricao_data["utterances"]:
        for utt in transcricao_data["utterances"]:
            speaker_label = utt.get("speaker", "A") 
            nome = speaker_map.get(speaker_label, f"Falante {speaker_label}")
            text = utt.get("text", "")
            texto_estilizado += f"{nome}:\n    {text}\n\n"
    else:
        texto_total = transcricao_data.get("text", "Nenhum texto retornado.")
        texto_estilizado += f"Texto Completo:\n    {texto_total}\n\n"

    if resumo_texto:
        texto_estilizado += "\n=== Resumo da Reunião (Gerado por IA) ===\n\n"
        texto_estilizado += resumo_texto.strip()
    else:
        texto_estilizado += "\n=== Resumo da Reunião ===\n\nNão foi possível gerar o resumo.\n"

    return texto_estilizado

# ---------------------------
# Programa principal
# ---------------------------
if __name__ == "__main__":
    
    audio_file = "/home/duda/Documentos/projetos_ia/python_transcricao/teste/teste1.mp3" 

    try:
        print(f"🎵 Fazendo upload de {audio_file}...")
        audio_url = upload_audio(audio_file)
        print("✅ Upload concluído:", audio_url)

        print("📜 Criando transcrição do áudio...")
        transcricao_data = transcrever_audio(audio_url)
        
        resumo_gerado = None
        if transcricao_data.get("status") == "completed":
            # Chama a nova função REST
            resumo_gerado = resumir_com_gemini_rest(transcricao_data)
        else:
            print("A transcrição falhou, não é possível gerar o resumo.")

        texto_final = transcricao_estilizada(transcricao_data, resumo_gerado)
        
        print("\n" + ("="*30) + "\n")
        print(texto_final)
        print("\n" + ("="*30) + "\n")

    except Exception as e:
        print(f"\n🚨 O processamento foi interrompido por um erro.")
        print(e)