# UNO Q Chat – Local AI on an Arduino Board

A browser chat interface for a language model running locally through [Ollama](https://ollama.com), built for the Arduino UNO Q. The board serves the page, runs the model and reports its own CPU, memory and temperature.

![Chat interface with the 3D globe](docs/interface.png)

> The interface and code comments are in Turkish. The screenshot was taken on a PC with a fake model, so the board readings are empty.

## Features

- **Local model.** Prompts go to Ollama on the same machine, not to a cloud API.
- **Streaming replies** with a stop button and tokens-per-second readout.
- **Live board status:** CPU, RAM, temperature, disk and uptime.
- **3D globe** in three.js that changes colour and speed while the model is thinking, listening or speaking.
- **Voice mode** (Chrome or Edge).
- **No Python packages.** The server uses only the standard library, and the page loads nothing from a CDN.

## Run it

On the board, with Python 3 and Ollama installed:

```bash
ollama pull gemma3:1b
python3 server.py
```

Then open `http://<board-ip>:8080`.

To try the interface on any computer without a model:

```bash
python tests/fake_ollama.py      # http://127.0.0.1:8080
```

| Variable | Default | Purpose |
|---|---|---|
| `CHAT_PORT` | `8080` | Web server port |
| `CHAT_HOST` | `0.0.0.0` | Listening address; `127.0.0.1` keeps it private to the machine |
| `CHAT_OLLAMA` | `127.0.0.1:11434` | Ollama address |

## Security and privacy

- There is no login. With the default settings, anyone on the same network can use the chat. Do not expose the port to the internet.
- Voice mode uses the browser's speech recognition, which may send audio to the browser vendor. Text chat stays on your network.
- Browsers allow the microphone only on `localhost` or HTTPS, so voice needs a tunnel, for example `ssh -L 8080:localhost:8080 user@board`.

## How it works

`server.py` serves four fixed files, reads board status from `/proc` and `/sys`, and forwards `/api/chat` to Ollama chunk by chunk. `index.html` holds the whole interface. The last 12 messages are sent as context; nothing is saved to disk.

## Tests

```bash
python -m unittest discover -s tests -v
```

They run the real server against a fake Ollama and cover streaming, error forwarding, an unreachable model, oversized requests, blocked file paths and board status parsing.

## Credits

- [three.js](https://threejs.org) r149 (`three.min.js`), MIT License
- `earth.jpg` comes from the three.js r149 example textures

## License

MIT
