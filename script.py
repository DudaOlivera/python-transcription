import requests
import time

ASSEMBLYAI_API_KEY = "SEU_API_KEY_AQUI"

def transcrever_audio(audio_url):
    # 1. Enviar áudio para AssemblyAI
    endpoint = "https://api.assemblyai.com/v2/transcript"
    headers = {
        "authorization": ASSEMBLYAI_API_KEY,
        "content-type": "application/json"
    }
    data = {
        "audio_url": audio_url,
        "speaker_labels": True,  # Ativa diarização
        "iab_categories": True    # Se quiser categorias automáticas
    }
    response = requests.post(endpoint, json=data, headers=headers)
    transcript_id = response.json()["id"]

    # 2. Aguardar conclusão da transcrição
    status = ""
    while status != "completed":
        poll = requests.get(f"{endpoint}/{transcript_id}", headers=headers)
        status = poll.json()["status"]
        if status == "failed":
            raise Exception("Transcrição falhou")
        time.sleep(5)  # Esperar 5s antes de checar novamente

    result = poll.json()
    return {
        "text": result["text"],
        "speakers": result.get("utterances", []),  # Lista de falas com quem falou
        "summary": result.get("summary", "")
    }

# Exemplo de uso
audio_url = "URL_DO_AUDIO_DO_BITRIX"
transcricao = transcrever_audio(audio_url)

print("=== Transcrição completa ===")
print(transcricao["text"])

print("\n=== Diarização ===")
for utt in transcricao["speakers"]:
    print(f"Falante {utt['speaker']}: {utt['text']}")

print("\n=== Resumo automático ===")
print(transcricao["summary"])
