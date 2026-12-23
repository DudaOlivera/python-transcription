# Transcritor e Resumidor de Áudio (AssemblyAI + Ollama)

Script em Python que transcreve um arquivo de áudio e gera um resumo da conversa.

  * **AssemblyAI** faz a transcrição em português e identifica quem está falando (diarização).
  * **Ollama** gera o resumo localmente, de graça. O texto da transcrição não sai da sua máquina.

O resultado é salvo em um arquivo `.txt`.

## Funcionalidades

  * Envia um áudio local (ex: `.mp3`) para a AssemblyAI.
  * Transcreve em português e numera os falantes como "Pessoa 1", "Pessoa 2"..., na ordem em que cada um fala pela primeira vez.
  * Mostra a transcrição no terminal, com uma cor por pessoa.
  * Gera um resumo com um modelo local do Ollama.
  * Salva transcrição e resumo em `transcricoes_salvas/<nome_do_audio>_transcricao_resumo.txt`.

## Instalação

```bash
python -m venv venv
source venv/bin/activate        # Windows: .\venv\Scripts\activate
pip install requests python-dotenv
```

Instale o [Ollama](https://ollama.com/download) e baixe o modelo:

```bash
ollama pull llama3.1:8b-instruct-q4_K_M
```

O modelo ocupa cerca de 5 GB e roda bem em uma GPU com 6 GB. Sem GPU ele também funciona, só que mais devagar.

## Configuração

Copie o arquivo de exemplo e coloque sua chave da AssemblyAI (em assemblyai.com/dashboard, seção API Keys):

```bash
cp .env.example .env
```

```
ASSEMBLYAI_API_KEY=sua_chave_da_assemblyai
PASTA_RESULTADOS=transcricoes_salvas
```

Opcionalmente, troque o modelo com `OLLAMA_MODEL=...` ou o endereço do Ollama com `OLLAMA_URL=...`.

O `.env` está no `.gitignore`. Nunca faça commit dele.

## Como usar

Com o Ollama rodando (`ollama serve`, se ele não iniciar sozinho):

```bash
python transcrever.py caminho/para/audio.mp3
```

Sem argumento, o script usa o áudio de exemplo `exemplos/exemplo.mp3`:

```bash
python transcrever.py
```

## Resultado

Se você processou `ligacao.mp3`, o resultado fica em `transcricoes_salvas/ligacao_transcricao_resumo.txt`:

```txt
TRANSCRIÇÃO POR FALANTE
───────────────────────────────────────────────────────────────────────────────
Pessoa 1: Olá, tudo bem?
Pessoa 2: Oi, tudo bem.
Pessoa 1: Estou ligando referente ao...
...

RESUMO GERAL DA CONVERSA
───────────────────────────────────────────────────────────────────────────────
A Pessoa 1 ligou para discutir [tópico]. A Pessoa 2 mencionou [ponto principal]...
```

O resumo vem de um modelo local menor e pode conter erros. Confira antes de usar.

## Privacidade

Áudios e transcrições podem ter dados de clientes. O `.gitignore` bloqueia arquivos de áudio e a pasta `transcricoes_salvas/`. A única exceção é `exemplos/exemplo.mp3`, um áudio de exemplo sem dados de clientes. Não coloque gravações reais no repositório.
