# Transcritor e Resumidor de Áudio (AssemblyAI + OpenAI)

Este é um script em Python que automatiza o processo de transcrever arquivos de áudio e gerar um resumo inteligente da conversa.

Ele utiliza:

  * **AssemblyAI** para a transcrição de áudio e identificação de falantes (diarização).
  * **OpenAI (GPT-4o-mini)** para gerar um resumo objetivo do texto transcrito.

O resultado final é salvo em um arquivo `.txt` formatado.

## Funcionalidades

  * Faz upload de um arquivo de áudio local (ex: `.mp3`).
  * Transcreve o áudio em português, identificando "Hunter" (Falante A) e "Cliente" (Falante B).
  * Exibe a transcrição formatada no terminal.
  * Envia a transcrição para a OpenAI e gera um resumo.
  * Salva a transcrição completa e o resumo em um arquivo de texto (ex: `nome_do_audio_transcricao_resumo.txt`).

## Instalação

Recomenda-se o uso de um ambiente virtual (`venv`) para isolar as dependências.

```bash
# Crie um ambiente virtual (ex: 'venv')
python -m venv venv

# Ative o ambiente (Linux/macOS)
source venv/bin/activate
# (Windows)
# .\venv\Scripts\activate

# Instale as bibliotecas necessárias
pip install requests openai
```

## Configuração

Antes de executar, você precisa configurar duas coisas diretamente no script Python:

1.  **Chaves de API:**
    Abra o arquivo (`.py`) e insira suas chaves de API nas seguintes variáveis:

    ```python
    ASSEMBLYAI_API_KEY ="SUA_CHAVE_DA_ASSEMBLYAI_AQUI"
    OPENAI_API_KEY = "SUA_CHAVE_DA_OPENAI_AQUI"
    ```

2.  **Caminho do Áudio:**
    Na parte final do script (`if __name__ == "__main__":`), altere a variável `caminho_audio` para apontar para o arquivo de áudio que você deseja processar.

    ```python
    if __name__ == "__main__":
        caminho_audio = "/caminho/para/seu/audio.mp3"  # <-- MUDE AQUI
        
        # ... resto do código ...
    ```

## Como Usar

Com seu ambiente virtual ativado e as configurações feitas, basta executar o script:

```bash
python seu_script.py
```

O script irá exibir o progresso no terminal, incluindo o envio, o status de processamento, a transcrição final e o resumo.

## Resultado

Após a execução, um novo arquivo de texto será criado no mesmo diretório do script, com o nome baseado no seu arquivo de áudio.

**Exemplo:** Se você processou `teste1.mp3`, o resultado será salvo em `teste1_transcricao_resumo.txt`.

O conteúdo do arquivo será:

```txt
🎙️ TRANSCRIÇÃO POR FALANTE
───────────────────────────────────────────────────────────────────────────────
Hunter: Olá, aqui é o Hunter, tudo bem?
Cliente: Oi, tudo bem.
Hunter: Eu estou ligando referente ao...
...

🧠 RESUMO GERAL DA CONVERSA
───────────────────────────────────────────────────────────────────────────────
O Hunter ligou para o Cliente para discutir [Tópico]. O Cliente mencionou [Ponto Principal].
Ambos concordaram em [Próximo Passo].
```
