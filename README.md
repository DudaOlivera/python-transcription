# Transcritor e Resumidor de Áudio (AssemblyAI + Ollama)

Script em Python que transcreve um arquivo de áudio e gera um resumo da conversa.

  * **AssemblyAI** faz a transcrição em português e identifica quem está falando (diarização).
  * **Ollama** gera o resumo localmente, de graça. O resumo não depende de nenhum serviço na nuvem.

O resultado é salvo em um arquivo `.txt`.

## Funcionalidades

  * Envia um áudio local (ex: `.mp3`) para a AssemblyAI.
  * Transcreve em português e numera os falantes como "Pessoa 1", "Pessoa 2"..., na ordem em que cada um fala pela primeira vez.
  * Mostra a transcrição no terminal, com uma cor por pessoa.
  * Gera um resumo com um modelo local do Ollama. O LLM recebe as falas identificadas por pessoa ("Pessoa 1: ...") e atribui cada ponto a quem o disse.
  * Em conversas longas que não cabem na janela de contexto do modelo, resume por blocos e depois junta os resumos.
  * Aplica tempo limite nas chamadas à AssemblyAI e à espera pela transcrição.
  * Salva transcrição e resumo em `transcricoes_salvas/<nome_do_audio>_transcricao_resumo.txt`.

## Tecnologias
  * **Python 3**
  * **AssemblyAI**: transcrição em português e identificação de falantes (API REST).
  * **Ollama** com o modelo `llama3.1:8b-instruct-q4_K_M`: geração do resumo em execução local.
  * **requests**: chamadas HTTP às duas APIs.
  * **python-dotenv**: leitura das configurações do `.env`.
  * **pydub**, **webrtcvad** e **SQLite**: usados apenas no validador de chamadas.

## Arquitetura
```mermaid
flowchart LR
    A[Áudio local .mp3] -->|upload| B[API externa: AssemblyAI]
    B -->|transcrição + falantes| C[transcrever.py]
    C -->|falas 'Pessoa N: ...'| D[Ollama local]
    D -->|resumo| C
    C --> E[transcricoes_salvas/*.txt]
```
Fluxo: o áudio é enviado à AssemblyAI, que devolve as falas separadas por pessoa. O script envia esse texto ao Ollama, que roda na sua máquina e devolve o resumo. Transcrição e resumo são salvos em um `.txt`.

## Instalação

```bash
git clone https://github.com/DudaOlivera/python-transcription.git
cd python-transcription
python -m venv venv
source venv/bin/activate        # Windows: .\venv\Scripts\activate
pip install -r requirements.txt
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

Opcionalmente:
  * `OLLAMA_MODEL=...` troca o modelo.
  * `OLLAMA_URL=...` troca o endereço do Ollama.
  * `TIMEOUT_TRANSCRICAO=...` define quantos segundos esperar pela AssemblyAI (padrão: 1800).
  * `MAX_CHARS_POR_BLOCO=...` define o tamanho máximo de texto por chamada ao Ollama (padrão: 60000).

Se `ASSEMBLYAI_API_KEY` não estiver configurada, o script avisa e encerra antes de enviar o áudio.

O `.env` está no `.gitignore`. Nunca faça commit dele.

## Privacidade
  * **O áudio é enviado à AssemblyAI** para ser transcrito. Ele fica sujeito aos termos e à política de privacidade deles. Não envie gravações que você não possa compartilhar com um serviço externo.
  * **O resumo é gerado localmente.** O texto da transcrição é enviado só ao Ollama, no seu computador (`localhost`), e não passa por nenhum serviço externo nessa etapa.
  * O `.env` (com a chave da API) e a pasta `transcricoes_salvas/` estão no `.gitignore`, para não irem ao repositório.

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


## Validador de chamadas
A pasta `validador/` tem scripts separados que verificam os áudios antes da transcrição (duração mínima de 20 s e, na versão técnica, detecção de voz). Eles precisam do `ffmpeg` instalado no sistema.
```bash
pip install -r validador/requirements.txt
python validador/processador_validador_tecnico.py
```
