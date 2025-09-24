import requests
import time
import json

ASSEMBLYAI_API_KEY = "0721de2a4db34b48b847ffa592f368e1"

# ---------------------------
# Upload do áudio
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

    response = requests.post(upload_url, headers=headers, data=read_file(file_path))
    response.raise_for_status()
    return response.json()["upload_url"]

# ---------------------------
# Enviar para AssemblyAI transcrever
# ---------------------------
def transcrever_audio(audio_url):
    endpoint = "https://api.assemblyai.com/v2/transcript"
    headers = {"authorization": ASSEMBLYAI_API_KEY, "content-type": "application/json"}

    # Forçar português e ativar identificação de falantes
    data = {
        "audio_url": audio_url,
        "speaker_labels": True,
        "language_code": "pt"  # força o reconhecimento em português
    }

    # Cria a transcrição
    response = requests.post(endpoint, json=data, headers=headers)
    response.raise_for_status()
    transcript_id = response.json()["id"]

    # Espera até a transcrição estar completa
    status = ""
    while status != "completed":
        poll = requests.get(f"{endpoint}/{transcript_id}", headers=headers)
        poll.raise_for_status()
        status = poll.json()["status"]
        if status == "failed":
            raise Exception("❌ Transcrição falhou")
        print("⏳ Processando... status:", status)
        time.sleep(5)

    return poll.json()

# ---------------------------
# Montar transcrição completa estilizada
# ---------------------------
def transcricao_estilizada(transcricao_data):
    # Dicionário para substituir spk_0 / spk_1 por nomes reais
    speaker_map = {
        "spk_0": "Entrevistador MHM",
        "spk_1": "Paulo Muzy",
        "A": "Entrevistador MHM",
        "B": "Paulo Muzy"
    }

    texto_estilizado = ""
    if "utterances" in transcricao_data and transcricao_data["utterances"]:
        for utt in transcricao_data["utterances"]:
            speaker = utt.get("speaker", "A")
            nome = speaker_map.get(speaker, speaker)
            text = utt.get("text", "")
            texto_estilizado += f"{nome}:\n    {text}\n\n"
        return texto_estilizado
    else:
        # Se não houver utterances, usa o texto total
        texto_total = transcricao_data.get("text", "")
        # Apenas coloca um recuo no texto
        return f"Texto:\n    {texto_total}"

# ---------------------------
# Programa principal
# ---------------------------
if __name__ == "__main__":
    audio_file = "teste.mp3"  # substitua pelo seu arquivo

    print(f"🎵 Fazendo upload de {audio_file}...")
    audio_url = upload_audio(audio_file)
    print("✅ Upload concluído:", audio_url)

    print("📜 Criando transcrição completa do áudio...")
    transcricao_data = transcrever_audio(audio_url)

    # Texto final estilizado
    texto_falantes = transcricao_estilizada(transcricao_data)
    print("\n=== Transcrição Estilizada ===\n")
    print(texto_falantes)
