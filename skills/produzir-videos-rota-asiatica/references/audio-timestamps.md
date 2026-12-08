# Análise de áudio e timestamps

## O que medir

O áudio da narração é a base de toda a montagem. Nunca estime os tempos só pelo texto. Meça o arquivo real.

## Comandos base

Ver duração e formato:

```sh
ffprobe -v error -show_entries format=duration,size -show_entries stream=codec_name,sample_rate,channels,duration -of default=noprint_wrappers=1 "caminho/do/audio.mp3"
```

Detectar pausas:

```sh
ffmpeg -i "caminho/do/audio.mp3" -af silencedetect=noise=-35dB:d=0.4 -f null - 2>&1 | grep -E "silence_(start|end)"
```

O comando acima lista silêncios com início, fim e duração. Use limiar -30dB para áudio de voz gravado e -35dB para narração TTS limpa.

## Energia por janela

O script `scripts/analyze_audio.py` decodifica o áudio para 16 kHz mono e calcula o RMS a cada 0.25s ou 0.5s. Valores baixos seguidos indicam pausa ou respiração. Valores altos seguidos indicam fala ativa.

Use a saída para confirmar os silêncios do `silencedetect` e para achar mudanças de frase que não geraram silêncio total.

## Como dividir

1. Liste as frases da transcrição na ordem.
2. Marque cada silêncio maior que 0.35s como possível fronteira de bloco.
3. Some as palavras por bloco e compare com a duração. Fala em português brasileiro fica perto de 2.5 a 3 palavras por segundo em narração calma.
4. Agrupe frases curtas no mesmo bloco para manter poucos cortes. O limite é 7 segundos por cena.
5. Anote cada bloco como `início - fim` com duas casas decimais. Exemplo real do projeto China: 0.00-4.81, pausa 4.81-5.20, 5.20-8.00, 8.00-11.11.
6. Exemplo real do projeto Japão, narração de 45.44s: 0.00-7.03, pausa 7.03-7.60, 7.60-13.56, pausa 13.56-14.26, 14.26-19.43, pausa 19.43-19.85, 19.85-26.85, pausa 26.85-27.39, 27.39-32.70, pausa 32.70-33.31, 33.31-39.58, pausa 39.58-40.29, 40.29-45.44.

## Pausas na montagem

Não deixe buraco de vídeo na pausa. Congele o último frame do trecho anterior durante a pausa com `tpad=stop_mode=clone:stop_duration=<duração da pausa>`. Isso mantém o vídeo com a mesma duração do áudio e o corte acontece no fim da pausa, que soa natural.

Se a pausa estiver no meio de um bloco, deixe o vídeo continuar. Só congele nas fronteiras entre blocos.

## Verificação

Depois de montar, rode `ffprobe` no final e confira se a duração é igual à do áudio. Extraia frames nos tempos de corte para confirmar que a cena certa está no tempo certo.
