---
name: capcut-mcp-unofficial
description: Crea e controlla bozze locali modificabili in CapCut Desktop su Mac. Usala per assemblare tagli, più reel nello stesso progetto, titoli e SRT, mantenendo i video originali su disco.
---

# Montare in CapCut Desktop

- Usa `create_reels` per creare una timeline per reel. Passa percorsi assoluti. I video restano su disco o sull’SSD. Controlla che l’SSD resti montato quando apri il progetto.
- Ogni clip ha `start` e `end` in secondi **nel video originale**. Le clip partono una dopo l’altra nell’ordine fornito. I tempi di `title` e dell’SRT sono invece **nel reel montato**, a partire da zero.
- Usa `validate_only: true` per controllare un piano prima di scrivere. Leggi la durata e i tagli restituiti. Per creare la bozza, rimuovi il flag e usa `register_in_capcut: true` per inserirla nella schermata Progetti. Per salvarla fuori dalla libreria usa `output_folder` con una cartella esistente.
- Usa `inspect_draft` con il `draft_path` restituito per controllare tracce e file mancanti. `registered: true` conferma l’iscrizione nel catalogo CapCut. La riproduzione nell’app richiede una verifica a parte.
- Per un montaggio da intervista, ricava i tagli dalla trascrizione o dall’ascolto. Mantieni i passaggi comprensibili da soli. L’import SRT mantiene i cue come testo modificabile. Per una richiesta di solo SRT consegna il file.

## Esempio verificabile

Genera un video di prova e un SRT con FFmpeg e Python:

```bash
demo="$(mktemp -d /tmp/capcut-mcp-demo.XXXXXX)"
ffmpeg -v error -f lavfi -i testsrc2=s=320x240:r=25 -t 8 -c:v libx264 "$demo/source.mp4"
python3 -c 'import pathlib,sys; pathlib.Path(sys.argv[1]).write_text("1\n00:00:00,000 --> 00:00:01,000\nPrima clip\n\n2\n00:00:01,250 --> 00:00:02,500\nSeconda clip\n", encoding="utf-8")' "$demo/demo.srt"
printf '%s\n' "$demo"
```

Sostituisci `/tmp/capcut-mcp-demo.XXXXXX` con la cartella stampata. Chiama `create_reels` con questi argomenti:

```json
{
  "project_name": "Prova due reel",
  "output_folder": "/tmp/capcut-mcp-demo.XXXXXX",
  "reels": [
    {
      "name": "Due tagli",
      "clips": [
        {"path": "/tmp/capcut-mcp-demo.XXXXXX/source.mp4", "start": 0.5, "end": 2},
        {"path": "/tmp/capcut-mcp-demo.XXXXXX/source.mp4", "start": 4, "end": 6}
      ],
      "title": {"text": "Due estratti", "start": 0, "end": 1.5},
      "srt_path": "/tmp/capcut-mcp-demo.XXXXXX/demo.srt"
    },
    {
      "name": "Taglio singolo",
      "clips": [{"path": "/tmp/capcut-mcp-demo.XXXXXX/source.mp4", "start": 2, "end": 4}]
    }
  ]
}
```

Risultato atteso: due timeline da 3,5 s e 2 s. La prima contiene due clip, un titolo e due cue SRT. Entrambe referenziano lo stesso MP4 originale. Per provarla nella libreria di CapCut, rimuovi `output_folder` e passa `"register_in_capcut": true` con un nome progetto libero.

## Comandi a basso livello

Per una composizione incrementale, chiama `create_draft {"width":1080,"height":1920}` e riusa il suo `draft_id` nella stessa sessione. Con `add_video` usa `video_url` per il percorso, `start` e `end` per il sorgente, `target_start` per la posizione in timeline. Con `add_subtitle` usa `srt_path`. Completa con `save_draft` e leggi `draft_path`. Gli errori MCP indicano un'operazione fallita. Un ID sconosciuto richiede il ripristino del flusso dalla bozza corretta.
